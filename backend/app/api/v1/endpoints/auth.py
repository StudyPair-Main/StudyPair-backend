import logging
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.schemas.auth import AuthResponse, AuthUser, LoginRequest, RegisterRequest

router = APIRouter(prefix="/auth", tags=["authentication"])
logger = logging.getLogger(__name__)


def _auth_url(path: str) -> tuple[str, str]:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(status_code=503, detail="Supabase Auth is not configured")
    return (
        f"{settings.supabase_url.rstrip('/')}/auth/v1/{path}",
        settings.supabase_publishable_key,
    )


def _parse_auth_response(body: Any) -> AuthResponse:
    if not isinstance(body, dict):
        raise HTTPException(status_code=502, detail="Supabase Auth returned an invalid response")
    raw_user = body.get("user") or body
    session = body.get("session") if isinstance(body.get("session"), dict) else body
    if not isinstance(raw_user, dict) or not raw_user.get("id"):
        raise HTTPException(status_code=502, detail="Supabase Auth returned an invalid response")
    try:
        return AuthResponse(
            user=AuthUser(id=raw_user["id"], email=raw_user.get("email")),
            access_token=session.get("access_token"),
            refresh_token=session.get("refresh_token"),
            token_type=session.get("token_type"),
            expires_in=session.get("expires_in"),
            expires_at=session.get("expires_at"),
        )
    except (TypeError, ValueError):
        raise HTTPException(status_code=502, detail="Supabase Auth returned an invalid response") from None


async def _call_supabase_auth(
    path: str,
    payload: dict[str, Any],
    *,
    invalid_credentials: bool = False,
) -> AuthResponse:
    url, publishable_key = _auth_url(path)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                url,
                headers={"apikey": publishable_key, "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Supabase Auth timed out") from None
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Supabase Auth is unavailable") from None

    if response.is_error:
        error_code = ""
        error_message = ""
        try:
            body = response.json()
            if isinstance(body, dict):
                nested_error = body.get("error")
                if isinstance(nested_error, dict):
                    error_code = nested_error.get("code", "")
                    error_message = nested_error.get("message", "")
                elif isinstance(nested_error, str):
                    error_message = nested_error
                error_code = body.get("code") or body.get("error_code") or error_code
                error_message = (
                    body.get("msg")
                    or body.get("message")
                    or body.get("error_description")
                    or error_message
                )
        except (ValueError, TypeError):
            pass

        normalized_code = str(error_code).lower()
        normalized_message = str(error_message).lower()
        logger.warning(
            "Supabase Auth request rejected: status=%s code=%s",
            response.status_code,
            normalized_code or "unknown",
        )

        if response.status_code == 429:
            if normalized_code == "over_request_rate_limit":
                detail = "Supabase Auth request limit reached. Wait a few minutes before retrying."
            else:
                detail = "Too many Auth attempts. Please wait and try again."

            retry_after = response.headers.get("Retry-After")
            headers = {"Retry-After": retry_after} if retry_after else None
            raise HTTPException(status_code=429, detail=detail, headers=headers)
        if response.status_code >= 500:
            raise HTTPException(status_code=502, detail="Supabase Auth is unavailable")
        if invalid_credentials:
            raise HTTPException(status_code=401, detail="Invalid email or password")
        # Supabase versions use either `msg` or `message`, and may include a
        # stable error code. Handle both formats without exposing raw upstream text.
        duplicate_codes = {"user_already_exists", "user_already_registered", "email_exists"}
        duplicate_messages = ("already registered", "already exists")
        if normalized_code in duplicate_codes or any(
            phrase in normalized_message for phrase in duplicate_messages
        ):
            raise HTTPException(status_code=409, detail="An account with this email already exists")
        if normalized_code in {"weak_password", "password_too_short"} or (
            "password should be at least" in normalized_message
        ):
            raise HTTPException(
                status_code=400,
                detail="Password does not meet the Auth password requirements",
            )
        raise HTTPException(status_code=400, detail="Registration could not be completed")

    try:
        return _parse_auth_response(response.json())
    except ValueError:
        raise HTTPException(status_code=502, detail="Supabase Auth returned an invalid response") from None


@router.post("/register", response_model=AuthResponse, status_code=201, summary="Register an account")
async def register(payload: RegisterRequest) -> AuthResponse:
    """Create an account through Supabase Auth without storing its password here."""
    return await _call_supabase_auth(
        "signup",
        {
            "email": str(payload.email),
            "password": payload.password,
            "data": {"fullname": payload.fullname},
        },
    )


@router.post("/login", response_model=AuthResponse, summary="Log in")
async def login(payload: LoginRequest) -> AuthResponse:
    """Exchange email and password for Supabase Auth tokens."""
    return await _call_supabase_auth(
        "token?grant_type=password",
        {"email": str(payload.email), "password": payload.password},
        invalid_credentials=True,
    )
