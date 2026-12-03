from typing import Literal

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):

    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Question asked by the user"
    )

    top_k: int = Field(
        default=3,
        ge=1,
        le=15
    )

    document_filter: list[str] | None = Field(
        default=None,
        description="Optional list of document filenames to restrict search to"
    )

    evidence_language: Literal["en", "hi"] | None = None
    answer_language: Literal["auto", "en", "hi"] | None = None


class SourceResponse(BaseModel):
    source: str
    page: str | int
    score: float
    text: str | None = None


class QuestionResponse(BaseModel):
    success: bool
    answer: str
    sources: list[SourceResponse]
    answered: bool


class SearchResponse(BaseModel):
    sources: list[SourceResponse]
    evidence_supported: bool | None = None
    answer: str | None = None
    translation_unavailable: bool = False
    answer_language: Literal["en", "hi"] | None = None


class SummarizeRequest(BaseModel):
    filename: str = Field(..., description="Target PDF document filename")
    summary_type: str = Field(
        default="detailed",
        description="short, detailed, executive, key_findings, terminology, conclusion"
    )
    language: str = Field(
        default="en",
        description="Language for summary focus and page labels: hi or en"
    )


class SummarizeResponse(BaseModel):
    success: bool
    filename: str
    summary_type: str
    language: str
    summary: str
    chunks_used: int


class SuggestedQuestionsRequest(BaseModel):
    filename: str = Field(..., description="Target PDF document filename")
    language: str = Field(
        default="auto",
        description="Preferred questions language: hi, en, or auto"
    )


class SuggestedQuestionsResponse(BaseModel):
    success: bool
    filename: str
    language: str
    questions: list[str]
