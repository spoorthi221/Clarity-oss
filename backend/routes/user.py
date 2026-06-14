"""
User profile and onboarding API.
- GET /user/onboarding — check if onboarding is complete
- PUT /user/onboarding — save onboarding (interests, experience, style, etc.)
- GET /user/me — user info + onboarding for Home and redirect logic
- GET /user/llm-quota — per-user daily LLM token quota status
"""

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, Extra
from typing import Optional, List, Dict, Any

from services.firestore_service import firestore_service
from services.security_service import encrypt_value, decrypt_value
from services.data_deletion_service import data_deletion_service
from services.llm_quota import stats as llm_quota_stats
from models.user import UpdateProfileRequest, UserSettingsPayload

router = APIRouter(prefix="/user", tags=["user"])


def _resolve_uid(authorization: Optional[str], x_user_id: Optional[str]) -> str:
    """Resolve user id from Bearer token (preferred) or X-User-Id header (dev only).

    SECURITY: Bearer token is always checked first. X-User-Id is only accepted
    in development/test environments to prevent identity spoofing in production.
    """
    # 1. Always prefer verified Firebase token
    if authorization and authorization.startswith("Bearer "):
        try:
            from firebase_admin import auth as firebase_auth
            token = authorization.split("Bearer ")[1]
            decoded = firebase_auth.verify_id_token(token)
            return decoded["uid"]
        except Exception:
            pass

    # 2. X-User-Id fallback — ONLY in development environments
    if x_user_id and x_user_id.strip():
        from config import settings as _settings
        if _settings.app_env.lower() in ("development", "dev", "local", "test"):
            return x_user_id.strip()
        raise HTTPException(
            status_code=401,
            detail="X-User-Id header is not allowed in production. Use Bearer token.",
        )

    raise HTTPException(status_code=401, detail="Missing authentication. Provide Authorization header.")


class OnboardingPayload(BaseModel):
    answers: Dict[str, Any] = Field(default_factory=dict)
    # Legacy fields for backward compatibility
    interests: List[str] = Field(default_factory=list)
    experience: str = ""
    explanationStyle: str = "balanced"
    checkFrequency: str = ""
    notifications: Dict[str, bool] = Field(default_factory=lambda: {"dailyBrief": True, "marketAlerts": False, "weeklyDigest": True})

    class Config:
        extra = Extra.allow


@router.get("/onboarding")
async def get_onboarding(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Return onboarding data and whether it is complete. Used to decide redirect after login."""
    uid = _resolve_uid(authorization, x_user_id)
    root = firestore_service.get_user_root(uid)
    if not root:
        return {"onboarding": None, "completed": False}
    onboarding = root.get("onboarding") or {}
    completed = bool(onboarding.get("completedAt") or (onboarding.get("interests") and onboarding.get("experience")))
    return {"onboarding": onboarding, "completed": completed}


@router.put("/onboarding")
async def put_onboarding(
    payload: OnboardingPayload,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Save onboarding to users/{uid}.onboarding. Context selector and chat use this."""
    uid = _resolve_uid(authorization, x_user_id)
    from datetime import datetime
    data = {
        "onboarding": {
            **payload.model_dump(exclude_unset=True),
            "completedAt": datetime.utcnow().isoformat() + "Z",
        }
    }
    ok = firestore_service.update_user_root(uid, data)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to save onboarding")
    return {"status": "ok", "completed": True}


@router.get("/portfolio")
async def get_portfolio(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Return user's portfolio if any (for Home dashboard)."""
    uid = _resolve_uid(authorization, x_user_id)
    portfolio = firestore_service.get_user_portfolio(uid)
    return {"portfolio": portfolio, "hasPortfolio": portfolio is not None}


@router.put("/profile")
async def update_profile(
    payload: UpdateProfileRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Update editable profile fields (name, phone, investor_type, interests)."""
    uid = _resolve_uid(authorization, x_user_id)
    update_data: Dict[str, Any] = {}
    if payload.name is not None:
        update_data["name"] = payload.name
    if payload.phone is not None:
        update_data["phone"] = payload.phone
    if payload.investor_type is not None:
        update_data["investor_type"] = payload.investor_type
    if payload.interests is not None:
        update_data["interests"] = payload.interests
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")
    ok = firestore_service.update_user(uid, update_data)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to update profile")
    return {"status": "ok", "updated": list(update_data.keys())}


@router.get("/settings")
async def get_settings(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Return user app settings (AI behavior, notifications, privacy, display)."""
    uid = _resolve_uid(authorization, x_user_id)
    settings = firestore_service.get_user_settings(uid)
    return {"settings": settings or {}}


@router.put("/settings")
async def update_settings(
    payload: UserSettingsPayload,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Save user app settings."""
    uid = _resolve_uid(authorization, x_user_id)
    data = {k: v for k, v in payload.model_dump().items() if v is not None}
    ok = firestore_service.update_user_settings(uid, data)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to save settings")
    return {"status": "ok"}


@router.get("/me")
async def get_me(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Return current user (profile + root including onboarding). For Home and nav."""
    uid = _resolve_uid(authorization, x_user_id)
    user = firestore_service.get_user(uid)
    root = firestore_service.get_user_root(uid)
    if not user:
        return {"id": uid, "name": None, "email": None, "onboarding": None, "onboardingCompleted": False}
    onboarding = (root or {}).get("onboarding") or {}
    onboarding_completed = bool(onboarding.get("completedAt") or onboarding.get("answers") or (onboarding.get("interests") and onboarding.get("experience")))
    return {
        "id": user.get("id", uid),
        "name": user.get("name"),
        "email": user.get("email"),
        "onboarding": onboarding,
        "onboardingCompleted": onboarding_completed,
    }


class IdentityProfilePayload(BaseModel):
    fullName: str = Field(..., min_length=1, max_length=200)
    pan: Optional[str] = Field(None, pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]$")


class DeleteAccountRequest(BaseModel):
    password: Optional[str] = None
    confirmEmail: Optional[str] = None


@router.get("/identity-profile")
async def get_identity_profile(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Get user's identity profile used for document ownership verification."""
    uid = _resolve_uid(authorization, x_user_id)
    root = firestore_service.get_user_root(uid)
    profile = (root or {}).get("identityProfile")
    if not profile:
        return {"identityProfile": None}
    # Mask PAN for display: ABCDE****F
    pan = None
    if profile.get("pan"):
        decrypted = decrypt_value(profile["pan"])
        if decrypted and len(decrypted) >= 10:
            pan = decrypted[:5] + "****" + decrypted[-1]
    return {
        "identityProfile": {
            "fullName": profile.get("fullName"),
            "nameVariants": profile.get("nameVariants", []),
            "panMasked": pan,
            "profileSource": profile.get("profileSource"),
        }
    }


@router.put("/identity-profile")
async def update_identity_profile(
    payload: IdentityProfilePayload,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Set or update user's identity profile for document ownership verification."""
    uid = _resolve_uid(authorization, x_user_id)
    from datetime import datetime

    # Check if profile already exists to determine source
    root = firestore_service.get_user_root(uid)
    existing = (root or {}).get("identityProfile")
    if existing and existing.get("profileSource") == "auto_learned":
        source = "both"
    else:
        source = "explicit"

    profile_data = {
        "identityProfile": {
            "fullName": payload.fullName,
            "nameVariants": existing.get("nameVariants", []) if existing else [],
            "pan": encrypt_value(payload.pan) if payload.pan else (existing or {}).get("pan"),
            "profileSource": source,
            "lastUpdatedAt": datetime.utcnow().isoformat() + "Z",
        }
    }
    ok = firestore_service.update_user_root(uid, profile_data)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to save identity profile")
    return {"status": "ok", "profileSource": source}


@router.delete("/account")
async def delete_account(
    payload: DeleteAccountRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Request account deletion. 30-day grace period before data is purged."""
    uid = _resolve_uid(authorization, x_user_id)
    user = firestore_service.get_user(uid)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    stored_password = user.get("password", "")
    if stored_password:
        if not payload.password:
            raise HTTPException(status_code=400, detail="Password required to confirm deletion")
        from services.security_service import verify_password
        if not verify_password(payload.password, stored_password):
            raise HTTPException(status_code=401, detail="Incorrect password")
    else:
        if not payload.confirmEmail or payload.confirmEmail.lower() != user.get("email", "").lower():
            raise HTTPException(status_code=400, detail="Please confirm your email address to delete account")

    try:
        result = await data_deletion_service.schedule_deletion(uid)
        try:
            import asyncio
            from services.audit_service import AuditLogEntry, audit_service
            from datetime import datetime
            import uuid
            asyncio.create_task(audit_service.log(AuditLogEntry(
                event_type="account.deletion_scheduled",
                user_id=uid, ip_address="api", action="delete", result="success",
                timestamp=datetime.utcnow(), request_id=str(uuid.uuid4())[:8],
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
    uid = _resolve_uid(authorization, x_user_id)
    try:
        result = await data_deletion_service.cancel_deletion(uid)
        try:
            import asyncio
            from services.audit_service import AuditLogEntry, audit_service
            from datetime import datetime
            import uuid
            asyncio.create_task(audit_service.log(AuditLogEntry(
                event_type="account.deletion_cancelled",
                user_id=uid, ip_address="api", action="update", result="success",
                timestamp=datetime.utcnow(), request_id=str(uuid.uuid4())[:8],
            )))
        except Exception:
            pass
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============================================================================
# LLM token quota — per-user daily cost cap
# ============================================================================

@router.get("/llm-quota")
async def get_llm_quota(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    """Return today's LLM token quota status for the current user.

    Used by the mobile app to show usage percentage in settings + warn before
    hitting the hard cap. The cap itself is enforced inside services/llm_client.py
    on every call (via services/llm_quota.check_quota).
    """
    uid = _resolve_uid(authorization, x_user_id)
    return llm_quota_stats(uid)

