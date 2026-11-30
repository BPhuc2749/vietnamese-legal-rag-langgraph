import asyncio

import app.loader as loader
from app.graph.context import build_context
from app.schemas.retrieval import RetrievalResult
from app.state.state import AgentState


async def rag_node(state: AgentState) -> dict:
    retriever = loader.hybrid_retriever
    if retriever is None:
        raise RuntimeError("Hybrid Retriever has not been initialized.")
    documents_per_query = await asyncio.gather(*[
        retriever.retrieve_async(item.query) for item in state["queries"]
    ])
    results = [
        RetrievalResult(topic=item.topic, query=item.query, documents=documents)
        for item, documents in zip(state["queries"], documents_per_query)
    ]
    return {
        "rag_results": results,
        "context": build_context(results),
        "retrieval_count": len(results),
    }
