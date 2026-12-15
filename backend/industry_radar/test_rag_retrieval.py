from unittest.mock import Mock

from django.test import TestCase

from benchmark.test_recommendations import RecommendationFixture
from .ai_client import AIError
from .models import DocumentChunk
from .rag_retrieval import approved_corpus, index_approved_windows, indexed_vectors


class RagIndexTests(RecommendationFixture, TestCase):
    def setUp(self):
        self.build_fixture()
        self.provider = Mock(embedding_model='test-embedding')
        self.provider.embed.return_value = ([1.0] + [0.0] * 1535, {})

    def test_idempotent_index_reuses_embeddings_and_preserves_review(self):
        first = index_approved_windows(self.provider)
        second = index_approved_windows(self.provider)
        self.assertEqual(first['created'], 1)
        self.assertEqual(second['embedding_calls'], 0)
        self.assertEqual(DocumentChunk.objects.filter(is_active=True).count(), 1)
        self.case.refresh_from_db()
        self.assertEqual(self.case.review_status, 'approved')

    def test_model_mismatch_is_rejected(self):
        index_approved_windows(self.provider)
        with self.assertRaisesMessage(AIError, 'RAG_INDEX_INCOMPLETE_OR_MODEL_MISMATCH'):
            indexed_vectors(list(approved_corpus().values()), 'another-model')

    def test_tampered_index_is_rejected(self):
        index_approved_windows(self.provider)
        DocumentChunk.objects.update(text='changed')
        with self.assertRaisesMessage(AIError, 'RAG_INDEX_HASH_MISMATCH'):
            indexed_vectors(list(approved_corpus().values()), self.provider.embedding_model)

    def test_review_changes_during_embedding_prevent_activation(self):
        def revoke(text):
            self.case.review_status = 'pending'
            self.case.save(update_fields=['review_status'])
            return [1.0] + [0.0] * 1535, {}
        self.provider.embed.side_effect = revoke
        with self.assertRaisesMessage(AIError, 'RAG_INDEX_SOURCE_CHANGED'):
            index_approved_windows(self.provider)
        self.assertFalse(DocumentChunk.objects.exists())

    def test_unapproved_case_is_excluded(self):
        self.case.review_status = 'pending'
        self.case.save(update_fields=['review_status'])
        self.assertEqual(index_approved_windows(self.provider)['passages'], 0)
        self.provider.embed.assert_not_called()
