"""
Document ownership verification service.

Compares extracted identity fields (name, PAN) from parsed documents
against the user's identity profile. Tags documents as "self",
"third_party", or "unverified".

Runs as Phase 2.5 in the document pipeline — after extraction,
before embedding.
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from difflib import SequenceMatcher
from typing import Optional, List, Tuple

from services.security_service import encrypt_value, decrypt_value
from services.firestore_service import firestore_service

logger = logging.getLogger(__name__)

# Fields that may contain the document holder's name
NAME_FIELDS = [
    "name", "employeeName", "holderName", "accountHolderName",
    "insuredName", "policyholderName", "investorName", "applicantName",
    "borrowerName", "depositorName", "subscriberName",
]

# Fields that may contain the document holder's PAN
PAN_FIELDS = ["pan", "panNumber", "panOfHolder", "employeePan"]

# Title prefixes to strip during normalization
TITLE_PREFIXES = {"mr", "mrs", "ms", "dr", "shri", "smt", "kumari", "sri", "prof", "late"}


@dataclass
class OwnershipResult:
    status: str            # "self" | "third_party" | "unverified"
    confidence: float      # 0.0 - 1.0
    detected_name: Optional[str] = None
    warning_message: Optional[str] = None


def normalize_name(name: str) -> str:
    """Lowercase, strip whitespace, remove honorific prefixes."""
    name = name.lower().strip()
    # Remove dots (common in initials: "V." -> "v")
    name = name.replace(".", " ")
    tokens = name.split()
    tokens = [t for t in tokens if t not in TITLE_PREFIXES]
    return " ".join(tokens)


def names_match(extracted: str, profile_name: str, variants: List[str]) -> Tuple[bool, float]:
    """Fuzzy name comparison using SequenceMatcher + token overlap.

    Returns (is_match, best_score). Threshold: 0.7
    """
    candidates = [profile_name] + (variants or [])
    best_ratio = 0.0
    norm_extracted = normalize_name(extracted)

    if not norm_extracted:
        return False, 0.0

    for candidate in candidates:
        if not candidate:
            continue
        norm_candidate = normalize_name(candidate)
        if not norm_candidate:
            continue

        # SequenceMatcher ratio
        ratio = SequenceMatcher(None, norm_extracted, norm_candidate).ratio()
        best_ratio = max(best_ratio, ratio)

        # Token overlap fallback (handles reordering: "Spoorthi V" vs "V Spoorthi")
        ext_tokens = set(norm_extracted.split())
        cand_tokens = set(norm_candidate.split())
        if ext_tokens and cand_tokens:
            overlap = len(ext_tokens & cand_tokens) / min(len(ext_tokens), len(cand_tokens))
            best_ratio = max(best_ratio, overlap)

    return best_ratio >= 0.7, best_ratio


def _extract_name_from_data(structured_data: dict) -> Optional[str]:
    """Extract the document holder's name from structured data."""
    for field in NAME_FIELDS:
        value = structured_data.get(field)
        if value and isinstance(value, str) and len(value.strip()) > 1:
            return value.strip()
    return None


def _extract_pan_from_data(structured_data: dict) -> Optional[str]:
    """Extract PAN from structured data."""
    for field in PAN_FIELDS:
        value = structured_data.get(field)
        if value and isinstance(value, str) and len(value.strip()) >= 10:
            return value.strip().upper()
    return None


async def verify_ownership(uid: str, structured_data: dict) -> OwnershipResult:
    """Compare extracted identity fields against user's identity profile.

    Algorithm:
    1. Extract name + PAN from structuredData
    2. Fetch user's identityProfile from Firestore
    3. If no profile → auto-learn from this document
    4. If profile exists → PAN check (exact) then name check (fuzzy)
    5. If neither extractable → "unverified"
    """
    doc_name = _extract_name_from_data(structured_data)
    doc_pan = _extract_pan_from_data(structured_data)

    # Nothing to compare
    if not doc_name and not doc_pan:
        logger.info(f"No identity fields found in document for user {uid}, marking unverified")
        return OwnershipResult(status="unverified", confidence=0.0)

    # Fetch user profile
    user_root = firestore_service.get_user_root(uid)
    identity_profile = (user_root or {}).get("identityProfile")

    # Auto-learn: first document sets the anchor
    if not identity_profile:
        logger.info(f"No identity profile for user {uid}, auto-learning from document")
        new_profile = {
            "identityProfile": {
                "fullName": doc_name,
                "nameVariants": [],
                "pan": encrypt_value(doc_pan) if doc_pan else None,
                "profileSource": "auto_learned",
                "lastUpdatedAt": datetime.utcnow().isoformat() + "Z",
            }
        }
        firestore_service.update_user_root(uid, new_profile)
        return OwnershipResult(
            status="self",
            confidence=0.8,
            detected_name=doc_name,
        )

    # Profile exists — compare
    profile_name = identity_profile.get("fullName")
    profile_variants = identity_profile.get("nameVariants", [])
    profile_pan_encrypted = identity_profile.get("pan")

    # PAN check (strongest signal)
    if doc_pan and profile_pan_encrypted:
        profile_pan = decrypt_value(profile_pan_encrypted)
        if profile_pan and doc_pan.upper() == profile_pan.upper():
            # PAN matches — definitely self. Learn name variant if new.
            _maybe_add_name_variant(uid, doc_name, profile_name, profile_variants, identity_profile)
            return OwnershipResult(
                status="self",
                confidence=1.0,
                detected_name=doc_name,
            )
        else:
            # PAN mismatch — definitely third party
            user_name = profile_name or "you"
            return OwnershipResult(
                status="third_party",
                confidence=1.0,
                detected_name=doc_name,
                warning_message=f"This document appears to belong to {doc_name or 'someone else'}, not {user_name}.",
            )

    # Name check (fuzzy)
    if doc_name and profile_name:
        is_match, score = names_match(doc_name, profile_name, profile_variants)
        if is_match:
            _maybe_add_name_variant(uid, doc_name, profile_name, profile_variants, identity_profile)
            return OwnershipResult(
                status="self",
                confidence=round(score, 2),
                detected_name=doc_name,
            )
        else:
            user_name = profile_name or "you"
            return OwnershipResult(
                status="third_party",
                confidence=round(1.0 - score, 2),
                detected_name=doc_name,
                warning_message=f"This document appears to belong to {doc_name}, not {user_name}.",
            )

    # Have doc identity but can't compare (e.g. doc has PAN but profile doesn't)
    return OwnershipResult(status="unverified", confidence=0.0, detected_name=doc_name)


def _maybe_add_name_variant(
    uid: str,
    doc_name: Optional[str],
    profile_name: Optional[str],
    existing_variants: List[str],
    identity_profile: dict,
) -> None:
    """If the document name is a new variant, add it to the profile."""
    if not doc_name or not profile_name:
        return

    norm_doc = normalize_name(doc_name)
    norm_profile = normalize_name(profile_name)
    norm_variants = [normalize_name(v) for v in existing_variants]

    # Already known
    if norm_doc == norm_profile or norm_doc in norm_variants:
        return

    # New variant — add it
    updated_variants = existing_variants + [doc_name]
    firestore_service.update_user_root(uid, {
        "identityProfile.nameVariants": updated_variants,
        "identityProfile.lastUpdatedAt": datetime.utcnow().isoformat() + "Z",
    })
    logger.info(f"Added name variant '{doc_name}' for user {uid}")
