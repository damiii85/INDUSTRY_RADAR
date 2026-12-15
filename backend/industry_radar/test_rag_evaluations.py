import io
import json
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase


class RagEvaluationCommandTests(SimpleTestCase):
    def test_default_answer_evaluation_is_read_only_without_provider(self):
        output = io.StringIO()
        with patch('industry_radar.management.commands.evaluate_rag_answers.GMSClient') as client:
            call_command('evaluate_rag_answers', stdout=output)
        client.assert_not_called()
        result = json.loads(output.getvalue())
        self.assertEqual(result['external_calls'], 0)
        self.assertEqual(result['approval_changes'], 0)
        self.assertEqual(result['questions'], 16)

    def test_unknown_question_id_rejected_before_any_provider_call(self):
        with patch('industry_radar.management.commands.evaluate_rag_answers.GMSClient') as client:
            with self.assertRaisesMessage(CommandError, 'RAG_EVALUATION_UNKNOWN_QUESTION_ID'):
                call_command('evaluate_rag_answers', ids='L2,NONEXISTENT', apply=True)
        client.assert_not_called()
