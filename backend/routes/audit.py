"""
Admin audit-log query endpoint.

Read-side of the audit-logging system. Events are written to the
`audit_logs` Firestore collection by middleware/audit_middleware.py and
services/audit_service.py. This route exposes them for compliance
queries, abuse investigations, and data-subject-access requests.

Access control: allowlist of Firebase user IDs in Settings.admin_user_ids
(comma-separated env var ADMIN_USER_IDS). Empty allowlist = no admins.
Returns 403 for any non-admin authenticated user.
"""

from datetime import datetime, timezone
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel

from config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/audit", tags=["audit"])


def _admin_ids() -> set[str]:
    raw = settings.admin_user_ids or ""
    return {uid.strip() for uid in raw.split(",") if uid.strip()}


async def require_admin(authorization: Optional[str] = Header(None)) -> str:
    """Resolve the Bearer token and 403 unless the user is on the admin allowlist.

    The routes.auth import is deferred so this module can be imported
    without triggering the full routes package (chat/agent/firebase).
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authentication.")
    from routes.auth import get_current_user as _verify_firebase_token
    uid = await _verify_firebase_token(authorization)
    admins = _admin_ids()
    if not admins or uid not in admins:
        raise HTTPException(status_code=403, detail="Admin access required.")
    return uid


class AuditLogRecord(BaseModel):
    event_type: Optional[str] = None
    user_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    action: Optional[str] = None
    result: Optional[str] = None
    metadata: Optional[dict] = None
    timestamp: Optional[datetime] = None
    request_id: Optional[str] = None


class AuditLogQueryResponse(BaseModel):
    logs: List[AuditLogRecord]
    count: int
    truncated: bool


def _parse_iso(value: Optional[str], param: str) -> Optional[datetime]:
    if value is None:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid ISO-8601 timestamp for '{param}': {value}",
        ) from exc


@router.get("/logs", response_model=AuditLogQueryResponse)
async def query_audit_logs(
    user_id: Optional[str] = Query(None, description="Filter by Firebase user ID"),
    event_type: Optional[str] = Query(None, description="Exact eventType match"),
    start: Optional[str] = Query(None, description="ISO-8601 inclusive lower bound on timestamp"),
    end: Optional[str] = Query(None, description="ISO-8601 exclusive upper bound on timestamp"),
    limit: int = Query(100, ge=1, le=1000, description="Max rows to return"),
    _admin_uid: str = Depends(require_admin),
) -> AuditLogQueryResponse:
    """Query the `audit_logs` Firestore collection with admin-only auth.

    Requires composite indexes (see firestore.indexes.json):
      - (userId ASC, timestamp DESC)
      - (eventType ASC, timestamp DESC)
    Filtering by both user_id and event_type in the same query requires a
    third index, which we skip; in that case we filter in-memory after the
    Firestore query to keep the index budget small.
    """
    start_dt = _parse_iso(start, "start")
    end_dt = _parse_iso(end, "end")

    # Lazy import so tests can patch firestore_service
    from services.firestore_service import firestore_service

    q = firestore_service.db.collection("audit_logs")

    if user_id:
        q = q.where("userId", "==", user_id)
    if event_type and not user_id:
        # Only apply as a Firestore filter when it can use the eventType index.
        q = q.where("eventType", "==", event_type)
    if start_dt:
        q = q.where("timestamp", ">=", start_dt)
    if end_dt:
        q = q.where("timestamp", "<", end_dt)

    q = q.order_by("timestamp", direction="DESCENDING").limit(limit + 1)

    try:
        docs = list(q.stream())
    except Exception as exc:
        logger.error("audit_logs query failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Audit log query failed.") from exc

    rows: list[AuditLogRecord] = []
    for doc in docs:
        data = doc.to_dict() or {}
        # Skip event_type mismatches that weren't Firestore-filtered.
        if event_type and user_id and data.get("eventType") != event_type:
            continue
        rows.append(
            AuditLogRecord(
                event_type=data.get("eventType"),
                user_id=data.get("userId"),
                ip_address=data.get("ipAddress"),
                user_agent=data.get("userAgent"),
                resource_type=data.get("resourceType"),
                resource_id=data.get("resourceId"),
                action=data.get("action"),
                result=data.get("result"),
                metadata=data.get("metadata"),
                timestamp=data.get("timestamp"),
                request_id=data.get("requestId"),
            )
        )

    truncated = len(rows) > limit
    if truncated:
        rows = rows[:limit]

    return AuditLogQueryResponse(logs=rows, count=len(rows), truncated=truncated)
