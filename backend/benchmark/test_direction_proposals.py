from copy import deepcopy

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from .direction_proposals import build_direction
from .test_recommendations import RecommendationFixture


class DirectionTests(SimpleTestCase):
    def setUp(self):
        self.candidate = {
            'expansion_business': '전기차 열관리 부품',
            'suitability': {'level': 'adjacent', 'basis': [{
                'domain': '기계·가공', 'member_evidence': [{'quote': '금속 절삭 부품 공급'}],
            }]},
            'timeline': [{'stage': 'production_supply', 'subsequent_event': 'confirmed',
                'evidence': [{'source_block_id': 1, 'quote': '2025년 7월 공조시스템 양산을 시작했습니다.',
                              'source_url': 'https://example.test/report'}]}],
        }

    def test_role_is_a_proposal_and_only_literal_products_are_disclosed(self):
        direction = build_direction(self.candidate)
        self.assertEqual(direction['status'], 'conditional_review')
        self.assertEqual(direction['kind'], 'review_proposal')
        self.assertEqual(direction['entry_role'], '가공·제작 공정 참여')
        self.assertEqual([p['name'] for p in direction['observed_products']], ['공조시스템'])
        self.assertIn(direction['observed_products'][0]['name'],
                      direction['observed_products'][0]['evidence']['quote'])
        self.assertTrue(all(step['deliverable'] and step['decision_rule']
                            for step in direction['validation_steps']))
        self.assertIn('투자 규모', ' '.join(direction['unconfirmed']))

    def test_unknown_member_does_not_get_a_market_entry_role(self):
        self.candidate['suitability'] = {'level': 'unknown', 'basis': []}
        direction = build_direction(self.candidate)
        self.assertEqual(direction['status'], 'needs_information')
        self.assertIsNone(direction['entry_role'])
        self.assertEqual(direction['member_basis'], [])
        self.assertEqual(len(direction['validation_steps']), 1)

    def test_plan_or_unknown_time_never_becomes_execution_supported_direction(self):
        for stage, timing in [('planned', 'unknown'), ('development', 'confirmed'),
                              ('production_supply', 'unknown')]:
            with self.subTest(stage=stage, timing=timing):
                self.candidate['timeline'][0].update(stage=stage, subsequent_event=timing)
                self.assertEqual(build_direction(self.candidate)['status'], 'exploratory')

    def test_product_not_in_source_is_not_added_from_case_label(self):
        self.candidate['expansion_business'] = 'BMS 하우징'
        self.candidate['timeline'][0]['evidence'][0]['quote'] = '생산 라인에 공급했습니다.'
        self.assertEqual(build_direction(self.candidate)['observed_products'], [])

    def test_build_does_not_mutate_source_or_members_facts(self):
        original = deepcopy(self.candidate)
        build_direction(self.candidate)
        self.assertEqual(self.candidate, original)


class DirectionAPITests(RecommendationFixture, TestCase):
    def test_direction_is_returned_and_survives_cache_without_external_ai(self):
        self.build_fixture()
        client = APIClient()
        client.force_authenticate(self.user)
        url = '/api/benchmark/me/recommendations/'
        first = client.post(url, self.params, format='json')
        self.assertEqual(first.status_code, 200, first.data)
        direction = first.data['unknown_novelty_results'][0]['direction_proposal']
        self.assertEqual(direction['entry_role'], '가공·제작 공정 참여')
        self.assertEqual(direction['status'], 'conditional_review')
        again = client.post(url, self.params, format='json')
        self.assertTrue(again.data['cache_hit'])
        self.assertEqual(again.data['unknown_novelty_results'][0]['direction_proposal'], direction)
