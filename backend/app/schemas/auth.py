from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    """Credentials and profile metadata for Supabase Auth registration."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    fullname: str = Field(min_length=1, max_length=200)


class LoginRequest(BaseModel):
    """Credentials exchanged for a Supabase Auth access token."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class AuthUser(BaseModel):
    """Non-sensitive Supabase Auth user identity."""

    id: UUID
    email: EmailStr | None = None


class AuthResponse(BaseModel):
    """Safe subset of a Supabase signup or login response."""

    user: AuthUser
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str | None = None
    expires_in: int | None = None
    expires_at: int | None = None
