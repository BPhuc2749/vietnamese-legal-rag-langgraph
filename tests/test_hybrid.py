import asyncio
import threading
from contextvars import ContextVar
import unittest
from unittest.mock import Mock

from langchain_core.documents import Document

from app.config import settings
from app.retrieval.hybrid_retriever import HybridRetriever


class HybridTests(unittest.TestCase):
    def test_candidate_budget_and_async_share_one_implementation(self):
        dense_docs = [Document(page_content=f"dense-{i}") for i in range(8)]
        # Deduplicate by content even if source metadata differs, as before.
        sparse_docs = [Document(page_content="dense-0", metadata={"document": "other"})] + [
            Document(page_content=f"sparse-{i}") for i in range(7)
        ]
        chroma = Mock()
        chroma.similarity_search.return_value = dense_docs
        bm25 = Mock()
        bm25.search.return_value = sparse_docs
        caller_thread = threading.get_ident()
        worker_threads = []
        request_context = ContextVar("request_context", default="missing")
        token = request_context.set("gradio-request")

        def rerank(query, documents, top_k):
            worker_threads.append(threading.get_ident())
            self.assertEqual(request_context.get(), "gradio-request")
            self.assertEqual(
                [doc.page_content for doc in documents],
                [f"dense-{i}" for i in range(8)] + [f"sparse-{i}" for i in range(7)],
            )
            self.assertEqual(top_k, 8)
            return documents[:top_k]

        ranker = Mock()
        ranker.rerank.side_effect = rerank
        old = (settings.retrieval_top_k, settings.context_top_k)
        settings.retrieval_top_k, settings.context_top_k = 8, 8
        retriever = HybridRetriever(chroma, bm25, ranker)
        try:
            sync_result = retriever.retrieve("question")
            async_result = asyncio.run(retriever.retrieve_async("question"))
            self.assertEqual(sync_result, async_result)
            self.assertEqual(len(async_result), 8)
            self.assertEqual(ranker.rerank.call_count, 2)  # Once per invocation.
            chroma.similarity_search.assert_called_with("question", k=8)
            bm25.search.assert_called_with("question", k=8)
            self.assertNotEqual(worker_threads[-1], caller_thread)
        finally:
            retriever.close()
            request_context.reset(token)
            settings.retrieval_top_k, settings.context_top_k = old

    def test_last_bm25_candidate_reaches_reranker(self):
        dense_docs = [Document(page_content=f"dense-{i}") for i in range(8)]
        sparse_docs = [Document(page_content=f"sparse-{i}") for i in range(8)]
        chroma, bm25, ranker = Mock(), Mock(), Mock()
        chroma.similarity_search.return_value = dense_docs
        bm25.search.return_value = sparse_docs
        # The most relevant chunk is at the very end of the merged pool.
        ranker.rerank.side_effect = lambda query, documents, top_k: documents[-top_k:]
        retriever = HybridRetriever(chroma, bm25, ranker)
        try:
            result = retriever.retrieve("question")
            candidates = ranker.rerank.call_args.args[1]
            self.assertEqual(len(candidates), 16)
            self.assertEqual(candidates[-1].page_content, "sparse-7")
            self.assertIn(sparse_docs[-1], result)
            ranker.rerank.assert_called_once()
        finally:
            retriever.close()
