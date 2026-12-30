"""Supabase access token verification (JWKS, with legacy HS256 support)."""
from fastapi.concurrency import run_in_threadpool
from postgrest.exceptions import APIError
from app.db.supabase_client import supabase
import asyncio
import time
from typing import Any
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.core.config import get_settings
from app.db.database import get_session_factory
from app.db.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)
_jwks: dict[str, dict[str, Any]] = {}
_jwks_cached_at = 0.0
_jwks_lock = asyncio.Lock()
_JWKS_TTL_SECONDS = 300


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def _get_signing_key(kid: str) -> dict[str, Any] | None:
    global _jwks_cached_at, _jwks
    settings = get_settings()
    if not settings.supabase_url:
        return None

    async with _jwks_lock:
        if not _jwks or time.monotonic() - _jwks_cached_at >= _JWKS_TTL_SECONDS:
            endpoint = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(endpoint)
                    response.raise_for_status()
                    body = response.json()
                _jwks = {
                    key["kid"]: key
                    for key in body.get("keys", [])
                    if isinstance(key, dict) and isinstance(key.get("kid"), str)
                }
                _jwks_cached_at = time.monotonic()
            except (httpx.HTTPError, ValueError, TypeError):
                return None
        return _jwks.get(kid)


async def verify_access_token(token: str) -> UUID:
    """Verify signature, issuer, audience, expiration and return the JWT subject."""
    settings = get_settings()
    try:
        headers = jwt.get_unverified_header(token)
        algorithm = headers.get("alg")
        kid = headers.get("kid")
        key: Any = None

        if isinstance(kid, str):
            jwk_data = await _get_signing_key(kid)
            if jwk_data is not None:
                jwk = jwt.PyJWK.from_dict(jwk_data)
                if algorithm != jwk.algorithm_name:
                    raise _unauthorized()
                key = jwk.key

        # Supabase's legacy JWT secret signs access tokens with HS256. New signing
        # keys are resolved by kid from the project's public JWKS above.
        if key is None and algorithm == "HS256" and settings.supabase_jwt_secret:
            key = settings.supabase_jwt_secret

        if key is None or algorithm not in {"HS256", "RS256", "ES256", "EdDSA"}:
            raise _unauthorized()
        if not settings.supabase_url:
            raise _unauthorized()

        claims = jwt.decode(
            token,
            key,
            algorithms=[algorithm],
            audience="authenticated",
            issuer=f"{settings.supabase_url.rstrip('/')}/auth/v1",
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
        return UUID(claims["sub"])
    except HTTPException:
        raise
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise _unauthorized() from None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:
    """Authenticate a request and load its corresponding public.users profile."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    user_id = await verify_access_token(credentials.credentials)
    try:
        result = await run_in_threadpool(
            lambda: supabase.table("users").select("id, email, fullname, department, bio")
            .eq("id", str(user_id)).execute()
        )
    except APIError as e:
        print("Error", e.code, e.message, )
        raise HTTPException(status_code=502, detail="Could not load your profile")
    user = User(**result.data[0]) if result.data else None
    if user is None:
        raise HTTPException(status_code=403, detail="Application profile is unavailable")
    return user
