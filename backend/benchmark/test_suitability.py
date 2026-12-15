from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from .suitability import assess_suitability
from .test_recommendations import RecommendationFixture, sha
from .services import profile_hash
from industry_radar.models import BusinessCase, CaseObservation, SourceBlock


class SuitabilityTests(SimpleTestCase):
    def assess(self, quote, expansion, **facts):
        return assess_suitability(
            SimpleNamespace(business_description=quote),
            SimpleNamespace(facts={'capabilities': [{'quote': quote}], **facts}),
            {'expansion_business': expansion, 'timeline': []},
        )

    def test_machining_is_adjacent_to_thermal_but_does_not_imply_robotics(self):
        quote = '금속 절삭·정밀 가공 기술을 보유하고 있습니다.'
        thermal = self.assess(quote, '전기차 열관리 부품')
        robot = self.assess(quote, '자율이동 물류로봇 AMR')
        self.assertEqual(thermal['level'], 'adjacent')
        self.assertEqual(thermal['basis'][0]['member_evidence'][0]['quote'], quote)
        self.assertEqual(robot['level'], 'unknown')

    def test_same_field_is_not_claimed_as_proven_transfer(self):
        result = self.assess('열유체 설계 기술을 보유합니다.', '냉각 모듈')
        self.assertEqual(result['level'], 'direct')
        self.assertTrue(result['checks'])
        self.assertTrue(result['limitations'])

    def test_plans_and_negation_are_not_capabilities_even_if_misclassified(self):
        for quote in ('AMR 개발 예정입니다.', '열관리 기술은 보유하지 않습니다.',
                      '냉각 기술은 없으며 도입을 검토합니다.'):
            with self.subTest(quote=quote):
                self.assertEqual(self.assess(quote, 'AMR 냉각')['level'], 'unknown')

    def test_interests_and_plans_fields_are_ignored(self):
        self.assertEqual(self.assess('가공 부품 공급', 'AMR', capabilities=[],
                                    plans=[{'quote': 'AMR'}], interests='AMR')['level'], 'unknown')

    def test_fabricated_member_quote_is_ignored(self):
        result = self.assess('금속 부품 공급', 'AMR', capabilities=[{'quote': 'AMR 개발'}])
        self.assertEqual(result['level'], 'unknown')

    def test_unknown_sector_remains_unknown_without_invented_requirements(self):
        result = self.assess('금속 절삭 기술', '의료 서비스')
        self.assertEqual(result['level'], 'unknown')
        self.assertEqual(result['target_domains'], [])

    def test_old_capability_in_disclosure_quote_does_not_become_target(self):
        quote = '정밀가공 부품을 공급합니다.'
        candidate = {'expansion_business': '자율이동 물류로봇 AMR', 'timeline': [{
            'product': 'AMR', 'evidence': [{'quote': '기존 정밀가공을 바탕으로 AMR 사업을 추진합니다.'}],
        }]}
        result = assess_suitability(SimpleNamespace(business_description=quote),
                                    SimpleNamespace(facts={'capabilities': [{'quote': quote}]}), candidate)
        self.assertEqual(result['level'], 'unknown')
        self.assertEqual(result['target_domains'], ['로봇 시스템'])

    def test_robot_parts_are_not_treated_as_whole_robot_system(self):
        quote = '금속 절삭 부품을 공급합니다.'
        self.assertEqual(self.assess(quote, '로봇 액추에이터')['level'], 'adjacent')
        self.assertEqual(self.assess(quote, 'AMR 시스템')['level'], 'unknown')

    def test_robot_software_does_not_prove_whole_robot_capability(self):
        result = self.assess('물류 로봇용 제어 소프트웨어를 공급합니다.', 'AMR')
        self.assertEqual(result['level'], 'adjacent')
        self.assertEqual([b['domain'] for b in result['basis']], ['소프트웨어'])


class SuitabilityAPITests(RecommendationFixture, TestCase):
    def setUp(self):
        self.build_fixture()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.case.expansion_business = '자율이동 물류로봇 AMR'
        self.case.save()
        text = '2024년 AMR을 고객 양산 라인에 공급했습니다.'
        self.block.text = text
        self.block.text_sha256 = sha(text)
        self.block.save()
        self.observation.evidence = [{'source_block_id': self.block.pk, 'quote': text}]
        self.observation.save()
        case = BusinessCase.objects.create(
            company=self.company, case_key='thermal', title='열관리 부품',
            existing_business='금속 부품', expansion_business='전기차 열관리 부품',
            review_status='approved', is_active=True,
        )
        text = '2024년 냉각 모듈 양산을 시작했습니다.'
        block = SourceBlock.objects.create(
            report=self.later, parser_version='test-parser', block_key='thermal', order=1,
            kind='paragraph', text=text, text_sha256=sha(text), review_state='ready',
        )
        CaseObservation.objects.create(
            case=case, report=self.later, event_key='thermal', product_label='냉각 모듈',
            change_kind='expansion', stage='production_supply', summary=text,
            event_date={'value': '2024', 'precision': 'year'}, review_status='approved',
            evidence=[{'source_block_id': block.pk, 'quote': text}],
        )

    def test_same_company_thermal_precedes_amr_for_machining_member(self):
        response = self.client.post('/api/benchmark/me/recommendations/', self.params, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        rows = response.data['unknown_novelty_results']
        self.assertEqual([r['suitability']['level'] for r in rows], ['adjacent', 'unknown'])
        self.assertEqual(rows[0]['expansion_business'], '전기차 열관리 부품')
        self.assertEqual(rows[0]['similarity_score'], rows[1]['similarity_score'])

    def test_member_facts_change_invalidates_cached_suitability(self):
        url = '/api/benchmark/me/recommendations/'
        first = self.client.post(url, self.params, format='json')
        self.analysis.facts = {}
        self.analysis.save(update_fields=['facts'])
        second = self.client.post(url, self.params, format='json')
        self.assertNotEqual(first.data['data_version'], second.data['data_version'])
        self.assertFalse(second.data['cache_hit'])
        self.assertTrue(all(r['suitability']['level'] == 'unknown'
                            for r in second.data['unknown_novelty_results']))

    def test_plan_does_not_outrank_confirmed_supply_by_domain_alone(self):
        self.case.expansion_business = '열관리 부품'
        self.case.save()
        planned = CaseObservation.objects.exclude(pk=self.observation.pk).get()
        planned.case.expansion_business = '신규 하우징'
        planned.case.save()
        planned.stage = 'planned'
        planned.event_date = None
        planned.save()
        response = self.client.post('/api/benchmark/me/recommendations/', self.params, format='json')
        rows = response.data['unknown_novelty_results']
        self.assertEqual(rows[0]['expansion_business'], '열관리 부품')
        self.assertEqual(rows[1]['suitability']['level'], 'direct')

    def test_no_supported_domain_has_explicit_review_status(self):
        self.analysis.facts = {}
        self.analysis.save()
        response = self.client.post('/api/benchmark/me/recommendations/', self.params, format='json')
        self.assertEqual(response.data['suitability_summary']['status'], 'unconfirmed')
        self.assertEqual(response.data['suitability_summary']['related_candidate_count'], 0)
        self.assertIn('suitability_unconfirmed', [w['code'] for w in response.data['warnings']])

    def test_robotics_member_gets_robotics_first_without_industry_filter(self):
        quote = 'AMR 시스템을 개발하고 고객 공장에 공급합니다.'
        self.profile.business_description = quote
        self.profile.industry = 'software'
        self.profile.save()
        self.analysis.facts = {'current_business': [{'quote': quote, 'value': 'AMR 공급'}]}
        self.analysis.profile_hash = profile_hash(self.profile)
        self.analysis.feature_text = 'AMR 공급'
        self.analysis.feature_hash = sha(self.analysis.feature_text)
        self.analysis.save()
        response = self.client.post('/api/benchmark/me/recommendations/', {
            **self.params, 'expected_profile_hash': self.analysis.profile_hash,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        rows = response.data['unknown_novelty_results']
        self.assertEqual(rows[0]['expansion_business'], '자율이동 물류로봇 AMR')
        self.assertEqual(rows[0]['suitability']['level'], 'direct')
        self.assertEqual(rows[1]['suitability']['level'], 'unknown')
