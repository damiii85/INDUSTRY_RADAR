from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from companies.models import Company

from industry_radar.ai_client import AIError
from .models import AIUsageEvent
from .dart_strategy import business_context_sources, strategy_schema, validate_strategy
from industry_radar.models import SourceBlock
from industry_radar.parsing import PARSER_VERSION
import hashlib
from . import test_dart_comparison as comparison_tests


class StrategyRetryTests(TestCase):
    """Exercise real reservation/cache behavior with a bounded fake provider."""

    def setUp(self):
        self.company = Company.objects.create(name='우리 기업', corp_code='00000001')
        self.peer = Company.objects.create(name='비교 기업', corp_code='00000002')
        self.client = APIClient()
        self.report(self.company, 2024, '20250320000001')
        self.report(self.peer, 2024, '20250320000002')
        self.user = get_user_model().objects.create_user(username='strategy-retry-member')
        self.client.force_authenticate(self.user)
        self.params = {'company_id': self.company.pk, 'peer_id': self.peer.pk,
                       'year': 2024, 'scope': 'CFS', 'as_of': '2026-06-01',
                       'external_ai_consent': True}
        self.provider = Mock(model='test', base='https://example.test')
        self.provider.extract.side_effect = AIError('AI_HTTP_401_NO_RETRY')
        patcher = patch('benchmark.dart_strategy.GMSClient', return_value=self.provider)
        patcher.start()
        self.addCleanup(patcher.stop)

    report = comparison_tests.DartComparisonTests.report

    def test_business_context_uses_ready_selected_report_and_rejects_changed_text(self):
        report = self.company.businessreport_set.get(fiscal_year=2024)
        text = '주요 제품은 전력 관리용 반도체이며 제품 개발과 공급을 수행합니다. ' * 4
        block = SourceBlock.objects.create(
            report=report, parser_version=PARSER_VERSION, block_key='business-product', order=1,
            kind='paragraph', review_state='ready', section_path=['주요 제품 및 서비스'],
            text=text, text_sha256=hashlib.sha256(text.encode()).hexdigest())
        panel = {'id': self.company.pk, 'name': self.company.name,
                 'report': {'rcept_no': report.rcept_no}, 'overview': None}
        rows = business_context_sources('company', panel)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['text'], text)
        self.assertEqual(rows[0]['url'], report.source_url)
        self.assertEqual(business_context_sources('company', {**panel, 'id': self.peer.pk}), [])
        for changes in ({'review_state': 'quarantined'}, {'text_sha256': '0' * 64},
                        {'parser_version': 'old-parser'}):
            with self.subTest(changes=changes):
                original = {key: getattr(block, key) for key in changes}
                SourceBlock.objects.filter(pk=block.pk).update(**changes)
                self.assertEqual(business_context_sources('company', panel), [])
                SourceBlock.objects.filter(pk=block.pk).update(**original)

    def test_provider_schema_contains_source_ids_but_no_literal_source_quotes(self):
        source = {'id': 'company-financial', 'text': '{"revenue": "2000"}'}
        schema = strategy_schema([source])
        citation = schema['properties']['new_business_opportunities']['items']['properties']['citations']['items']
        self.assertEqual(citation['required'], ['source_id'])
        self.assertNotIn('quote', citation['properties'])
        output = {'new_business_opportunities': [{
            'title': '과제', 'rationale': '검토 이유', 'risks': [], 'next_steps': [],
            'citations': [{'source_id': source['id']}],
        }], 'existing_business_improvements': [], 'missing_data': []}
        checked = validate_strategy(output, [source])
        self.assertEqual(checked['new_business_opportunities'][0]['citations'][0]['quote'], source['text'])

    def test_unknown_source_id_and_fabricated_legacy_quote_remain_rejected(self):
        source = {'id': 'company-overview', 'text': '실제 공시 원문입니다.'}
        for proof in ({'source_id': 'invented'}, {'source_id': source['id'], 'quote': '없는 문장'}):
            output = {'new_business_opportunities': [{
                'title': '과제', 'rationale': '검토 이유', 'risks': [], 'next_steps': [],
                'citations': [proof],
            }], 'existing_business_improvements': [], 'missing_data': []}
            with self.assertRaises(AIError):
                validate_strategy(output, [source])

    def post(self, **changes):
        return self.client.post('/api/benchmark/strategy/', {**self.params, **changes}, format='json')

    def test_failed_call_exposes_original_code_and_repeat_does_not_call_provider(self):
        failed = self.post()
        self.assertEqual(failed.status_code, 503)
        self.assertEqual(failed.data['attempt']['last_error_code'], 'AI_HTTP_401_NO_RETRY')
        self.assertTrue(failed.data['attempt']['retry_allowed'])
        repeated = self.post()
        self.assertEqual(repeated.status_code, 409)
        self.assertEqual(repeated.data['attempt'], failed.data['attempt'])
        self.assertEqual(self.provider.extract.call_count, 1)

    def test_explicit_retry_preserves_failure_history_and_caches_success(self):
        failed = self.post()
        previous = AIUsageEvent.objects.get()
        self.provider.extract.side_effect = None
        self.provider.extract.return_value = ({'new_business_opportunities': [],
                                              'existing_business_improvements': [],
                                              'missing_data': ['자료 부족']}, {})
        retry = self.post(retry_event_id=failed.data['attempt']['event_id'])
        self.assertEqual(retry.status_code, 200, retry.data)
        previous.refresh_from_db()
        self.assertEqual(previous.status, 'failed')
        self.assertEqual(previous.safe_error_code, 'AI_HTTP_401_NO_RETRY')
        self.assertEqual(AIUsageEvent.objects.count(), 2)
        self.assertTrue(self.post().data['cache_hit'])
        self.assertTrue(self.post(retry_event_id=previous.pk).data['cache_hit'])
        self.assertEqual(self.provider.extract.call_count, 2)

    def test_uncertain_and_running_requests_cannot_be_retried(self):
        self.provider.extract.side_effect = AIError('AI_TIMEOUT_NO_RETRY')
        first = self.post()
        event_id = first.data['attempt']['event_id']
        self.assertFalse(first.data['attempt']['retry_allowed'])
        self.assertEqual(self.post(retry_event_id=event_id).status_code, 409)
        AIUsageEvent.objects.filter(pk=event_id).update(status='running', safe_error_code='')
        running = self.post(retry_event_id=event_id)
        self.assertEqual(running.status_code, 409)
        self.assertFalse(running.data['attempt']['retry_allowed'])
        self.assertEqual(self.provider.extract.call_count, 1)

    def test_retry_id_cannot_reference_another_members_request(self):
        failed = self.post()
        other = get_user_model().objects.create_user(username='other-retry-member')
        foreign = AIUsageEvent.objects.create(user=other, operation='dart_strategy',
                                             request_key='f' * 64, status='failed',
                                             reserved_calls=1, actual_calls=1,
                                             safe_error_code='AI_HTTP_401_NO_RETRY')
        response = self.post(retry_event_id=foreign.pk)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data['attempt']['event_id'], failed.data['attempt']['event_id'])
        self.assertEqual(self.provider.extract.call_count, 1)

    @override_settings(AI_DAILY_LIMITS_ENABLED=True, MEMBER_AI_ANALYSES_PER_DAY=1)
    def test_retry_is_counted_against_daily_quota(self):
        failed = self.post()
        response = self.post(retry_event_id=failed.data['attempt']['event_id'])
        self.assertEqual(response.status_code, 429)
        self.assertEqual(AIUsageEvent.objects.count(), 1)

    def test_legacy_failed_record_remains_inspectable_without_deleting_it(self):
        self.post()
        event = AIUsageEvent.objects.get()
        event.events = []
        event.save(update_fields=['events'])
        response = self.post()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data['attempt']['event_id'], event.pk)
        self.assertEqual(response.data['attempt']['last_error_code'], event.safe_error_code)
