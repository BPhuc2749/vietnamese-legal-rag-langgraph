from pydantic import BaseModel, Field


class AnswerOutput(BaseModel):
    final_answer: str = Field(min_length=1)
    citation_ids: list[str] = Field(default_factory=list)


class Citation(BaseModel):
    chunk_id: str
    title: str
    document: str
    article: str = ""
    page_start: int | None = None
    page_end: int | None = None
    url: str = ""
