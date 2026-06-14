"""
Data Deletion Service
Handles GDPR/DPDPA-compliant account deletion with a 30-day grace period.

Lifecycle:
  schedule_deletion() → accountStatus = "deletion_scheduled"
  cancel_deletion()   → accountStatus = "active"
  purge_user_data()   → deletes all PII, sets accountStatus = "purged"
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

GRACE_PERIOD_DAYS = 30

# Subcollections directly under users/{uid}
_USER_SUBCOLLECTIONS: List[str] = [
    "vault_documents",
    "vault_meta",
    "vault_cache",
    "profile",
    "settings",
    "memory",
    "learning_progress",
    "gamification",
    "gamification_events",
    "notifications",
    "data_edge_items",
]

# Nested subcollections: (parent_collection, child_subcollection)
_NESTED_SUBCOLLECTIONS: List[tuple] = [
    ("vault_collections", "folders"),
    ("chat_sessions", "messages"),
]

# Top-level global collections that contain per-user documents (field = "user_id")
_GLOBAL_COLLECTIONS: List[str] = [
    "pattern_searches",
    "portfolio_analyses",
    "user_actions",
    "conversation_sessions",
    "conversation_messages",
    "chat_messages",
]

# Firestore batch write safety limit (Firestore max = 500)
_BATCH_LIMIT = 450

# ---------------------------------------------------------------------------
# Lazy module-level singleton — replaced at runtime or patched in tests
# ---------------------------------------------------------------------------

firestore_service = None


def _get_firestore_service():
    """Return the firestore_service singleton, importing lazily on first call."""
    import services.data_deletion_service as _self
    if _self.firestore_service is None:
        from services.firestore_service import firestore_service as _fs
        _self.firestore_service = _fs
    return _self.firestore_service


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class DataDeletionService:
    """Manages account deletion scheduling, cancellation, and full data purge."""

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def schedule_deletion(self, user_id: str) -> Dict[str, Any]:
        """
        Schedule account deletion after GRACE_PERIOD_DAYS.

        Returns:
            {"status": "scheduled", "deletionDate": <iso>}
            {"status": "already_scheduled", "deletionDate": <iso>}

        Raises:
            ValueError: if account is already purged or user not found.
        """
        fs = _get_firestore_service()
        user = fs.get_user(user_id)

        if user is None:
            raise ValueError(f"User {user_id} not found")

        account_status = user.get("accountStatus", "active")

        if account_status == "purged":
            raise ValueError(f"Account {user_id} has already been deleted and cannot be rescheduled")

        if account_status == "deletion_scheduled":
            deletion_date = user.get("deletionDate", "")
            return {"status": "already_scheduled", "deletionDate": deletion_date}

        # Schedule the deletion
        deletion_date = (datetime.utcnow() + timedelta(days=GRACE_PERIOD_DAYS)).isoformat()
        scheduled_at = datetime.utcnow().isoformat()

        fs.update_user_root(user_id, {
            "accountStatus": "deletion_scheduled",
            "deletionScheduledAt": scheduled_at,
            "deletionDate": deletion_date,
        })

        logger.info(f"Deletion scheduled for user {user_id}, purge date: {deletion_date}")
        return {"status": "scheduled", "deletionDate": deletion_date}

    async def cancel_deletion(self, user_id: str) -> Dict[str, Any]:
        """
        Cancel a pending deletion and restore account to active.

        Returns:
            {"status": "active"}

        Raises:
            ValueError: if deletion is not scheduled, or account already purged.
        """
        fs = _get_firestore_service()
        user = fs.get_user(user_id)

        if user is None:
            raise ValueError(f"User {user_id} not found")

        account_status = user.get("accountStatus", "active")

        if account_status == "purged":
            raise ValueError(f"Account {user_id} has already been deleted and cannot be restored")

        if account_status != "deletion_scheduled":
            raise ValueError(f"Deletion is not scheduled for user {user_id} (current status: {account_status})")

        fs.update_user_root(user_id, {
            "accountStatus": "active",
            "deletionScheduledAt": None,
            "deletionDate": None,
        })

        logger.info(f"Deletion cancelled for user {user_id}, account restored to active")
        return {"status": "active"}

    async def purge_user_data(self, user_id: str) -> Dict[str, Any]:
        """
        Permanently delete all user data. Called by a background job after grace period.

        Steps:
          1. _purge_storage      — Firebase Storage blobs
          2. _purge_pinecone     — Pinecone namespace user_{uid}
          3. _purge_subcollections — Firestore subcollections under users/{uid}
          4. _purge_global_collections — Firestore global collections with user_id field
          5. _anonymize_audit_logs — Redact PII from audit_logs
          6. _strip_user_document — Overwrite root user doc with tombstone

        Returns:
            {"status": "purged", "errors": [...]}
        """
        errors: List[str] = []
        fs = _get_firestore_service()

        user = fs.get_user(user_id)
        if user is None:
            raise ValueError(f"User {user_id} not found")

        # Step 1 — Firebase Storage
        try:
            await self._purge_storage(user_id)
        except Exception as exc:
            msg = f"_purge_storage failed: {exc}"
            logger.error(msg)
            errors.append(msg)

        # Step 2 — Pinecone namespace
        try:
            await self._purge_pinecone(user_id)
        except Exception as exc:
            msg = f"_purge_pinecone failed: {exc}"
            logger.error(msg)
            errors.append(msg)

        # Step 3 — Firestore subcollections
        try:
            await self._purge_subcollections(user_id, fs)
        except Exception as exc:
            msg = f"_purge_subcollections failed: {exc}"
            logger.error(msg)
            errors.append(msg)

        # Step 4 — Global collections
        try:
            await self._purge_global_collections(user_id, fs)
        except Exception as exc:
            msg = f"_purge_global_collections failed: {exc}"
            logger.error(msg)
            errors.append(msg)

        # Step 5 — Anonymize audit logs
        try:
            await self._anonymize_audit_logs(user_id, fs)
        except Exception as exc:
            msg = f"_anonymize_audit_logs failed: {exc}"
            logger.error(msg)
            errors.append(msg)

        # Step 6 — Strip the user root document (always attempt, even if prior steps failed)
        try:
            await self._strip_user_document(user_id, fs, errors)
        except Exception as exc:
            msg = f"_strip_user_document failed: {exc}"
            logger.error(msg)
            errors.append(msg)

        logger.info(f"Purge completed for user {user_id}. Errors: {len(errors)}")
        return {"status": "purged", "errors": errors}

    # ------------------------------------------------------------------
    # Private purge steps
    # ------------------------------------------------------------------

    async def _purge_storage(self, user_id: str) -> None:
        """Delete all Firebase Storage blobs under users/{uid}/."""
        try:
            from firebase_admin import storage as fb_storage
            bucket = fb_storage.bucket()
            prefix = f"users/{user_id}/"
            blobs = bucket.list_blobs(prefix=prefix)
            deleted = 0
            for blob in blobs:
                try:
                    blob.delete()
                    deleted += 1
                except Exception as exc:
                    logger.warning(f"Failed to delete blob {blob.name}: {exc}")
            logger.info(f"Storage purge: deleted {deleted} blobs for user {user_id}")
        except ImportError:
            logger.warning("firebase_admin.storage not available — skipping storage purge")

    async def _purge_pinecone(self, user_id: str) -> None:
        """Delete the user's Pinecone namespace user_{uid}."""
        try:
            from pipeline.pinecone_upserter import PineconeUpserter
            upserter = PineconeUpserter()
            namespace = f"user_{user_id}"
            upserter.delete_namespace(namespace)
            logger.info(f"Pinecone namespace {namespace} deleted for user {user_id}")
        except ImportError:
            logger.warning("pipeline.pinecone_upserter not available — skipping Pinecone purge")
        except Exception as exc:
            logger.warning(f"Pinecone purge failed for user {user_id}: {exc}")
            raise

    async def _purge_subcollections(self, user_id: str, fs) -> None:
        """
        Delete all documents in subcollections directly under users/{uid}.
        Also deletes nested subcollections (e.g. vault_collections/*/folders/*).
        Uses Firestore batch deletes capped at _BATCH_LIMIT per batch.
        """
        db = fs.db

        # Simple subcollections
        for sub in _USER_SUBCOLLECTIONS:
            col_ref = db.collection("users").document(user_id).collection(sub)
            self._batch_delete_collection(db, col_ref)

        # Nested subcollections: users/{uid}/{parent}/{doc_id}/{child}
        for parent_sub, child_sub in _NESTED_SUBCOLLECTIONS:
            parent_ref = db.collection("users").document(user_id).collection(parent_sub)
            parent_docs = parent_ref.stream()
            for parent_doc in parent_docs:
                child_ref = parent_ref.document(parent_doc.id).collection(child_sub)
                self._batch_delete_collection(db, child_ref)
            # Delete the parent docs themselves
            self._batch_delete_collection(db, parent_ref)

        logger.info(f"Subcollections purged for user {user_id}")

    async def _purge_global_collections(self, user_id: str, fs) -> None:
        """
        Delete documents from global top-level collections where user_id == user_id.
        """
        db = fs.db
        total_deleted = 0

        for collection_name in _GLOBAL_COLLECTIONS:
            try:
                query = db.collection(collection_name).where("user_id", "==", user_id)
                docs = query.stream()
                batch = db.batch()
                count = 0
                for doc in docs:
                    batch.delete(doc.reference)
                    count += 1
                    if count >= _BATCH_LIMIT:
                        batch.commit()
                        batch = db.batch()
                        count = 0
                if count > 0:
                    batch.commit()
                total_deleted += count
            except Exception as exc:
                logger.warning(f"Failed to purge global collection {collection_name} for user {user_id}: {exc}")

        logger.info(f"Global collection purge: removed docs from {len(_GLOBAL_COLLECTIONS)} collections for user {user_id}")

    async def _anonymize_audit_logs(self, user_id: str, fs) -> None:
        """
        Redact PII from audit_logs where userId == user_id.
        Replaces userId and ipAddress with anonymized tokens rather than deleting records
        (preserving audit trail integrity).
        """
        db = fs.db
        try:
            query = db.collection("audit_logs").where("userId", "==", user_id)
            docs = query.stream()
            batch = db.batch()
            count = 0
            for doc in docs:
                batch.update(doc.reference, {
                    "userId": "[deleted]",
                    "ipAddress": "[redacted]",
                    "userAgent": "[redacted]",
                })
                count += 1
                if count >= _BATCH_LIMIT:
                    batch.commit()
                    batch = db.batch()
                    count = 0
            if count > 0:
                batch.commit()
            logger.info(f"Anonymized {count} audit log entries for user {user_id}")
        except Exception as exc:
            logger.warning(f"Audit log anonymization failed for user {user_id}: {exc}")
            raise

    async def _strip_user_document(
        self,
        user_id: str,
        fs_or_errors=None,
        errors: Optional[List[str]] = None,
    ) -> None:
        """
        Overwrite the users/{uid} root document with a tombstone record.
        Preserves the document for referential integrity but removes all PII.

        Supports two calling conventions:
          Internal (from purge_user_data): _strip_user_document(user_id, fs, errors)
          Direct (tests / standalone):     _strip_user_document(user_id, errors)
        """
        # Resolve fs and errors from the flexible signature
        if isinstance(fs_or_errors, list):
            # Called as _strip_user_document(user_id, errors_list)
            resolved_errors: List[str] = fs_or_errors
            resolved_fs = _get_firestore_service()
        else:
            # Called as _strip_user_document(user_id, fs_object, errors_list)
            resolved_fs = fs_or_errors if fs_or_errors is not None else _get_firestore_service()
            resolved_errors = errors if errors is not None else []

        now = datetime.utcnow().isoformat()
        tombstone = {
            "accountStatus": "purged",
            "name": "[deleted]",
            "email": "[deleted]",
            "phone": "[deleted]",
            "password": None,
            "firebase_uid": None,
            "identityProfile": None,
            "onboarding": None,
            "deletionCompletedAt": now,
            "purgeErrors": resolved_errors,
        }
        resolved_fs.update_user_root(user_id, tombstone)
        logger.info(f"User root document stripped (tombstoned) for user {user_id}")

    # ------------------------------------------------------------------
    # Internal helper
    # ------------------------------------------------------------------

    def _batch_delete_collection(self, db, col_ref) -> int:
        """
        Delete all documents in a Firestore CollectionReference in batches.
        Returns total count of deleted documents.
        """
        total = 0
        while True:
            docs = list(col_ref.limit(_BATCH_LIMIT).stream())
            if not docs:
                break
            batch = db.batch()
            for doc in docs:
                batch.delete(doc.reference)
            batch.commit()
            total += len(docs)
            if len(docs) < _BATCH_LIMIT:
                break
        return total


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

data_deletion_service = DataDeletionService()
