from langchain_core.documents import Document
from pydantic import BaseModel


class RetrievalResult(BaseModel):
    topic: str
    query: str
    documents: list[Document]


class ContextChunk(BaseModel):
    chunk_id: str
    topics: list[str]
    document: Document
