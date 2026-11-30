from langchain_core.documents import Document


def merge_candidates(
    dense: list[Document], sparse: list[Document]
) -> list[Document]:
    """Preserve source order and remove duplicate content before reranking."""
    unique = {}
    for document in dense + sparse:
        unique.setdefault(document.page_content, document)
    return list(unique.values())


def document_key(document: Document) -> tuple:
    """Identify a chunk without rebuilding existing indexes."""
    metadata = document.metadata
    return (
        metadata.get("document", metadata.get("source", "")),
        metadata.get("article", ""),
        metadata.get("page_start", metadata.get("page")),
        metadata.get("page_end"),
        document.page_content,
    )
