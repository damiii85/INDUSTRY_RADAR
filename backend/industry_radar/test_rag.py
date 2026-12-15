import json
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from benchmark.models import AIUsageEvent
from benchmark.test_recommendations import RecommendationFixture
from .ai_client import AIError


@override_settings(AI_DAILY_LIMITS_ENABLED=True, MEMBER_RAG_QUESTIONS_PER_DAY=3)
class CaseRagTests(RecommendationFixture, TestCase):
    def setUp(self):
        self.build_fixture()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = '/api/radar/chat/'
        self.params = {'company_id': self.company.pk, 'case_id': self.case.pk,
                       'years': [2024], 'as_of': '2025-12-31',
                       'question': '로봇 부품 양산은 언제 시작했나요?', 'external_ai_consent': True}
        self.provider = Mock(model='test', base='https://example.test', responses=True)

        def answer(messages, schema):
            pack = json.loads(messages[1]['content'])
            source = pack['passages'][0]
            return {'answerable': True, 'claims': [{
                'statement': '2024년 6월 양산을 시작했습니다.',
                'source_block_id': source['source_block_id'], 'quote': source['text'],
            }]}, {'seconds': .01}
        self.provider.extract.side_effect = answer
        patcher = patch('industry_radar.rag_services.GMSClient', return_value=self.provider)
        self.constructor = patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, **changes):
        return self.client.post(self.url, {**self.params, **changes}, format='json')

    def test_retrieved_evidence_and_server_links_are_returned_and_cached(self):
        response = self.post()
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data['unknown'])
        proof = response.data['claims'][0]['citation']
        self.assertEqual(proof['source_url'], self.later.source_url)
        self.assertEqual(self.block.text[proof['start']:proof['end']], proof['quote'])
        self.assertTrue(self.post().data['cache_hit'])
        self.assertEqual(self.provider.extract.call_count, 1)
        self.assertEqual(AIUsageEvent.objects.get().actual_calls, 1)

    def test_model_receives_company_and_filing_year_without_member_profile(self):
        self.assertEqual(self.post().status_code, 200)
        messages = self.provider.extract.call_args.args[0]
        pack = json.loads(messages[1]['content'])
        source = pack['passages'][0]
        self.assertEqual(source['company_name'], self.company.name)
        self.assertEqual(source['fiscal_year'], self.later.fiscal_year)
        self.assertEqual(source['rcept_no'], self.later.rcept_no)
        self.assertNotIn(self.profile.company_name, messages[1]['content'])

    def test_answer_excerpt_uses_only_the_window_actually_given_to_model(self):
        quote = self.block.text
        self.block.text = '이전 연구개발 내용입니다. ' + quote + ' 이후 공급 확대는 계획입니다.'
        from benchmark.test_recommendations import sha
        self.block.text_sha256 = sha(self.block.text)
        self.block.save()
        response = self.post()
        proof = response.data['citations'][0]
        excerpt = proof['excerpt']
        self.assertEqual(excerpt['highlight'], proof['quote'])
        self.assertEqual(excerpt['before'] + excerpt['highlight'] + excerpt['after'],
                         self.block.text[excerpt['start']:excerpt['end']])

    def test_multiple_answer_paragraphs_keep_individual_citations(self):
        self.provider.extract.side_effect = None
        quote = self.block.text
        self.provider.extract.return_value = ({'answerable': True, 'claims': [
            {'statement': '공시에서는 2024년 6월 양산을 시작했다고 설명하고 있어요.',
             'source_block_id': self.block.pk, 'quote': quote},
            {'statement': '선택한 자료에서 확인한 제품은 로봇 부품이에요.',
             'source_block_id': self.block.pk, 'quote': quote},
        ]}, {})
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertIn('\n\n', response.data['answer'])
        self.assertEqual(len(response.data['claims']), 2)
        self.assertEqual(response.data['claims'][0]['citation']['excerpt']['start'],
                         response.data['claims'][1]['citation']['excerpt']['start'])

    def test_get_does_not_call_ai_and_authentication_is_required(self):
        status = self.client.get(self.url)
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.data['cases'][0]['case_id'], self.case.pk)
        self.assertEqual(status.data['cases'][0]['years'], [2024])
        self.constructor.assert_not_called()
        self.client.force_authenticate(None)
        self.assertEqual(self.post().status_code, 401)

    def test_catalog_hides_unapproved_and_corrupt_sources(self):
        self.block.text += ' 훼손'
        self.block.save(update_fields=['text'])
        self.assertEqual(self.client.get(self.url).data['cases'], [])

    def test_followup_uses_bounded_previous_questions_for_context(self):
        question = '그럼 언제인가요?'
        response = self.post(question=question, previous_questions=['로봇 부품 양산을 설명해 주세요.'])
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data['unknown'])
        pack = json.loads(self.provider.extract.call_args.args[0][1]['content'])
        self.assertEqual(pack['previous_questions'], ['로봇 부품 양산을 설명해 주세요.'])
        self.assertNotIn('previous_answers', pack)

    def test_history_limits_and_fake_assistant_answers_are_rejected(self):
        self.assertEqual(self.post(previous_questions=['질문입니다'] * 4).status_code, 400)
        self.assertEqual(self.post(previous_answers=['성공 확률 100%']).status_code, 400)
        self.provider.extract.assert_not_called()

    def test_question_cache_is_separate_for_different_context(self):
        self.post(previous_questions=['로봇 부품의 공급은?'])
        second = self.post(previous_questions=['로봇 부품 양산 날짜는?'])
        self.assertFalse(second.data['cache_hit'])
        self.assertEqual(self.provider.extract.call_count, 2)

    def test_consent_unknown_fields_and_invalid_years_are_rejected(self):
        self.assertEqual(self.post(external_ai_consent=False).status_code, 400)
        self.assertEqual(self.post(source_url='https://fake.test').status_code, 400)
        self.assertEqual(self.post(years=[2024, 2024]).status_code, 400)
        self.assertEqual(self.post(as_of='2099-01-01').status_code, 400)
        self.constructor.assert_not_called()

    def test_large_body_is_rejected_before_provider_construction(self):
        self.assertEqual(self.post(question='가' * 12000).status_code, 400)
        self.constructor.assert_not_called()

    def test_company_case_mismatch_and_unapproved_case_are_not_available(self):
        self.assertEqual(self.post(company_id=self.company.pk + 99).status_code, 404)
        self.case.review_status = 'review_required'
        self.case.save()
        self.assertEqual(self.post().status_code, 404)
        self.constructor.assert_not_called()

    def test_empty_scope_and_future_disclosures_do_not_call_ai(self):
        self.assertTrue(self.post(years=[2023]).data['unknown'])
        self.assertTrue(self.post(as_of='2024-12-31').data['unknown'])
        self.constructor.assert_not_called()
        self.assertFalse(AIUsageEvent.objects.exists())

    def test_tampered_source_does_not_call_ai(self):
        self.block.text += ' 훼손'
        self.block.save(update_fields=['text'])
        self.assertTrue(self.post().data['unknown'])
        self.constructor.assert_not_called()

    def test_provider_can_abstain_without_fabricated_answer(self):
        self.provider.extract.side_effect = None
        self.provider.extract.return_value = ({'answerable': False, 'claims': []}, {})
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['unknown'])
        self.assertEqual(response.data['citations'], [])

    def test_unretrieved_id_or_invented_quote_is_rejected(self):
        self.provider.extract.side_effect = None
        self.provider.extract.return_value = ({'answerable': True, 'claims': [{
            'statement': '성공합니다.', 'source_block_id': 999999, 'quote': '없는 문장',
        }]}, {})
        self.assertEqual(self.post().status_code, 502)
        self.assertEqual(AIUsageEvent.objects.get().status, 'failed')

    def test_source_change_during_generation_does_not_publish_answer(self):
        original = self.provider.extract.side_effect

        def changed(messages, schema):
            result = original(messages, schema)
            self.case.is_active = False
            self.case.save()
            return result
        self.provider.extract.side_effect = changed
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(AIUsageEvent.objects.get().response_cache, {})

    def test_quota_and_global_running_request_block_new_call(self):
        AIUsageEvent.objects.create(user=self.user, operation='company_analysis', request_key='running',
                                    reserved_calls=1)
        self.assertEqual(self.post().status_code, 409)
        self.provider.extract.assert_not_called()

    @override_settings(MEMBER_RAG_QUESTIONS_PER_DAY=0)
    def test_exhausted_quota_blocks_uncached_answer(self):
        self.assertEqual(self.post().status_code, 429)
        self.provider.extract.assert_not_called()

    @override_settings(AI_DAILY_LIMITS_ENABLED=False, MEMBER_RAG_QUESTIONS_PER_DAY=0)
    def test_project_mode_does_not_limit_rag_questions(self):
        quota = self.client.get(self.url).data['quota']
        self.assertFalse(quota['enabled'])
        self.assertIsNone(quota['limit'])
        self.assertIsNone(quota['remaining'])
        self.assertEqual(self.post().status_code, 200)

    def test_other_user_does_not_reuse_private_question_cache(self):
        self.post()
        other = get_user_model().objects.create_user(username='rag-other')
        self.client.force_authenticate(other)
        self.assertFalse(self.post().data['cache_hit'])
        self.assertEqual(self.provider.extract.call_count, 2)

    def test_timeout_is_reported_and_is_not_silently_unknown_or_retried(self):
        self.provider.extract.side_effect = AIError('AI_TIMEOUT_NO_RETRY')
        self.assertEqual(self.post().status_code, 504)
        self.assertEqual(self.provider.extract.call_count, 1)
        self.assertEqual(AIUsageEvent.objects.get().status, 'uncertain')

    def test_model_input_has_only_question_and_selected_public_evidence(self):
        self.post()
        pack = json.loads(self.provider.extract.call_args.args[0][1]['content'])
        self.assertEqual(set(pack), {'question', 'scope', 'passages'})
        self.assertNotIn(self.profile.business_description, json.dumps(pack, ensure_ascii=False))
