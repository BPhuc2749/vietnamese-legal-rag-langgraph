"""Small embedding adapter for the existing ZeroGPU Space."""

from langchain_core.embeddings import Embeddings


class SpaceEmbeddings(Embeddings):
    def __init__(self, encode):
        self.encode = encode

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.encode(texts, False)

    def embed_query(self, text: str) -> list[float]:
        return self.encode([text], True)[0]


def zero_gpu_embeddings() -> SpaceEmbeddings:
    import spaces

    from app.models.model_manager import model_manager

    @spaces.GPU(duration=10)
    def encode(texts: list[str], is_query: bool):
        # Only embedding uses GPU; Chroma, BM25, reranking and LLM stay outside.
        model = model_manager.get_embedding_model()
        if is_query:
            return [model.embed_query(texts[0])]
        return model.embed_documents(texts)

    return SpaceEmbeddings(encode)
