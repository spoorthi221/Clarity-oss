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

from routes.auth import get_current_user as _verify_firebase_token
from services.share_service import share_service
from services.share_card_types import get_card_type
from models.vault import (
    CreateShareRequest,
    CreateShareResponse,
    VerifyPinRequest,
    VerifyPinResponse,
    ShareCardType,
)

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
        card_config = get_card_type(body.card_type.value)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Fetch vault data from the underlying service (not the LangChain tool)
    try:
        service = _get_vault_service(card_config.service_key)
        method = getattr(service, card_config.service_method)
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

    return result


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

    # Build OG tags — safely handle missing keys
    safe_public = {k: v if v is not None else "?" for k, v in public.items()}
    og_title = card_config.og_title_template.format_map(safe_public)
    og_description = card_config.og_description_template.format_map(safe_public)

    # Determine primary display value
    primary_value = ""
    subtitle = ""
    card_type = data["card_type"]
    if card_type == ShareCardType.TAX_READINESS.value:
        score = public.get("score", 0)
        primary_value = f"{score}%"
        docs_up = public.get("docs_uploaded", 0)
        docs_exp = public.get("docs_expected", 0)
        subtitle = f"{docs_up}/{docs_exp} documents uploaded"
    elif card_type == ShareCardType.NET_WORTH.value:
        growth = public.get("yoy_growth_percent", 0)
        primary_value = f"+{growth}%" if growth and growth > 0 else f"{growth}%"
        subtitle = "Year-over-year growth"
    elif card_type == ShareCardType.FINANCIAL_HEALTH.value:
        score = public.get("composite_score", 0)
        primary_value = f"{score}/100"
        subtitle = "Financial Health Score"

    return templates.TemplateResponse(
        "share_base.html",
        {
            "request": request,
            "share_id": share_id,
            "card_title": card_config.title,
            "primary_value": primary_value,
            "subtitle": subtitle,
            "og_title": og_title,
            "og_description": og_description,
            "share_url": str(request.url),
        },
    )


@router.post("/api/share/{share_id}/verify", response_model=VerifyPinResponse)
async def verify_share_pin(share_id: str, body: VerifyPinRequest, request: Request):
    """Verify PIN and return detail data. No auth required."""
    client_ip = request.client.host if request.client else "unknown"

    result = share_service.verify_pin(share_id, body.pin, client_ip)

    if result.status == "rate_limited":
        raise HTTPException(status_code=429, detail=result.message)
    if result.status == "error":
        raise HTTPException(status_code=401, detail=result.message)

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
