import json

from app.retrieval.documents import document_key
from app.schemas.answer import Citation
from app.schemas.retrieval import ContextChunk, RetrievalResult


def build_context(results: list[RetrievalResult]) -> list[ContextChunk]:
    """Keep each query's top chunks; merge duplicates without refilling."""
    chunks = {}
    for result in results:
        for document in result.documents:
            key = document_key(document)
            if key not in chunks:
                chunks[key] = ContextChunk(
                    chunk_id=f"C{len(chunks) + 1}", topics=[], document=document
                )
            chunk = chunks[key]
            if result.topic not in chunk.topics:
                chunk.topics.append(result.topic)
    return list(chunks.values())


def format_context(context: list[ContextChunk]) -> str:
    return json.dumps([
        {
            "chunk_id": chunk.chunk_id,
            "topics": chunk.topics,
            "metadata": chunk.document.metadata,
            "content": chunk.document.page_content,
        }
        for chunk in context
    ], ensure_ascii=False, default=str)


def resolve_citations(
    citation_ids: list[str], context: list[ContextChunk]
) -> list[Citation]:
    """Build source details from retrieved metadata, never from model text."""
    by_id = {chunk.chunk_id: chunk for chunk in context}
    citations = []
    for chunk_id in dict.fromkeys(citation_ids):
        chunk = by_id.get(chunk_id)
        if chunk is None:
            raise ValueError(f"Unknown citation ID: {chunk_id}")
        metadata = chunk.document.metadata
        document = str(metadata.get("document") or metadata.get("source") or "Tài liệu")
        article = str(metadata.get("article") or "")
        page_start = metadata.get("page_start", metadata.get("page"))
        page_end = metadata.get("page_end", page_start)
        parts = [document]
        if article:
            parts.append(article)
        if page_start is not None:
            page_label = str(page_start)
            if page_end is not None and page_end != page_start:
                page_label += f"–{page_end}"
            parts.append(f"trang {page_label}")
        citations.append(Citation(
            chunk_id=chunk_id,
            title=", ".join(parts),
            document=document,
            article=article,
            page_start=page_start,
            page_end=page_end,
            url=str(metadata.get("url") or ""),
        ))
    return citations
