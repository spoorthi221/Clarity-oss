import pytest
from fastapi import HTTPException

from config import settings
from services.search_access_service import resolve_vault_uid


@pytest.mark.asyncio
async def test_resolve_vault_uid_uses_verified_bearer(monkeypatch):
    async def fake_verify(_authorization: str) -> str:
        return "auth-user"

    monkeypatch.setattr("services.search_access_service._verify_bearer", fake_verify)
    uid = await resolve_vault_uid(
        authorization="Bearer good-token",
        x_user_id="dev-user",
        requested_user_id="auth-user",
    )
    assert uid == "auth-user"


@pytest.mark.asyncio
async def test_resolve_vault_uid_rejects_mismatched_requested_user(monkeypatch):
    async def fake_verify(_authorization: str) -> str:
        return "auth-user"

    monkeypatch.setattr("services.search_access_service._verify_bearer", fake_verify)
    with pytest.raises(HTTPException) as exc:
        await resolve_vault_uid(
            authorization="Bearer good-token",
            x_user_id=None,
            requested_user_id="victim-user",
        )
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_resolve_vault_uid_allows_dev_header_fallback(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    uid = await resolve_vault_uid(
        authorization=None,
        x_user_id="local-user",
        requested_user_id=None,
    )
    assert uid == "local-user"


@pytest.mark.asyncio
async def test_resolve_vault_uid_disables_header_fallback_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    uid = await resolve_vault_uid(
        authorization=None,
        x_user_id="spoofed-user",
        requested_user_id=None,
    )
    assert uid is None
