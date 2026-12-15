import io
import json
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from .review_audit import audit_observation
from .case_drafts import planned_schedule_date


class ComparisonCommandTests(SimpleTestCase):
    def test_production_ahead_expression_preserves_schedule_not_actual_date(self):
        proof = [{'quote': '제품을 수주 하여 2026년 양산을 앞두고 있습니다.'}]
        self.assertEqual(planned_schedule_date('2026', proof),
                         {'value': '2026', 'precision': 'year'})
        self.assertIsNone(planned_schedule_date('2025', proof))
        self.assertIsNone(planned_schedule_date('2021', [
            {'quote': '2021년 설립된 회사는 2026년 양산을 앞두고 있습니다.'},
        ]))

    def test_establishment_date_cannot_be_reused_as_future_schedule(self):
        quote = '2021년 2월 공식 출범하였으며 AAM 기체개발을 수행할 예정입니다.'
        self.assertIsNone(planned_schedule_date('2021-02', [{'quote': quote}]))
        self.assertEqual(planned_schedule_date('2024', [
            {'quote': '2024년부터 전기차에 적용할 예정입니다.'},
        ]), {'value': '2024', 'precision': 'year'})

    def test_default_plan_never_collects(self):
        output = io.StringIO()
        with patch('industry_radar.management.commands.collect_comparison_sample.call_command') as collect:
            call_command('collect_comparison_sample', stdout=output)
        collect.assert_not_called()
        plan = json.loads(output.getvalue())
        self.assertEqual(len(plan['reports']), 6)
        self.assertEqual(plan['ai_calls'], 0)

    def test_collection_failure_is_not_silently_reported_as_success(self):
        output = io.StringIO()
        with patch('industry_radar.management.commands.collect_comparison_sample.call_command',
                   side_effect=CommandError('DART_NETWORK_FAILURE')) as collect:
            with self.assertRaisesMessage(CommandError, 'SAMPLE_INCOMPLETE'):
                call_command('collect_comparison_sample', collect=True, stdout=output)
        self.assertEqual(collect.call_count, 6)
        self.assertTrue(all(r['status'] == 'failed' for r in json.loads(output.getvalue())['reports']))
        self.assertEqual(json.loads(output.getvalue())['reports'][0]['error'], 'DART_NETWORK_FAILURE')

    def test_sale_contract_flag_does_not_change_stage_or_approve(self):
        observation = SimpleNamespace(
            case=SimpleNamespace(company_id=1, subject={'type': 'group'}),
            report=SimpleNamespace(company_id=1, fiscal_year=2024),
            stage='planned', event_date=None, change_kind='business_changes',
            evidence=[{'quote': '지분을 매도하는 계약을 체결하였습니다.'}],
        )
        codes = {row['code'] for row in audit_observation(observation)}
        self.assertIn('possible_exit_review', codes)
        self.assertIn('event_date_unknown', codes)
        self.assertIn('subject_scope_review', codes)
        self.assertEqual(observation.stage, 'planned')

    def test_planned_date_and_old_event_remain_review_flags(self):
        observation = SimpleNamespace(
            case=SimpleNamespace(company_id=1, subject={'type': 'parent'}),
            report=SimpleNamespace(company_id=1, fiscal_year=2024),
            stage='planned', event_date={'value': '2021', 'precision': 'year'},
            change_kind='new_businesses', evidence=[],
        )
        codes = {row['code'] for row in audit_observation(observation)}
        self.assertIn('planned_date_is_not_actual_event', codes)
        self.assertIn('historical_event_in_later_report', codes)
