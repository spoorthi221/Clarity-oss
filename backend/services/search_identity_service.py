from typing import Optional

from fastapi import HTTPException, status

from config import settings
from routes.auth import get_current_user


async def resolve_search_uid(
    authorization: Optional[str],
    x_user_id: Optional[str],
    user_id: Optional[str],
) -> Optional[str]:
    """
    Resolve the effective user ID for /api/search.

    Security behavior:
    - If a Bearer token is present, it is the source of truth.
    - If an explicit user id is also supplied, it must match token uid.
    - Without a token, user-id override is only allowed in development.
    """
    requested_uid = (x_user_id or user_id or "").strip() or None

    if authorization and authorization.startswith("Bearer "):
        token_uid = await get_current_user(authorization)
        if requested_uid and requested_uid != token_uid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User ID does not match authenticated token",
            )
        return token_uid

    if requested_uid:
        if settings.app_env == "development":
            return requested_uid
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header required for vault search",
        )

    # Anonymous search still allowed for non-vault sources.
    return None
