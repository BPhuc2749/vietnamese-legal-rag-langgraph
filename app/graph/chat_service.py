"""Chat events shared by FastAPI SSE and the standalone Gradio Space."""

import logging
from time import perf_counter

from langchain_core.messages import AIMessage, HumanMessage

from app.schemas.chat import ChatRequest, ChatResponse, ResponseMetadata
from app.state.state import create_initial_state

logger = logging.getLogger(__name__)


def error_message(error: Exception) -> str:
    code = getattr(error, "code", None)
    if code == 503:
        return "Model Gemini đang quá tải. Vui lòng chờ một lúc rồi thử lại."
    if code == 429:
        return "Gemini đã chạm giới hạn quota hoặc tần suất gọi. Vui lòng kiểm tra quota và thử lại sau."
    return "Không thể hoàn tất câu trả lời. Vui lòng thử lại sau."


async def stream_chat(request: ChatRequest, graph):
    started = perf_counter()
    history = [
        HumanMessage(content=msg.content) if msg.role == "user"
        else AIMessage(content=msg.content)
        for msg in request.chat_history[-6:]
    ]
    state = create_initial_state(request.query, history)
    statuses = {
        "query_planning": "Đang chuẩn hóa câu hỏi và lập query...",
        "retrieval": "Đang tìm và xếp hạng các đoạn tài liệu...",
        "answer": "Đang tổng hợp câu trả lời...",
    }
    yield {"type": "status", "text": statuses["query_planning"]}
    try:
        async for mode, data in graph.astream(
            state, stream_mode=["updates", "custom"]
        ):
            if mode == "custom":
                yield data
                continue
            for node, update in data.items():
                state.update(update)
                if node == "query_planning":
                    yield {"type": "status", "text": statuses["retrieval"]}
                elif node == "retrieval":
                    yield {"type": "status", "text": statuses["answer"]}
                elif node == "answer":
                    response = ChatResponse(
                        final_answer=state["final_answer"],
                        citations=state["citations"],
                        metadata=ResponseMetadata(
                            retrieval_count=state["retrieval_count"],
                            context_count=len(state["context"]),
                            processing_time=round(perf_counter() - started, 2),
                        ),
                    )
                    yield {"type": "answer", **response.model_dump()}
        yield {"type": "done"}
    except Exception as error:
        logger.exception("Chat streaming failed")
        yield {"type": "error", "text": error_message(error)}
