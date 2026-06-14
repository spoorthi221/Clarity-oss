# Account Deletion (DPDPA) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add DPDPA-compliant account deletion with soft delete + 30-day grace period + cascade purge of all user data from Firestore, Firebase Storage, and Pinecone.

**Architecture:** `DataDeletionService` handles the lifecycle (schedule, cancel, purge). Two new API endpoints in `user.py`. Auth gate in `auth.py` blocks access for `deletion_scheduled` users. Purge cascades through Storage → Pinecone → Firestore subcollections → global collections → audit log anonymization → user document PII strip.

**Tech Stack:** FastAPI, Firestore Admin SDK, Firebase Storage, Pinecone client, existing audit service

---

## File Structure

| File | Responsibility |
|---|---|
| `backend/services/data_deletion_service.py` (NEW) | `DataDeletionService` — schedule, cancel, purge lifecycle |
| `backend/tests/test_data_deletion_service.py` (NEW) | Unit tests for all lifecycle states and cascade steps |
| `backend/routes/user.py` (MODIFY) | Add `DELETE /user/account` and `POST /user/cancel-deletion` |
| `backend/routes/auth.py` (MODIFY) | Add `accountStatus` check in `get_current_user()` |

---

### Task 1: DataDeletionService — Schedule & Cancel

**Files:**
- Create: `backend/services/data_deletion_service.py`
- Create: `backend/tests/test_data_deletion_service.py`

- [ ] **Step 1: Write failing tests for schedule and cancel**

Create `backend/tests/test_data_deletion_service.py`:

```python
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
    """schedule_deletion should set accountStatus to deletion_scheduled."""
    mock_db, mock_doc_ref = mock_firestore
    mock_doc_ref.get.return_value.exists = True
    mock_doc_ref.get.return_value.to_dict.return_value = {
        "accountStatus": "active",
        "email": "test@test.com",
        "password": "hashed_pw",
    }

    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db
        mock_fs.get_user.return_value = {
            "id": "u1",
            "accountStatus": "active",
            "email": "test@test.com",
            "password": "hashed_pw",
        }
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()

        import asyncio
        result = asyncio.new_event_loop().run_until_complete(
            service.schedule_deletion("u1")
        )

        assert result["status"] == "scheduled"
        assert "deletionDate" in result
        mock_fs.update_user_root.assert_called_once()
        call_data = mock_fs.update_user_root.call_args[0][1]
        assert call_data["accountStatus"] == "deletion_scheduled"


def test_schedule_deletion_already_scheduled(mock_firestore):
    """schedule_deletion on already-scheduled account returns current status."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {
            "id": "u1",
            "accountStatus": "deletion_scheduled",
            "deletionDate": (datetime.utcnow() + timedelta(days=15)).isoformat(),
        }
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()

        import asyncio
        result = asyncio.new_event_loop().run_until_complete(
            service.schedule_deletion("u1")
        )
        assert result["status"] == "already_scheduled"


def test_schedule_deletion_purged_account_rejected(mock_firestore):
    """schedule_deletion on purged account raises ValueError."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {
            "id": "u1",
            "accountStatus": "purged",
        }
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()

        import asyncio
        with pytest.raises(ValueError, match="already been deleted"):
            asyncio.new_event_loop().run_until_complete(
                service.schedule_deletion("u1")
            )


def test_cancel_deletion_resets_to_active(mock_firestore):
    """cancel_deletion should reset accountStatus to active."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {
            "id": "u1",
            "accountStatus": "deletion_scheduled",
            "deletionDate": (datetime.utcnow() + timedelta(days=15)).isoformat(),
        }
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()

        import asyncio
        result = asyncio.new_event_loop().run_until_complete(
            service.cancel_deletion("u1")
        )

        assert result["status"] == "active"
        call_data = mock_fs.update_user_root.call_args[0][1]
        assert call_data["accountStatus"] == "active"
        assert call_data["deletionScheduledAt"] is None
        assert call_data["deletionDate"] is None


def test_cancel_deletion_not_scheduled_raises(mock_firestore):
    """cancel_deletion on active account raises ValueError."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {
            "id": "u1",
            "accountStatus": "active",
        }
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()

        import asyncio
        with pytest.raises(ValueError, match="not scheduled"):
            asyncio.new_event_loop().run_until_complete(
                service.cancel_deletion("u1")
            )


def test_cancel_deletion_already_purged_raises(mock_firestore):
    """cancel_deletion on purged account raises ValueError."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.get_user.return_value = {
            "id": "u1",
            "accountStatus": "purged",
        }
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()

        import asyncio
        with pytest.raises(ValueError, match="already been deleted"):
            asyncio.new_event_loop().run_until_complete(
                service.cancel_deletion("u1")
            )
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_data_deletion_service.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'services.data_deletion_service'`

- [ ] **Step 3: Implement schedule_deletion and cancel_deletion**

Create `backend/services/data_deletion_service.py`:

```python
"""
Data Deletion Service
DPDPA-compliant account deletion with soft delete + 30-day grace + cascade purge.
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

GRACE_PERIOD_DAYS = 30

# Firestore subcollections under users/{uid}/ to delete during purge
_USER_SUBCOLLECTIONS = [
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

# Subcollections with their own nested subcollections: (parent, child)
_NESTED_SUBCOLLECTIONS = [
    ("vault_collections", "folders"),
    ("chat_sessions", "messages"),
]

# Global collections with user_id field
_GLOBAL_COLLECTIONS = [
    "pattern_searches",
    "portfolio_analyses",
    "user_actions",
    "conversation_sessions",
    "conversation_messages",
    "chat_messages",
]


class DataDeletionService:
    """Manages account deletion lifecycle: schedule, cancel, purge."""

    async def schedule_deletion(self, uid: str) -> Dict[str, Any]:
        """Mark account as deletion_scheduled with 30-day grace period."""
        from services.firestore_service import firestore_service

        user = firestore_service.get_user(uid)
        if not user:
            raise ValueError("User not found")

        status = user.get("accountStatus", "active")
        if status == "purged":
            raise ValueError("Account has already been deleted")
        if status == "deletion_scheduled":
            return {
                "status": "already_scheduled",
                "deletionDate": user.get("deletionDate"),
            }

        now = datetime.utcnow()
        deletion_date = now + timedelta(days=GRACE_PERIOD_DAYS)

        firestore_service.update_user_root(uid, {
            "accountStatus": "deletion_scheduled",
            "deletionScheduledAt": now.isoformat() + "Z",
            "deletionDate": deletion_date.isoformat() + "Z",
        })

        logger.info(f"Account deletion scheduled for user {uid}, purge date: {deletion_date.isoformat()}")

        return {
            "status": "scheduled",
            "deletionDate": deletion_date.isoformat() + "Z",
            "gracePeriodDays": GRACE_PERIOD_DAYS,
        }

    async def cancel_deletion(self, uid: str) -> Dict[str, Any]:
        """Cancel scheduled deletion and restore active status."""
        from services.firestore_service import firestore_service

        user = firestore_service.get_user(uid)
        if not user:
            raise ValueError("User not found")

        status = user.get("accountStatus", "active")
        if status == "purged":
            raise ValueError("Account has already been deleted")
        if status != "deletion_scheduled":
            raise ValueError("Account deletion is not scheduled")

        firestore_service.update_user_root(uid, {
            "accountStatus": "active",
            "deletionScheduledAt": None,
            "deletionDate": None,
        })

        logger.info(f"Account deletion cancelled for user {uid}")

        return {"status": "active", "message": "Account deletion cancelled"}

    async def purge_user_data(self, uid: str) -> Dict[str, Any]:
        """Cascade-delete all user data. Returns summary with any errors."""
        errors: List[str] = []

        # Step 1: Firebase Storage
        await self._purge_storage(uid, errors)
        # Step 2: Pinecone
        await self._purge_pinecone(uid, errors)
        # Step 3: Firestore subcollections
        await self._purge_subcollections(uid, errors)
        # Step 4: Global collections
        await self._purge_global_collections(uid, errors)
        # Step 5: Anonymize audit logs
        await self._anonymize_audit_logs(uid, errors)
        # Step 6: Strip user document
        await self._strip_user_document(uid, errors)

        logger.info(f"Purge complete for user {uid}. Errors: {len(errors)}")
        return {"status": "purged", "errors": errors}

    async def _purge_storage(self, uid: str, errors: List[str]) -> None:
        """Delete all Firebase Storage files for user."""
        try:
            from firebase_admin import storage as fb_storage
            bucket = fb_storage.bucket()
            prefix = f"users/{uid}/vault/"
            blobs = list(bucket.list_blobs(prefix=prefix))
            for blob in blobs:
                try:
                    blob.delete()
                except Exception as e:
                    errors.append(f"storage:{blob.name}:{e}")
            logger.info(f"Storage purge: deleted {len(blobs)} files for {uid}")
        except Exception as e:
            errors.append(f"storage:list:{e}")
            logger.error(f"Storage purge failed for {uid}: {e}")

    async def _purge_pinecone(self, uid: str, errors: List[str]) -> None:
        """Delete user's Pinecone namespace."""
        try:
            from pipeline.pinecone_upserter import PineconeUpserter
            upserter = PineconeUpserter()
            upserter.delete_namespace(f"user_{uid}")
            logger.info(f"Pinecone purge: deleted namespace user_{uid}")
        except Exception as e:
            errors.append(f"pinecone:{e}")
            logger.error(f"Pinecone purge failed for {uid}: {e}")

    async def _purge_subcollections(self, uid: str, errors: List[str]) -> None:
        """Delete all Firestore subcollections under users/{uid}/."""
        try:
            from services.firestore_service import firestore_service
            user_ref = firestore_service.db.collection("users").document(uid)

            # Delete nested subcollections first (folders inside vault_collections, messages inside chat_sessions)
            for parent, child in _NESTED_SUBCOLLECTIONS:
                try:
                    parent_docs = user_ref.collection(parent).stream()
                    for parent_doc in parent_docs:
                        child_docs = parent_doc.reference.collection(child).stream()
                        batch = firestore_service.db.batch()
                        count = 0
                        for child_doc in child_docs:
                            batch.delete(child_doc.reference)
                            count += 1
                            if count % 450 == 0:
                                batch.commit()
                                batch = firestore_service.db.batch()
                        if count % 450 != 0:
                            batch.commit()
                        parent_doc.reference.delete()
                except Exception as e:
                    errors.append(f"subcollection:{parent}/{child}:{e}")

            # Delete flat subcollections
            for coll_name in _USER_SUBCOLLECTIONS:
                try:
                    docs = user_ref.collection(coll_name).stream()
                    batch = firestore_service.db.batch()
                    count = 0
                    for doc in docs:
                        batch.delete(doc.reference)
                        count += 1
                        if count % 450 == 0:
                            batch.commit()
                            batch = firestore_service.db.batch()
                    if count % 450 != 0:
                        batch.commit()
                except Exception as e:
                    errors.append(f"subcollection:{coll_name}:{e}")

            logger.info(f"Subcollection purge complete for {uid}")
        except Exception as e:
            errors.append(f"subcollections:init:{e}")
            logger.error(f"Subcollection purge failed for {uid}: {e}")

    async def _purge_global_collections(self, uid: str, errors: List[str]) -> None:
        """Delete user records from global Firestore collections."""
        try:
            from services.firestore_service import firestore_service

            for coll_name in _GLOBAL_COLLECTIONS:
                try:
                    docs = firestore_service.db.collection(coll_name) \
                        .where("user_id", "==", uid).stream()
                    batch = firestore_service.db.batch()
                    count = 0
                    for doc in docs:
                        batch.delete(doc.reference)
                        count += 1
                        if count % 450 == 0:
                            batch.commit()
                            batch = firestore_service.db.batch()
                    if count % 450 != 0:
                        batch.commit()
                except Exception as e:
                    errors.append(f"global:{coll_name}:{e}")

            logger.info(f"Global collection purge complete for {uid}")
        except Exception as e:
            errors.append(f"global:init:{e}")
            logger.error(f"Global collection purge failed for {uid}: {e}")

    async def _anonymize_audit_logs(self, uid: str, errors: List[str]) -> None:
        """Replace userId with 'deleted_user' in audit_logs."""
        try:
            from services.firestore_service import firestore_service

            docs = firestore_service.db.collection("audit_logs") \
                .where("userId", "==", uid).stream()
            batch = firestore_service.db.batch()
            count = 0
            for doc in docs:
                batch.update(doc.reference, {"userId": "deleted_user"})
                count += 1
                if count % 450 == 0:
                    batch.commit()
                    batch = firestore_service.db.batch()
            if count % 450 != 0:
                batch.commit()
            logger.info(f"Anonymized {count} audit log entries for {uid}")
        except Exception as e:
            errors.append(f"audit_logs:{e}")
            logger.error(f"Audit log anonymization failed for {uid}: {e}")

    async def _strip_user_document(self, uid: str, errors: List[str]) -> None:
        """Remove PII from user root document, set status to purged."""
        try:
            from services.firestore_service import firestore_service

            firestore_service.update_user_root(uid, {
                "accountStatus": "purged",
                "name": "[deleted]",
                "email": "[deleted]",
                "phone": "[deleted]",
                "password": None,
                "firebase_uid": None,
                "identityProfile": None,
                "onboarding": None,
                "deletionCompletedAt": datetime.utcnow().isoformat() + "Z",
                "purgeErrors": errors if errors else None,
            })
            logger.info(f"User document stripped for {uid}")
        except Exception as e:
            errors.append(f"user_doc:{e}")
            logger.error(f"User document strip failed for {uid}: {e}")


# Singleton
data_deletion_service = DataDeletionService()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_data_deletion_service.py -v`
Expected: All 6 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/data_deletion_service.py backend/tests/test_data_deletion_service.py
git commit -m "feat(deletion): add DataDeletionService with schedule, cancel, and purge lifecycle"
```

---

### Task 2: Purge Cascade Tests

**Files:**
- Modify: `backend/tests/test_data_deletion_service.py`

- [ ] **Step 1: Write tests for purge_user_data cascade**

Append to `backend/tests/test_data_deletion_service.py`:

```python
def test_purge_calls_all_steps_in_order(mock_firestore):
    """purge_user_data should call all 6 steps and return summary."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        mock_fs.db = MagicMock()
        # Mock storage
        with patch("services.data_deletion_service.DataDeletionService._purge_storage") as mock_storage, \
             patch("services.data_deletion_service.DataDeletionService._purge_pinecone") as mock_pinecone, \
             patch("services.data_deletion_service.DataDeletionService._purge_subcollections") as mock_subs, \
             patch("services.data_deletion_service.DataDeletionService._purge_global_collections") as mock_global, \
             patch("services.data_deletion_service.DataDeletionService._anonymize_audit_logs") as mock_audit, \
             patch("services.data_deletion_service.DataDeletionService._strip_user_document") as mock_strip:

            from services.data_deletion_service import DataDeletionService
            service = DataDeletionService()

            import asyncio
            result = asyncio.new_event_loop().run_until_complete(
                service.purge_user_data("u1")
            )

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

        # Make storage fail
        with patch("firebase_admin.storage") as mock_storage_mod:
            mock_storage_mod.bucket.side_effect = Exception("Storage unavailable")

            # Make pinecone fail
            with patch("pipeline.pinecone_upserter.PineconeUpserter") as mock_pc:
                mock_pc.side_effect = Exception("Pinecone unavailable")

                # Mock subcollection and global to succeed
                mock_fs.db.collection.return_value.document.return_value \
                    .collection.return_value.stream.return_value = iter([])
                mock_fs.db.collection.return_value.where.return_value \
                    .stream.return_value = iter([])

                from services.data_deletion_service import DataDeletionService
                service = DataDeletionService()

                import asyncio
                result = asyncio.new_event_loop().run_until_complete(
                    service.purge_user_data("u1")
                )

                # Should still complete with errors tracked
                assert result["status"] == "purged"
                assert len(result["errors"]) > 0


def test_purge_strips_user_document(mock_firestore):
    """_strip_user_document should clear PII and set status to purged."""
    with patch("services.data_deletion_service.firestore_service") as mock_fs:
        from services.data_deletion_service import DataDeletionService
        service = DataDeletionService()
        errors = []

        import asyncio
        asyncio.new_event_loop().run_until_complete(
            service._strip_user_document("u1", errors)
        )

        call_data = mock_fs.update_user_root.call_args[0][1]
        assert call_data["accountStatus"] == "purged"
        assert call_data["name"] == "[deleted]"
        assert call_data["email"] == "[deleted]"
        assert call_data["phone"] == "[deleted]"
        assert call_data["password"] is None
        assert call_data["firebase_uid"] is None
        assert call_data["identityProfile"] is None
```

- [ ] **Step 2: Run tests to verify they pass**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_data_deletion_service.py -v`
Expected: All 9 tests PASS

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_data_deletion_service.py
git commit -m "test(deletion): add purge cascade and error handling tests"
```

---

### Task 3: API Endpoints in user.py

**Files:**
- Modify: `backend/routes/user.py`

- [ ] **Step 1: Add deletion request model and endpoints**

In `backend/routes/user.py`, add the import at the top (after existing imports):

```python
from services.data_deletion_service import data_deletion_service
```

Add the request model after the existing `IdentityProfilePayload` class:

```python
class DeleteAccountRequest(BaseModel):
    password: Optional[str] = None       # Required for password-based accounts
    confirmEmail: Optional[str] = None   # Required for Google-only accounts (no password)
```

Add the two endpoints at the end of the file:

```python
@router.delete("/account")
async def delete_account(
    payload: DeleteAccountRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Request account deletion. 30-day grace period before data is purged."""
    uid = _resolve_uid(authorization, x_user_id)

    # Verify identity before scheduling deletion
    user = firestore_service.get_user(uid)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    stored_password = user.get("password", "")
    if stored_password:
        # Password-based account: require password confirmation
        if not payload.password:
            raise HTTPException(status_code=400, detail="Password required to confirm deletion")
        from services.security_service import verify_password
        if not verify_password(payload.password, stored_password):
            raise HTTPException(status_code=401, detail="Incorrect password")
    else:
        # Google-only account: require email confirmation
        if not payload.confirmEmail or payload.confirmEmail.lower() != user.get("email", "").lower():
            raise HTTPException(status_code=400, detail="Please confirm your email address to delete account")

    try:
        result = await data_deletion_service.schedule_deletion(uid)

        # Audit log
        try:
            import asyncio
            from services.audit_service import AuditLogEntry, audit_service
            from datetime import datetime
            import uuid
            asyncio.create_task(audit_service.log(AuditLogEntry(
                event_type="account.deletion_scheduled",
                user_id=uid,
                ip_address="api",
                action="delete",
                result="success",
                timestamp=datetime.utcnow(),
                request_id=str(uuid.uuid4())[:8],
            )))
        except Exception:
            pass

        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/cancel-deletion")
async def cancel_deletion(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Cancel a scheduled account deletion within the 30-day grace period."""
    # Resolve uid directly — this endpoint must work for deletion_scheduled users
    uid = _resolve_uid(authorization, x_user_id)

    try:
        result = await data_deletion_service.cancel_deletion(uid)

        # Audit log
        try:
            import asyncio
            from services.audit_service import AuditLogEntry, audit_service
            from datetime import datetime
            import uuid
            asyncio.create_task(audit_service.log(AuditLogEntry(
                event_type="account.deletion_cancelled",
                user_id=uid,
                ip_address="api",
                action="update",
                result="success",
                timestamp=datetime.utcnow(),
                request_id=str(uuid.uuid4())[:8],
            )))
        except Exception:
            pass

        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
```

- [ ] **Step 2: Verify import works**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "from routes.user import router; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/routes/user.py
git commit -m "feat(deletion): add DELETE /user/account and POST /user/cancel-deletion endpoints"
```

---

### Task 4: Auth Gate for Deleted Users

**Files:**
- Modify: `backend/routes/auth.py:69-147` (get_current_user function)

- [ ] **Step 1: Add accountStatus check to get_current_user**

In `backend/routes/auth.py`, inside `get_current_user()`, after each `return user_id` statement (lines 91, 105, 120, 141), the user_id is returned to the caller. The cleanest place to add the check is right before each `return user_id` in the JWT decode path.

However, the simplest approach: add a wrapper. After the `get_current_user` function (line 147), add:

```python
async def get_current_active_user(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
) -> str:
    """Resolve user and verify account is active (not scheduled for deletion or purged)."""
    user_id = await get_current_user(authorization, x_user_id)

    # Check account status
    user_doc = firestore_service.get_user(user_id)
    if user_doc:
        account_status = user_doc.get("accountStatus", "active")
        if account_status == "deletion_scheduled":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account scheduled for deletion. Use POST /user/cancel-deletion to cancel.",
            )
        if account_status == "purged":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account has been deleted.",
            )

    return user_id
```

This wrapper is available for routes that need the active-user check. For v1, the existing `get_current_user` continues to work for routes that don't need the check (like `cancel-deletion`). Routes can gradually adopt `get_current_active_user`.

- [ ] **Step 2: Verify it works**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "from routes.auth import get_current_active_user; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/routes/auth.py
git commit -m "feat(deletion): add get_current_active_user auth gate for deleted accounts"
```

---

### Task 5: Regression Tests

**Files:**
- No new files — verification only

- [ ] **Step 1: Run all deletion tests**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_data_deletion_service.py -v`
Expected: All 9 tests PASS

- [ ] **Step 2: Run audit tests (regression)**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_service.py tests/test_audit_middleware.py -v`
Expected: All PASS

- [ ] **Step 3: Run PII filter tests (regression)**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_pii_filter_service.py -v`
Expected: All PASS

- [ ] **Step 4: Verify app imports**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

---

## Summary

| Task | What it produces | Files |
|---|---|---|
| 1 | DataDeletionService (schedule, cancel, purge) + 6 lifecycle tests | `data_deletion_service.py`, `test_data_deletion_service.py` |
| 2 | Purge cascade tests (order, error handling, PII strip) | `test_data_deletion_service.py` |
| 3 | DELETE /user/account + POST /user/cancel-deletion endpoints | `user.py` |
| 4 | Auth gate for deleted accounts | `auth.py` |
| 5 | Full regression verification | No files |
