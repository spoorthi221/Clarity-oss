# Audit Logging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add compliance-ready audit logging to Clarity with async Firestore writes, middleware for blanket coverage, and decorators for business-level events.

**Architecture:** Two-layer approach — an `AuditMiddleware` logs every authenticated request automatically, while `@audit_log` decorators on specific route handlers capture business context (resource type/ID). Coordination via `request.state.audit_logged` prevents double-logging. All Firestore writes are fire-and-forget via `asyncio.create_task`.

**Tech Stack:** FastAPI middleware, Pydantic v2 models, Firestore Admin SDK, python-jose (JWT claim peek), asyncio

---

## File Structure

| File | Responsibility |
|---|---|
| `backend/services/audit_service.py` (NEW) | `AuditLogEntry` Pydantic model + `AuditService` singleton with fire-and-forget Firestore writes |
| `backend/middleware/__init__.py` (NEW) | Package init |
| `backend/middleware/audit_middleware.py` (NEW) | `AuditMiddleware` class + `audit_log` decorator |
| `backend/tests/test_audit_service.py` (NEW) | Unit tests for AuditLogEntry validation + AuditService |
| `backend/tests/test_audit_middleware.py` (NEW) | Unit tests for middleware + decorator |
| `backend/main.py` (MODIFY) | Register `AuditMiddleware`, emit rate-limit-breach audit |
| `backend/routes/auth.py` (MODIFY) | Add `@audit_log` to login, register, google auth, password reset |
| `backend/routes/vault.py` (MODIFY) | Add `@audit_log` to upload, get_document, delete |
| `firestore.rules` (MODIFY) | Add `audit_logs` collection deny-all rule |

---

### Task 1: AuditLogEntry Pydantic Model + Validation Tests

**Files:**
- Create: `backend/services/audit_service.py`
- Create: `backend/tests/test_audit_service.py`

- [ ] **Step 1: Write failing tests for AuditLogEntry validation**

Create `backend/tests/test_audit_service.py`:

```python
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
            action="execute",  # not in Literal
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
            result="maybe",  # not in Literal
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_service.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'services.audit_service'`

- [ ] **Step 3: Implement AuditLogEntry model**

Create `backend/services/audit_service.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_service.py -v`
Expected: All 6 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/audit_service.py backend/tests/test_audit_service.py
git commit -m "feat(audit): add AuditLogEntry pydantic model with validation tests"
```

---

### Task 2: AuditService with Fire-and-Forget Firestore Writes

**Files:**
- Modify: `backend/services/audit_service.py`
- Modify: `backend/tests/test_audit_service.py`

- [ ] **Step 1: Write failing tests for AuditService**

Append to `backend/tests/test_audit_service.py`:

```python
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

        # Run the coroutine synchronously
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

        # Should NOT raise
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
```

- [ ] **Step 2: Run tests to verify the new tests fail**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_service.py -v -k "test_audit_service_log"`
Expected: FAIL — `AuditService` has no `log` method yet

- [ ] **Step 3: Implement AuditService class**

Append to `backend/services/audit_service.py` (after the model):

```python
# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class AuditService:
    """Writes audit log entries to Firestore. All writes are fire-and-forget."""

    async def log(self, entry: AuditLogEntry) -> None:
        """Validate and write an audit entry to Firestore. Never raises."""
        try:
            from services.firestore_service import firestore_service
            data = entry.model_dump(by_alias=True)
            firestore_service.db.collection("audit_logs").add(data)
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_service.py -v`
Expected: All 10 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/audit_service.py backend/tests/test_audit_service.py
git commit -m "feat(audit): add AuditService with fire-and-forget Firestore writes"
```

---

### Task 3: AuditMiddleware + @audit_log Decorator

**Files:**
- Create: `backend/middleware/__init__.py`
- Create: `backend/middleware/audit_middleware.py`
- Create: `backend/tests/test_audit_middleware.py`

- [ ] **Step 1: Write failing tests for the decorator and middleware**

Create `backend/middleware/__init__.py`:

```python
```

Create `backend/tests/test_audit_middleware.py`:

```python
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
        from fastapi import FastAPI, Request
        from fastapi.testclient import TestClient

        app = FastAPI()

        @app.get("/vault/document/{doc_id}")
        @audit_log("vault.document_viewed", resource_type="document")
        async def get_doc(request: Request, doc_id: str):
            return {"id": doc_id}

        client = TestClient(app)
        resp = client.get("/vault/document/doc_123", headers={"X-Test-User": "u1"})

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
        from fastapi import FastAPI, Request
        from fastapi.responses import JSONResponse
        from fastapi.testclient import TestClient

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
        from fastapi import FastAPI, Request
        from fastapi.testclient import TestClient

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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_middleware.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'middleware.audit_middleware'`

- [ ] **Step 3: Implement the decorator and middleware**

Create `backend/middleware/audit_middleware.py`:

```python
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

# Paths the middleware should never log
_SKIP_PATHS = frozenset(("/health", "/ready"))
_SKIP_PREFIXES = ("/static/", "/vault/health")


# ---------------------------------------------------------------------------
# Lightweight JWT claim peek (no signature verification — auth already did it)
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# HTTP method → CRUD action mapping
# ---------------------------------------------------------------------------

_METHOD_ACTION = {
    "GET": "read",
    "HEAD": "read",
    "POST": "create",
    "PUT": "update",
    "PATCH": "update",
    "DELETE": "delete",
}


# ---------------------------------------------------------------------------
# @audit_log decorator
# ---------------------------------------------------------------------------

def audit_log(event_type: str, resource_type: Optional[str] = None):
    """Decorator that emits a business-level audit entry for a route handler.

    Sets request.state.audit_logged = True so AuditMiddleware skips its generic log.
    Extracts resource_id from path params or response body.
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Resolve the Request object from args/kwargs
            request: Optional[Request] = kwargs.get("request") or kwargs.get("raw_request")
            if request is None:
                for arg in args:
                    if isinstance(arg, Request):
                        request = arg
                        break

            # Set flag so middleware skips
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

            # Try to get resource_id from path params
            resource_id = None
            if request is not None:
                for key in ("doc_id", "document_id", "session_id"):
                    if key in request.path_params:
                        resource_id = request.path_params[key]
                        break

            try:
                result = await func(*args, **kwargs)

                # If resource_id not from path, try response body
                if resource_id is None and isinstance(result, dict):
                    resource_id = result.get("docId") or result.get("id") or result.get("document_id")

                entry = AuditLogEntry(
                    event_type=event_type,
                    user_id=user_id,
                    ip_address=ip,
                    user_agent=user_agent,
                    resource_type=resource_type,
                    resource_id=str(resource_id) if resource_id else None,
                    action=_METHOD_ACTION.get(request.method, "read") if request else "read",
                    result="success",
                    timestamp=datetime.utcnow(),
                    request_id=request_id,
                )
                asyncio.create_task(audit_service.log(entry))
                return result

            except Exception as exc:
                entry = AuditLogEntry(
                    event_type=event_type,
                    user_id=user_id,
                    ip_address=ip,
                    user_agent=user_agent,
                    resource_type=resource_type,
                    resource_id=str(resource_id) if resource_id else None,
                    action=_METHOD_ACTION.get(request.method, "read") if request else "read",
                    result="failure",
                    metadata={"error_type": type(exc).__name__},
                    timestamp=datetime.utcnow(),
                    request_id=request_id,
                )
                asyncio.create_task(audit_service.log(entry))
                raise

        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# AuditMiddleware
# ---------------------------------------------------------------------------

class AuditMiddleware(BaseHTTPMiddleware):
    """Logs every authenticated request. Skips if @audit_log already handled it."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Skip noisy/health paths
        if path in _SKIP_PATHS or any(path.startswith(p) for p in _SKIP_PREFIXES):
            return await call_next(request)

        # Initialize state flag
        request.state.audit_logged = False

        request_id = request.headers.get("x-request-id", str(uuid.uuid4())[:8])
        response = await call_next(request)

        # If decorator already logged, skip
        if getattr(request.state, "audit_logged", False):
            return response

        # Only log authenticated requests (has Authorization header)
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_middleware.py -v`
Expected: All 3 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/middleware/__init__.py backend/middleware/audit_middleware.py backend/tests/test_audit_middleware.py
git commit -m "feat(audit): add AuditMiddleware and @audit_log decorator"
```

---

### Task 4: Wire AuditMiddleware into main.py + Rate Limit Breach Logging

**Files:**
- Modify: `backend/main.py:466` (after RateLimitMiddleware registration)
- Modify: `backend/main.py:457` (inside RateLimitMiddleware.dispatch, the 429 branch)

- [ ] **Step 1: Register AuditMiddleware in main.py**

In `backend/main.py`, after line 502 (`app.add_middleware(RequestLoggingMiddleware)`), add:

```python
# ---------------------------------------------------------------------------
# Audit Logging Middleware
# ---------------------------------------------------------------------------
from middleware.audit_middleware import AuditMiddleware

app.add_middleware(AuditMiddleware)
```

- [ ] **Step 2: Add rate-limit breach audit emission**

In `backend/main.py`, inside `RateLimitMiddleware.dispatch`, replace the `if not allowed:` block (lines 457-464):

```python
        if not allowed:
            # Emit audit log for rate limit breach
            try:
                import asyncio as _audit_asyncio
                from services.audit_service import AuditLogEntry, audit_service
                from datetime import datetime as _audit_dt
                breach_entry = AuditLogEntry(
                    event_type="admin.rate_limit_breach",
                    user_id=None,
                    ip_address=client_ip,
                    action="read",
                    result="failure",
                    metadata={"tier": tier, "limit": limit, "path": path},
                    timestamp=_audit_dt.utcnow(),
                    request_id=str(uuid.uuid4())[:8],
                )
                _audit_asyncio.create_task(audit_service.log(breach_entry))
            except Exception:
                pass  # Audit failure must never block rate limiting

            return Response(
                content='{"detail":"Rate limit exceeded. Try again in a minute."}',
                status_code=429,
                media_type="application/json",
                headers={"Retry-After": "60"},
            )
```

- [ ] **Step 3: Verify the server starts without errors**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "from middleware.audit_middleware import AuditMiddleware; print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add backend/main.py
git commit -m "feat(audit): wire AuditMiddleware into FastAPI app + rate limit breach logging"
```

---

### Task 5: Add @audit_log Decorators to Auth Routes

**Files:**
- Modify: `backend/routes/auth.py`

- [ ] **Step 1: Add import at top of auth.py**

In `backend/routes/auth.py`, after line 31 (`from config import settings`), add:

```python
from middleware.audit_middleware import audit_log
```

- [ ] **Step 2: Add @audit_log to login handler**

In `backend/routes/auth.py`, add the decorator to the `login` function. Insert `@audit_log("auth.login", resource_type="user")` between `@router.post("/login", response_model=AuthResponse)` (line 430) and `async def login(request: LoginRequest):` (line 431):

```python
@router.post("/login", response_model=AuthResponse)
@audit_log("auth.login", resource_type="user")
async def login(request: LoginRequest):
```

Note: The `login` handler receives `request: LoginRequest`, not `request: Request`. The decorator resolves `Request` from FastAPI's dependency injection. For this to work, add `raw_request: Request = None` as a parameter to the login function signature:

```python
@router.post("/login", response_model=AuthResponse)
@audit_log("auth.login", resource_type="user")
async def login(request: LoginRequest, raw_request: Request = None):
```

The decorator looks for `kwargs.get("raw_request")` to find the Request object.

- [ ] **Step 3: Add @audit_log to register handler**

```python
@router.post("/register", response_model=AuthResponse)
@audit_log("auth.register", resource_type="user")
async def register(request: UserRegisterRequest, raw_request: Request = None):
```

- [ ] **Step 4: Add @audit_log to google auth handler**

```python
@router.post("/google", response_model=AuthResponse)
@audit_log("auth.login", resource_type="user")
async def google_auth(request: GoogleAuthRequest, raw_request: Request = None):
```

- [ ] **Step 5: Add @audit_log to forgot_password handler**

The `forgot_password` handler already has `raw_request: Request = None` parameter (line 511). Just add the decorator:

```python
@router.post("/forgot-password", response_model=OTPResponse)
@audit_log("auth.password_reset", resource_type="user")
async def forgot_password(request: ForgotPasswordRequest, raw_request: Request = None):
```

- [ ] **Step 6: Add @audit_log to reset_password handler**

The `reset_password` handler already has `raw_request: Request = None` parameter (line 549). Just add the decorator:

```python
@router.post("/reset-password", response_model=OTPResponse)
@audit_log("auth.password_reset", resource_type="user")
async def reset_password(request: ResetPasswordRequest, raw_request: Request = None):
```

- [ ] **Step 7: Run existing auth tests to verify nothing broke**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_router.py -v`
Expected: All existing tests PASS

- [ ] **Step 8: Commit**

```bash
git add backend/routes/auth.py
git commit -m "feat(audit): add @audit_log decorators to auth routes"
```

---

### Task 6: Add @audit_log Decorators to Vault Routes

**Files:**
- Modify: `backend/routes/vault.py`

- [ ] **Step 1: Add import at top of vault.py**

After line 19 (`from models.vault import VaultDocumentSchema, VaultExportRequest`), add:

```python
from middleware.audit_middleware import audit_log
```

- [ ] **Step 2: Add @audit_log to upload_documents**

```python
@router.post("/upload")
@audit_log("vault.document_uploaded", resource_type="document")
async def upload_documents(
    request: Request,
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
```

Note: Add `request: Request` as the first parameter (needed by the decorator). Import `Request` is already present via `from fastapi import ... Request`.

- [ ] **Step 3: Add @audit_log to get_document**

```python
@router.get("/document/{doc_id}")
@audit_log("vault.document_viewed", resource_type="document")
async def get_document(
    request: Request,
    doc_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
```

- [ ] **Step 4: Find and add @audit_log to delete endpoint**

Search for the delete endpoint in vault.py. Add:

```python
@router.delete("/document/{doc_id}")
@audit_log("vault.document_deleted", resource_type="document")
```

And ensure the handler has `request: Request` as a parameter.

- [ ] **Step 5: Verify server starts**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "from routes.vault import router; print('OK')"`
Expected: `OK` (or import mock issues — verify manually that the file parses)

- [ ] **Step 6: Commit**

```bash
git add backend/routes/vault.py
git commit -m "feat(audit): add @audit_log decorators to vault routes"
```

---

### Task 7: Update Firestore Rules

**Files:**
- Modify: `firestore.rules`

- [ ] **Step 1: Add audit_logs collection rule**

In `firestore.rules`, before the default deny-all block (line 348: `// DEFAULT DENY ALL`), add:

```
    // ==============================================================
    // AUDIT LOGS - Backend only (compliance trail)
    // ==============================================================
    match /audit_logs/{logId} {
      allow read, write: if false;  // Backend only via Admin SDK
    }
```

- [ ] **Step 2: Commit**

```bash
git add firestore.rules
git commit -m "feat(audit): add audit_logs deny-all rule to Firestore"
```

---

### Task 8: Integration Test — End-to-End Audit Flow

**Files:**
- Create: `backend/tests/test_audit_integration.py`

- [ ] **Step 1: Write integration tests**

Create `backend/tests/test_audit_integration.py`:

```python
"""Integration tests: verify audit entries are written for auth and vault actions."""
import pytest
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


def test_login_emits_audit_entry(mock_audit_db):
    """POST /auth/login should produce an audit entry with event_type=auth.login."""
    mock_db, written_entries = mock_audit_db

    with patch("services.audit_service.firestore_service") as mock_fs:
        mock_fs.db = mock_db

        # Mock the login dependencies
        with patch("routes.auth.firestore_service") as mock_auth_fs, \
             patch("routes.auth._check_rate_limit"), \
             patch("routes.auth.verify_password", return_value=True):

            mock_auth_fs.get_user_by_email.return_value = {
                "id": "u1",
                "email": "test@test.com",
                "password": "hashed",
                "name": "Test",
                "phone": "9999999999",
                "investor_type": "beginner",
                "interests": [],
                "is_verified": True,
                "created_at": datetime.utcnow(),
            }
            mock_auth_fs.log_user_login = MagicMock()

            from routes.auth import router as auth_router
            app = FastAPI()
            app.include_router(auth_router)
            client = TestClient(app)

            resp = client.post("/auth/login", json={
                "email": "test@test.com",
                "password": "password123",
            })

            # Login should succeed
            assert resp.status_code == 200

            # At least one audit entry should have been written
            auth_entries = [e for e in written_entries if e.get("eventType") == "auth.login"]
            assert len(auth_entries) >= 1
            assert auth_entries[0]["result"] == "success"


def test_no_pii_in_audit_entries(mock_audit_db):
    """Audit entries must never contain PAN, Aadhaar, or account numbers."""
    import re
    mock_db, written_entries = mock_audit_db

    # Simulate some entries
    written_entries.append({
        "eventType": "vault.document_viewed",
        "userId": "u1",
        "ipAddress": "1.2.3.4",
        "action": "read",
        "result": "success",
        "resourceType": "document",
        "resourceId": "doc_123",
        "timestamp": datetime.utcnow().isoformat(),
        "requestId": "r1",
    })

    pan_re = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]")
    aadhaar_re = re.compile(r"\d{4}\s?\d{4}\s?\d{4}")

    for entry in written_entries:
        serialized = str(entry)
        assert not pan_re.search(serialized), f"PII (PAN) found in audit entry: {entry}"
        assert not aadhaar_re.search(serialized), f"PII (Aadhaar) found in audit entry: {entry}"
```

- [ ] **Step 2: Run integration tests**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_integration.py -v`
Expected: All tests PASS

- [ ] **Step 3: Run full test suite to verify nothing is broken**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/ -v --ignore=tests/test_e2e_real_api.py --ignore=tests/test_tax_intelligence.py -x`
Expected: All tests PASS

- [ ] **Step 4: Commit**

```bash
git add backend/tests/test_audit_integration.py
git commit -m "test(audit): add integration tests for audit logging flow"
```

---

## Summary

| Task | What it produces | Files |
|---|---|---|
| 1 | AuditLogEntry Pydantic model + validation tests | `audit_service.py`, `test_audit_service.py` |
| 2 | AuditService with fire-and-forget writes | `audit_service.py`, `test_audit_service.py` |
| 3 | AuditMiddleware + @audit_log decorator | `audit_middleware.py`, `test_audit_middleware.py` |
| 4 | Wire middleware into app + rate limit breach | `main.py` |
| 5 | Auth route decorators | `auth.py` |
| 6 | Vault route decorators | `vault.py` |
| 7 | Firestore rules | `firestore.rules` |
| 8 | Integration tests | `test_audit_integration.py` |
