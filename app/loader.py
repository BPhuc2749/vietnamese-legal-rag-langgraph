"""Load shared resources once at application startup."""

from app.models.model_manager import model_manager

hybrid_retriever = None


def load_application(embedding_model=None) -> None:
    global hybrid_retriever
    if hybrid_retriever is not None:
        return
    # Import heavy libraries only when starting the application.
    from app.retrieval.bm25_manager import BM25Manager
    from app.retrieval.chroma_manager import ChromaManager
    from app.retrieval.hybrid_retriever import HybridRetriever
    from app.retrieval.reranker import Reranker

    model_manager.load_models()
    chroma = ChromaManager(model_manager, embedding_model=embedding_model)
    bm25 = BM25Manager()
    bm25.load()
    hybrid_retriever = HybridRetriever(chroma, bm25, Reranker(model_manager))


def close_application() -> None:
    global hybrid_retriever
    if hybrid_retriever is not None:
        hybrid_retriever.close()
        hybrid_retriever = None
