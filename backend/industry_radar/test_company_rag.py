import json
from datetime import date
from unittest.mock import Mock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from benchmark.test_recommendations import RecommendationFixture
from .company_rag import retrieve_company
from .financials import financial_hash
from .models import CompanyFinancialSnapshot


class CompanyRagTests(RecommendationFixture, TestCase):
    def setUp(self):
        self.build_fixture()
        self.case.review_status = 'draft'
        self.case.save()
        self.params = {'company_id': self.company.pk, 'years': [2024],
                       'as_of': date(2025, 12, 31), 'question': '로봇 양산 시점은?',
                       'external_ai_consent': True}
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = '/api/radar/company-chat/'

    def financial(self):
        payload = {'currency': 'KRW', 'accounts': {
            'revenue': {'current': '2000000', 'previous': '1000000'},
            'cost_of_sales': {'current': '1600000', 'previous': '900000'},
        }}
        return CompanyFinancialSnapshot.objects.create(
            report=self.later, scope='OFS', **payload, source_hash=financial_hash(payload))

    def test_company_paragraph_is_usable_without_approved_case(self):
        rows = retrieve_company(self.params)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['text'], self.block.text)
        self.assertEqual(rows[0]['proof']['source_url'], self.later.source_url)

    def test_wrong_company_year_and_cutoff_do_not_leak_sources(self):
        for changes in ({'company_id': self.company.pk + 100}, {'years': [2023]},
                        {'as_of': date(2024, 1, 1)}):
            with self.subTest(changes=changes):
                self.assertEqual(retrieve_company({**self.params, **changes}), [])

    def test_unreviewed_changed_or_old_parser_blocks_are_excluded(self):
        for changes in ({'review_state': 'quarantined'}, {'text_sha256': '0' * 64},
                        {'parser_version': 'old-parser'}):
            original = {key: getattr(self.block, key) for key in changes}
            for key, value in changes.items():
                setattr(self.block, key, value)
            self.block.save()
            self.assertEqual(retrieve_company(self.params), [])
            for key, value in original.items():
                setattr(self.block, key, value)
            self.block.save()

    def test_withdrawn_report_is_excluded(self):
        self.later.is_withdrawn = True
        self.later.save()
        self.assertEqual(retrieve_company(self.params), [])

    def test_financial_values_have_explicit_derived_source(self):
        snapshot = self.financial()
        rows = retrieve_company({**self.params, 'question': '매출액과 원가율'})
        self.assertEqual(len(rows), 1)
        self.assertIn('2000000KRW', rows[0]['text'])
        self.assertIn('원가율: 80.00%', rows[0]['text'])
        self.assertEqual(rows[0]['proof']['source_kind'], 'financial')
        self.assertIsNone(rows[0]['proof']['source_block_id'])
        self.assertEqual(rows[0]['proof']['source_id'], f'financial:{snapshot.pk}')
        snapshot.source_hash = '0' * 64
        snapshot.save()
        self.assertEqual(retrieve_company({**self.params, 'question': '매출액과 원가율'}), [])

    def test_short_revenue_change_question_prioritizes_verified_financials(self):
        self.financial()
        rows = retrieve_company({**self.params, 'question': '최근 매출 변화는?'})
        self.assertTrue(rows)
        self.assertEqual(rows[0]['proof']['source_kind'], 'financial')
        self.assertIn('매출액: 2000000KRW', rows[0]['text'])

    @patch('industry_radar.rag_services.GMSClient')
    def test_example_questions_use_selected_financial_evidence_without_ai(self, client):
        snapshot = self.financial()
        params = {'company_id': self.company.pk, 'years': '2024', 'as_of': '2025-12-31'}
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        self.assertIn('선택한 연도의 회사 전체 매출액은 얼마인가요?', response.data['suggested_questions'])
        self.assertNotIn('연구개발비는 얼마인가요?', response.data['suggested_questions'])
        self.assertNotIn('실제 양산은 언제 시작했나요?', response.data['suggested_questions'])
        snapshot.source_hash = '0' * 64
        snapshot.save()
        response = self.client.get(self.url, params)
        self.assertNotIn('선택한 연도의 회사 전체 매출액은 얼마인가요?', response.data['suggested_questions'])
        client.assert_not_called()

    def test_examples_do_not_fall_back_to_other_years(self):
        self.financial()
        response = self.client.get(self.url, {
            'company_id': self.company.pk, 'years': '2023', 'as_of': '2025-12-31',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['suggested_questions'], [])

    def test_api_catalog_and_answer_do_not_require_case_id(self):
        catalog = self.client.get(self.url, {'company_id': self.company.pk})
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual(catalog.data['company']['years'], [2023, 2024])
        provider = Mock(model='test', base='https://example.test', responses=True)

        def answer(messages, schema):
            source = json.loads(messages[1]['content'])['passages'][0]
            return {'answerable': True, 'claims': [{
                'statement': '공시에서 로봇 부품 양산을 확인했습니다.',
                'source_block_id': source['source_block_id'], 'quote': source['text'],
            }]}, {}

        provider.extract.side_effect = answer
        with patch('industry_radar.rag_services.GMSClient', return_value=provider):
            result = self.client.post(self.url, self.params, format='json')
            self.assertEqual(result.status_code, 200, result.data)
            self.assertFalse(result.data['unknown'])
            self.assertTrue(self.client.post(self.url, self.params, format='json').data['cache_hit'])
            self.assertEqual(provider.extract.call_count, 1)

    def test_missing_evidence_skips_external_ai(self):
        with patch('industry_radar.rag_services.GMSClient') as client:
            result = self.client.post(self.url, {**self.params, 'question': '우주선 연료는?'}, format='json')
            self.assertEqual(result.status_code, 200)
            self.assertTrue(result.data['unknown'])
            client.assert_not_called()

    def test_external_consent_is_still_required(self):
        result = self.client.post(self.url, {**self.params, 'external_ai_consent': False}, format='json')
        self.assertEqual(result.status_code, 400)
