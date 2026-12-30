from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StudyRequestCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    topic_id: UUID
    start_time: datetime
    duration_minutes: int = Field(default=60, gt=0)
    max_members: int = Field(default=2, ge=2, le=4)

    @field_validator("start_time")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("start_time must include a timezone")
        return value


class StudyRequestTopic(BaseModel):
    id: UUID
    course: str
    name: str
    description: str | None
    category: str | None


class StudyRequestMember(BaseModel):
    id: UUID
    fullname: str
    department: str | None
    bio: str | None
    joined_at: datetime
    attended: bool


StudyRequestStatus = Literal["open", "matched", "in_progress", "completed", "cancelled"]
StudyRequestStatusFilter = Literal[
    "all", "open", "matched", "in_progress", "completed", "cancelled"
]


class StudyRequestOut(BaseModel):
    id: UUID
    user_id: UUID
    topic_id: UUID
    start_time: datetime
    duration_minutes: int
    max_members: int
    status: StudyRequestStatus
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime
    topic: StudyRequestTopic
    members: list[StudyRequestMember]


