import pytest
from fastapi import HTTPException

from services import search_identity_service
from services.search_identity_service import resolve_search_uid


@pytest.mark.asyncio
async def test_resolve_search_uid_allows_anonymous_without_user_hint(monkeypatch):
    monkeypatch.setattr(search_identity_service.settings, "app_env", "production", raising=False)
    uid = await resolve_search_uid(authorization=None, x_user_id=None, user_id=None)
    assert uid is None


@pytest.mark.asyncio
async def test_resolve_search_uid_rejects_unauthed_override_in_production(monkeypatch):
    monkeypatch.setattr(search_identity_service.settings, "app_env", "production", raising=False)
    with pytest.raises(HTTPException) as exc:
        await resolve_search_uid(authorization=None, x_user_id="victim_uid", user_id=None)
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_resolve_search_uid_allows_dev_override(monkeypatch):
    monkeypatch.setattr(search_identity_service.settings, "app_env", "development", raising=False)
    uid = await resolve_search_uid(authorization=None, x_user_id=None, user_id="dev_user")
    assert uid == "dev_user"


@pytest.mark.asyncio
async def test_resolve_search_uid_rejects_token_uid_mismatch(monkeypatch):
    monkeypatch.setattr(search_identity_service.settings, "app_env", "production", raising=False)

    async def _fake_get_current_user(_authorization: str) -> str:
        return "token_uid"

    monkeypatch.setattr(search_identity_service, "get_current_user", _fake_get_current_user)

    with pytest.raises(HTTPException) as exc:
        await resolve_search_uid(
            authorization="Bearer token",
            x_user_id="other_uid",
            user_id=None,
        )

    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_resolve_search_uid_uses_token_uid(monkeypatch):
    monkeypatch.setattr(search_identity_service.settings, "app_env", "production", raising=False)

    async def _fake_get_current_user(_authorization: str) -> str:
        return "token_uid"

    monkeypatch.setattr(search_identity_service, "get_current_user", _fake_get_current_user)

    uid = await resolve_search_uid(
        authorization="Bearer token",
        x_user_id="token_uid",
        user_id=None,
    )
    assert uid == "token_uid"
