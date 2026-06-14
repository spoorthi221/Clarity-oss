# Shareable Insight Cards — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let users generate shareable links for vault insights (tax readiness, net worth, financial health) with OG previews for WhatsApp and PIN-protected details.

**Architecture:** FastAPI serves a Jinja2 HTML card page at `/share/{id}`. A share service stores snapshots in Firestore `shares/` collection. PIN verification via bcrypt. Frontend gets a ShareButton + ShareDialog component.

**Tech Stack:** FastAPI + Jinja2 (templates), bcrypt (PIN hashing), Firestore (storage), React + TypeScript (frontend components)

---

### Task 1: Install dependencies and set up Jinja2 templates

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `backend/main.py`
- Create: `backend/templates/share_base.html` (placeholder)
- Create: `backend/static/og/` (directory for OG images)

- [ ] **Step 1: Add jinja2 and bcrypt to requirements.txt**

Open `backend/requirements.txt` and add these two lines at the end:

```
jinja2>=3.1.0
bcrypt>=4.0.0
```

- [ ] **Step 2: Install the dependencies**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && pip install jinja2 bcrypt`

- [ ] **Step 3: Mount templates and static files in main.py**

In `backend/main.py`, add these imports near the top (after existing imports around line 10):

```python
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
```

Then after the existing `app.include_router(...)` block (around line 520), add:

```python
# --- Static files & templates for shareable cards ---
import os
_backend_dir = os.path.dirname(os.path.abspath(__file__))
_static_dir = os.path.join(_backend_dir, "static")
if os.path.isdir(_static_dir):
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")
```

- [ ] **Step 4: Create static/og directory and a placeholder OG image**

Run:
```bash
mkdir -p /Users/spoorthiv/Desktop/Clarity/backend/static/og
```

(OG images will be static branded PNGs per card type. For now, the directory exists.)

- [ ] **Step 5: Create a minimal templates/share_base.html to verify Jinja2 works**

Create `backend/templates/share_base.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta property="og:title" content="{{ og_title }}">
    <meta property="og:description" content="{{ og_description }}">
    <meta property="og:type" content="website">
    <meta property="og:url" content="{{ share_url }}">
    <meta property="og:site_name" content="Clarity">
    <title>{{ og_title }}</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0a0a0a; color: #fff; min-height: 100vh; display: flex; flex-direction: column; align-items: center; justify-content: center; }
        .card { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); border-radius: 20px; padding: 40px; max-width: 420px; width: 90%; box-shadow: 0 20px 60px rgba(0,0,0,0.5); text-align: center; }
        .card-title { font-size: 14px; text-transform: uppercase; letter-spacing: 2px; color: #8b8fa3; margin-bottom: 16px; }
        .card-score { font-size: 72px; font-weight: 800; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; line-height: 1; }
        .card-subtitle { font-size: 16px; color: #a0a0b0; margin-top: 12px; }
        .pin-section { margin-top: 32px; padding-top: 24px; border-top: 1px solid #2a2a4a; }
        .pin-label { font-size: 13px; color: #8b8fa3; margin-bottom: 10px; }
        .pin-input { background: #0d0d1a; border: 1px solid #2a2a4a; border-radius: 10px; color: #fff; font-size: 24px; letter-spacing: 12px; text-align: center; padding: 12px; width: 180px; outline: none; }
        .pin-input:focus { border-color: #667eea; }
        .pin-btn { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: #fff; border: none; border-radius: 10px; padding: 12px 32px; font-size: 15px; font-weight: 600; cursor: pointer; margin-top: 12px; }
        .pin-btn:hover { opacity: 0.9; }
        .detail-section { display: none; margin-top: 24px; text-align: left; }
        .detail-section.visible { display: block; }
        .detail-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #1a1a2e; font-size: 14px; }
        .detail-label { color: #8b8fa3; }
        .detail-value { color: #fff; font-weight: 600; }
        .branding { margin-top: 32px; font-size: 13px; color: #555; }
        .branding a { color: #667eea; text-decoration: none; }
        .error-msg { color: #ff6b6b; font-size: 13px; margin-top: 8px; display: none; }
        {% block extra_styles %}{% endblock %}
    </style>
</head>
<body>
    <div class="card">
        {% block card_content %}
        <div class="card-title">{{ card_title }}</div>
        <div class="card-score">{{ primary_value }}</div>
        <div class="card-subtitle">{{ subtitle }}</div>
        {% endblock %}

        <div class="pin-section">
            <div class="pin-label">Enter PIN to see full details</div>
            <input type="password" class="pin-input" id="pinInput" maxlength="6" inputmode="numeric" pattern="[0-9]*" placeholder="----">
            <div class="error-msg" id="errorMsg"></div>
            <br>
            <button class="pin-btn" id="verifyBtn" onclick="verifyPin()">Unlock Details</button>
        </div>

        <div class="detail-section" id="detailSection">
            {% block detail_content %}{% endblock %}
        </div>

        <div class="branding">
            <a href="https://clarity.app">Get your score at clarity.app</a>
        </div>
    </div>

    <script>
        async function verifyPin() {
            const pin = document.getElementById('pinInput').value;
            const errEl = document.getElementById('errorMsg');
            const btn = document.getElementById('verifyBtn');
            if (!pin || pin.length < 4) { errEl.textContent = 'Enter a 4-6 digit PIN'; errEl.style.display = 'block'; return; }
            btn.disabled = true; btn.textContent = 'Verifying...';
            try {
                const res = await fetch('/api/share/{{ share_id }}/verify', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ pin }),
                });
                const data = await res.json();
                if (res.ok && data.status === 'ok') {
                    errEl.style.display = 'none';
                    document.getElementById('detailSection').classList.add('visible');
                    renderDetails(data.detail_data);
                    document.querySelector('.pin-section').style.display = 'none';
                } else {
                    errEl.textContent = data.message || 'Incorrect PIN';
                    errEl.style.display = 'block';
                }
            } catch (e) {
                errEl.textContent = 'Network error. Try again.';
                errEl.style.display = 'block';
            }
            btn.disabled = false; btn.textContent = 'Unlock Details';
        }

        function renderDetails(data) {
            const el = document.getElementById('detailSection');
            if (!data || typeof data !== 'object') return;
            let html = '';
            for (const [key, value] of Object.entries(data)) {
                if (typeof value === 'object' && value !== null) continue;
                const label = key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
                html += '<div class="detail-row"><span class="detail-label">' + label + '</span><span class="detail-value">' + value + '</span></div>';
            }
            el.innerHTML = html;
        }

        document.getElementById('pinInput').addEventListener('keydown', function(e) {
            if (e.key === 'Enter') verifyPin();
        });
    </script>
</body>
</html>
```

- [ ] **Step 6: Commit**

```bash
git add backend/requirements.txt backend/main.py backend/templates/share_base.html backend/static/
git commit -m "feat(share): add jinja2/bcrypt deps, mount templates and static files"
```

---

### Task 2: Create CARD_TYPES registry

**Files:**
- Create: `backend/services/share_card_types.py`

- [ ] **Step 1: Create the card types registry**

Create `backend/services/share_card_types.py`:

```python
"""
Share Card Types Registry
=========================
Each card type maps a vault_intelligence query_type to:
- public_fields: what's visible without PIN
- og templates: Open Graph meta tags for WhatsApp/Twitter previews
- template: Jinja2 HTML partial for the card layout

Adding a new card type = add one dict entry here + one HTML template in templates/cards/.
"""

CARD_TYPES = {
    "tax_readiness": {
        "title": "Tax Readiness",
        "query_type": "tax_readiness",
        "service_key": "vault_insights",
        "service_method": "get_tax_readiness",
        "public_fields": ["score", "docs_uploaded", "docs_expected"],
        "og_title_template": "Tax Readiness: {score}% | Clarity",
        "og_description_template": "I've uploaded {docs_uploaded}/{docs_expected} documents for ITR. Check your readiness.",
        "template": "cards/tax_readiness.html",
    },
    "net_worth": {
        "title": "Net Worth",
        "query_type": "net_worth",
        "service_key": "vault_insights",
        "service_method": "get_net_worth",
        "public_fields": ["yoy_growth_percent", "asset_liability_ratio"],
        "og_title_template": "Net Worth: +{yoy_growth_percent}% this year | Clarity",
        "og_description_template": "Tracking my financial growth with Clarity.",
        "template": "cards/net_worth.html",
    },
    "financial_health": {
        "title": "Financial Health",
        "query_type": "full_insights",
        "service_key": "vault_insights",
        "service_method": "get_full_insights",
        "public_fields": ["composite_score", "sub_scores"],
        "og_title_template": "Financial Health: {composite_score}/100 | Clarity",
        "og_description_template": "How healthy are your finances? Check with Clarity.",
        "template": "cards/financial_health.html",
    },
}


def get_card_type(card_type: str) -> dict:
    """Return card type config or raise ValueError."""
    if card_type not in CARD_TYPES:
        valid = ", ".join(sorted(CARD_TYPES.keys()))
        raise ValueError(f"Unknown card_type '{card_type}'. Must be one of: {valid}")
    return CARD_TYPES[card_type]
```

- [ ] **Step 2: Commit**

```bash
git add backend/services/share_card_types.py
git commit -m "feat(share): add CARD_TYPES registry for shareable insight cards"
```

---

### Task 3: Create share service (Firestore CRUD + PIN hashing)

**Files:**
- Create: `backend/services/share_service.py`

- [ ] **Step 1: Create the share service**

Create `backend/services/share_service.py`:

```python
"""
Share Service
=============
Firestore CRUD for shareable insight cards.
Handles: create share, get share, verify PIN, increment views, rate limiting.
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional

import bcrypt
from firebase_admin_setup import get_firestore_db
from services.share_card_types import get_card_type

logger = logging.getLogger(__name__)

SHARE_EXPIRY_DAYS = 30
MAX_PIN_ATTEMPTS = 5
PIN_ATTEMPT_WINDOW_SECONDS = 3600  # 1 hour


class ShareService:
    """Manages shareable insight card snapshots in Firestore."""

    def __init__(self):
        self.db = get_firestore_db()
        self.collection = "shares"

    def create_share(
        self,
        user_id: str,
        card_type: str,
        pin: str,
        vault_data: Dict[str, Any],
    ) -> Dict[str, str]:
        """Create a new shareable card snapshot.

        Args:
            user_id: Creator's Firestore UID.
            card_type: Key from CARD_TYPES (e.g., "tax_readiness").
            pin: 4-6 digit PIN (plain text — will be hashed).
            vault_data: Full response from vault_intelligence service.

        Returns:
            {"share_id": "xK9m2p", "share_url": "/share/xK9m2p"}
        """
        card_config = get_card_type(card_type)

        # Extract public fields only
        public_snapshot = {}
        for field in card_config["public_fields"]:
            if isinstance(vault_data, dict):
                public_snapshot[field] = vault_data.get(field)

        # Hash PIN
        pin_hash = bcrypt.hashpw(pin.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")

        # Generate unique ID
        share_id = secrets.token_urlsafe(6)  # ~8 chars

        now = datetime.now(timezone.utc)
        doc = {
            "card_type": card_type,
            "public_snapshot": public_snapshot,
            "detail_snapshot": vault_data,
            "pin_hash": pin_hash,
            "user_id": user_id,
            "created_at": now,
            "expires_at": now + timedelta(days=SHARE_EXPIRY_DAYS),
            "view_count": 0,
            "pin_attempts": {},
        }

        self.db.collection(self.collection).document(share_id).set(doc)
        logger.info(f"[ShareService] Created share {share_id} for user {user_id}, type={card_type}")

        return {"share_id": share_id, "share_url": f"/share/{share_id}"}

    def get_share(self, share_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a share document. Returns None if not found or expired."""
        doc_ref = self.db.collection(self.collection).document(share_id)
        doc = doc_ref.get()
        if not doc.exists:
            return None

        data = doc.to_dict()

        # Check expiry
        expires_at = data.get("expires_at")
        if expires_at:
            if hasattr(expires_at, "timestamp"):
                expires_dt = expires_at
            else:
                expires_dt = datetime.fromisoformat(str(expires_at))
            if datetime.now(timezone.utc) > expires_dt.replace(tzinfo=timezone.utc):
                return None

        return data

    def increment_view_count(self, share_id: str) -> None:
        """Increment the view count for a share."""
        from google.cloud.firestore_v1 import Increment
        self.db.collection(self.collection).document(share_id).update(
            {"view_count": Increment(1)}
        )

    def verify_pin(self, share_id: str, pin: str, client_ip: str) -> Dict[str, Any]:
        """Verify PIN with rate limiting.

        Returns:
            {"status": "ok", "detail_data": {...}} on success.
            {"status": "error", "message": "..."} on failure.
            {"status": "rate_limited", "message": "..."} on too many attempts.
        """
        data = self.get_share(share_id)
        if not data:
            return {"status": "error", "message": "Share not found or expired."}

        # Rate limiting per IP
        pin_attempts = data.get("pin_attempts", {})
        ip_data = pin_attempts.get(client_ip, {})
        attempt_count = ip_data.get("count", 0)
        last_attempt = ip_data.get("last_attempt")

        # Reset if window has passed
        if last_attempt:
            if hasattr(last_attempt, "timestamp"):
                last_dt = last_attempt
            else:
                last_dt = datetime.fromisoformat(str(last_attempt))
            elapsed = (datetime.now(timezone.utc) - last_dt.replace(tzinfo=timezone.utc)).total_seconds()
            if elapsed > PIN_ATTEMPT_WINDOW_SECONDS:
                attempt_count = 0

        if attempt_count >= MAX_PIN_ATTEMPTS:
            return {"status": "rate_limited", "message": "Too many attempts. Try again in 1 hour."}

        # Verify PIN
        pin_hash = data.get("pin_hash", "")
        is_valid = bcrypt.checkpw(pin.encode("utf-8"), pin_hash.encode("utf-8"))

        # Update attempt count
        now = datetime.now(timezone.utc)
        pin_attempts[client_ip] = {
            "count": 0 if is_valid else attempt_count + 1,
            "last_attempt": now,
        }
        self.db.collection(self.collection).document(share_id).update(
            {"pin_attempts": pin_attempts}
        )

        if is_valid:
            return {"status": "ok", "detail_data": data.get("detail_snapshot", {})}

        remaining = MAX_PIN_ATTEMPTS - (attempt_count + 1)
        return {"status": "error", "message": f"Incorrect PIN. {remaining} attempts remaining."}

    def delete_share(self, user_id: str, share_id: str) -> bool:
        """Delete a share. Only the creator can delete."""
        data = self.get_share(share_id)
        if not data or data.get("user_id") != user_id:
            return False
        self.db.collection(self.collection).document(share_id).delete()
        return True

    def list_user_shares(self, user_id: str) -> list:
        """List all shares created by a user."""
        docs = (
            self.db.collection(self.collection)
            .where("user_id", "==", user_id)
            .order_by("created_at", direction="DESCENDING")
            .limit(50)
            .stream()
        )
        results = []
        for doc in docs:
            d = doc.to_dict()
            d["share_id"] = doc.id
            d.pop("detail_snapshot", None)  # Don't return full data in list
            d.pop("pin_hash", None)
            d.pop("pin_attempts", None)
            results.append(d)
        return results


share_service = ShareService()
```

- [ ] **Step 2: Commit**

```bash
git add backend/services/share_service.py
git commit -m "feat(share): add ShareService with Firestore CRUD, PIN hashing, rate limiting"
```

---

### Task 4: Create share routes (3 endpoints)

**Files:**
- Create: `backend/routes/share.py`
- Modify: `backend/main.py` (register router)

- [ ] **Step 1: Create the share routes**

Create `backend/routes/share.py`:

```python
"""
Share Routes
============
3 endpoints for shareable insight cards:
- POST /api/share/create (auth required) — create a share link
- GET  /share/{share_id} (public) — view the card page
- POST /api/share/{share_id}/verify (public) — verify PIN, get details
"""

import logging
import os
from typing import Optional

from fastapi import APIRouter, HTTPException, Header, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from routes.auth import get_current_user as _verify_firebase_token
from services.share_service import share_service
from services.share_card_types import get_card_type, CARD_TYPES

logger = logging.getLogger(__name__)

# Templates setup
_this_dir = os.path.dirname(os.path.abspath(__file__))
_backend_dir = os.path.dirname(_this_dir)
_templates_dir = os.path.join(_backend_dir, "templates")
templates = Jinja2Templates(directory=_templates_dir)

router = APIRouter(tags=["Share"])


# --- Auth helper (same pattern as vault.py) ---

async def get_current_user(
    authorization: Optional[str] = None,
    x_user_id: Optional[str] = None,
) -> str:
    if authorization and authorization.startswith("Bearer "):
        return await _verify_firebase_token(authorization)
    from config import settings as _settings
    if x_user_id and _settings.app_env.lower() in ("development", "dev", "local", "test"):
        return x_user_id
    raise HTTPException(status_code=401, detail="Missing authentication.")


# --- Request/Response Models ---

class CreateShareRequest(BaseModel):
    card_type: str = Field(..., description="Card type: tax_readiness, net_worth, financial_health")
    pin: str = Field(..., min_length=4, max_length=6, pattern=r"^\d{4,6}$", description="4-6 digit PIN")


class CreateShareResponse(BaseModel):
    share_id: str
    share_url: str


class VerifyPinRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=6)


# --- Endpoints ---

@router.post("/api/share/create", response_model=CreateShareResponse)
async def create_share(
    body: CreateShareRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Create a shareable insight card link."""
    uid = await get_current_user(authorization, x_user_id)

    # Validate card type
    try:
        card_config = get_card_type(body.card_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Fetch vault data from the underlying service (not the LangChain tool)
    try:
        service = _get_vault_service(card_config["service_key"])
        method = getattr(service, card_config["service_method"])
        vault_data = method(uid)
    except Exception as e:
        logger.error(f"[Share] Failed to fetch vault data for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unable to generate insight. Try again.")

    # Create share
    result = share_service.create_share(
        user_id=uid,
        card_type=body.card_type,
        pin=body.pin,
        vault_data=vault_data,
    )

    return CreateShareResponse(**result)


@router.get("/share/{share_id}", response_class=HTMLResponse)
async def view_share(request: Request, share_id: str):
    """Public card page with OG tags. No auth required."""
    data = share_service.get_share(share_id)
    if not data:
        return HTMLResponse(
            content="<html><body style='background:#0a0a0a;color:#fff;font-family:sans-serif;display:flex;align-items:center;justify-content:center;height:100vh'>"
                    "<div style='text-align:center'><h2>This insight has expired</h2>"
                    "<p style='color:#888;margin-top:12px'>Generate your own at <a href='https://clarity.app' style='color:#667eea'>clarity.app</a></p></div></body></html>",
            status_code=404,
        )

    # Increment view count (fire-and-forget)
    try:
        share_service.increment_view_count(share_id)
    except Exception:
        pass

    card_config = get_card_type(data["card_type"])
    public = data.get("public_snapshot", {})

    # Build OG tags
    og_title = card_config["og_title_template"].format(**{k: v or "?" for k, v in public.items()})
    og_description = card_config["og_description_template"].format(**{k: v or "?" for k, v in public.items()})

    # Determine primary display value
    primary_value = ""
    subtitle = ""
    if data["card_type"] == "tax_readiness":
        score = public.get("score", 0)
        primary_value = f"{score}%"
        docs_up = public.get("docs_uploaded", 0)
        docs_exp = public.get("docs_expected", 0)
        subtitle = f"{docs_up}/{docs_exp} documents uploaded"
    elif data["card_type"] == "net_worth":
        growth = public.get("yoy_growth_percent", 0)
        primary_value = f"+{growth}%" if growth and growth > 0 else f"{growth}%"
        subtitle = "Year-over-year growth"
    elif data["card_type"] == "financial_health":
        score = public.get("composite_score", 0)
        primary_value = f"{score}/100"
        subtitle = "Financial Health Score"

    return templates.TemplateResponse(
        "share_base.html",
        {
            "request": request,
            "share_id": share_id,
            "card_title": card_config["title"],
            "primary_value": primary_value,
            "subtitle": subtitle,
            "og_title": og_title,
            "og_description": og_description,
            "share_url": str(request.url),
        },
    )


@router.post("/api/share/{share_id}/verify")
async def verify_share_pin(share_id: str, body: VerifyPinRequest, request: Request):
    """Verify PIN and return detail data. No auth required."""
    client_ip = request.client.host if request.client else "unknown"

    result = share_service.verify_pin(share_id, body.pin, client_ip)

    if result["status"] == "rate_limited":
        raise HTTPException(status_code=429, detail=result["message"])
    if result["status"] == "error":
        raise HTTPException(status_code=401, detail=result["message"])

    return result


# --- Internal helpers ---

def _get_vault_service(service_key: str):
    """Import and return the vault service singleton."""
    if service_key == "vault_insights":
        from services.vault_insights_service import vault_insights_service
        return vault_insights_service
    elif service_key == "vault_alerts":
        from services.vault_alerts_service import vault_alerts_service
        return vault_alerts_service
    elif service_key == "cross_doc":
        from services.cross_document_intelligence_service import cross_document_intelligence_service
        return cross_document_intelligence_service
    elif service_key == "lakshmi":
        from services.lakshmi_intelligence_service import lakshmi_intelligence_service
        return lakshmi_intelligence_service
    raise ValueError(f"Unknown service_key: {service_key}")
```

- [ ] **Step 2: Register the router in main.py**

In `backend/main.py`, add after the existing router registrations (around line 520):

```python
try:
    from routes.share import router as share_router
    app.include_router(share_router)
    logger.info("✓ Share routes registered")
except Exception as e:
    logger.warning(f"Share routes not available: {e}")
```

- [ ] **Step 3: Commit**

```bash
git add backend/routes/share.py backend/main.py
git commit -m "feat(share): add share routes — create, view, verify PIN"
```

---

### Task 5: Create card HTML templates (3 card types)

**Files:**
- Create: `backend/templates/cards/tax_readiness.html`
- Create: `backend/templates/cards/net_worth.html`
- Create: `backend/templates/cards/financial_health.html`

Note: These are optional Jinja2 template overrides. For v1, `share_base.html` handles all 3 card types using the `primary_value` / `subtitle` / `card_title` variables set in the route. The card-specific templates are placeholders for future per-card customization (circular progress rings, gauge charts, etc.).

- [ ] **Step 1: Create the cards directory**

Run:
```bash
mkdir -p /Users/spoorthiv/Desktop/Clarity/backend/templates/cards
```

- [ ] **Step 2: Create tax_readiness.html**

Create `backend/templates/cards/tax_readiness.html`:

```html
{# Tax Readiness card — extends share_base.html for future customization #}
{# For v1, share_base.html handles rendering via primary_value/subtitle #}
{% extends "share_base.html" %}

{% block extra_styles %}
.progress-ring { margin: 20px auto; }
{% endblock %}

{% block card_content %}
<div class="card-title">{{ card_title }}</div>
<div class="card-score">{{ primary_value }}</div>
<div class="card-subtitle">{{ subtitle }}</div>
{% endblock %}
```

- [ ] **Step 3: Create net_worth.html**

Create `backend/templates/cards/net_worth.html`:

```html
{% extends "share_base.html" %}

{% block card_content %}
<div class="card-title">{{ card_title }}</div>
<div class="card-score">{{ primary_value }}</div>
<div class="card-subtitle">{{ subtitle }}</div>
{% endblock %}
```

- [ ] **Step 4: Create financial_health.html**

Create `backend/templates/cards/financial_health.html`:

```html
{% extends "share_base.html" %}

{% block card_content %}
<div class="card-title">{{ card_title }}</div>
<div class="card-score">{{ primary_value }}</div>
<div class="card-subtitle">{{ subtitle }}</div>
{% endblock %}
```

- [ ] **Step 5: Commit**

```bash
git add backend/templates/cards/
git commit -m "feat(share): add card HTML templates for 3 card types"
```

---

### Task 6: Create frontend ShareButton and ShareDialog components

**Files:**
- Create: `frontend/src/app/components/share/ShareButton.tsx`
- Create: `frontend/src/app/components/share/ShareDialog.tsx`

- [ ] **Step 1: Create the share components directory**

Run:
```bash
mkdir -p /Users/spoorthiv/Desktop/Clarity/frontend/src/app/components/share
```

- [ ] **Step 2: Create ShareButton.tsx**

Create `frontend/src/app/components/share/ShareButton.tsx`:

```tsx
import { useState } from "react";
import { ShareDialog } from "./ShareDialog";

interface ShareButtonProps {
  cardType: "tax_readiness" | "net_worth" | "financial_health";
  label?: string;
  className?: string;
}

export function ShareButton({ cardType, label = "Share", className = "" }: ShareButtonProps) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-indigo-500 to-purple-600 text-white text-sm font-medium hover:opacity-90 transition-opacity ${className}`}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8" />
          <polyline points="16 6 12 2 8 6" />
          <line x1="12" y1="2" x2="12" y2="15" />
        </svg>
        {label}
      </button>
      {open && <ShareDialog cardType={cardType} onClose={() => setOpen(false)} />}
    </>
  );
}
```

- [ ] **Step 3: Create ShareDialog.tsx**

Create `frontend/src/app/components/share/ShareDialog.tsx`:

```tsx
import { useState } from "react";

interface ShareDialogProps {
  cardType: string;
  onClose: () => void;
}

const CARD_LABELS: Record<string, string> = {
  tax_readiness: "Tax Readiness Score",
  net_worth: "Net Worth Summary",
  financial_health: "Financial Health Score",
};

export function ShareDialog({ cardType, onClose }: ShareDialogProps) {
  const [pin, setPin] = useState("");
  const [shareUrl, setShareUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  const handleCreate = async () => {
    if (pin.length < 4 || !/^\d+$/.test(pin)) {
      setError("Enter a 4-6 digit PIN");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const token = localStorage.getItem("token") || "";
      const res = await fetch("/api/share/create", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ card_type: cardType, pin }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to create share link");
      setShareUrl(window.location.origin + data.share_url);
    } catch (e: any) {
      setError(e.message || "Something went wrong");
    }
    setLoading(false);
  };

  const handleCopy = async () => {
    await navigator.clipboard.writeText(shareUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div
        className="bg-[#1a1a2e] rounded-2xl p-6 w-[90%] max-w-md shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <h3 className="text-lg font-semibold text-white mb-1">
          Share {CARD_LABELS[cardType] || cardType}
        </h3>
        <p className="text-sm text-gray-400 mb-6">
          Anyone with the link sees your score. Full details require the PIN.
        </p>

        {!shareUrl ? (
          <>
            <label className="text-xs text-gray-500 uppercase tracking-wide">Set a PIN for details</label>
            <input
              type="password"
              inputMode="numeric"
              maxLength={6}
              placeholder="4-6 digit PIN"
              value={pin}
              onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
              className="w-full mt-2 px-4 py-3 bg-[#0d0d1a] border border-[#2a2a4a] rounded-xl text-white text-center text-xl tracking-[0.3em] outline-none focus:border-indigo-500"
              autoFocus
            />
            {error && <p className="text-red-400 text-sm mt-2">{error}</p>}
            <button
              onClick={handleCreate}
              disabled={loading}
              className="w-full mt-4 py-3 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold disabled:opacity-50"
            >
              {loading ? "Generating..." : "Generate Share Link"}
            </button>
          </>
        ) : (
          <>
            <div className="flex items-center gap-2 mt-2 p-3 bg-[#0d0d1a] rounded-xl border border-[#2a2a4a]">
              <input
                readOnly
                value={shareUrl}
                className="flex-1 bg-transparent text-white text-sm outline-none truncate"
              />
              <button
                onClick={handleCopy}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-500 transition-colors whitespace-nowrap"
              >
                {copied ? "Copied!" : "Copy"}
              </button>
            </div>
            <p className="text-xs text-gray-500 mt-3 text-center">
              Link expires in 30 days. Share the PIN separately.
            </p>
          </>
        )}

        <button
          onClick={onClose}
          className="w-full mt-4 py-2 text-gray-500 text-sm hover:text-gray-300 transition-colors"
        >
          Close
        </button>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/app/components/share/
git commit -m "feat(share): add ShareButton and ShareDialog frontend components"
```

---

### Task 7: Wire up and verify end-to-end

**Files:**
- Modify: `backend/main.py` (verify all registrations)

- [ ] **Step 1: Verify the backend starts without import errors**

Run:
```bash
cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "
from services.share_card_types import CARD_TYPES, get_card_type
print(f'Card types: {list(CARD_TYPES.keys())}')
ct = get_card_type('tax_readiness')
print(f'Tax readiness config: {ct[\"title\"]} -> {ct[\"query_type\"]}')
print('OK')
"
```

Expected: `Card types: ['tax_readiness', 'net_worth', 'financial_health']` and `OK`

- [ ] **Step 2: Verify share service imports clean**

Run:
```bash
cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "
from services.share_service import share_service
print(f'ShareService collection: {share_service.collection}')
print('OK')
"
```

Expected: `ShareService collection: shares` and `OK`

- [ ] **Step 3: Verify routes import clean**

Run:
```bash
cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "
from routes.share import router
print(f'Routes: {[r.path for r in router.routes]}')
print('OK')
"
```

Expected: Routes list including `/api/share/create`, `/share/{share_id}`, `/api/share/{share_id}/verify` and `OK`

- [ ] **Step 4: Final commit**

```bash
git add -A
git commit -m "feat(share): shareable insight cards — complete v1 implementation"
```
