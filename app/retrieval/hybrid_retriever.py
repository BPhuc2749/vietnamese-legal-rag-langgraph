import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from typing import TYPE_CHECKING

from langchain_core.documents import Document

from app.config import settings
from app.retrieval.documents import merge_candidates

if TYPE_CHECKING:
    from app.retrieval.bm25_manager import BM25Manager
    from app.retrieval.chroma_manager import ChromaManager
    from app.retrieval.reranker import Reranker


class HybridRetriever:
    def __init__(
        self,
        chroma_manager: "ChromaManager",
        bm25_manager: "BM25Manager",
        reranker: "Reranker",
    ):
        self.chroma = chroma_manager
        self.bm25 = bm25_manager
        self.reranker = reranker
        self.executor = ThreadPoolExecutor(max_workers=settings.retrieval_workers)

    def retrieve(self, query: str) -> list[Document]:
        # Rerank all unique candidates from both sources, without an early cap.
        dense = self.chroma.similarity_search(query, k=settings.retrieval_top_k)
        sparse = self.bm25.search(query, k=settings.retrieval_top_k)
        candidates = merge_candidates(dense, sparse)
        return self.reranker.rerank(
            query, candidates, top_k=settings.context_top_k
        )

    async def retrieve_async(self, query: str) -> list[Document]:
        loop = asyncio.get_running_loop()
        # Preserve Gradio/ZeroGPU and tracing context in the retrieval worker.
        context = copy_context()
        return await loop.run_in_executor(self.executor, context.run, self.retrieve, query)

    def close(self) -> None:
        self.executor.shutdown(wait=True, cancel_futures=True)
