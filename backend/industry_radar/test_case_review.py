from django.test import TestCase
import hashlib

from companies.models import Company
from .case_review import CaseReviewError, link_draft_cases, review_plan
from .models import BusinessCase, BusinessReport, CaseObservation, SourceBlock
from .review_audit import case_link_suggestions


class CaseReviewTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(corp_code='00123456', name='검토기업')
        self.source = self.case('aam-later', 'AAM 비즈니스 진출')
        self.target = self.case('aam-earlier', 'AAM 사업')
        report = BusinessReport.objects.create(
            company=self.company, fiscal_year=2024, report_type='A001',
            rcept_no='20250317000001', period_end='2024-12-31',
            filed_at='2025-03-17T00:00:00Z', raw_sha256='a' * 64,
        )
        self.observation = CaseObservation.objects.create(
            case=self.source, report=report, event_key='later', stage='planned',
            review_status='review_required', summary='AAM 사업 수행 예정',
            evidence=[{'source_block_id': 1, 'quote': '예정'}],
        )

    def case(self, key, title):
        return BusinessCase.objects.create(
            company=self.company, case_key=key, title=title,
            subject={'type': 'group'}, review_status='review_required', is_active=False,
        )

    def test_preview_does_not_move_and_link_retains_original_and_evidence(self):
        plan = review_plan(self.source.pk, self.target.pk)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.case_id, self.source.pk)
        link_draft_cases(self.source.pk, self.target.pk, plan['expected_hash'],
                         '두 보고서 모두 같은 Supernal AAM 합작법인 사업을 기술함')
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.case_id, self.target.pk)
        self.assertEqual(self.observation.evidence[0]['quote'], '예정')
        self.assertEqual(self.observation.review_status, 'review_required')
        self.assertTrue(BusinessCase.objects.filter(pk=self.source.pk).exists())
        self.target.refresh_from_db()
        self.assertFalse(self.target.is_active)
        self.assertEqual(self.observation.validation['case_link_history'][0]['source_case_id'],
                         self.source.pk)

    def test_intervening_review_edit_rejects_stale_plan_without_moving(self):
        plan = review_plan(self.source.pk, self.target.pk)
        self.observation.summary = '사용자가 검토한 새 요약'
        self.observation.save()
        with self.assertRaisesMessage(CaseReviewError, 'STALE_REVIEW_PLAN'):
            link_draft_cases(self.source.pk, self.target.pk, plan['expected_hash'], '검토 중 변경 보호 확인')
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.case_id, self.source.pk)

    def test_approved_data_is_protected(self):
        self.observation.review_status = 'approved'
        self.observation.save()
        with self.assertRaisesMessage(CaseReviewError, 'REVIEWED_OBSERVATION_PROTECTED'):
            review_plan(self.source.pk, self.target.pk)

    def test_other_company_and_subject_scope_cannot_be_linked(self):
        self.target.subject = {'type': 'parent'}
        self.target.save()
        with self.assertRaisesMessage(CaseReviewError, 'DIFFERENT_SUBJECT_SCOPE'):
            review_plan(self.source.pk, self.target.pk)
        self.target.company = Company.objects.create(corp_code='00123457', name='다른기업')
        self.target.save()
        with self.assertRaisesMessage(CaseReviewError, 'DIFFERENT_COMPANY'):
            review_plan(self.source.pk, self.target.pk)

    def test_link_suggestion_needs_verified_shared_quote_and_never_moves_rows(self):
        earlier_report = BusinessReport.objects.create(
            company=self.company, fiscal_year=2023, report_type='A001',
            rcept_no='20240317000001', period_end='2023-12-31',
            filed_at='2024-03-17T00:00:00Z', raw_sha256='a' * 64,
        )
        earlier = CaseObservation.objects.create(
            case=self.target, report=earlier_report, event_key='earlier',
            stage='planned', review_status='review_required',
        )
        text = 'Supernal 합작법인은 AAM 기체개발 및 연관 사업을 수행할 예정입니다.'
        for observation in [earlier, self.observation]:
            block = SourceBlock.objects.create(
                report=observation.report, parser_version='test', block_key='aam',
                order=0, text=text, text_sha256=hashlib.sha256(text.encode()).hexdigest(),
                review_state='ready',
            )
            observation.evidence = [{'source_block_id': block.pk, 'quote': text}]
            observation.save()
        suggestions = case_link_suggestions()
        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0]['source_case_id'], self.source.pk)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.case_id, self.source.pk)
        block.review_state = 'quarantined'
        block.save()
        self.assertEqual(case_link_suggestions(), [])
