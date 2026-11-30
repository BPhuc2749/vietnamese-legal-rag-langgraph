import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.v1 import deps
from app.graph.chat_service import stream_chat
from app.schemas.chat import ChatRequest

router = APIRouter()


def sse_event(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post(
    "/streaming",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def chat_streaming(request: ChatRequest, graph=Depends(deps.get_graph)):
    async def events():
        async for event in stream_chat(request, graph):
            yield sse_event(event)

    return StreamingResponse(
        events(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
