from pydantic import BaseModel, Field, field_validator


class RetrievalQuery(BaseModel):
    topic: str = Field(min_length=1)
    query: str = Field(
        min_length=1,
        description="Giữ nguyên câu hỏi một ý đã rõ nghĩa; chỉ bổ sung chủ thể từ memory hoặc tách yêu cầu nhiều ý.",
    )

    @field_validator("topic", "query")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Text must not be blank.")
        return value


class QueryPlan(BaseModel):
    resolved_question: str = Field(
        min_length=1,
        description="Toàn bộ yêu cầu gốc sau khi khôi phục chủ thể nếu cần; không thêm phạm vi mới.",
    )
    queries: list[RetrievalQuery] = Field(min_length=1, max_length=3)

    @field_validator("resolved_question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question must not be blank.")
        return value

    @field_validator("queries")
    @classmethod
    def remove_duplicate_queries(cls, queries: list[RetrievalQuery]):
        unique = {}
        for item in queries:
            key = " ".join(item.query.casefold().split())
            unique.setdefault(key, item)
        return list(unique.values())
