from langchain_core.prompts import ChatPromptTemplate
from langgraph.config import get_stream_writer

from app.graph.context import format_context, resolve_citations
from app.models.model_manager import model_manager
from app.prompts.loader import load_prompt
from app.schemas.answer import AnswerOutput
from app.state.state import AgentState

ANSWER_PROMPT = load_prompt("answer.md")


async def answer_node(state: AgentState) -> dict:
    if not state["context"]:
        return {
            "final_answer": "Chưa có đủ căn cứ trong kho tài liệu để trả lời câu hỏi này.",
            "citations": [],
        }
    prompt = ChatPromptTemplate.from_messages([
        ("system", ANSWER_PROMPT),
        ("human", "Original question:\n{user_query}\n\n"
         "Resolved question:\n{resolved_question}\n\n"
         "Query Plan:\n{query_plan}\n\nRAG Results:\n{context}"),
    ])
    # A dict schema uses LangChain's incremental JSON parser, without regex.
    structured_llm = model_manager.get_llm().with_structured_output(
        AnswerOutput.model_json_schema(), method="json_schema"
    )
    chain = prompt | structured_llm
    writer = get_stream_writer()
    previous_text = ""
    output = {}
    async for partial in chain.astream({
        "user_query": state["user_query"],
        "resolved_question": state["resolved_question"],
        "query_plan": [item.model_dump() for item in state["queries"]],
        "context": format_context(state["context"]),
    }):
        output = partial
        text = partial.get("final_answer", "")
        if isinstance(text, str) and text.startswith(previous_text):
            delta = text[len(previous_text):]
            if delta:
                writer({"type": "answer_delta", "text": delta})
            previous_text = text

    answer = AnswerOutput.model_validate(output)
    citations = resolve_citations(answer.citation_ids, state["context"])
    return {"final_answer": answer.final_answer, "citations": citations}
