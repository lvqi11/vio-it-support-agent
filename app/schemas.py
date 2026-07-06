from typing import Literal
from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    user: str | None = Field(default=None, max_length=100)
    department: str | None = Field(default=None, max_length=100)
    response_style: Literal["full", "concise", "grounded"] = "full"


class SourceDocument(BaseModel):
    title: str
    category: str
    path: str
    score: float
    excerpt: str


class AskResponse(BaseModel):
    question: str
    intent: str
    risk_level: Literal["低", "中", "高"]
    need_human: bool
    answer: str
    sources: list[SourceDocument]
    ticket_draft: dict[str, str] | None = None


class TicketRequest(BaseModel):
    description: str = Field(..., min_length=1, max_length=3000)
    user: str | None = Field(default=None, max_length=100)
    department: str | None = Field(default=None, max_length=100)


class FeedbackRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    answer: str = Field(..., min_length=1)
    rating: Literal["useful", "not_useful", "unsafe", "wrong"]
    comment: str | None = Field(default=None, max_length=1000)
    user: str | None = Field(default=None, max_length=100)
