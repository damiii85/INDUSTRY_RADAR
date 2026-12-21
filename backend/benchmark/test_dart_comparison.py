from datetime import date, datetime
import hashlib
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from companies.models import Company
from industry_radar.financials import financial_hash
from industry_radar.models import (
    BusinessCase, BusinessReport, CaseObservation, CompanyFinancialSnapshot, SourceBlock,
)
from industry_radar.parsing import PARSER_VERSION
from .models import AIUsageEvent


class DartComparisonTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='내 검색 기업', corp_code='00000001')
        self.peer = Company.objects.create(name='다른 검색 기업', corp_code='00000002')
        self.client = APIClient()
        self.url = '/api/companies/compare/'

    def report(self, company, year, receipt, *, scope='CFS', currency='KRW', revenue='1400'):
        report = BusinessReport.objects.create(
            company=company, fiscal_year=year, period_end=date(year, 12, 31), report_type='A001',
            rcept_no=receipt, filed_at=timezone.make_aware(datetime(year + 1, 3, 20)),
            source_url=f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',
            active_parser_version=PARSER_VERSION,
        )
        accounts = {'revenue': {'current': revenue, 'previous': '1000'},
                    'cost_of_sales': {'current': '900', 'previous': '800'}}
        payload = {'currency': currency, 'accounts': accounts}
        CompanyFinancialSnapshot.objects.create(
            report=report, scope=scope, source_hash=financial_hash(payload), **payload,
        )
        return report

    def compare(self, **options):
        return self.client.get(self.url, {
            'company_id': self.company.pk, 'peer_id': self.peer.pk, 'as_of': '2026-06-01', **options,
        })

    def test_default_compares_most_recent_common_year_and_same_scope(self):
        self.report(self.company, 2023, '20240320000001')
        self.report(self.peer, 2023, '20240320000002')
        self.report(self.company, 2024, '20250320000001', revenue='1500')
        self.report(self.peer, 2024, '20250320000002', revenue='1300')
        self.report(self.peer, 2025, '20260320000002')

        result = self.compare().data

        self.assertEqual(result['fiscal_year'], 2024)
        self.assertEqual(result['shared_years'], [2024, 2023])
        self.assertEqual(result['company']['financial_metrics']['revenue'], '1500')
        self.assertEqual(result['peer']['financial_metrics']['revenue'], '1300')
        self.assertEqual(result['financial_comparison']['deltas']['revenue'], '200')
        self.assertEqual(len(result['company']['coverage']), 5)

    def test_scope_or_data_gap_cannot_produce_a_comparison_delta(self):
        self.report(self.company, 2024, '20250320000001', scope='CFS')
        self.report(self.peer, 2024, '20250320000002', scope='OFS')
        response = self.compare()
        self.assertEqual(response.data['financial_comparison']['status'], 'scope_mismatch')
        self.assertIsNone(response.data['financial_comparison']['deltas'])

        requested = self.compare(scope='CFS')
        self.assertEqual(requested.data['financial_comparison']['status'], 'data_pending')
        self.assertIsNone(requested.data['peer']['financial_metrics'])

    def test_catalogue_company_without_reports_can_still_be_selected(self):
        self.report(self.company, 2024, '20250320000001')
        response = self.compare()
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data['fiscal_year'])
        self.assertEqual(response.data['available_years'], [2024])
        self.assertIsNone(self.compare(year=2024).data['peer']['report'])

    def test_same_company_is_rejected(self):
        self.assertEqual(self.compare(peer_id=self.company.pk).status_code, 400)

    def test_private_report_preserves_snapshot_and_matches_strategy_version(self):
        self.report(self.company, 2024, '20250320000001', revenue='1500')
        self.report(self.peer, 2024, '20250320000002')
        comparison = self.compare().data
        version = comparison['comparison_version']
        payload = {
            'company_id': self.company.pk, 'peer_id': self.peer.pk,
            'year': 2024, 'scope': 'CFS', 'as_of': '2026-06-01',
            'comparison_version': version,
        }
        url = '/api/benchmark/me/reports/'
        self.assertEqual(self.client.get(url).status_code, 401)
        user = get_user_model().objects.create_user(username='report-owner')
        other = get_user_model().objects.create_user(username='report-reader')
        self.client.force_authenticate(user)
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 400)
        cache = {'comparison_version': version, 'missing_data': ['공시 자료 부족']}
        event = AIUsageEvent.objects.create(
            user=user, operation='dart_strategy', status=AIUsageEvent.Status.SUCCEEDED,
            request_key='a' * 64, reserved_calls=1, response_cache=cache,
        )
        payload['strategy_id'] = event.pk
        self.assertEqual(self.client.post(url, {**payload, 'comparison_version': '0' * 64}, format='json').status_code, 409)
        event.response_cache = {**cache, 'comparison_version': '1' * 64}
        event.save(update_fields=['response_cache'])
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 400)
        event.response_cache = cache
        event.save(update_fields=['response_cache'])
        created = self.client.post(url, payload, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 200)
        detail_url = f"{url}{created.data['id']}/"
        self.client.force_authenticate(other)
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 404)
        self.client.force_authenticate(user)
        self.company.name = '변경된 회사명'
        self.company.save(update_fields=['name'])
        saved = self.client.get(detail_url).data
        self.assertEqual(saved['comparison']['company']['name'], comparison['company']['name'])
        self.assertEqual(saved['strategy'], cache)
        self.assertEqual(self.client.get(url).data['count'], 1)
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(url).data['count'], 0)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    @patch('benchmark.dart_strategy.GMSClient')
    def test_outdated_comparison_stops_strategy_before_provider_call(self, client):
        self.client.force_authenticate(get_user_model().objects.create_user(username='strategy-owner'))
        response = self.client.post('/api/benchmark/strategy/', {
            'company_id': self.company.pk, 'peer_id': self.peer.pk, 'as_of': '2026-06-01',
            'comparison_version': '0' * 64, 'external_ai_consent': True,
        }, format='json')
        self.assertEqual(response.status_code, 409)
        client.assert_not_called()

    def test_timeline_uses_approved_citations_at_cutoff(self):
        report = self.report(self.company, 2025, '20260320000001')
        self.report(self.peer, 2025, '20260320000002')
        quote = '해당 연도에 공급을 개시했다.'
        block = SourceBlock.objects.create(
            report=report, parser_version=PARSER_VERSION, block_key='b000001', order=1,
            kind='paragraph', text=quote, text_sha256=hashlib.sha256(quote.encode()).hexdigest(),
            review_state='ready',
        )
        case = BusinessCase.objects.create(
            company=self.company, case_key='test-case', title='공급 사례', existing_business='설비',
            expansion_business='신제품', review_status='approved', is_active=True,
        )
        CaseObservation.objects.create(
            report=report, case=case, event_key='supply', product_label='신제품',
            change_kind='business_changes', stage='production_supply', review_status='approved',
            event_date={'value': '2025', 'precision': 'year'}, summary=quote,
            evidence=[{'source_block_id': block.pk, 'quote': quote}],
        )

        response = self.compare()
        self.assertEqual(response.data['company']['changes'][0]['citations'][0]['quote'], quote)
        self.assertEqual(response.data['company']['coverage'][-1]['status'], 'reviewed_change')
        past = self.compare(year=2025, as_of='2026-01-31')
        self.assertEqual(past.data['company']['changes'], [])
