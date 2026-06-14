"""
Audit Middleware & Decorator
- AuditMiddleware: logs every authenticated request automatically
- @audit_log: decorator for business-level events on specific routes
Coordination: decorator sets request.state.audit_logged so middleware skips.
"""

import asyncio
import logging
import uuid
from datetime import datetime
from functools import wraps
from typing import Optional

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from services.audit_service import AuditLogEntry, audit_service

logger = logging.getLogger(__name__)

_SKIP_PATHS = frozenset(("/health", "/ready"))
_SKIP_PREFIXES = ("/static/", "/vault/health")


def _peek_user_id(authorization: Optional[str]) -> Optional[str]:
    """Extract user_id from JWT 'sub' claim without verification."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split("Bearer ", 1)[1]
    try:
        from jose import jwt as jose_jwt
        claims = jose_jwt.get_unverified_claims(token)
        return claims.get("sub")
    except Exception:
        return None


_METHOD_ACTION = {
    "GET": "read",
    "HEAD": "read",
    "POST": "create",
    "PUT": "update",
    "PATCH": "update",
    "DELETE": "delete",
}


def audit_log(event_type: str, resource_type: Optional[str] = None):
    """Decorator that emits a business-level audit entry for a route handler.

    Works with any FastAPI handler signature — does NOT require a Request parameter.
    Finds the Request via args/kwargs inspection (works when handler has `request: Request`)
    or gracefully degrades with defaults when Request is not available (e.g., handlers
    that only have a Pydantic body param like `request: LoginRequest`).
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Try to find a Starlette Request in the handler's parameters
            request: Optional[Request] = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            if request is None:
                for val in kwargs.values():
                    if isinstance(val, Request):
                        request = val
                        break

            if request is not None:
                request.state.audit_logged = True

            ip = request.client.host if request and request.client else "unknown"
            user_agent = request.headers.get("user-agent") if request else None
            request_id = (
                request.headers.get("x-request-id", str(uuid.uuid4())[:8])
                if request
                else str(uuid.uuid4())[:8]
            )
            user_id = _peek_user_id(
                request.headers.get("authorization") if request else None
            )

            resource_id = None
            if request is not None:
                for key in ("doc_id", "document_id", "session_id"):
                    if key in request.path_params:
                        resource_id = request.path_params[key]
                        break

            try:
                result = await func(*args, **kwargs)

                if resource_id is None and isinstance(result, dict):
                    resource_id = result.get("docId") or result.get("id") or result.get("document_id")

                entry = AuditLogEntry(
                    event_type=event_type,
                    user_id=user_id,
                    ip_address=ip,
                    user_agent=user_agent,
                    resource_type=resource_type,
                    resource_id=str(resource_id) if resource_id else None,
                    action=_METHOD_ACTION.get(request.method, "read") if request else "create",
                    result="success",
                    timestamp=datetime.utcnow(),
                    request_id=request_id,
                )
                await audit_service.log(entry)
                return result

            except Exception as exc:
                entry = AuditLogEntry(
                    event_type=event_type,
                    user_id=user_id,
                    ip_address=ip,
                    user_agent=user_agent,
                    resource_type=resource_type,
                    resource_id=str(resource_id) if resource_id else None,
                    action=_METHOD_ACTION.get(request.method, "read") if request else "create",
                    result="failure",
                    metadata={"error_type": type(exc).__name__},
                    timestamp=datetime.utcnow(),
                    request_id=request_id,
                )
                await audit_service.log(entry)
                raise

        return wrapper
    return decorator


class AuditMiddleware(BaseHTTPMiddleware):
    """Logs every authenticated request. Skips if @audit_log already handled it."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        if path in _SKIP_PATHS or any(path.startswith(p) for p in _SKIP_PREFIXES):
            return await call_next(request)

        request.state.audit_logged = False

        request_id = request.headers.get("x-request-id", str(uuid.uuid4())[:8])
        response = await call_next(request)

        if getattr(request.state, "audit_logged", False):
            return response

        authorization = request.headers.get("authorization")
        if not authorization:
            return response

        user_id = _peek_user_id(authorization)
        ip = request.client.host if request.client else "unknown"

        entry = AuditLogEntry(
            event_type=f"api.{request.method.lower()}",
            user_id=user_id,
            ip_address=ip,
            user_agent=request.headers.get("user-agent"),
            resource_type=None,
            resource_id=None,
            action=_METHOD_ACTION.get(request.method, "read"),
            result="success" if response.status_code < 400 else "failure",
            metadata={"path": path, "status_code": response.status_code},
            timestamp=datetime.utcnow(),
            request_id=request_id,
        )
        asyncio.create_task(audit_service.log(entry))

        return response
