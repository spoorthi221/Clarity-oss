"""Tests for data deletion service."""
import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch


@pytest.fixture
def mock_firestore():
    mock_db = MagicMock()
    mock_doc_ref = MagicMock()
    mock_db.collection.return_value.document.return_value = mock_doc_ref
    return mock_db, mock_doc_ref


def test_schedule_deletion_sets_status(mock_firestore):
    mock_db, mock_doc_ref = mock_firestore
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {"id": "u1", "accountStatus": "active", "email": "t@t.com", "password": "hash"}
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()
        import asyncio
        result = asyncio.new_event_loop().run_until_complete(service.schedule_deletion("u1"))
        assert result["status"] == "scheduled"
        assert "deletionDate" in result
        mock_fs.update_user_root.assert_called_once()
        call_data = mock_fs.update_user_root.call_args[0][1]
        assert call_data["accountStatus"] == "deletion_scheduled"


def test_schedule_deletion_already_scheduled(mock_firestore):
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {"id": "u1", "accountStatus": "deletion_scheduled", "deletionDate": (datetime.utcnow() + timedelta(days=15)).isoformat()}
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()
        import asyncio
        result = asyncio.new_event_loop().run_until_complete(service.schedule_deletion("u1"))
        assert result["status"] == "already_scheduled"


def test_schedule_deletion_purged_rejected(mock_firestore):
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {"id": "u1", "accountStatus": "purged"}
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()
        import asyncio
        with pytest.raises(ValueError, match="already been deleted"):
            asyncio.new_event_loop().run_until_complete(service.schedule_deletion("u1"))


def test_cancel_deletion_resets_to_active(mock_firestore):
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {"id": "u1", "accountStatus": "deletion_scheduled", "deletionDate": (datetime.utcnow() + timedelta(days=15)).isoformat()}
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()
        import asyncio
        result = asyncio.new_event_loop().run_until_complete(service.cancel_deletion("u1"))
        assert result["status"] == "active"
        call_data = mock_fs.update_user_root.call_args[0][1]
        assert call_data["accountStatus"] == "active"
        assert call_data["deletionScheduledAt"] is None
        assert call_data["deletionDate"] is None


def test_cancel_deletion_not_scheduled_raises(mock_firestore):
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {"id": "u1", "accountStatus": "active"}
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()
        import asyncio
        with pytest.raises(ValueError, match="not scheduled"):
            asyncio.new_event_loop().run_until_complete(service.cancel_deletion("u1"))


def test_cancel_deletion_purged_raises(mock_firestore):
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {"id": "u1", "accountStatus": "purged"}
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()
        import asyncio
        with pytest.raises(ValueError, match="already been deleted"):
            asyncio.new_event_loop().run_until_complete(service.cancel_deletion("u1"))


def test_purge_calls_all_steps_in_order(mock_firestore):
    """purge_user_data should call all 6 steps and return summary."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.db = MagicMock()
        with patch("services.data_deletion_service.DataDeletionService._purge_storage") as mock_storage, \
             patch("services.data_deletion_service.DataDeletionService._purge_pinecone") as mock_pinecone, \
             patch("services.data_deletion_service.DataDeletionService._purge_subcollections") as mock_subs, \
             patch("services.data_deletion_service.DataDeletionService._purge_global_collections") as mock_global, \
             patch("services.data_deletion_service.DataDeletionService._anonymize_audit_logs") as mock_audit, \
             patch("services.data_deletion_service.DataDeletionService._strip_user_document") as mock_strip:
            from services.data_deletion_service import DataDeletionService
            service = DataDeletionService()
            import asyncio
            result = asyncio.new_event_loop().run_until_complete(service.purge_user_data("u1"))
            assert result["status"] == "purged"
            mock_storage.assert_called_once()
            mock_pinecone.assert_called_once()
            mock_subs.assert_called_once()
            mock_global.assert_called_once()
            mock_audit.assert_called_once()
            mock_strip.assert_called_once()


def test_purge_continues_on_step_failure(mock_firestore):
    """If a purge step fails, remaining steps should still run."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.db = MagicMock()
        mock_fs.update_user_root = MagicMock()
        with patch("services.data_deletion_service.DataDeletionService._purge_storage", side_effect=Exception("Storage unavailable")):
            with patch("services.data_deletion_service.DataDeletionService._purge_pinecone", side_effect=Exception("Pinecone unavailable")):
                mock_fs.db.collection.return_value.document.return_value \
                    .collection.return_value.stream.return_value = iter([])
                mock_fs.db.collection.return_value.where.return_value \
                    .stream.return_value = iter([])
                from services.data_deletion_service import DataDeletionService
                service = DataDeletionService()
                import asyncio
                result = asyncio.new_event_loop().run_until_complete(service.purge_user_data("u1"))
                assert result["status"] == "purged"
                assert len(result["errors"]) > 0


def test_purge_strips_user_document(mock_firestore):
    """_strip_user_document should clear PII and set status to purged."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()
        errors = []
        import asyncio
        asyncio.new_event_loop().run_until_complete(service._strip_user_document("u1", errors))
        call_data = mock_fs.update_user_root.call_args[0][1]
        assert call_data["accountStatus"] == "purged"
        assert call_data["name"] == "[deleted]"
        assert call_data["email"] == "[deleted]"
        assert call_data["phone"] == "[deleted]"
        assert call_data["password"] is None
        assert call_data["firebase_uid"] is None
