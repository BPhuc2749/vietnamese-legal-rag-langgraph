import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmark.reranker.current_topk import historical_rows, reused_rows, write_json
from benchmark.reranker.topk_sensitivity import calculate_metrics


class CurrentTopKTests(unittest.TestCase):
    def test_dataset_must_match_historical_hash_and_count(self):
        validation = {"dataset_sha256": "original", "dataset_rows": 80}
        summary = {"input_validation": {"dataset_sha256": "original"},
                   "evaluated_queries": 80}
        with patch("benchmark.reranker.current_topk.validate_and_prepare",
                   return_value=([{"question_id": "1"}], validation)):
            with patch("benchmark.reranker.current_topk.load_json", return_value=summary):
                rows, _ = historical_rows(1)
                self.assertEqual(rows[0]["question_id"], "1")
                validation["dataset_sha256"] = "modified-labels"
                with self.assertRaisesRegex(ValueError, "Dataset differs"):
                    historical_rows(1)

    def test_saved_candidates_cannot_use_a_different_question(self):
        expected = {"question_id": "1", "query": "Original question",
                    "evidence": ["Evidence"], "expected_documents": ["law.pdf"]}
        payload = {"dataset_sha256": "original", "retrieval_k_per_source": 8,
                   "queries": [{**expected, "query": "Different question"}]}
        with patch("benchmark.reranker.current_topk.load_json", return_value=payload):
            with self.assertRaisesRegex(ValueError, "query"):
                reused_rows(Path("unused.json"), [expected], "original")

    def test_outputs_cannot_overwrite_existing_results(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "summary.json"
            write_json(path, {"original": True})
            with self.assertRaises(FileExistsError):
                write_json(path, {"original": False})
            self.assertEqual(json.loads(path.read_text()), {"original": True})

    def test_top_k_uses_the_same_ranking_and_handles_short_pools(self):
        row = {
            "candidates": [
                {"content": "Relevant evidence", "metadata": {"document": "law.pdf"}},
                {"content": "Unrelated", "metadata": {"document": "other.pdf"}},
            ],
            "expected_documents": ["law.pdf"], "evidence": ["Relevant evidence"],
        }
        ranking = [1, 0]
        self.assertEqual(calculate_metrics(row, ranking, 1)["expected_document_recall"], 0)
        full = calculate_metrics(row, ranking, 8)
        self.assertEqual(full["expected_document_recall"], 1)
        self.assertEqual(full["precision"], 0.5)
        self.assertEqual(full["evidence_coverage"], 1)
