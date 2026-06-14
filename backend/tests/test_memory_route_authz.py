from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from routes.memory import router


def _build_client():
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_memory_profile_requires_authorization(monkeypatch):
    client = _build_client()
    monkeypatch.setattr("routes.memory.SERVICES_AVAILABLE", True)

    response = client.get("/memory/profile")
    assert response.status_code == 401


def test_memory_profile_blocks_cross_user_access(monkeypatch):
    client = _build_client()
    monkeypatch.setattr("routes.memory.SERVICES_AVAILABLE", True)
    monkeypatch.setattr("routes.memory.get_current_user", AsyncMock(return_value="user_1"))
    monkeypatch.setattr(
        "routes.memory.memory_service",
        SimpleNamespace(get_user_memory=AsyncMock(return_value={"profile": {}})),
    )

    response = client.get(
        "/memory/profile",
        params={"user_id": "user_2"},
        headers={"Authorization": "Bearer token"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Cannot access another user's memory"


def test_memory_profile_uses_authenticated_user(monkeypatch):
    client = _build_client()
    mock_get_user_memory = AsyncMock(return_value={"profile": {}, "preferences": {}})
    monkeypatch.setattr("routes.memory.SERVICES_AVAILABLE", True)
    monkeypatch.setattr("routes.memory.get_current_user", AsyncMock(return_value="user_1"))
    monkeypatch.setattr(
        "routes.memory.memory_service",
        SimpleNamespace(get_user_memory=mock_get_user_memory),
    )

    response = client.get("/memory/profile", headers={"Authorization": "Bearer token"})

    assert response.status_code == 200
    assert response.json()["user_id"] == "user_1"
    mock_get_user_memory.assert_awaited_once_with("user_1")
