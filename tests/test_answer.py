import unittest

from langchain_core.documents import Document

from app.graph.context import build_context, resolve_citations
from app.schemas.retrieval import RetrievalResult


class ContextTests(unittest.TestCase):
    def test_shared_chunks_are_not_refilled_and_keep_topics(self):
        shared = Document(page_content="Evidence", metadata={
            "document": "law.pdf", "article": "Điều 1", "page_start": 2, "page_end": 3,
        })
        results = [
            RetrievalResult(topic="A", query="a", documents=[shared]),
            RetrievalResult(topic="B", query="b", documents=[shared]),
        ]
        context = build_context(results)
        self.assertEqual(len(context), 1)
        self.assertEqual(context[0].topics, ["A", "B"])
        citation = resolve_citations(["C1", "C1"], context)
        self.assertEqual(len(citation), 1)
        self.assertIn("Điều 1", citation[0].title)
        self.assertEqual(citation[0].page_start, 2)
        with self.assertRaises(ValueError):
            resolve_citations(["C99"], context)

    def test_same_text_in_different_documents_is_preserved(self):
        results = [RetrievalResult(topic="A", query="a", documents=[
            Document(page_content="Same", metadata={"document": name})
            for name in ("a.pdf", "b.pdf")
        ])]
        self.assertEqual(len(build_context(results)), 2)

    def test_two_queries_can_have_sixteen_unique_chunks(self):
        results = [
            RetrievalResult(topic=str(q), query=str(q), documents=[
                Document(page_content=f"query-{q}-chunk-{i}") for i in range(8)
            ])
            for q in range(2)
        ]
        self.assertEqual(len(build_context(results)), 16)
