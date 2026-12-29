from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints import auth
from app.schemas.auth import RegisterRequest
from tests.conftest import OTHER_USER_ID, USER_ID

pytestmark = pytest.mark.asyncio


async def test_unauthenticated_profile_request_is_rejected(unauthenticated_client):
    response = await unauthenticated_client.get("/api/v1/users/me")
    assert response.status_code == 401


async def test_profile_patch_only_accepts_own_profile_fields(api_client):
    client, _ = api_client
    response = await client.patch(
        "/api/v1/users/me",
        json={"user_id": str(OTHER_USER_ID), "fullname": "Impersonated"},
    )
    assert response.status_code == 422


async def test_profile_me_returns_authenticated_user(api_client):
    client, _ = api_client
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 200
    assert response.json()["id"] == str(USER_ID)
    assert "password_hash" not in response.json()


async def test_profile_patch_updates_only_allowed_fields(api_client):
    client, _ = api_client
    response = await client.patch(
        "/api/v1/users/me", json={"fullname": "Updated Name", "bio": "Biology student"}
    )
    assert response.status_code == 200
    assert response.json()["fullname"] == "Updated Name"
    assert response.json()["bio"] == "Biology student"


async def test_profile_id_returns_public_fields(api_client):
    client, _ = api_client
    response = await client.get(f"/api/v1/users/{OTHER_USER_ID}")
    assert response.status_code == 200
    assert response.json()["id"] == str(OTHER_USER_ID)
    assert "email" not in response.json()
    assert "password_hash" not in response.json()


async def test_register_forwards_credentials_and_fullname_to_supabase(monkeypatch):
    calls = {}

    class FakeResponse:
        is_error = False

        @staticmethod
        def json():
            return {
                "user": {"id": str(USER_ID), "email": "new@example.com"},
                "access_token": "access-token",
                "refresh_token": "refresh-token",
                "expires_in": 3600,
                "token_type": "bearer",
            }

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, *, headers, json):
            calls.update(url=url, headers=headers, payload=json)
            return FakeResponse()

    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(
            supabase_url="https://example.supabase.co",
            supabase_publishable_key="publishable-key",
        ),
    )
    monkeypatch.setattr(auth.httpx, "AsyncClient", FakeClient)

    result = await auth.register(
        RegisterRequest(email="new@example.com", password="do-not-store", fullname="New Student")
    )
    assert calls["url"] == "https://example.supabase.co/auth/v1/signup"
    assert calls["headers"]["apikey"] == "publishable-key"
    assert calls["payload"]["password"] == "do-not-store"
    assert calls["payload"]["data"] == {"fullname": "New Student"}
    assert result.user.id == USER_ID
    assert result.access_token == "access-token"


async def test_login_maps_invalid_credentials_to_401(monkeypatch):
    class FakeResponse:
        is_error = True
        status_code = 400

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(
            supabase_url="https://example.supabase.co",
            supabase_publishable_key="publishable-key",
        ),
    )
    monkeypatch.setattr(auth.httpx, "AsyncClient", FakeClient)
    with pytest.raises(HTTPException) as error:
        await auth._call_supabase_auth(
            "token?grant_type=password",
            {"email": "user@example.com", "password": "bad"},
            invalid_credentials=True,
        )
    assert error.value.status_code == 401
