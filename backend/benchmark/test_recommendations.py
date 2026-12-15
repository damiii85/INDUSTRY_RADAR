from datetime import datetime
import hashlib
import json
import os
from threading import Event, Thread
from unittest import skipUnless
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import connection, connections
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import MemberCompanyProfile
from companies.models import Company
from industry_radar.ai_client import AIError
from industry_radar.models import BusinessCase, BusinessReport, CaseObservation, CompanySnapshot, SourceBlock
from .models import AIUsageEvent, MemberAnalysis
from .services import MemberAIError, profile_hash
from .recommendation_service import run_recommendations


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class RecommendationFixture:
    def build_fixture(self):
        self.user = get_user_model().objects.create_user(username='recommendation-member')
        self.profile = MemberCompanyProfile.objects.create(
            user=self.user, company_name='우리 정밀', industry='machinery', interests='로봇',
            business_description='금속 정밀가공 부품을 자동차 부품 기업에 공급합니다.',
        )
        features = '금속 정밀가공 부품'
        self.analysis = MemberAnalysis.objects.create(
            profile=self.profile, profile_hash=profile_hash(self.profile),
            feature_input_hash='a' * 64, processing_key='b' * 64,
            provider_signature='c' * 64, status='ready_for_comparison',
            facts={'current_business': [{
                'value': features, 'source_field': 'business_description',
                'quote': features, 'char_start': 0, 'char_end': len(features),
            }], 'products_services': []},
            feature_text=features, feature_hash=sha(features),
            embedding=[1.0] + [0.0] * 1535, embedding_dimensions=1536,
            embedding_model='test-embedding', llm_model='test-llm',
            prompt_version='test', schema_version='test',
        )
        self.company = Company.objects.create(corp_code='00123456', name='참고기업')
        self.past = self.report(self.company, 2023, '20240317000001')
        self.snapshot = self.make_snapshot(self.past)
        self.later = self.report(self.company, 2024, '20250317000001')
        self.case = BusinessCase.objects.create(
            company=self.company, case_key='robot', title='로봇 부품 확장',
            existing_business='금속 부품', expansion_business='로봇 부품',
            canonical_tags=['로봇부품'], review_status='approved', is_active=True,
            subject={'type': 'parent'},
        )
        text = '2024년 6월 로봇 부품 양산을 시작했습니다.'
        self.block = SourceBlock.objects.create(
            report=self.later, parser_version='test-parser', block_key='robot', order=0,
            kind='paragraph', text=text, text_sha256=sha(text), review_state='ready',
        )
        self.observation = CaseObservation.objects.create(
            case=self.case, report=self.later, event_key='robot-production',
            product_label='로봇 부품', change_kind='expansion', stage='production_supply',
            event_date={'value': '2024-06', 'precision': 'month'}, summary='로봇 부품 양산 시작',
            review_status='approved', evidence=[{'source_block_id': self.block.pk, 'quote': text}],
        )
        self.params = {
            'analysis_id': self.analysis.pk, 'expected_profile_hash': profile_hash(self.profile),
            'candidate_years': [2021, 2022, 2023, 2024],
            'as_of': '2025-12-31', 'limit': 3,
            'generate_explanation': False, 'external_ai_consent': False,
        }

    def report(self, company, year, receipt, **changes):
        return BusinessReport.objects.create(**{
            'company': company, 'fiscal_year': year, 'period_end': f'{year}-12-31',
            'report_type': 'A001', 'rcept_no': receipt,
            'filed_at': datetime(year + 1, 3, 17, tzinfo=ZoneInfo('Asia/Seoul')),
            'report_name': f'사업보고서 ({year}.12)', 'active_parser_version': 'test-parser',
            'raw_path': 'test.zip', 'raw_sha256': '0' * 64,
            'source_url': f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',
            **changes,
        })

    def make_snapshot(self, report, vector=None, **changes):
        features = '금속 정밀가공 부품'
        return CompanySnapshot.objects.create(**{
            'report': report, 'processing_key': str(report.pk).zfill(64),
            'feature_text': features, 'embedding_input_hash': sha(features),
            'review_status': 'approved', 'is_active': True,
            'embedding': vector if vector is not None else [1.0] + [0.0] * 1535,
            'embedding_dimensions': 1536, 'embedding_model': 'test-embedding',
            'llm_model': 'test-llm', 'prompt_version': 'test', 'schema_version': 'test',
            **changes,
        })

    def provider(self):
        client = Mock(model='test-explainer', base='https://example.test/v1', responses=True)

        def explain(messages, schema):
            pack = json.loads(messages[1]['content'])
            return {'explanations': [{
                'candidate_key': item['candidate_key'],
                'facts': ['공시에 로봇 부품 양산이 기재돼 있습니다.'],
                'inference': '기존 가공 사업과의 관련성을 검토할 수 있습니다.',
                'unknowns': ['기술 전이 가능성은 추가 확인이 필요합니다.'],
                'evidence': [{'source_block_id': item['evidence'][0]['source_block_id'],
                              'quote': item['evidence'][0]['quote']}],
            } for item in reversed(pack['candidates'])]}, {'seconds': 0.01, 'usage': {}}
        client.extract.side_effect = explain
        return client


@override_settings(AI_DAILY_LIMITS_ENABLED=True, MEMBER_AI_EXPLANATIONS_PER_DAY=3)
class RecommendationAPITests(RecommendationFixture, TestCase):
    def setUp(self):
        self.build_fixture()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = '/api/benchmark/me/recommendations/'
        self.provider_mock = self.provider()
        self.patcher = patch('benchmark.recommendation_service.GMSClient', return_value=self.provider_mock)
        self.constructor = self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def post(self, **changes):
        return self.client.post(self.url, {**self.params, **changes}, format='json')

    def scope_get(self):
        return self.client.get(self.url, {'as_of': self.params['as_of']})

    def test_get_is_private_and_never_generates_ai(self):
        response = self.scope_get()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['eligible_company_count'], 1)
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.constructor.assert_not_called()
        self.assertFalse(AIUsageEvent.objects.exists())

    def test_anonymous_and_other_members_analysis_are_rejected(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.scope_get().status_code, 401)
        other = get_user_model().objects.create_user(username='other')
        MemberCompanyProfile.objects.create(user=other, company_name='다른 회사', industry='other',
                                           business_description='다른 회사의 충분히 긴 사업 소개입니다.')
        self.client.force_authenticate(other)
        self.assertEqual(self.post().status_code, 409)  # Wrong current profile hash.
        other_profile = MemberCompanyProfile.objects.get(user=other)
        self.assertEqual(self.post(expected_profile_hash=profile_hash(other_profile)).status_code, 404)
        self.constructor.assert_not_called()

    def test_computation_returns_past_similarity_then_after_case_without_ai(self):
        response = self.post()
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['similar_companies'][0]['matched_year'], 2023)
        self.assertEqual(response.data['similar_companies'][0]['similarity_score'], 1.0)
        case = response.data['unknown_novelty_results'][0]
        self.assertEqual(case['timeline'][0]['subsequent_event'], 'confirmed')
        self.assertEqual(case['novelty'], 'unknown')
        self.assertEqual(case['timeline'][0]['evidence'][0]['rcept_no'], self.later.rcept_no)
        self.constructor.assert_not_called()

    def test_second_computation_reuses_cache_and_get_restores_result(self):
        self.post()
        self.assertTrue(self.post().data['cache_hit'])
        self.assertIsNotNone(self.scope_get().data['result'])

    def test_no_approved_data_returns_preparation_state_without_ai(self):
        self.snapshot.review_status = 'review_required'
        self.snapshot.save()
        self.assertEqual(self.scope_get().data['status'], 'data_pending')
        self.assertEqual(self.post(generate_explanation=True, external_ai_consent=True).status_code, 409)
        self.constructor.assert_not_called()

    def test_same_company_keeps_only_highest_snapshot_and_earlier_year_tie(self):
        report = self.report(self.company, 2022, '20230317000001')
        self.make_snapshot(report)
        response = self.post()
        self.assertEqual(response.data['eligible_company_count'], 1)
        self.assertEqual(response.data['similar_companies'][0]['matched_year'], 2022)

    def test_same_expansion_label_groups_companies_and_preserves_supporting_case(self):
        other = Company.objects.create(corp_code='00999999', name='두번째 기업')
        past = self.report(other, 2023, '20240317000002')
        self.make_snapshot(past, vector=[0.8, 0.6] + [0.0] * 1534)
        later = self.report(other, 2024, '20250317000002')
        case = BusinessCase.objects.create(
            company=other, case_key='robot-other', title='다른 로봇 사례',
            existing_business='가공', expansion_business='로봇 부품',
            review_status='approved', is_active=True,
        )
        text = '2024년 로봇 부품을 공급했습니다.'
        block = SourceBlock.objects.create(
            report=later, parser_version='test-parser', block_key='other', order=0,
            kind='paragraph', text=text, text_sha256=sha(text), review_state='ready',
        )
        CaseObservation.objects.create(
            case=case, report=later, event_key='other', product_label='로봇 부품',
            change_kind='expansion', stage='production_supply', summary=text,
            event_date={'value': '2024', 'precision': 'year'}, review_status='approved',
            evidence=[{'source_block_id': block.pk, 'quote': text}],
        )
        response = self.post()
        self.assertEqual(len(response.data['unknown_novelty_results']), 1)
        item = response.data['unknown_novelty_results'][0]
        self.assertEqual(item['company_id'], self.company.pk)
        self.assertEqual(len(item['supporting_cases']), 1)

    def test_own_company_is_excluded(self):
        self.profile.company = self.company
        self.profile.save()
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['eligible_company_count'], 0)

    def test_incompatible_model_and_corrupt_hash_are_excluded(self):
        self.snapshot.embedding_model = 'different-model'
        self.snapshot.save()
        self.assertEqual(self.post().data['eligible_company_count'], 0)
        self.snapshot.embedding_model = 'test-embedding'
        self.snapshot.embedding_input_hash = 'f' * 64
        self.snapshot.save()
        self.assertEqual(self.post().data['eligible_company_count'], 0)

    def test_old_event_in_later_report_is_not_new_expansion(self):
        self.observation.event_date = {'value': '2019', 'precision': 'year'}
        self.observation.save()
        self.assertEqual(self.post().data['unknown_novelty_results'], [])

    def test_unknown_event_date_stays_unknown(self):
        self.observation.event_date = None
        self.observation.save()
        case = self.post().data['unknown_novelty_results'][0]
        self.assertEqual(case['timeline'][0]['subsequent_event'], 'unknown')

    def test_legacy_planned_schedule_does_not_confirm_actual_event(self):
        text = '2024년 로봇 부품 양산을 시작할 예정입니다.'
        self.block.text, self.block.text_sha256 = text, sha(text)
        self.block.save()
        self.observation.evidence = [{'source_block_id': self.block.pk, 'quote': text}]
        self.observation.stage = 'planned'
        self.observation.event_date = {'value': '2024', 'precision': 'year'}
        self.observation.save()
        item = self.post().data['unknown_novelty_results'][0]['timeline'][0]
        self.assertIsNone(item['event_date'])
        self.assertEqual(item['planned_event_date']['value'], '2024')
        self.assertEqual(item['subsequent_event'], 'unknown')

    def test_planned_schedule_metadata_is_preserved_without_inventing_production(self):
        text = '2026년 로봇 부품 양산을 시작할 예정입니다.'
        self.block.text, self.block.text_sha256 = text, sha(text)
        self.block.save()
        self.observation.evidence = [{'source_block_id': self.block.pk, 'quote': text}]
        self.observation.stage = 'planned'
        self.observation.event_date = None
        self.observation.validation = {'planned_event_date': {'value': '2026', 'precision': 'year'}}
        self.observation.save()
        item = self.post().data['unknown_novelty_results'][0]['timeline'][0]
        self.assertEqual(item['planned_event_date']['value'], '2026')
        self.assertIsNone(item['event_date'])
        self.assertEqual(item['stage'], 'planned')

    def test_unrelated_establishment_date_is_not_a_planned_schedule(self):
        self.observation.stage = 'planned'
        self.observation.event_date = {'value': '2021-02', 'precision': 'month'}
        self.observation.validation = {'planned_event_date': self.observation.event_date}
        self.observation.save()
        item = self.post().data['unknown_novelty_results'][0]['timeline'][0]
        self.assertIsNone(item['event_date'])
        self.assertIsNone(item['planned_event_date'])
        self.assertEqual(item['subsequent_event'], 'unknown')

    def test_withdrawn_case_is_risk_not_growth_recommendation(self):
        self.observation.stage = 'withdrawn'
        self.observation.save()
        response = self.post()
        self.assertEqual(response.data['unknown_novelty_results'], [])
        self.assertEqual(len(response.data['risk_cases']), 1)

    def test_business_already_in_profile_is_excluded(self):
        self.analysis.facts['current_business'] = [{'value': '로봇 부품 제조'}]
        self.analysis.save()
        self.assertEqual(self.post().data['unknown_novelty_results'], [])

    def test_invalid_quote_or_cross_report_evidence_is_excluded(self):
        self.observation.evidence[0]['quote'] = '원문에 없는 매출액'
        self.observation.save()
        self.assertEqual(self.post().data['unknown_novelty_results'], [])

    def test_cutoff_does_not_include_after_report_not_yet_public(self):
        response = self.post(as_of='2024-12-31')
        self.assertEqual(len(response.data['similar_companies']), 1)
        self.assertEqual(response.data['unknown_novelty_results'], [])

    def test_later_unapproved_correction_does_not_use_old_approved_snapshot(self):
        self.past.is_current = False
        self.past.save()
        self.report(self.company, 2023, '20250617000001',
                    filed_at=datetime(2025, 6, 17, tzinfo=ZoneInfo('Asia/Seoul')))
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.post(as_of='2024-12-31').status_code, 200)

    def test_data_approval_change_invalidates_cache(self):
        self.post()
        self.case.is_active = False
        self.case.save()
        self.assertEqual(self.scope_get().data['status'], 'stale')
        self.assertEqual(self.post().data['unknown_novelty_results'], [])

    def test_ai_explanation_requires_explicit_consent(self):
        self.assertEqual(self.post(generate_explanation=True).status_code, 400)
        self.constructor.assert_not_called()

    def test_ai_explanation_is_verified_and_cached_without_changing_scores(self):
        response = self.post(generate_explanation=True, external_ai_consent=True)
        self.assertEqual(response.status_code, 200, response.data)
        candidate = response.data['unknown_novelty_results'][0]
        self.assertEqual(candidate['explanation']['status'], 'ready')
        self.assertEqual(candidate['similarity_score'], 1.0)
        self.assertTrue(self.post(generate_explanation=True, external_ai_consent=True).data['cache_hit'])
        self.assertEqual(self.provider_mock.extract.call_count, 1)
        self.assertEqual(AIUsageEvent.objects.get().operation, 'recommendation_explanation')

    def test_invalid_ai_quote_is_blocked_but_calculated_results_survive(self):
        original = self.provider_mock.extract.side_effect
        def bad(*args):
            result, usage = original(*args)
            result['explanations'][0]['evidence'][0]['quote'] = '없는 인용'
            return result, usage
        self.provider_mock.extract.side_effect = bad
        response = self.post(generate_explanation=True, external_ai_consent=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['unknown_novelty_results'][0]['explanation']['status'], 'unavailable')
        self.assertEqual(AIUsageEvent.objects.get().status, 'failed')

    def test_timeout_does_not_retry_and_retains_computed_results(self):
        self.provider_mock.extract.side_effect = AIError('AI_TIMEOUT_NO_RETRY')
        response = self.post(generate_explanation=True, external_ai_consent=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['unknown_novelty_results']), 1)
        self.assertEqual(self.provider_mock.extract.call_count, 1)
        self.assertEqual(AIUsageEvent.objects.get().status, 'uncertain')

    @override_settings(MEMBER_AI_EXPLANATIONS_PER_DAY=0)
    def test_explanation_quota_does_not_block_free_computation(self):
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post(generate_explanation=True, external_ai_consent=True).status_code, 429)
        self.provider_mock.extract.assert_not_called()

    @override_settings(AI_DAILY_LIMITS_ENABLED=False, MEMBER_AI_EXPLANATIONS_PER_DAY=0)
    def test_project_mode_does_not_limit_optional_explanation(self):
        response = self.post(generate_explanation=True, external_ai_consent=True)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['unknown_novelty_results'][0]['explanation']['status'], 'ready')

    def test_data_change_during_explanation_does_not_publish_old_citations(self):
        original = self.provider_mock.extract.side_effect
        def change(*args):
            output = original(*args)
            self.observation.review_status = 'rejected'
            self.observation.save()
            return output
        self.provider_mock.extract.side_effect = change
        response = self.post(generate_explanation=True, external_ai_consent=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['unknown_novelty_results'], [])

    def test_profile_edit_during_ai_finishes_usage_but_does_not_cache_as_current(self):
        original = self.provider_mock.extract.side_effect
        def change(*args):
            output = original(*args)
            self.profile.interests = '새 관심'
            self.profile.save()
            return output
        self.provider_mock.extract.side_effect = change
        self.assertEqual(self.post(generate_explanation=True, external_ai_consent=True).status_code, 409)
        self.assertEqual(AIUsageEvent.objects.get().status, 'succeeded')
        self.analysis.refresh_from_db()
        self.assertEqual(self.analysis.recommendation_cache, {})

    def test_missing_company_and_unknown_fields_are_rejected(self):
        self.assertEqual(self.post(company_id=999999).status_code, 404)
        self.assertEqual(self.post(candidate_years=[2023, 2023]).status_code, 400)
        self.assertEqual(self.post(extra='x').status_code, 400)


@skipUnless(connection.vendor == 'postgresql', 'Requires PostgreSQL locks')
class RecommendationConcurrencyTests(RecommendationFixture, TransactionTestCase):
    def test_overlapping_explanations_use_one_reservation(self):
        self.build_fixture()
        from datetime import date
        params = {**self.params, 'as_of': date.fromisoformat(self.params['as_of']),
                  'generate_explanation': True, 'external_ai_consent': True}
        provider = self.provider()
        started, release = Event(), Event()
        failures = []
        original = provider.extract.side_effect
        def blocked(*args):
            started.set()
            if not release.wait(10):
                raise RuntimeError('Worker not released')
            return original(*args)
        provider.extract.side_effect = blocked
        def worker():
            try:
                run_recommendations(self.user, params)
            except Exception as error:
                failures.append(error)
            finally:
                connections.close_all()
        with patch('benchmark.recommendation_service.GMSClient', return_value=provider):
            thread = Thread(target=worker)
            thread.start()
            try:
                self.assertTrue(started.wait(10))
                with self.assertRaises(MemberAIError) as raised:
                    run_recommendations(self.user, params)
                self.assertEqual(raised.exception.error_code, 'analysis_in_progress')
            finally:
                release.set()
                thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(provider.extract.call_count, 1)


@skipUnless(os.getenv('RUN_GMS_RECOMMENDATION_SMOKE') == '1', 'Paid explanation smoke is opt-in')
class GMSRecommendationSmokeTests(RecommendationFixture, TestCase):
    def test_live_explanation_on_synthetic_approved_case(self):
        from datetime import date
        self.build_fixture()
        result = run_recommendations(self.user, {
            **self.params, 'as_of': date.fromisoformat(self.params['as_of']),
            'generate_explanation': True, 'external_ai_consent': True,
        })
        self.assertEqual(result['unknown_novelty_results'][0]['explanation']['status'], 'ready')
        self.assertEqual(AIUsageEvent.objects.get().actual_calls, 1)
        self.assertEqual(AIUsageEvent.objects.get().status, 'succeeded')
