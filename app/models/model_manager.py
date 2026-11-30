import tempfile
from pathlib import Path

from app.config import settings


class ModelManager:
    def __init__(self):
        self.llm = None
        self.embedding_model = None
        self.reranker = None

    def load_models(self):
        from flashrank import Ranker
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_huggingface import HuggingFaceEmbeddings

        # No automatic API retry: keep quota usage predictable.
        self.llm = ChatGoogleGenerativeAI(
            model=settings.llm_model,
            google_api_key=settings.google_api_key,
            max_retries=1,
            timeout=60,
        )
        self.embedding_model = HuggingFaceEmbeddings(
            model_name=settings.embedding_model,
            model_kwargs={"device": settings.embedding_device} if settings.embedding_device else {},
        )
        self.reranker = Ranker(
            model_name=settings.reranker_model,
            cache_dir=str(Path(tempfile.gettempdir()) / "legal-rag-flashrank"),
        )

    def get_llm(self):
        if self.llm is None:
            raise RuntimeError("LLM has not been loaded yet.")
        return self.llm

    def get_embedding_model(self):
        if self.embedding_model is None:
            raise RuntimeError("Embedding model has not been loaded yet.")
        return self.embedding_model

    def get_reranker(self):
        if self.reranker is None:
            raise RuntimeError("Reranker has not been loaded yet.")
        return self.reranker


model_manager = ModelManager()
