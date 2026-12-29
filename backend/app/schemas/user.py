from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class UserUpdate(BaseModel):
    """Editable fields for the authenticated user's own profile."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    fullname: str | None = Field(default=None, min_length=1, max_length=200)
    department: str | None = Field(default=None, max_length=200)
    bio: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_patch(self) -> "UserUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one profile field must be supplied")
        if "fullname" in self.model_fields_set and self.fullname is None:
            raise ValueError("fullname cannot be null")
        return self


class UserMe(BaseModel):
    """Signed-in user's profile, including their email address."""

    id: UUID
    email: str
    fullname: str
    department: str | None
    bio: str | None

    model_config = ConfigDict(from_attributes=True)


class PublicUser(BaseModel):
    """Public profile fields; excludes email and credentials."""

    id: UUID
    fullname: str
    department: str | None
    bio: str | None

    model_config = ConfigDict(from_attributes=True)
