from flashrank import RerankRequest
from langchain_core.documents import Document

from app.config import settings
from app.models.model_manager import ModelManager


class Reranker:
    def __init__(self, model_manager: ModelManager):
        self.ranker = model_manager.get_reranker()

    def rerank(
        self,
        query: str,
        documents: list[Document],
        top_k: int | None = None,
    ) -> list[Document]:
        if not documents:
            return []
        if top_k is None:
            top_k = settings.context_top_k
        passages = [
            {"id": index, "text": doc.page_content}
            for index, doc in enumerate(documents)
        ]
        results = self.ranker.rerank(RerankRequest(query=query, passages=passages))
        return [
            Document(
                page_content=documents[item["id"]].page_content,
                metadata={
                    **documents[item["id"]].metadata,
                    "rerank_score": float(item["score"]),
                },
            )
            for item in results[:top_k]
        ]
