from pydantic import BaseModel, Field


class QuestionRequest(BaseModel):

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

    response_language: str = Field(
        default="auto",
        description="Preferred answer language: hi, en, or auto"
    )

    document_filter: list[str] | None = Field(
        default=None,
        description="Optional list of document filenames to restrict search to"
    )


class SourceResponse(BaseModel):
    source: str
    page: str | int
    score: float
    text: str | None = None


class QuestionResponse(BaseModel):
    success: bool
    answer: str
    sources: list[SourceResponse]


class SummarizeRequest(BaseModel):
    filename: str = Field(..., description="Target PDF document filename")
    summary_type: str = Field(
        default="detailed",
        description="short, detailed, executive, key_findings, terminology, conclusion"
    )
    language: str = Field(
        default="en",
        description="Preferred summary language: hi, en, or auto"
    )


class SummarizeResponse(BaseModel):
    success: bool
    filename: str
    summary_type: str
    language: str
    summary: str
    chunks_used: int


class CompareRequest(BaseModel):
    filenames: list[str] = Field(
        ...,
        min_length=2,
        description="List of at least two document filenames to compare"
    )
    aspect: str | None = Field(
        default=None,
        description="Specific research aspect or topic to compare"
    )
    language: str = Field(
        default="en",
        description="Preferred comparison language: hi, en, or auto"
    )


class CompareResponse(BaseModel):
    success: bool
    filenames: list[str]
    language: str
    comparison: str
    supporting_sources: list[SourceResponse] = []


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
