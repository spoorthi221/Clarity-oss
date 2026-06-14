import logging
from typing import Optional
from fastapi import HTTPException

logger = logging.getLogger(__name__)


def resolve_effective_user_id(
    requested_user_id: Optional[str],
    authenticated_uid: Optional[str],
) -> Optional[str]:
    """
    Derive the user id that backend persistence is allowed to use.
    - Anonymous requests cannot set user identity via payload.
    - Authenticated requests must not impersonate another user id.
    """
    if not authenticated_uid:
        return None

    if requested_user_id and requested_user_id != authenticated_uid:
        logger.error(
            f"[chat_identity] 403 MISMATCH: requested_user_id={requested_user_id!r} != authenticated_uid={authenticated_uid!r}"
        )
        raise HTTPException(status_code=403, detail="user_id does not match authenticated user")

    return authenticated_uid
