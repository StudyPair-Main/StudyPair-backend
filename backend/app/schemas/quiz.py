from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GeneratedQuestion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1, max_length=4000)

    @field_validator("options")
    @classmethod
    def validate_options(cls, options: list[str]) -> list[str]:
        cleaned = [option.strip() for option in options]
        if any(not option for option in cleaned):
            raise ValueError("Each option must contain text")
        if len({option.casefold() for option in cleaned}) != 4:
            raise ValueError("Quiz options must be distinct")
        return cleaned


class GeneratedQuiz(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[GeneratedQuestion] = Field(min_length=5, max_length=5)


class QuizQuestionOut(BaseModel):
    id: UUID
    question_number: int
    question: str
    options: list[str]


class QuizOut(BaseModel):
    request_id: UUID
    questions: list[QuizQuestionOut]


class QuizAnswerSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: UUID
    selected_option: int = Field(ge=0, le=3)


class QuizSubmitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[QuizAnswerSubmission] = Field(min_length=5, max_length=5)


class QuizAnswerReview(BaseModel):
    question_id: UUID
    question_number: int
    question: str
    options: list[str]
    selected_option: int
    correct_option: int
    is_correct: bool
    explanation: str


class QuizAttemptOut(BaseModel):
    id: UUID
    request_id: UUID
    user_id: UUID
    score: int
    total_questions: int
    created_at: datetime


class QuizSubmitOut(BaseModel):
    attempt: QuizAttemptOut
    answers: list[QuizAnswerReview]
