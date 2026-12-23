"""Two-company scope, source attribution, partial answers and cache isolation."""
import json
from datetime import date
from unittest.mock import Mock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import AccountProfile
from benchmark.test_recommendations import RecommendationFixture, sha
from companies.models import Company
from .ai_client import AIError
from .company_rag import retrieve_comparison
from .models import SourceBlock
from .rag_services import validate_answer


class ComparisonRagTests(RecommendationFixture, TestCase):
    def setUp(self):
        self.build_fixture()
        self.peer = Company.objects.create(corp_code='00876543', name='비교대상기업')
        self.peer_report = self.report(self.peer, 2024, '20250317000002')
        text = '2024년 8월 로봇 부품 양산을 시작했습니다.'
        self.peer_block = SourceBlock.objects.create(
            report=self.peer_report, parser_version='test-parser', block_key='robot',
            order=0, kind='paragraph', text=text, text_sha256=sha(text), review_state='ready',
        )
        self.params = {'company_id': self.company.pk, 'peer_id': self.peer.pk,
                       'years': [2024], 'as_of': date(2025, 12, 31),
                       'question': '우리 기업과 분석 기업의 로봇 양산 시점을 비교해 주세요.',
                       'external_ai_consent': True}
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = '/api/radar/company-chat/'

    def provider(self, *, partial=False, unknown=False):
        provider = Mock(model='test-comparison', base='https://example.test', responses=True)

        def answer(messages, schema):
            self.pack = json.loads(messages[1]['content'])
            rows = self.pack['passages'][:1] if partial else self.pack['passages']
            return {'answerable': not unknown, 'claims': [] if unknown else [{
                'statement': f"{item['company_name']}: {item['text']}",
                'source_block_id': item['source_block_id'], 'quote': item['text'],
            } for item in rows]}, {}

        provider.extract.side_effect = answer
        return provider

    def test_retrieval_keeps_both_companies_and_correct_provenance(self):
        rows = retrieve_comparison(self.params)
        self.assertEqual({p['proof']['company_id'] for p in rows}, {self.company.pk, self.peer.pk})
        for row in rows:
            expected = self.later if row['proof']['company_id'] == self.company.pk else self.peer_report
            self.assertEqual(row['proof']['rcept_no'], expected.rcept_no)
            self.assertEqual(row['proof']['source_url'], expected.source_url)

    def test_per_company_budget_does_not_crowd_out_peer(self):
        for index in range(8):
            text = f'로봇 부품 양산 {index}번 공시 근거입니다.'
            SourceBlock.objects.create(
                report=self.later, parser_version='test-parser', block_key=f'extra-{index}',
                order=index + 1, kind='paragraph', text=text, text_sha256=sha(text), review_state='ready',
            )
        rows = retrieve_comparison(self.params)
        self.assertEqual(sum(row['proof']['company_id'] == self.company.pk for row in rows), 5)
        self.assertEqual(sum(row['proof']['company_id'] == self.peer.pk for row in rows), 1)

    def test_registered_company_is_resolved_server_side(self):
        AccountProfile.objects.create(user=self.user, nickname='회원', analysis_company=self.company)
        response = self.client.get(self.url, {'company_id': self.peer.pk})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['comparison'])
        self.assertEqual(response.data['company']['company_id'], self.company.pk)
        self.assertEqual(response.data['peer']['company_id'], self.peer.pk)
        params = {k: v for k, v in self.params.items() if k != 'peer_id'}
        params['company_id'] = self.peer.pk
        with patch('industry_radar.rag_services.GMSClient', return_value=self.provider()):
            result = self.client.post(self.url, params, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data['scope']['peer_id'], self.peer.pk)
        self.assertEqual(result.data['comparison_status'], 'both_grounded')

    def test_missing_registered_company_preserves_explicit_single_scope(self):
        result = self.client.get(self.url, {'company_id': self.company.pk})
        self.assertFalse(result.data['comparison'])
        self.assertTrue(result.data['scope_notice'])

    def test_same_or_nonexistent_company_is_rejected(self):
        for peer_id, expected in ((self.company.pk, 400), (9999999, 404)):
            result = self.client.post(self.url, {**self.params, 'peer_id': peer_id}, format='json')
            self.assertEqual(result.status_code, expected)

    def test_invalid_large_ids_are_validation_errors(self):
        for key in ('company_id', 'peer_id'):
            response = self.client.get(self.url, {'company_id': self.company.pk, key: 2**100})
            self.assertEqual(response.status_code, 400)
            response = self.client.post(self.url, {**self.params, key: 2**100}, format='json')
            self.assertEqual(response.status_code, 400)

    def test_suggestions_require_evidence_from_both_companies(self):
        for block in (self.block, self.peer_block):
            block.section_path = ['사업의 개요']
            block.text = '주요 사업은 로봇 부품 제조 사업입니다.'
            block.text_sha256 = sha(block.text)
            block.save()
        query = {'company_id': self.company.pk, 'peer_id': self.peer.pk,
                 'years': '2024', 'as_of': '2025-12-31'}
        with patch('industry_radar.rag_services.GMSClient') as provider:
            first = self.client.get(self.url, query)
            self.assertIn('두 기업의 주요 사업을 공시 근거로 비교해 주세요.', first.data['suggested_questions'])
            self.peer_block.review_state = 'quarantined'
            self.peer_block.save()
            second = self.client.get(self.url, query)
            self.assertEqual(second.data['suggested_questions'], [])
            provider.assert_not_called()

    def test_company_names_that_overlap_are_not_misidentified(self):
        self.peer.name = self.company.name + '부품'
        self.peer.save()
        rows = retrieve_comparison(self.params)
        output = {'answerable': True, 'claims': [{
            'statement': f'{self.peer.name}의 양산을 확인했습니다.',
            'source_block_id': self.peer_block.pk, 'quote': self.peer_block.text,
        }]}
        statements, citations = validate_answer(output, rows)
        self.assertEqual(len(statements), 1)
        self.assertEqual(citations[0]['company_id'], self.peer.pk)

    def test_cutoff_and_year_apply_to_both_sides(self):
        self.assertEqual(retrieve_comparison({**self.params, 'as_of': date(2024, 1, 1)}), [])
        self.assertEqual(retrieve_comparison({**self.params, 'years': [2022]}), [])
        self.peer_report.is_withdrawn = True
        self.peer_report.save()
        rows = retrieve_comparison(self.params)
        self.assertEqual({row['proof']['company_id'] for row in rows}, {self.company.pk})

    def test_both_sides_answer_with_individual_citations_and_cached_pair(self):
        provider = self.provider()
        with patch('industry_radar.rag_services.GMSClient', return_value=provider):
            first = self.client.post(self.url, self.params, format='json')
            second = self.client.post(self.url, self.params, format='json')
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data['comparison_status'], 'both_grounded')
        self.assertEqual(first.data['missing_data'], [])
        self.assertEqual(len(first.data['retrieval']['per_company']), 2)
        self.assertTrue(second.data['cache_hit'])
        self.assertEqual(provider.extract.call_count, 1)
        self.assertEqual({p['company_name'] for p in self.pack['passages']}, {self.company.name, self.peer.name})

    def test_one_sided_answer_marks_other_company_missing(self):
        with patch('industry_radar.rag_services.GMSClient', return_value=self.provider(partial=True)):
            result = self.client.post(self.url, self.params, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data['comparison_status'], 'partial')
        self.assertIn(self.peer.name, result.data['missing_data'][0])

    def test_missing_side_is_not_replaced_by_other_company(self):
        self.peer_block.review_state = 'quarantined'
        self.peer_block.save()
        with patch('industry_radar.rag_services.GMSClient', return_value=self.provider()):
            result = self.client.post(self.url, self.params, format='json')
        self.assertEqual(result.data['comparison_status'], 'partial')
        self.assertEqual(result.data['retrieval']['per_company'][1]['returned_chunks'], 0)
        self.assertIn(self.peer.name, result.data['missing_data'][0])

    def test_unknown_answer_names_both_missing_companies(self):
        with patch('industry_radar.rag_services.GMSClient', return_value=self.provider(unknown=True)):
            result = self.client.post(self.url, self.params, format='json')
        self.assertTrue(result.data['unknown'])
        self.assertEqual(result.data['comparison_status'], 'unavailable')
        self.assertEqual(len(result.data['missing_data']), 2)

    def test_no_evidence_does_not_call_ai(self):
        with patch('industry_radar.rag_services.GMSClient') as provider:
            result = self.client.post(self.url, {**self.params, 'years': [2022]}, format='json')
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.data['unknown'])
        self.assertEqual(len(result.data['missing_data']), 2)
        provider.assert_not_called()

    def test_source_from_one_company_cannot_be_attributed_to_the_other(self):
        rows = retrieve_comparison(self.params)
        output = {'answerable': True, 'claims': [{
            'statement': f'{self.peer.name}의 양산을 확인했습니다.',
            'source_block_id': self.block.pk, 'quote': self.block.text,
        }]}
        with self.assertRaisesMessage(AIError, 'RAG_INVALID_COMPANY_ATTRIBUTION'):
            validate_answer(output, rows)

    def test_pair_is_part_of_cache_key(self):
        provider = self.provider()
        with patch('industry_radar.rag_services.GMSClient', return_value=provider):
            self.client.post(self.url, self.params, format='json')
            reverse = {**self.params, 'company_id': self.peer.pk, 'peer_id': self.company.pk}
            result = self.client.post(self.url, reverse, format='json')
        self.assertFalse(result.data['cache_hit'])
        self.assertEqual(provider.extract.call_count, 2)

    def test_consent_is_required_for_comparison(self):
        response = self.client.post(self.url, {**self.params, 'external_ai_consent': False}, format='json')
        self.assertEqual(response.status_code, 400)
