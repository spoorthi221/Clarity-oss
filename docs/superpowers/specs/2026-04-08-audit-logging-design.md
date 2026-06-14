# Audit Logging System — Design Spec

**Date:** 2026-04-08
**Status:** Approved
**Scope:** Sub-project A of Clarity Security Hardening

---

## Goal

Add compliance-ready audit logging to Clarity. Every auth event, document access, and chat session is recorded in Firestore with structured metadata. Logs are backend-only (no user-facing UI in v1), written async (never block requests), and never contain PII or message content.

This satisfies RBI's requirement for financial data access logging and provides the foundation for future alerting, data lifecycle policies, and compliance dashboards.

---

## Approach: Middleware + Decorator Pattern

Two logging layers that complement each other:

1. **AuditMiddleware** — FastAPI middleware that automatically logs every authenticated API request with user, IP, path, status code, and request_id.
2. **`@audit_log` decorator** — Applied to specific route handlers that need business-level context (resource_type, resource_id, event_type).

The middleware and decorator coordinate via `request.state.audit_logged`: when the decorator handles a request, it sets this flag so the middleware skips its generic log for that request. No double-logging.

---

## Audit Log Schema

Pydantic model validated before every Firestore write:

```python
class AuditLogEntry(BaseModel):
    event_type: str                          # e.g. "auth.login", "vault.document_viewed"
    user_id: Optional[str] = None            # null for unauthenticated events
    ip_address: str
    user_agent: Optional[str] = None
    resource_type: Optional[str] = None      # "document", "chat_session", "user"
    resource_id: Optional[str] = None
    action: Literal["create", "read", "update", "delete"]
    result: Literal["success", "failure"]
    metadata: Optional[Dict[str, Any]] = None  # event-specific (e.g. failure reason)
    timestamp: datetime                      # set server-side at creation
    request_id: str                          # correlates with RequestLoggingMiddleware
```

**Serialization:** `camelCase` aliases to match Firestore/frontend convention.

**Firestore collection:** `audit_logs` — backend Admin SDK writes only, all client read/write denied.

---

## Event Taxonomy

### Auth Events

| Event Type | Trigger | Action | Resource Type |
|---|---|---|---|
| `auth.login` | Successful login | `read` | `user` |
| `auth.login_failed` | Wrong password, expired OTP, invalid token | `read` | `user` |
| `auth.register` | New user created | `create` | `user` |
| `auth.logout` | Explicit logout | `update` | `user` |
| `auth.password_reset` | Password reset requested/completed | `update` | `user` |
| `auth.token_refresh` | JWT refreshed | `read` | `user` |

### Vault Events

| Event Type | Trigger | Action | Resource Type |
|---|---|---|---|
| `vault.document_uploaded` | New document added | `create` | `document` |
| `vault.document_viewed` | Document content accessed | `read` | `document` |
| `vault.document_deleted` | Document removed | `delete` | `document` |
| `vault.document_downloaded` | Document file downloaded | `read` | `document` |

### Chat Events

| Event Type | Trigger | Action | Resource Type |
|---|---|---|---|
| `chat.session_created` | New chat session | `create` | `chat_session` |
| `chat.message_sent` | User sends message (no content logged) | `create` | `chat_session` |
| `chat.multimodal_query` | Image/doc sent to chat | `create` | `chat_session` |

### System Events

| Event Type | Trigger | Action | Resource Type |
|---|---|---|---|
| `admin.config_changed` | Runtime config modification | `update` | `null` |
| `admin.rate_limit_breach` | Rate limit exceeded | `read` | `null` |

### PII Rule

Audit logs **never** contain message content, document text, PAN numbers, Aadhaar numbers, account numbers, or any personally identifiable information beyond `user_id`. They record *that* something happened, *who* did it, and *to which resource* — never *what* the content was.

---

## AuditService

**File:** `backend/services/audit_service.py`

Singleton class following existing service patterns (`otp_service`, `email_service`):

```python
class AuditService:
    async def log(self, entry: AuditLogEntry) -> None
    async def log_auth_event(self, event_type, user_id, ip, result, metadata=None) -> None
    async def log_document_event(self, event_type, user_id, doc_id, ip, result) -> None
    async def log_chat_event(self, event_type, user_id, session_id, ip) -> None
```

**Behavior:**
- Convenience methods construct `AuditLogEntry` and delegate to `log()`
- `log()` validates via Pydantic, then writes to `firestore_service.db.collection("audit_logs").add(entry.model_dump(by_alias=True))`
- All writes are fire-and-forget via `asyncio.create_task` — a failed audit write must never break a user request
- Write failures are caught and logged to Python logger (visible in stdout/Sentry)

**Singleton:** `audit_service = AuditService()` at module level.

---

## AuditMiddleware

**File:** `backend/middleware/audit_middleware.py`

### Middleware Class

Stacked in `main.py` after `RequestLoggingMiddleware`. For every authenticated request:

1. Extract `user_id` from auth header via lightweight JWT claim peek: `jose_jwt.decode(token, options={"verify_exp": False, "verify_signature": False})` — reads `sub` claim without validation (the real auth middleware already validated upstream). If header is missing or decode fails, `user_id` is `None`.
2. Capture IP (`request.client.host`), user agent, path, method
3. Generate or reuse `request_id` from `X-Request-ID` header (or `uuid4()[:8]`)
4. Call `await call_next(request)` to get response
5. If `request.state.audit_logged` is not set (i.e., no decorator handled it), write a generic audit entry via `audit_service.log()` as fire-and-forget task
6. Skip paths: `/health`, `/ready`, `/static/*`

### `@audit_log` Decorator

A function decorator for route handlers that need business-level context:

```python
def audit_log(event_type: str, resource_type: str = None):
    def decorator(func):
        @wraps(func)
        async def wrapper(request: Request, *args, **kwargs):
            request.state.audit_logged = True
            try:
                result = await func(request, *args, **kwargs)
                # emit success audit entry (fire-and-forget)
                return result
            except Exception as e:
                # emit failure audit entry with error type in metadata
                raise
        return wrapper
    return decorator
```

The decorator extracts `resource_id` via a resolution chain:
1. Route path params: check `kwargs` for keys matching `document_id`, `doc_id`, `session_id`, `user_id`
2. If not found in path params, check `request.path_params` (FastAPI populates this for path variables)
3. For upload endpoints where `resource_id` is only known after the handler runs, extract from the response dict's `id` or `document_id` field
4. If no resource_id can be resolved, log with `resource_id=None` — never fail

---

## Files Changed

### New Files (2)

| File | Purpose |
|---|---|
| `backend/services/audit_service.py` | `AuditService` class, `AuditLogEntry` Pydantic model, singleton instance |
| `backend/middleware/audit_middleware.py` | `AuditMiddleware` class, `@audit_log` decorator |

### Modified Files (4)

| File | Change |
|---|---|
| `backend/main.py` | Import and add `AuditMiddleware` to stack (after `RequestLoggingMiddleware`). Emit `admin.rate_limit_breach` audit entry in `RateLimitMiddleware` when limit exceeded. |
| `backend/routes/auth.py` | Add `@audit_log("auth.login", resource_type="user")` to login handler. Add `@audit_log("auth.register", ...)` to register. Add to logout, password reset, token refresh handlers. |
| `backend/routes/vault.py` | Add `@audit_log("vault.document_uploaded", resource_type="document")` to upload. Add to view, delete handlers. |
| `firestore.rules` | Add `match /audit_logs/{logId} { allow read, write: if false; }` — backend Admin SDK bypasses rules, clients fully denied. |

### Not Changed

- Chat routes — covered generically by middleware for v1
- Agent layer, services, config, models — no changes needed
- Frontend — no user-facing audit UI in v1

---

## Design Decisions

1. **Fire-and-forget writes** — Audit logging must never degrade user experience. A Firestore write failure logs to stderr but doesn't propagate.

2. **No PII in logs** — Regulatory and security requirement. `user_id` is the only identifier; never store names, emails, document content, or financial data in audit entries.

3. **Middleware + decorator coordination** — `request.state.audit_logged` flag prevents double-logging. Middleware provides blanket coverage; decorators provide precision.

4. **Lightweight user extraction in middleware** — The middleware peeks at JWT claims directly (no Firebase verification round-trip) to get `user_id`. If the token is malformed, `user_id` is `null` and the event is still logged.

5. **Firestore over a separate DB** — Same infrastructure, simpler ops, queryable via Admin SDK. Can export to BigQuery later for analytics and long-term retention.

6. **Singleton service pattern** — Matches existing codebase conventions (`otp_service`, `email_service`, `firestore_service`).

---

## Out of Scope (v1)

- User-facing activity history UI
- Alerting on suspicious patterns
- BigQuery export / long-term archival
- Data retention enforcement (background cleanup job)
- Audit log search API endpoint
- Chat route decorators (middleware covers them generically)

---

## Testing Strategy

- Unit tests for `AuditLogEntry` Pydantic validation (edge cases: missing fields, invalid enums)
- Unit tests for `AuditService.log()` with mocked Firestore
- Integration test: hit auth endpoints, verify audit_logs collection has entries
- Integration test: upload a document, verify vault audit entry exists
- Negative test: verify audit write failure doesn't break the request (mock Firestore to raise)
- Verify no PII in any audit log entry (scan test entries for PAN/Aadhaar regex patterns)
