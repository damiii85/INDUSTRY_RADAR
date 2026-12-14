from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from industry_radar.models import BusinessReport, CompanySnapshot
from .models import Company


class PublicCompanyAPITests(TestCase):
    def setUp(self):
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
