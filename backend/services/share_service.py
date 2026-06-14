"""
Share Service
=============
Firestore CRUD for shareable insight cards.
Handles: create share, get share, verify PIN, increment views, rate limiting.
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List

import bcrypt
from firebase_admin_setup import get_firestore_db
from services.share_card_types import get_card_type
from models.vault import (
    ShareDocument,
    ShareCardType,
    CreateShareResponse,
    VerifyPinResponse,
    ShareListItem,
)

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
        card_type: ShareCardType,
        pin: str,
        vault_data: Dict[str, Any],
    ) -> CreateShareResponse:
        """Create a new shareable card snapshot."""
        card_config = get_card_type(card_type.value if isinstance(card_type, ShareCardType) else card_type)

        # Extract public fields only
        public_snapshot: Dict[str, Any] = {}
        for field in card_config.public_fields:
            if isinstance(vault_data, dict):
                public_snapshot[field] = vault_data.get(field)

        # Hash PIN
        pin_hash = bcrypt.hashpw(pin.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")

        # Generate unique ID
        share_id = secrets.token_urlsafe(6)

        now = datetime.now(timezone.utc)
        doc = ShareDocument(
            card_type=card_type if isinstance(card_type, ShareCardType) else ShareCardType(card_type),
            public_snapshot=public_snapshot,
            detail_snapshot=vault_data,
            pin_hash=pin_hash,
            user_id=user_id,
            created_at=now,
            expires_at=now + timedelta(days=SHARE_EXPIRY_DAYS),
            view_count=0,
            pin_attempts={},
        )

        self.db.collection(self.collection).document(share_id).set(doc.model_dump())
        logger.info(f"[ShareService] Created share {share_id} for user {user_id}, type={card_type}")

        return CreateShareResponse(share_id=share_id, share_url=f"/share/{share_id}")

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

    def verify_pin(self, share_id: str, pin: str, client_ip: str) -> VerifyPinResponse:
        """Verify PIN with rate limiting."""
        data = self.get_share(share_id)
        if not data:
            return VerifyPinResponse(status="error", message="Share not found or expired.")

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
            return VerifyPinResponse(status="rate_limited", message="Too many attempts. Try again in 1 hour.")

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
            return VerifyPinResponse(status="ok", detail_data=data.get("detail_snapshot", {}))

        remaining = MAX_PIN_ATTEMPTS - (attempt_count + 1)
        return VerifyPinResponse(status="error", message=f"Incorrect PIN. {remaining} attempts remaining.")

    def delete_share(self, user_id: str, share_id: str) -> bool:
        """Delete a share. Only the creator can delete."""
        data = self.get_share(share_id)
        if not data or data.get("user_id") != user_id:
            return False
        self.db.collection(self.collection).document(share_id).delete()
        return True

    def list_user_shares(self, user_id: str) -> List[ShareListItem]:
        """List all shares created by a user."""
        docs = (
            self.db.collection(self.collection)
            .where("user_id", "==", user_id)
            .order_by("created_at", direction="DESCENDING")
            .limit(50)
            .stream()
        )
        results: List[ShareListItem] = []
        for doc in docs:
            d = doc.to_dict()
            results.append(ShareListItem(
                share_id=doc.id,
                card_type=d.get("card_type", "tax_readiness"),
                public_snapshot=d.get("public_snapshot", {}),
                created_at=d.get("created_at"),
                expires_at=d.get("expires_at"),
                view_count=d.get("view_count", 0),
            ))
        return results


share_service = ShareService()
