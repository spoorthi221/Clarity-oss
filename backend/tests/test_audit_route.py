"""Unit tests for GET /api/audit/logs admin endpoint.

The routes package __init__ imports routes.chat which cascades into
Firebase, so we stub routes.chat in sys.modules before importing the
route under test. The admin-verification helper lazily imports
routes.auth.get_current_user so we can mock that at call time.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True, scope="module")
def _stub_chat_router():
    """Prevent routes/__init__.py from pulling the agent/firebase chain."""
    stub = MagicMock()
    stub.router = MagicMock()
    sys.modules.setdefault("routes.chat", stub)
    yield
    # Leave the stub in place — other tests in the suite may rely on it.


def _row(event_type: str = "api.get", user_id: str = "u1",
         ts: datetime | None = None) -> dict:
    return {
        "eventType": event_type,
        "userId": user_id,
        "ipAddress": "1.2.3.4",
        "userAgent": "curl/8.0",
        "resourceType": None,
        "resourceId": None,
        "action": "read",
        "result": "success",
        "metadata": {"path": "/vault/stats"},
        "timestamp": ts or datetime(2026, 4, 20, 12, 0, tzinfo=timezone.utc),
        "requestId": "abc12345",
    }


def _make_client(admin_ids: str, resolved_uid: str, rows: list[dict]):
    """Build a TestClient with mocked settings + firestore + token verifier."""
    from routes import audit as audit_module

    # Patch admin allowlist
    audit_module.settings = MagicMock(admin_user_ids=admin_ids)

    # Mock lazy token verifier by injecting a fake routes.auth module.
    fake_auth = MagicMock()
    fake_auth.get_current_user = AsyncMock(return_value=resolved_uid)
    sys.modules["routes.auth"] = fake_auth

    # Mock Firestore query chain
    mock_docs = [SimpleNamespace(to_dict=lambda r=row: r) for row in rows]
    mock_query = MagicMock()
    mock_query.where.return_value = mock_query
    mock_query.order_by.return_value = mock_query
    mock_query.limit.return_value = mock_query
    mock_query.stream.return_value = iter(mock_docs)

    fake_firestore_module = MagicMock()
    fake_firestore_module.firestore_service.db.collection.return_value = mock_query
    sys.modules["services.firestore_service"] = fake_firestore_module

    app = FastAPI()
    app.include_router(audit_module.router)
    return TestClient(app), mock_query


def test_missing_auth_returns_401():
    client, _ = _make_client("admin-uid", "admin-uid", [])
    r = client.get("/api/audit/logs")
    assert r.status_code == 401


def test_non_admin_returns_403():
    client, _ = _make_client("admin-uid", "other-uid", [])
    r = client.get("/api/audit/logs", headers={"Authorization": "Bearer x"})
    assert r.status_code == 403


def test_empty_allowlist_returns_403():
    client, _ = _make_client("", "any-uid", [])
    r = client.get("/api/audit/logs", headers={"Authorization": "Bearer x"})
    assert r.status_code == 403


def test_admin_gets_rows():
    rows = [_row(user_id="u1"), _row(user_id="u2")]
    client, _ = _make_client("admin-uid", "admin-uid", rows)
    r = client.get("/api/audit/logs", headers={"Authorization": "Bearer x"})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 2
    assert body["truncated"] is False
    assert body["logs"][0]["user_id"] == "u1"


def test_filter_by_user_id_adds_where():
    client, mock_query = _make_client("admin-uid", "admin-uid", [])
    client.get(
        "/api/audit/logs?user_id=target-uid",
        headers={"Authorization": "Bearer x"},
    )
    mock_query.where.assert_any_call("userId", "==", "target-uid")


def test_filter_by_event_type_adds_where():
    client, mock_query = _make_client("admin-uid", "admin-uid", [])
    client.get(
        "/api/audit/logs?event_type=vault.document_uploaded",
        headers={"Authorization": "Bearer x"},
    )
    mock_query.where.assert_any_call(
        "eventType", "==", "vault.document_uploaded"
    )


def test_invalid_start_returns_400():
    client, _ = _make_client("admin-uid", "admin-uid", [])
    r = client.get(
        "/api/audit/logs?start=not-a-date",
        headers={"Authorization": "Bearer x"},
    )
    assert r.status_code == 400


def test_truncated_when_over_limit():
    rows = [_row(user_id=f"u{i}") for i in range(6)]
    client, _ = _make_client("admin-uid", "admin-uid", rows)
    r = client.get(
        "/api/audit/logs?limit=5", headers={"Authorization": "Bearer x"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 5
    assert body["truncated"] is True
