from django.test import SimpleTestCase

from industry_radar.ai_client import AIError
from .dart_strategy import validate_strategy


class DartStrategyValidationTests(SimpleTestCase):
    def output(self, quote):
        return {'new_business_opportunities': [], 'existing_business_improvements': [{
            'title': '검토 과제', 'rationale': '공시의 생산 현황을 확인한다.', 'risks': [],
            'next_steps': ['원문 대조'], 'citations': [{'source_id': 'company-overview', 'quote': quote}],
        }], 'missing_data': []}

    def test_quotes_must_come_from_supplied_public_sources(self):
        sources = [{'id': 'company-overview', 'text': '공개된 생산 현황'}]
        self.assertEqual(validate_strategy(self.output('생산 현황'), sources)['missing_data'], [])
        with self.assertRaisesMessage(AIError, 'STRATEGY_INVALID_CITATION'):
            validate_strategy(self.output('확인되지 않은 제품'), sources)
