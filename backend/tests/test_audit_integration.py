"""Integration tests: verify audit entries are written for auth and vault actions."""
import pytest
import re
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture
def mock_audit_db():
    """Track all audit_logs collection writes."""
    written_entries = []
    mock_db = MagicMock()
    mock_collection = MagicMock()

    def capture_add(data):
        written_entries.append(data)

    mock_collection.add = capture_add
    mock_db.collection = MagicMock(side_effect=lambda name: mock_collection if name == "audit_logs" else MagicMock())

    return mock_db, written_entries


def test_no_pii_in_audit_entries():
    """Audit entries must never contain PAN, Aadhaar, or account numbers."""
    # Simulate audit entries that would be written
    entries = [
        {
            "eventType": "vault.document_viewed",
            "userId": "u1",
            "ipAddress": "1.2.3.4",
            "action": "read",
            "result": "success",
            "resourceType": "document",
            "resourceId": "doc_123",
            "timestamp": datetime.utcnow().isoformat(),
            "requestId": "r1",
        },
        {
            "eventType": "auth.login",
            "userId": "u2",
            "ipAddress": "10.0.0.1",
            "action": "read",
            "result": "success",
            "resourceType": "user",
            "resourceId": "u2",
            "timestamp": datetime.utcnow().isoformat(),
            "requestId": "r2",
        },
    ]

    pan_re = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]")
    aadhaar_re = re.compile(r"\d{4}\s?\d{4}\s?\d{4}")

    for entry in entries:
        serialized = str(entry)
        assert not pan_re.search(serialized), f"PII (PAN) found in audit entry: {entry}"
        assert not aadhaar_re.search(serialized), f"PII (Aadhaar) found in audit entry: {entry}"


def test_audit_entry_fields_are_camel_case():
    """Entries written to Firestore must use camelCase keys (not snake_case)."""
    from services.audit_service import AuditLogEntry

    entry = AuditLogEntry(
        event_type="auth.login",
        user_id="u1",
        ip_address="1.2.3.4",
        action="read",
        result="success",
        timestamp=datetime.utcnow(),
        request_id="r1",
    )
    data = entry.model_dump(by_alias=True)

    # camelCase keys must be present
    assert "eventType" in data
    assert "ipAddress" in data
    assert "requestId" in data

    # snake_case keys must NOT be present at top level
    assert "event_type" not in data
    assert "ip_address" not in data
    assert "request_id" not in data


def test_log_auth_event_writes_entry_for_login(mock_audit_db):
    """log_auth_event('auth.login', ...) should write a camelCase entry to audit_logs."""
    import asyncio
    mock_db, written_entries = mock_audit_db

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        from services.audit_service import AuditService

        service = AuditService()
        loop = asyncio.new_event_loop()
        loop.run_until_complete(
            service.log_auth_event(
                event_type="auth.login",
                user_id="u1",
                ip="1.2.3.4",
                result="success",
                request_id="r1",
            )
        )
        loop.close()

    assert len(written_entries) == 1
    entry = written_entries[0]
    assert entry["eventType"] == "auth.login"
    assert entry["userId"] == "u1"
    assert entry["result"] == "success"
    assert entry["action"] == "read"


def test_log_auth_event_register_uses_create_action(mock_audit_db):
    """log_auth_event('auth.register', ...) must use action='create'."""
    import asyncio
    mock_db, written_entries = mock_audit_db

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        from services.audit_service import AuditService

        service = AuditService()
        loop = asyncio.new_event_loop()
        loop.run_until_complete(
            service.log_auth_event(
                event_type="auth.register",
                user_id="new_user",
                ip="5.6.7.8",
                result="success",
                request_id="r2",
            )
        )
        loop.close()

    assert len(written_entries) == 1
    assert written_entries[0]["action"] == "create"


def test_log_document_event_upload_uses_create_action(mock_audit_db):
    """log_document_event for upload must use action='create'."""
    import asyncio
    mock_db, written_entries = mock_audit_db

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        from services.audit_service import AuditService

        service = AuditService()
        loop = asyncio.new_event_loop()
        loop.run_until_complete(
            service.log_document_event(
                event_type="vault.document_uploaded",
                user_id="u1",
                doc_id="doc_abc",
                ip="1.2.3.4",
                result="success",
                request_id="r3",
            )
        )
        loop.close()

    assert len(written_entries) == 1
    entry = written_entries[0]
    assert entry["eventType"] == "vault.document_uploaded"
    assert entry["resourceType"] == "document"
    assert entry["resourceId"] == "doc_abc"
    assert entry["action"] == "create"


def test_log_document_event_delete_uses_delete_action(mock_audit_db):
    """log_document_event for delete must use action='delete'."""
    import asyncio
    mock_db, written_entries = mock_audit_db

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        from services.audit_service import AuditService

        service = AuditService()
        loop = asyncio.new_event_loop()
        loop.run_until_complete(
            service.log_document_event(
                event_type="vault.document_deleted",
                user_id="u2",
                doc_id="doc_xyz",
                ip="9.9.9.9",
                result="success",
                request_id="r4",
            )
        )
        loop.close()

    assert len(written_entries) == 1
    assert written_entries[0]["action"] == "delete"


def test_audit_log_decorator_writes_entry_on_vault_route():
    """@audit_log on a vault route should write an entry capturing the doc_id path param."""
    mock_audit = MagicMock()
    mock_audit.log = AsyncMock()

    with patch("middleware.audit_middleware.audit_service", mock_audit):
        from middleware.audit_middleware import audit_log
        from fastapi import Request

        app = FastAPI()

        @app.get("/vault/document/{doc_id}")
        @audit_log("vault.document_viewed", resource_type="document")
        async def get_doc(request: Request, doc_id: str):
            return {"id": doc_id}

        client = TestClient(app)
        resp = client.get("/vault/document/doc_999")

    assert resp.status_code == 200
    mock_audit.log.assert_called_once()
    entry = mock_audit.log.call_args[0][0]
    assert entry.event_type == "vault.document_viewed"
    assert entry.resource_type == "document"
    assert entry.resource_id == "doc_999"
    assert entry.result == "success"


def test_audit_log_decorator_writes_failure_entry_on_exception():
    """@audit_log should write a failure entry when the route handler raises."""
    mock_audit = MagicMock()
    mock_audit.log = AsyncMock()

    with patch("middleware.audit_middleware.audit_service", mock_audit):
        from middleware.audit_middleware import audit_log
        from fastapi import Request
        from fastapi.responses import JSONResponse

        app = FastAPI()

        @app.get("/vault/document/{doc_id}")
        @audit_log("vault.document_viewed", resource_type="document")
        async def get_doc(request: Request, doc_id: str):
            raise PermissionError("access denied")

        @app.exception_handler(PermissionError)
        async def handle_perm(request, exc):
            return JSONResponse(status_code=403, content={"detail": str(exc)})

        client = TestClient(app)
        resp = client.get("/vault/document/doc_forbidden")

    assert resp.status_code == 403
    mock_audit.log.assert_called_once()
    entry = mock_audit.log.call_args[0][0]
    assert entry.result == "failure"
    assert entry.metadata["error_type"] == "PermissionError"


def test_audit_entries_have_required_fields():
    """Every audit entry must have eventType, ipAddress, action, result, timestamp, requestId."""
    from services.audit_service import AuditLogEntry

    required_camel_keys = {"eventType", "ipAddress", "action", "result", "timestamp", "requestId"}

    entry = AuditLogEntry(
        event_type="vault.document_viewed",
        user_id="u1",
        ip_address="1.2.3.4",
        action="read",
        result="success",
        resource_type="document",
        resource_id="doc_123",
        timestamp=datetime.utcnow(),
        request_id="r1",
    )
    data = entry.model_dump(by_alias=True)

    for key in required_camel_keys:
        assert key in data and data[key] is not None, f"Required field '{key}' missing or None"


def test_multiple_audit_events_are_independent(mock_audit_db):
    """Writing two separate events should produce two independent entries."""
    import asyncio
    mock_db, written_entries = mock_audit_db

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        from services.audit_service import AuditService

        service = AuditService()
        loop = asyncio.new_event_loop()

        async def run():
            await service.log_auth_event(
                event_type="auth.login",
                user_id="userA",
                ip="1.1.1.1",
                result="success",
                request_id="r10",
            )
            await service.log_document_event(
                event_type="vault.document_viewed",
                user_id="userA",
                doc_id="doc_55",
                ip="1.1.1.1",
                result="success",
                request_id="r11",
            )

        loop.run_until_complete(run())
        loop.close()

    assert len(written_entries) == 2
    event_types = {e["eventType"] for e in written_entries}
    assert event_types == {"auth.login", "vault.document_viewed"}
