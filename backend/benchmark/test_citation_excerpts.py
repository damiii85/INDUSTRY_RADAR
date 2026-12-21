from django.test import TestCase
from rest_framework.test import APIClient

from .recommendations import citations_for
from .test_recommendations import RecommendationFixture, sha


class CitationExcerptTests(RecommendationFixture, TestCase):
    def setUp(self):
        self.build_fixture()

    def test_excerpt_is_an_exact_slice_of_same_verified_block(self):
        quote = self.observation.evidence[0]['quote']
        self.block.text = '이전에는 관련 기술을 개발했습니다. ' + quote + ' 이후에는 공급 범위를 넓힐 계획입니다.'
        self.block.text_sha256 = sha(self.block.text)
        self.block.save()
        proof = citations_for(self.observation)[0]
        excerpt = proof['excerpt']
        self.assertEqual(excerpt['highlight'], quote)
        self.assertIn('개발했습니다', excerpt['before'])
        self.assertIn('계획입니다', excerpt['after'])
        self.assertEqual(excerpt['before'] + quote + excerpt['after'],
                         self.block.text[excerpt['start']:excerpt['end']])
        self.assertFalse(excerpt['leading_omitted'])
        self.assertFalse(excerpt['trailing_omitted'])

    def test_long_context_is_bounded_and_omissions_are_explicit(self):
        quote = self.observation.evidence[0]['quote']
        self.block.text = '앞문맥 ' * 100 + quote + ' 뒷문맥' * 100
        self.block.text_sha256 = sha(self.block.text)
        self.block.save()
        excerpt = citations_for(self.observation)[0]['excerpt']
        self.assertEqual(len(excerpt['before']), 180)
        self.assertEqual(len(excerpt['after']), 180)
        self.assertTrue(excerpt['leading_omitted'])
        self.assertTrue(excerpt['trailing_omitted'])

    def test_no_context_is_invented_when_quote_is_whole_block(self):
        excerpt = citations_for(self.observation)[0]['excerpt']
        self.assertEqual(excerpt['before'], '')
        self.assertEqual(excerpt['after'], '')

    def test_hash_failure_still_blocks_both_quote_and_context(self):
        self.block.text += ' 변조된 내용'
        self.block.save(update_fields=['text'])
        self.assertEqual(citations_for(self.observation), [])

    def test_context_changes_invalidate_cache_even_with_same_quote(self):
        client = APIClient()
        client.force_authenticate(self.user)
        url = '/api/benchmark/me/recommendations/'
        first = client.post(url, self.params, format='json')
        self.block.text += ' 추가로 개발 계획을 설명합니다.'
        self.block.text_sha256 = sha(self.block.text)
        self.block.save()
        second = client.post(url, self.params, format='json')
        self.assertEqual(second.status_code, 200)
        self.assertNotEqual(first.data['data_version'], second.data['data_version'])
        self.assertFalse(second.data['cache_hit'])
