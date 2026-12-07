"""Offline tests for evidence, time boundaries, chunk provenance and API safety."""

import unittest
from unittest.mock import patch

import ai_validation as ai
import rag_validation as rag
import similarity_validation as similarity
import validation_common as common


class ValidationTests(unittest.TestCase):
    def extraction(self):
        pack = {"rcept_no": "20240301000001", "fiscal_year": 2023,
                "passages": [{"block_id": "b1", "text": "2023년 양산을 시작했다."}]}
        result = {"rcept_no": pack["rcept_no"], "fiscal_year": 2023,
                  **{field: [] for field in ai.FIELDS}}
        result["new_businesses"] = [{"value": "양산 시작", "stage": "production_supply",
                                     "evidence": [{"block_id": "b1", "quote": "양산을 시작했다."}]}]
        return result, pack

    def test_quote_must_match_supplied_passage(self):
        result, pack = self.extraction()
        self.assertTrue(ai.validate_extraction(result, pack)["schema_valid"])
        result["new_businesses"][0]["evidence"][0]["quote"] = "매출이 발생했다."
        with self.assertRaisesRegex(ValueError, "QUOTE_NOT_IN_SUPPLIED_SOURCE"):
            ai.validate_extraction(result, pack)

    def test_future_or_wrong_report_metadata_rejected(self):
        result, pack = self.extraction()
        result["fiscal_year"] = 2025
        with self.assertRaisesRegex(ValueError, "SOURCE_METADATA"):
            ai.validate_extraction(result, pack)

    def test_missing_evidence_and_invalid_stage_rejected(self):
        result, pack = self.extraction()
        result["new_businesses"][0]["evidence"] = []
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED_FACT"):
            ai.validate_extraction(result, pack)
        result, pack = self.extraction()
        result["new_businesses"][0]["stage"] = "guaranteed_success"
        with self.assertRaisesRegex(ValueError, "FACT_STAGE"):
            ai.validate_extraction(result, pack)

    def test_publication_cutoff_excludes_later_filing(self):
        reports = [{"year": 2023, "rcept_dt": "20240301"},
                   {"year": 2023, "rcept_dt": "20240516"},
                   {"year": 2025, "rcept_dt": "20260301"}]
        self.assertEqual(similarity.eligible(reports, "20240331"), reports[:1])

    def test_cosine_dimension_and_nonfinite_checks(self):
        self.assertAlmostEqual(common.cosine([1.0, 0.0], [1.0, 0.0]), 1)
        for right in ([1.0], [float("nan"), 0.0], [0.0, 0.0]):
            with self.assertRaises(ValueError):
                common.cosine([1.0, 0.0], right)

    def test_section_windows_keep_source_ids_and_metadata(self):
        report = {"company": "example", "year": 2023, "rcept_no": "r1",
                  "source_url": "https://example.invalid/r1", "blocks": [
                      {"block_id": "b1", "section": "products", "text": "a"*1500},
                      {"block_id": "b2", "section": "research", "text": "b"*50},
                  ]}
        groups = rag.make_chunks([report])
        self.assertEqual(len(groups["B_section"]), 2)
        for chunk in groups["C_section_split"]:
            self.assertLessEqual(len(chunk["body"]), 1200)
            self.assertEqual(chunk["company"], "example")
            self.assertEqual(len(chunk["block_ids"]), 1)

    def test_filter_excludes_other_company_and_year(self):
        question = {"company": "a", "year": 2023, "question": "로봇"}
        chunks = [{"company": "a", "year": 2023, "text": "로봇 개발", "chunk_id": "1"},
                  {"company": "b", "year": 2023, "text": "로봇 개발", "chunk_id": "2"},
                  {"company": "a", "year": 2025, "text": "로봇 개발", "chunk_id": "3"}]
        self.assertEqual([c["chunk_id"] for c in rag.lexical_rank(question, chunks)], ["1"])

    def test_responses_endpoint_and_content_parser(self):
        cfg = {"key": "test-secret", "base": "https://example.invalid/v1/responses",
               "llm": "test", "embedding": "test"}
        with patch.object(common, "config", return_value=cfg):
            client = common.GMS()
        self.assertTrue(client.responses)
        self.assertEqual(client.cfg["base"], "https://example.invalid/v1")
        self.assertEqual(common.answer_text({"output": [{"content": [
            {"type": "output_text", "text": "OK"}]}]}), "OK")

    def test_api_error_does_not_expose_auth_url(self):
        cfg = {"key": "test-secret", "base": "https://example.invalid/v1/",
               "llm": "test", "embedding": "test"}
        with patch.object(common, "config", return_value=cfg):
            client = common.GMS()
        with patch.object(client.session, "request", side_effect=common.requests.ConnectionError("test-secret")):
            with self.assertRaises(common.APIError) as caught:
                client.request("responses", {"model": "test"}, cache=False)
        self.assertNotIn("test-secret", str(caught.exception))
        self.assertNotIn("test-secret", str(client.events))


if __name__ == "__main__":
    unittest.main()
