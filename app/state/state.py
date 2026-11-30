from typing import TypedDict

from langchain_core.messages import BaseMessage

from app.schemas.answer import Citation
from app.schemas.planning import RetrievalQuery
from app.schemas.retrieval import ContextChunk, RetrievalResult


class AgentState(TypedDict):
    user_query: str
    chat_history: list[BaseMessage]
    resolved_question: str
    queries: list[RetrievalQuery]
    rag_results: list[RetrievalResult]
    context: list[ContextChunk]
    final_answer: str
    citations: list[Citation]
    retrieval_count: int


def create_initial_state(
    user_query: str,
    chat_history: list[BaseMessage],
) -> AgentState:
    return {
        "user_query": user_query,
        "chat_history": chat_history[-6:],
        "resolved_question": "",
        "queries": [],
        "rag_results": [],
        "context": [],
        "final_answer": "",
        "citations": [],
        "retrieval_count": 0,
    }
