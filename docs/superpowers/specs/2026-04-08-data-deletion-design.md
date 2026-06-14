# Account Deletion (DPDPA Compliance) — Design Spec

**Date:** 2026-04-08
**Status:** Approved
**Scope:** Sub-project C of Clarity Security Hardening

---

## Goal

Add DPDPA-compliant account deletion to Clarity. Users can request account deletion, which soft-deletes immediately (blocks access) and hard-purges all data after a 30-day grace period. Users can cancel within the window.

---

## Approach: Two-Phase Soft Delete + Purge

Phase 1 (immediate): Mark account as `deletion_scheduled`, block all access.
Phase 2 (after 30 days): Cascade-purge all user data from Firestore, Firebase Storage, and Pinecone.

---

## Account Lifecycle

```
active → deletion_scheduled → purged
               ↓
          active (if cancelled within 30 days)
```

### User Document Fields

Three fields added to the `users/{uid}` root document:

```python
{
    "accountStatus": "active" | "deletion_scheduled" | "purged",  # default: "active"
    "deletionScheduledAt": datetime | None,   # when user requested deletion
    "deletionDate": datetime | None,          # scheduledAt + 30 days — when purge runs
}
```

### State Behavior

| State | Login | API Access | Data | Cancel Allowed |
|---|---|---|---|---|
| `active` | Allowed | Full access | Intact | N/A |
| `deletion_scheduled` | Blocked (403) | Blocked (403) | Preserved but inaccessible | Yes |
| `purged` | Blocked (403) | Blocked (403) | Deleted | No |

---

## API Endpoints

### DELETE /user/account

**Auth:** Required (Bearer token).

**Behavior:**
1. Verify user identity (require password confirmation in request body)
2. Set `accountStatus: "deletion_scheduled"`
3. Set `deletionScheduledAt: datetime.utcnow()`
4. Set `deletionDate: datetime.utcnow() + timedelta(days=30)`
5. Emit audit log: `event_type="account.deletion_scheduled"`
6. Return `{"status": "scheduled", "deletionDate": "2026-05-08T..."}`

**Request body:**
```json
{
    "password": "user_current_password"
}
```

Password confirmation prevents accidental deletion and unauthorized requests with stolen tokens. For Google-only accounts (no password), require `confirmEmail` field matching the account email instead.

### POST /user/cancel-deletion

**Auth:** Required (Bearer token — special case: allowed even when `deletion_scheduled`).

**Behavior:**
1. Verify `accountStatus == "deletion_scheduled"`
2. Verify `deletionDate` hasn't passed
3. Reset `accountStatus: "active"`, clear `deletionScheduledAt` and `deletionDate`
4. Emit audit log: `event_type="account.deletion_cancelled"`
5. Return `{"status": "active", "message": "Account deletion cancelled"}`

---

## Auth Gate

In `backend/routes/auth.py`, `get_current_user()` — after resolving `user_id` from the JWT, check `accountStatus`:

```python
# Check account status
user_doc = firestore_service.get_user(user_id)
if user_doc and user_doc.get("accountStatus") == "deletion_scheduled":
    raise HTTPException(status_code=403, detail="Account scheduled for deletion. Cancel or wait for purge.")
if user_doc and user_doc.get("accountStatus") == "purged":
    raise HTTPException(status_code=403, detail="Account has been deleted.")
```

**Performance note:** This adds a Firestore read to every authenticated request. For v1 this is acceptable — most users will be `active` and the check is fast. A Redis cache of account status (TTL 5 min) can be added later if this becomes a bottleneck.

**Exception:** The `cancel-deletion` endpoint must bypass this check. It resolves the user_id from the JWT directly (same `jose_jwt.decode` logic) without calling `get_current_user`, then verifies the account is in `deletion_scheduled` state before proceeding.

---

## Purge Cascade

`DataDeletionService.purge_user_data(uid)` deletes in this order:

### Step 1: Firebase Storage (files first — largest data)
- List and delete all blobs under `users/{uid}/vault/*`
- Use `bucket.list_blobs(prefix=f"users/{uid}/vault/")` then `blob.delete()`

### Step 2: Pinecone vectors
- `PineconeUpserter.delete_namespace(f"user_{uid}")`
- Already exists in `backend/pipeline/pinecone_upserter.py`

### Step 3: Firestore subcollections (user-scoped)

Delete all documents in each subcollection under `users/{uid}/`:

| Subcollection | Has Nested Subcollections |
|---|---|
| `vault_documents/*` | No |
| `vault_collections/*/folders/*` then `vault_collections/*` | Yes — delete folders first |
| `vault_meta/*` | No |
| `vault_cache/*` | No |
| `chat_sessions/*/messages/*` then `chat_sessions/*` | Yes — delete messages first |
| `profile/*` | No |
| `settings/*` | No |
| `memory/*` | No |
| `learning_progress/*` | No |
| `gamification/*` | No |
| `gamification_events/*` | No |
| `notifications/*` | No |
| `data_edge_items/*` | No |

Uses Firestore batch deletes (max 500 per batch) for efficiency.

### Step 4: Global collections (records with user_id field)

Query and delete documents where `user_id == uid`:

- `pattern_searches`
- `portfolio_analyses`
- `user_actions`
- `conversation_sessions`
- `conversation_messages`
- `chat_messages`

### Step 5: Audit logs — anonymize, don't delete

Replace `userId` with `"deleted_user"` in `audit_logs` where `userId == uid`. Retain entries for RBI 7-year compliance requirement.

### Step 6: User root document — strip PII, mark purged

```python
firestore_service.db.collection("users").document(uid).update({
    "accountStatus": "purged",
    "name": "[deleted]",
    "email": "[deleted]",
    "phone": "[deleted]",
    "password": None,
    "firebase_uid": None,
    "deletionCompletedAt": datetime.utcnow(),
})
```

Keep the document shell for referential integrity (other collections may reference this uid).

### Error Handling

Each step is wrapped in try/except. If a step fails:
- Log the error with step name and uid
- Continue to the next step (best-effort deletion)
- Track failed steps in a `purgeErrors` list
- Write `purgeErrors` to the user document for manual follow-up

---

## DataDeletionService

**File:** `backend/services/data_deletion_service.py`

```python
class DataDeletionService:
    async def schedule_deletion(self, uid: str) -> dict:
        """Set accountStatus to deletion_scheduled, set deletionDate."""

    async def cancel_deletion(self, uid: str) -> dict:
        """Reset accountStatus to active if within grace period."""

    async def purge_user_data(self, uid: str) -> dict:
        """Cascade-delete all user data. Returns summary with any errors."""

    async def _purge_storage(self, uid: str) -> None:
        """Delete all Firebase Storage files for user."""

    async def _purge_pinecone(self, uid: str) -> None:
        """Delete user's Pinecone namespace."""

    async def _purge_subcollections(self, uid: str) -> None:
        """Delete all Firestore subcollections under users/{uid}."""

    async def _purge_global_collections(self, uid: str) -> None:
        """Delete user records from global Firestore collections."""

    async def _anonymize_audit_logs(self, uid: str) -> None:
        """Replace userId with 'deleted_user' in audit_logs."""

    async def _strip_user_document(self, uid: str, errors: list) -> None:
        """Remove PII from user root document, set status to purged."""
```

**Singleton:** `data_deletion_service = DataDeletionService()`

---

## Files Changed

### New Files (2)

| File | Purpose |
|---|---|
| `backend/services/data_deletion_service.py` | `DataDeletionService` — schedule, cancel, purge lifecycle |
| `backend/tests/test_data_deletion_service.py` | Unit tests for lifecycle, cascade, auth gate, edge cases |

### Modified Files (2)

| File | Change |
|---|---|
| `backend/routes/user.py` | Add `DELETE /user/account` and `POST /user/cancel-deletion` endpoints |
| `backend/routes/auth.py` | Add `accountStatus` check in `get_current_user()` after user_id resolution |

---

## Design Decisions

1. **Soft delete + 30-day grace** — DPDPA allows reasonable processing time. 30 days matches industry standard (Google, Meta). Prevents irreversible accidents.

2. **Password confirmation for deletion** — Stolen tokens can't delete accounts. Google-only users confirm via email match instead.

3. **Cancel-deletion bypasses auth gate** — The auth gate blocks `deletion_scheduled` users, but they need to be able to cancel. This endpoint does its own auth.

4. **Best-effort purge** — Each step is independent. A Storage failure shouldn't prevent Firestore cleanup. Errors tracked in `purgeErrors` for manual follow-up.

5. **Anonymize audit logs, don't delete** — RBI requires 7-year financial access logs. Replace userId with `"deleted_user"` to comply with both DPDPA (erasure) and RBI (retention).

6. **Keep user document shell** — Other collections may reference the uid. The shell has `accountStatus: "purged"` and no PII.

7. **Purge as background task for v1** — No cron job needed yet. Purge can be triggered manually or via a simple background task. Auto-purge cron can be added later.

---

## Out of Scope (v1)

- Automated cron job to purge expired accounts
- Data export endpoint (`GET /user/export`)
- Retention policies for chat/document data
- Community content cleanup (discussions/replies left as orphaned)
- Email notification before/after deletion
- Admin panel for managing deletions

---

## Testing Strategy

- Unit tests for `schedule_deletion()`: sets correct fields, returns expected response
- Unit tests for `cancel_deletion()`: resets to active, rejects if past grace period, rejects if already purged
- Unit tests for `purge_user_data()`: each step called in order, errors tracked, user document stripped
- Auth gate test: `deletion_scheduled` user gets 403 on normal endpoints
- Auth gate test: `deletion_scheduled` user can still call cancel-deletion
- Password confirmation test: wrong password rejected, Google user uses email confirmation
- Edge case: double-deletion request (already scheduled → return current status)
- Edge case: cancel after purge (rejected with 410 Gone)
- Edge case: purge with no data (empty user → completes without error)
