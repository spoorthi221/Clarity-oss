"""
Audit Logging Service
Compliance-ready audit logging with async Firestore writes.
Logs are fire-and-forget — a write failure never blocks a user request.
"""

import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pydantic Model
# ---------------------------------------------------------------------------

class AuditLogEntry(BaseModel):
    """Validated audit log entry. Serializes to camelCase for Firestore."""

    event_type: str = Field(..., alias="eventType")
    user_id: Optional[str] = Field(None, alias="userId")
    ip_address: str = Field(..., alias="ipAddress")
    user_agent: Optional[str] = Field(None, alias="userAgent")
    resource_type: Optional[str] = Field(None, alias="resourceType")
    resource_id: Optional[str] = Field(None, alias="resourceId")
    action: Literal["create", "read", "update", "delete"]
    result: Literal["success", "failure"]
    metadata: Optional[Dict[str, Any]] = None
    timestamp: datetime
    request_id: str = Field(..., alias="requestId")

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

# Lazy sentinel — replaced at runtime or patched in tests
firestore_service = None


class AuditService:
    """Writes audit log entries to Firestore. All writes are fire-and-forget."""

    async def log(self, entry: AuditLogEntry) -> None:
        """Validate and write an audit entry to Firestore. Never raises."""
        try:
            import services.audit_service as _self_module
            if _self_module.firestore_service is None:
                from services.firestore_service import firestore_service as _fs
                _self_module.firestore_service = _fs
            data = entry.model_dump(by_alias=True)
            _self_module.firestore_service.db.collection("audit_logs").add(data)
        except Exception as exc:
            logger.error(f"Audit log write failed: {exc}", exc_info=True)

    async def log_auth_event(
        self,
        event_type: str,
        user_id: Optional[str],
        ip: str,
        result: str,
        request_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        entry = AuditLogEntry(
            event_type=event_type,
            user_id=user_id,
            ip_address=ip,
            action="create" if event_type == "auth.register" else "read",
            result=result,
            resource_type="user",
            resource_id=user_id,
            metadata=metadata,
            timestamp=datetime.utcnow(),
            request_id=request_id,
        )
        await self.log(entry)

    async def log_document_event(
        self,
        event_type: str,
        user_id: str,
        doc_id: str,
        ip: str,
        result: str,
        request_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        action_map = {
            "vault.document_uploaded": "create",
            "vault.document_viewed": "read",
            "vault.document_deleted": "delete",
            "vault.document_downloaded": "read",
        }
        entry = AuditLogEntry(
            event_type=event_type,
            user_id=user_id,
            ip_address=ip,
            action=action_map.get(event_type, "read"),
            result=result,
            resource_type="document",
            resource_id=doc_id,
            metadata=metadata,
            timestamp=datetime.utcnow(),
            request_id=request_id,
        )
        await self.log(entry)

    async def log_chat_event(
        self,
        event_type: str,
        user_id: str,
        session_id: Optional[str],
        ip: str,
        request_id: str,
    ) -> None:
        entry = AuditLogEntry(
            event_type=event_type,
            user_id=user_id,
            ip_address=ip,
            action="create",
            result="success",
            resource_type="chat_session",
            resource_id=session_id,
            timestamp=datetime.utcnow(),
            request_id=request_id,
        )
        await self.log(entry)


# Singleton
audit_service = AuditService()
