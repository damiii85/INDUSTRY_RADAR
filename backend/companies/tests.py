from datetime import datetime
import hashlib
from zoneinfo import ZoneInfo
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from industry_radar.models import BusinessReport, CompanySnapshot, SourceBlock
from industry_radar.parsing import PARSER_VERSION
from industry_radar.case_drafts import prepare_case_drafts
from .models import Company


class PublicCompanyAPITests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()
        self.company = Company.objects.create(
            corp_code='00123456', name='검증기업', stock_code='012345',
            industry_code='303', profile={
                'ceo_nm': '대표', 'corp_name_eng': 'Example',
                'internal_private': 'do-not-publish',
            },
        )
        self.other = Company.objects.create(
            corp_code='00999999', name='다른기업', is_supported=True,
        )
        self.report = self.make_report('20250317000001')

    def make_report(self, receipt, **changes):
        data = {
            'company': self.company, 'fiscal_year': 2024,
            'period_end': '2024-12-31', 'report_type': 'A001',
            'rcept_no': receipt, 'filed_at': datetime(
                2025, 3, 17, tzinfo=ZoneInfo('Asia/Seoul'),
            ), 'filed_at_precision': 'date', 'report_name': '사업보고서 (2024.12)',
            'raw_path': 'private/raw.zip', 'raw_sha256': 'a' * 64,
            'source_url': f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',
        }
        return BusinessReport.objects.create(**{**data, **changes})

    def snapshot(self, **changes):
        return CompanySnapshot.objects.create(**{
            'report': self.report, 'processing_key': 'b' * 64,
            'feature_text': '공개 전 사업', 'llm_model': 'test',
            'prompt_version': 'test', 'schema_version': 'test',
            'embedding_model': 'test', 'embedding_dimensions': 1536,
            'embedding_input_hash': 'c' * 64,
            'facts': {'private_fact': 'do-not-publish'}, **changes,
        })

    @patch('requests.get')
    @patch('requests.post')
    def test_public_search_uses_db_and_never_calls_external_apis(self, post, get):
        response = self.client.get('/api/companies/', {'q': '검증'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['corp_code'], '00123456')
        get.assert_not_called()
        post.assert_not_called()

    def test_codes_and_filters_preserve_leading_zeroes(self):
        for query in ('00123456', '012345'):
            self.assertEqual(self.client.get('/api/companies/', {'q': query}).data['count'], 1)
        self.assertEqual(self.client.get('/api/companies/', {'industry': '303', 'year': 2024}).data['count'], 1)
        self.assertEqual(self.client.get('/api/companies/', {'supported_only': True}).data['results'][0]['id'], self.other.pk)

    def test_suggestions_rank_initials_and_exact_codes(self):
        Company.objects.create(corp_code='00000001', name='한국검증기업')
        for query in ('ㄱ', 'ㄱㅈ', 'ᄀᄌ', '검ㅈ'):
            with self.subTest(query=query):
                response = self.client.get('/api/companies/suggestions/', {'q': query})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data['results'][0]['id'], self.company.pk)
        for query in ('012345', '00123456', '검기업'):
            response = self.client.get('/api/companies/suggestions/', {'q': query})
            self.assertEqual(response.data['results'][0]['id'], self.company.pk)
        self.assertEqual(self.client.get('/api/companies/', {'q': 'ㄱㅈ'}).data['count'], 2)

    def test_suggestions_prefer_name_match_then_reports_and_limit_rows(self):
        exact = Company.objects.create(corp_code='00000001', name='검증')
        Company.objects.create(corp_code='00000002', name='검증산업', stock_code='000001')
        for index in range(3, 10):
            Company.objects.create(corp_code=f'{index:08}', name=f'검증업체{index}')
        response = self.client.get('/api/companies/suggestions/', {'q': '검증'})
        results = response.data['results']
        self.assertEqual(len(results), 6)
        self.assertEqual([item['id'] for item in results[:2]], [exact.pk, self.company.pk])
        self.assertEqual(set(results[0]), {'id', 'name', 'stock_code', 'corp_code'})
        self.assertEqual(self.client.get('/api/companies/suggestions/').status_code, 400)

    def test_query_validation_and_pagination(self):
        for params in ({'q': 'x' * 101}, {'year': 'wrong'}, {'page': 0},
                       {'page_size': 51}, {'unknown': 'x'}):
            self.assertEqual(self.client.get('/api/companies/', params).status_code, 400)
        response = self.client.get('/api/companies/', {'page_size': 1})
        self.assertEqual(response.data['count'], 2)
        self.assertEqual(len(response.data['results']), 1)
        self.assertIsNotNone(response.data['next'])
        self.assertTrue(response.data['next'].startswith('/api/companies/'))

    def test_unapproved_analysis_does_not_become_available(self):
        self.snapshot(review_status='review_required')
        response = self.client.get(f'/api/companies/{self.company.pk}/')
        self.assertEqual(response.data['analysis_status'], 'review_required')
        self.assertEqual(response.data['available_years'], [])
        self.assertEqual(response.data['collected_years'], [2024])
        self.assertNotIn('do-not-publish', str(response.data))
        self.assertNotIn('private_fact', str(response.data))

    def test_approved_active_analysis_marks_public_year(self):
        self.snapshot(review_status='approved', is_active=True)
        response = self.client.get(f'/api/companies/{self.company.pk}/')
        self.assertEqual(response.data['available_years'], [2024])
        self.assertEqual(response.data['analysis_status'], 'ready')

    def test_report_metadata_does_not_expose_storage_or_facts(self):
        self.snapshot(review_status='review_required')
        response = self.client.get(f'/api/companies/{self.company.pk}/reports/')
        self.assertEqual(response.status_code, 200)
        result = response.data['results'][0]
        self.assertEqual(result['analysis_status'], 'review_required')
        self.assertTrue(result['selected'])
        for key in ('raw_path', 'raw_sha256', 'facts', 'feature_text'):
            self.assertNotIn(key, result)

    def test_historical_cutoff_uses_then_available_version(self):
        self.report.is_current = False
        self.report.save()
        correction = self.make_report(
            '20250617000001', is_correction=True, supersedes=self.report,
            filed_at=datetime(2025, 6, 17, tzinfo=ZoneInfo('Asia/Seoul')),
        )
        url = f'/api/companies/{self.company.pk}/reports/'
        past = self.client.get(url, {'as_of': '2025-04-01'})
        self.assertEqual(past.data['results'][0]['id'], self.report.pk)
        now = self.client.get(url, {'as_of': '2025-07-01'})
        self.assertEqual(now.data['results'][0]['id'], correction.pk)
        versions = self.client.get(url, {'as_of': '2025-07-01', 'include_versions': True})
        self.assertEqual(versions.data['count'], 2)
        self.assertEqual([row['selected'] for row in versions.data['results']], [True, False])

    def test_no_report_before_cutoff_does_not_fall_back(self):
        response = self.client.get(f'/api/companies/{self.company.pk}/reports/', {'as_of': '2024-01-01'})
        self.assertEqual(response.data['count'], 0)

    def test_withdrawn_latest_does_not_resurrect_old_version(self):
        self.report.is_current = False
        self.report.save()
        self.make_report('20250617000001', is_withdrawn=True,
                         filed_at=datetime(2025, 6, 17, tzinfo=ZoneInfo('Asia/Seoul')))
        response = self.client.get(f'/api/companies/{self.company.pk}/reports/', {'as_of': '2025-07-01'})
        self.assertEqual(response.data['count'], 0)

    def test_missing_company_returns_404(self):
        self.assertEqual(self.client.get('/api/companies/999999/').status_code, 404)
        self.assertEqual(self.client.get('/api/companies/999999/reports/').status_code, 404)

    def source_paragraph(self, **changes):
        text = '자동차 및 자동차 부품을 생산하고 판매하는 사업을 운영하고 있습니다. ' * 4
        return SourceBlock.objects.create(**{
            'report': self.report, 'parser_version': PARSER_VERSION,
            'block_key': 'overview', 'order': 0,
            'section_path': ['II. 사업의 내용', '1. 사업의 개요'],
            'kind': 'paragraph', 'text': text,
            'text_sha256': hashlib.sha256(text.encode()).hexdigest(),
            'review_state': 'ready', **changes,
        })

    def test_verified_original_overview_can_be_read_without_publishing_ai_draft(self):
        self.snapshot(review_status='review_required')
        block = self.source_paragraph()
        result = self.client.get(f'/api/companies/{self.company.pk}/reports/').data['results'][0]
        overview = result['business_overview']
        self.assertEqual(overview['text'], block.text)
        self.assertEqual(overview['rcept_no'], self.report.rcept_no)
        self.assertEqual(overview['fiscal_year'], 2024)
        self.assertEqual(result['analysis_status'], 'review_required')
        self.assertNotIn('private_fact', str(result))

    def test_quarantined_or_hash_mismatched_overview_is_not_published(self):
        block = self.source_paragraph(review_state='quarantined')
        url = f'/api/companies/{self.company.pk}/reports/'
        self.assertIsNone(self.client.get(url).data['results'][0]['business_overview'])
        block.review_state = 'ready'
        block.text_sha256 = '0' * 64
        block.save()
        self.assertIsNone(self.client.get(url).data['results'][0]['business_overview'])

    def test_long_overview_keeps_exact_source_offsets_and_truncation_label(self):
        text = '공개 사업개요 문장입니다. ' * 200
        self.source_paragraph(text=text, text_sha256=hashlib.sha256(text.encode()).hexdigest())
        overview = self.client.get(f'/api/companies/{self.company.pk}/reports/').data['results'][0]['business_overview']
        self.assertTrue(overview['truncated'])
        self.assertEqual(overview['char_end'], 2000)
        self.assertEqual(overview['text'], text[:2000])

    def test_case_drafts_are_inactive_unapproved_and_idempotent(self):
        block = self.source_paragraph()
        snapshot = self.snapshot(
            review_status='review_required', facts={'new_businesses': [{
                'value': '로봇 부품', 'stage': 'planned', 'subject': 'parent',
                'event_date': None,
                'evidence': [{'source_block_id': block.pk, 'quote': block.text}],
            }]}, validation={'input': {'passages': [
                {'source_block_id': block.pk, 'text': block.text},
            ]}},
        )
        _, rows, rejected = prepare_case_drafts(snapshot.pk)
        self.assertEqual(rejected, 0)
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]['case'].is_active)
        self.assertEqual(rows[0]['observation'].review_status, 'review_required')
        self.assertIsNone(rows[0]['observation'].event_date)
        rows[0]['case'].first_observed_fiscal_year = 2025
        rows[0]['case'].save()
        self.assertFalse(prepare_case_drafts(snapshot.pk)[1][0]['created'])
        rows[0]['case'].refresh_from_db()
        self.assertEqual(rows[0]['case'].first_observed_fiscal_year, 2024)

    def test_case_draft_rejects_quote_outside_original_ai_input(self):
        block = self.source_paragraph()
        snapshot = self.snapshot(facts={'business_changes': [{
            'value': '지원하지 않는 주장', 'evidence': [{'source_block_id': block.pk, 'quote': block.text}],
        }]}, validation={'input': {'passages': []}})
        _, rows, rejected = prepare_case_drafts(snapshot.pk)
        self.assertEqual(rows, [])
        self.assertEqual(rejected, 1)

    def test_draft_keeps_plan_date_separate_from_actual_event(self):
        text = '2025년 로봇 부품 양산을 시작할 예정입니다.'
        block = self.source_paragraph(text=text, text_sha256=hashlib.sha256(text.encode()).hexdigest())
        snapshot = self.snapshot(facts={'new_businesses': [{
            'value': '로봇 부품', 'stage': 'planned', 'subject': 'parent',
            'event_date': '2025',
            'evidence': [{'source_block_id': block.pk, 'quote': block.text}],
        }]}, validation={'input': {'passages': [
            {'source_block_id': block.pk, 'text': block.text},
        ]}})
        observation = prepare_case_drafts(snapshot.pk)[1][0]['observation']
        self.assertIsNone(observation.event_date)
        self.assertIsNone(observation.planned_production_date)
        self.assertEqual(observation.validation['planned_event_date'],
                         {'value': '2025', 'precision': 'year'})

    def test_regeneration_preserves_reviewed_case_link(self):
        from industry_radar.case_review import link_draft_cases, review_plan
        from industry_radar.models import BusinessCase, CaseObservation

        block = self.source_paragraph()
        snapshot = self.snapshot(facts={'new_businesses': [{
            'value': 'AAM 사업 진출', 'stage': 'planned', 'subject': 'group',
            'evidence': [{'source_block_id': block.pk, 'quote': block.text}],
        }]}, validation={'input': {'passages': [{'source_block_id': block.pk, 'text': block.text}]}})
        source = prepare_case_drafts(snapshot.pk)[1][0]['case']
        target = BusinessCase.objects.create(
            company=self.company, case_key='aam-canonical', title='AAM',
            subject={'type': 'group'}, review_status='review_required', is_active=False,
        )
        plan = review_plan(source.pk, target.pk)
        link_draft_cases(source.pk, target.pk, plan['expected_hash'], '같은 사업 주체와 같은 AAM 사업임을 검토')
        row = prepare_case_drafts(snapshot.pk)[1][0]
        self.assertFalse(row['created'])
        self.assertEqual(row['case'].pk, target.pk)
        self.assertEqual(CaseObservation.objects.count(), 1)
