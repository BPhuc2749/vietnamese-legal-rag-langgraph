from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.answer import Citation


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20000)


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=5000)
    chat_history: list[ChatMessage] = Field(default_factory=list, max_length=100)

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Query must not be blank.")
        return value


class ResponseMetadata(BaseModel):
    retrieval_count: int
    context_count: int
    processing_time: float


class ChatResponse(BaseModel):
    final_answer: str
    citations: list[Citation]
    metadata: ResponseMetadata
