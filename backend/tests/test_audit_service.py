"""Tests for audit logging service."""
import pytest
from datetime import datetime


def test_audit_log_entry_valid():
    """A fully populated entry should validate."""
    from services.audit_service import AuditLogEntry

    entry = AuditLogEntry(
        event_type="auth.login",
        user_id="user_123",
        ip_address="203.0.113.42",
        user_agent="Mozilla/5.0",
        resource_type="user",
        resource_id="user_123",
        action="read",
        result="success",
        metadata={"method": "password"},
        timestamp=datetime.utcnow(),
        request_id="a1b2c3d4",
    )
    assert entry.event_type == "auth.login"
    assert entry.result == "success"


def test_audit_log_entry_minimal():
    """Entry with only required fields should validate."""
    from services.audit_service import AuditLogEntry

    entry = AuditLogEntry(
        event_type="admin.rate_limit_breach",
        ip_address="10.0.0.1",
        action="read",
        result="failure",
        timestamp=datetime.utcnow(),
        request_id="xyz789",
    )
    assert entry.user_id is None
    assert entry.resource_type is None
    assert entry.metadata is None


def test_audit_log_entry_invalid_action():
    """Invalid action literal should raise ValidationError."""
    from services.audit_service import AuditLogEntry
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        AuditLogEntry(
            event_type="auth.login",
            ip_address="10.0.0.1",
            action="execute",
            result="success",
            timestamp=datetime.utcnow(),
            request_id="abc",
        )


def test_audit_log_entry_invalid_result():
    """Invalid result literal should raise ValidationError."""
    from services.audit_service import AuditLogEntry
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        AuditLogEntry(
            event_type="auth.login",
            ip_address="10.0.0.1",
            action="read",
            result="maybe",
            timestamp=datetime.utcnow(),
            request_id="abc",
        )


def test_audit_log_entry_camel_case_serialization():
    """model_dump(by_alias=True) should produce camelCase keys for Firestore."""
    from services.audit_service import AuditLogEntry

    entry = AuditLogEntry(
        event_type="vault.document_viewed",
        user_id="u1",
        ip_address="1.2.3.4",
        user_agent="test",
        resource_type="document",
        resource_id="doc_1",
        action="read",
        result="success",
        timestamp=datetime.utcnow(),
        request_id="r1",
    )
    data = entry.model_dump(by_alias=True)
    assert "eventType" in data
    assert "userId" in data
    assert "ipAddress" in data
    assert "userAgent" in data
    assert "resourceType" in data
    assert "resourceId" in data
    assert "requestId" in data


import asyncio
from unittest.mock import MagicMock, patch, AsyncMock


@pytest.fixture
def mock_firestore_db():
    """Mock Firestore db with collection().add() chain."""
    mock_db = MagicMock()
    mock_collection = MagicMock()
    mock_db.collection.return_value = mock_collection
    return mock_db, mock_collection


def test_audit_service_log_writes_to_firestore(mock_firestore_db):
    """AuditService.log() should write to audit_logs collection."""
    mock_db, mock_collection = mock_firestore_db

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        from services.audit_service import AuditService, AuditLogEntry

        service = AuditService()
        entry = AuditLogEntry(
            event_type="auth.login",
            user_id="u1",
            ip_address="1.2.3.4",
            action="read",
            result="success",
            timestamp=datetime.utcnow(),
            request_id="r1",
        )

        loop = asyncio.new_event_loop()
        loop.run_until_complete(service.log(entry))
        loop.close()

        mock_db.collection.assert_called_with("audit_logs")
        mock_collection.add.assert_called_once()
        written_data = mock_collection.add.call_args[0][0]
        assert written_data["eventType"] == "auth.login"
        assert written_data["userId"] == "u1"


def test_audit_service_log_swallows_firestore_errors(mock_firestore_db):
    """A Firestore write failure must not raise — it logs to stderr instead."""
    mock_db, mock_collection = mock_firestore_db
    mock_collection.add.side_effect = Exception("Firestore unavailable")

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        from services.audit_service import AuditService, AuditLogEntry

        service = AuditService()
        entry = AuditLogEntry(
            event_type="auth.login",
            ip_address="1.2.3.4",
            action="read",
            result="success",
            timestamp=datetime.utcnow(),
            request_id="r1",
        )

        loop = asyncio.new_event_loop()
        loop.run_until_complete(service.log(entry))
        loop.close()


def test_audit_service_log_auth_event(mock_firestore_db):
    """Convenience method log_auth_event should construct and write entry."""
    mock_db, mock_collection = mock_firestore_db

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

        mock_db.collection.assert_called_with("audit_logs")
        mock_collection.add.assert_called_once()


def test_audit_service_log_document_event(mock_firestore_db):
    """Convenience method log_document_event should construct and write entry."""
    mock_db, mock_collection = mock_firestore_db

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        from services.audit_service import AuditService

        service = AuditService()
        loop = asyncio.new_event_loop()
        loop.run_until_complete(
            service.log_document_event(
                event_type="vault.document_viewed",
                user_id="u1",
                doc_id="doc_123",
                ip="1.2.3.4",
                result="success",
                request_id="r1",
            )
        )
        loop.close()

        written_data = mock_collection.add.call_args[0][0]
        assert written_data["resourceType"] == "document"
        assert written_data["resourceId"] == "doc_123"
