from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ChecklistItemCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=1, max_length=500)


class ChecklistItemPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=500)
    done: bool | None = None

    @model_validator(mode="after")
    def validate_patch(self) -> "ChecklistItemPatch":
        if not self.model_fields_set:
            raise ValueError("At least one checklist field must be supplied")
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("title cannot be null")
        if "done" in self.model_fields_set and self.done is None:
            raise ValueError("done cannot be null")
        return self


class ChecklistItemOut(BaseModel):
    id: UUID
    request_id: UUID
    title: str
    done: bool
    created_at: datetime
