import logging
from typing import Optional

from fastapi import HTTPException, status

from config import settings

logger = logging.getLogger(__name__)


async def _verify_bearer(authorization: str) -> str:
    from routes.auth import get_current_user

    return await get_current_user(authorization)


async def resolve_vault_uid(
    authorization: Optional[str],
    x_user_id: Optional[str],
    requested_user_id: Optional[str],
) -> Optional[str]:
    """
    Resolve the vault identity for search.

    Production requires a verified Bearer token.
    Development allows X-User-Id fallback for local testing.
    """
    uid: Optional[str] = None

    if authorization:
        if not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid Authorization header",
            )
        uid = await _verify_bearer(authorization)
    elif settings.app_env == "development" and x_user_id and x_user_id.strip():
        uid = x_user_id.strip()

    if uid and requested_user_id and requested_user_id != uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="user_id does not match authenticated user",
        )

    return uid
