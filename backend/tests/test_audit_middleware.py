"""Tests for audit middleware and @audit_log decorator."""
import asyncio
import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient


@pytest.fixture
def mock_audit_service():
    """Mock audit_service singleton."""
    mock = MagicMock()
    mock.log = AsyncMock()
    return mock


def test_audit_log_decorator_emits_success_entry(mock_audit_service):
    """@audit_log should emit a success audit entry when handler succeeds."""
    with patch("middleware.audit_middleware.audit_service", mock_audit_service):
        from middleware.audit_middleware import audit_log

        app = FastAPI()

        @app.get("/vault/document/{doc_id}")
        @audit_log("vault.document_viewed", resource_type="document")
        async def get_doc(request: Request, doc_id: str):
            return {"id": doc_id}

        client = TestClient(app)
        resp = client.get("/vault/document/doc_123")

        assert resp.status_code == 200
        mock_audit_service.log.assert_called_once()
        entry = mock_audit_service.log.call_args[0][0]
        assert entry.event_type == "vault.document_viewed"
        assert entry.resource_type == "document"
        assert entry.resource_id == "doc_123"
        assert entry.result == "success"


def test_audit_log_decorator_emits_failure_on_exception(mock_audit_service):
    """@audit_log should emit a failure audit entry when handler raises."""
    with patch("middleware.audit_middleware.audit_service", mock_audit_service):
        from middleware.audit_middleware import audit_log
        from fastapi.responses import JSONResponse

        app = FastAPI()

        @app.get("/vault/document/{doc_id}")
        @audit_log("vault.document_viewed", resource_type="document")
        async def get_doc(request: Request, doc_id: str):
            raise ValueError("not found")

        @app.exception_handler(ValueError)
        async def handle_value_error(request, exc):
            return JSONResponse(status_code=404, content={"detail": str(exc)})

        client = TestClient(app)
        resp = client.get("/vault/document/doc_123")

        assert resp.status_code == 404
        mock_audit_service.log.assert_called_once()
        entry = mock_audit_service.log.call_args[0][0]
        assert entry.result == "failure"
        assert entry.metadata["error_type"] == "ValueError"


def test_audit_log_decorator_sets_audit_logged_flag(mock_audit_service):
    """Decorator should set request.state.audit_logged = True."""
    with patch("middleware.audit_middleware.audit_service", mock_audit_service):
        from middleware.audit_middleware import audit_log

        app = FastAPI()
        captured_flag = {}

        @app.get("/test")
        @audit_log("test.event")
        async def handler(request: Request):
            captured_flag["value"] = getattr(request.state, "audit_logged", False)
            return {"ok": True}

        client = TestClient(app)
        client.get("/test")
        assert captured_flag["value"] is True
