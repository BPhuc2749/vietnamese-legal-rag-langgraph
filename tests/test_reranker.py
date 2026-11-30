import unittest
from unittest.mock import Mock

from langchain_core.documents import Document

from app.retrieval.reranker import Reranker


class RerankerTests(unittest.TestCase):
    def test_ranking_uses_ids_and_keeps_original_metadata(self):
        documents = [
            Document(page_content=str(i), metadata={"document": f"law-{i}.pdf"})
            for i in range(8)
        ]
        manager = Mock()
        manager.get_reranker.return_value.rerank.return_value = [
            {"id": i, "score": i / 10} for i in reversed(range(8))
        ]
        ranked = Reranker(manager).rerank("query", documents, top_k=4)
        self.assertEqual([doc.page_content for doc in ranked], ["7", "6", "5", "4"])
        self.assertEqual(ranked[0].metadata["document"], "law-7.pdf")
        self.assertNotIn("rerank_score", documents[7].metadata)

    def test_empty_candidates_skip_model(self):
        manager = Mock()
        ranker = Reranker(manager)
        self.assertEqual(ranker.rerank("query", []), [])
        manager.get_reranker.return_value.rerank.assert_not_called()
