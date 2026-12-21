from decimal import Decimal
import hashlib
from unittest.mock import Mock

from django.test import TestCase, SimpleTestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from companies.models import Company
from .models import BusinessReport, RevenueStructure, SourceBlock
from .revenue import compare_structures
from .revenue_import import import_structure
from .services import DartClient, DartError


class RevenueTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(corp_code='00123456', name='합성 부품기업')
        self.report = BusinessReport.objects.create(
            company=self.company, fiscal_year=2024, period_end='2024-12-31', report_type='A001',
            rcept_no='20250317000001', filed_at='2025-03-17T00:00:00Z',
            raw_sha256='a' * 64, source_url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20250317000001',
        )
        text = '단위 백만원. 연결 매출: 자동차 부품 80, 로봇 부품 20, 합계 100.'
        self.block = SourceBlock.objects.create(
            report=self.report, parser_version='test', block_key='sales', order=0,
            kind='paragraph', text=text, text_sha256=hashlib.sha256(text.encode()).hexdigest(),
            review_state='ready',
        )
        proof = [{'source_block_id': self.block.pk, 'quote': text}]
        self.payload = {
            'rcept_no': self.report.rcept_no, 'period_start': '2024-01-01', 'period_end': '2024-12-31',
            'period_kind': 'annual', 'accounting_scope': 'consolidated', 'accounting_basis': 'IFRS',
            'classification_basis': 'business-v1', 'coverage_status': 'complete',
            'currency': 'KRW', 'unit_multiplier': 1000000, 'total_revenue': '100',
            'total_evidence': proof, 'segments': [
                {'label': '자동차 부품', 'comparable_key': 'auto-parts', 'revenue': '80', 'evidence': proof},
                {'label': '로봇 부품', 'comparable_key': 'robot-parts', 'revenue': '20', 'evidence': proof},
            ],
        }
        self.client = APIClient()
        self.url = f'/api/companies/{self.company.pk}/revenue-structures/'

    def test_draft_import_idempotent_and_hidden_until_reviewed(self):
        row, created = import_structure(self.payload)
        self.assertTrue(created)
        self.assertFalse(import_structure(self.payload)[1])
        self.assertEqual(self.client.get(self.url).data['results'], [])
        row.review_status = 'approved'
        row.save()
        result = self.client.get(self.url).data['results'][0]
        self.assertEqual(result['dominant_segment'], '자동차 부품')
        self.assertEqual(result['segments'][0]['calculated_share'], '80.0000')
        self.assertEqual(Decimal(result['segments'][0]['revenue_base_units']), Decimal('80000000'))

    def test_wrong_quote_and_company_source_are_rejected_atomically(self):
        self.payload['segments'][0]['evidence'][0]['quote'] = '없는 문장'
        with self.assertRaises(ValidationError):
            import_structure(self.payload)
        self.assertEqual(RevenueStructure.objects.count(), 0)

    def test_incomplete_total_is_not_used_to_claim_dominant_business(self):
        self.payload['coverage_status'] = 'partial'
        self.payload['total_revenue'] = None
        self.payload['total_evidence'] = []
        self.payload['segments'] = [self.payload['segments'][1]]
        row, _ = import_structure(self.payload)
        row.review_status = 'approved'
        row.save()
        result = self.client.get(self.url).data['results'][0]
        self.assertIsNone(result['dominant_segment'])
        self.assertIsNone(result['segments'][0]['calculated_share'])

    def test_complete_coverage_requires_sum_and_exact_values(self):
        self.payload['segments'][0]['revenue'] = '81'
        with self.assertRaises(ValidationError):
            import_structure(self.payload)
        self.assertEqual(RevenueStructure.objects.count(), 0)

    def test_review_edit_is_not_overwritten_by_changed_import(self):
        row, _ = import_structure(self.payload)
        self.payload['total_revenue'] = '101'
        with self.assertRaises(ValidationError):
            import_structure(self.payload)
        row.refresh_from_db()
        self.assertEqual(row.total_revenue, Decimal('100'))

    def test_historical_cutoff_does_not_leak_future_report(self):
        row, _ = import_structure(self.payload)
        row.review_status = 'approved'
        row.save()
        self.assertEqual(self.client.get(self.url, {'as_of': '2025-01-01'}).data['results'], [])

    def test_invalid_query_rejected(self):
        self.assertEqual(self.client.get(self.url, {'from_year': 2025, 'to_year': 2021}).status_code, 400)

    def test_new_unreviewed_correction_suppresses_old_approved_revenue(self):
        row, _ = import_structure(self.payload)
        row.review_status = 'approved'
        row.save()
        self.report.is_current = False
        self.report.save()
        BusinessReport.objects.create(
            company=self.company, fiscal_year=2024, period_end='2024-12-31', report_type='A001',
            rcept_no='20250617000001', filed_at='2025-06-17T00:00:00Z',
            raw_sha256='b' * 64, is_correction=True, supersedes=self.report,
        )
        self.assertEqual(self.client.get(self.url, {'as_of': '2025-04-01'}).data['status'], 'ready')
        self.assertEqual(self.client.get(self.url).data['results'], [])

    def test_modified_source_after_approval_is_not_published(self):
        row, _ = import_structure(self.payload)
        row.review_status = 'approved'
        row.save()
        self.block.text_sha256 = '0' * 64
        self.block.save()
        self.assertEqual(self.client.get(self.url).data['results'], [])

    def test_other_company_case_cannot_be_associated(self):
        from .models import BusinessCase
        other = Company.objects.create(corp_code='00123457', name='다른 기업')
        case = BusinessCase.objects.create(company=other, case_key='other')
        self.payload['segments'][0]['case_id'] = case.pk
        with self.assertRaises(ValidationError):
            import_structure(self.payload)
        self.assertEqual(RevenueStructure.objects.count(), 0)


class RevenueComparisonTests(SimpleTestCase):
    def structure(self, year, multiplier=1):
        from datetime import date
        row = Mock(period_kind='annual', accounting_scope='consolidated', accounting_basis='IFRS',
                   classification_basis='v1', currency='KRW', unit_multiplier=multiplier,
                   period_start=date(year, 1, 1), period_end=date(year, 12, 31))
        row.report.company_id = 1
        row.segments.all.return_value = [Mock(comparable_key='robot', label='로봇',
                                            amount_precision='exact', revenue=Decimal('20'))]
        return row

    def test_unit_normalization_and_zero_denominator(self):
        before, after = self.structure(2023, 1000), self.structure(2024)
        after.segments.all.return_value[0].revenue = Decimal('30000')
        self.assertEqual(compare_structures(before, after)['segments'][0]['change_percent'], '50.0000')
        before.segments.all.return_value[0].revenue = Decimal('0')
        self.assertIsNone(compare_structures(before, after)['segments'][0]['change_percent'])

    def test_scope_and_classification_changes_cannot_be_compared(self):
        before, after = self.structure(2023), self.structure(2024)
        after.accounting_scope = 'separate'
        self.assertFalse(compare_structures(before, after)['comparable'])
        after.accounting_scope = 'consolidated'
        after.classification_basis = 'restated-v2'
        self.assertFalse(compare_structures(before, after)['comparable'])


class DisclosureInventoryTests(SimpleTestCase):
    def test_correction_history_requested_and_not_silently_truncated(self):
        client = DartClient('test-key')
        client.get = Mock(return_value={'status': '000', 'list': [{'corp_code': '00123456'}], 'total_page': 2})
        with self.assertRaisesMessage(DartError, 'DART_INVENTORY_PAGE_LIMIT'):
            client.disclosure_inventory('00123456', '20250101', '20251231', max_pages=1)
        self.assertEqual(client.get.call_args.args[1]['last_reprt_at'], 'N')
