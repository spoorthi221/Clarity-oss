# Document Ownership Verification — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Verify that uploaded vault documents belong to the authenticated user by comparing extracted identity fields (name, PAN) against the user's identity profile, tagging mismatches as "third_party" and excluding them from personal financial insights.

**Architecture:** Post-extraction ownership check (Phase 2.5) in the document pipeline. A new `document_ownership_service.py` compares extracted name (fuzzy via difflib) and PAN (exact) against the user's identity profile stored on their Firestore user document. Third-party documents are accepted but tagged, warned about via API response, and excluded from insights/alerts/cross-doc intelligence.

**Tech Stack:** Python, FastAPI, Firestore, difflib (stdlib), existing security_service.py for encryption

**Spec:** `docs/superpowers/specs/2026-04-08-document-ownership-verification-design.md`

---

## File Structure

### New Files
| File | Responsibility |
|------|---------------|
| `backend/services/document_ownership_service.py` | Ownership verification engine: name normalization, fuzzy matching, PAN comparison, auto-learn |
| `backend/tests/test_document_ownership_service.py` | Unit tests for ownership verification |

### Modified Files
| File | Change |
|------|--------|
| `backend/models/vault.py` | Add `OwnershipStatus` enum, ownership fields to `VaultDocumentSchema`, `IdentityProfileSchema` model |
| `backend/routes/user.py` | Add `PUT /user/identity-profile` and `GET /user/identity-profile` endpoints |
| `backend/services/document_pipeline_service.py` | Insert Phase 2.5 ownership verification between parse and embed |
| `backend/routes/vault.py` | Include `ownershipStatus`, `ownershipWarning` in document API responses |
| `backend/services/vault_insights_service.py` | Filter `_get_parsed_documents()` to `ownershipStatus != "third_party"` |
| `backend/services/vault_alerts_service.py` | Filter `get_alerts()` to `ownershipStatus != "third_party"` |
| `backend/services/cross_document_intelligence_service.py` | Filter `_get_docs_by_type_and_fy()` to `ownershipStatus != "third_party"` |
| `backend/services/document_embedder.py` | Add `ownershipStatus` to Pinecone metadata |

---

## Task 1: Add Ownership Models to vault.py

**Files:**
- Modify: `backend/models/vault.py`

- [ ] **Step 1: Read current models file**

Read `backend/models/vault.py` to confirm current state before editing.

- [ ] **Step 2: Add OwnershipStatus enum and IdentityProfileSchema**

Add after the `ParseStatus` enum (around line 13) and before `VaultDocumentSchema`:

```python
class OwnershipStatus(str, Enum):
    SELF = "self"
    THIRD_PARTY = "third_party"
    UNVERIFIED = "unverified"


class IdentityProfileSchema(BaseModel):
    """User identity profile for document ownership verification."""
    fullName: Optional[str] = None
    nameVariants: List[str] = Field(default_factory=list)
    pan: Optional[str] = None  # encrypted
    profileSource: Optional[str] = None  # "explicit" | "auto_learned" | "both"
    lastUpdatedAt: Optional[datetime] = None
```

- [ ] **Step 3: Add ownership fields to VaultDocumentSchema**

Add these fields to `VaultDocumentSchema` after the `relatedDocuments` field (around line 80):

```python
    # Ownership verification
    ownershipStatus: Optional[str] = None  # "self" | "third_party" | "unverified"
    ownershipConfidence: Optional[float] = None
    detectedOwnerName: Optional[str] = None  # encrypted
    ownershipVerifiedAt: Optional[datetime] = None
```

- [ ] **Step 4: Commit**

```bash
git add backend/models/vault.py
git commit -m "feat(vault): add ownership status models and identity profile schema"
```

---

## Task 2: Create Document Ownership Service

**Files:**
- Create: `backend/services/document_ownership_service.py`

- [ ] **Step 1: Create the ownership service file**

Create `backend/services/document_ownership_service.py` with the full implementation:

```python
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
    from services.firestore_service import firestore_service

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
    from services.firestore_service import firestore_service
    updated_variants = existing_variants + [doc_name]
    firestore_service.update_user_root(uid, {
        "identityProfile.nameVariants": updated_variants,
        "identityProfile.lastUpdatedAt": datetime.utcnow().isoformat() + "Z",
    })
    logger.info(f"Added name variant '{doc_name}' for user {uid}")
```

- [ ] **Step 2: Commit**

```bash
git add backend/services/document_ownership_service.py
git commit -m "feat(vault): add document ownership verification service"
```

---

## Task 3: Write Tests for Ownership Service

**Files:**
- Create: `backend/tests/test_document_ownership_service.py`

- [ ] **Step 1: Create the test file**

```python
"""Tests for document ownership verification service."""

import pytest
from unittest.mock import patch, MagicMock
from services.document_ownership_service import (
    normalize_name,
    names_match,
    _extract_name_from_data,
    _extract_pan_from_data,
    verify_ownership,
    OwnershipResult,
)


class TestNormalizeName:
    def test_lowercase_and_strip(self):
        assert normalize_name("  SPOORTHI VISHWANATH  ") == "spoorthi vishwanath"

    def test_removes_title_prefixes(self):
        assert normalize_name("Mr. Rahul Sharma") == "rahul sharma"
        assert normalize_name("Smt Priya Devi") == "priya devi"
        assert normalize_name("Dr. Anand Kumar") == "anand kumar"
        assert normalize_name("Shri Ram Prasad") == "ram prasad"

    def test_removes_dots(self):
        assert normalize_name("V. Spoorthi") == "v spoorthi"

    def test_empty_string(self):
        assert normalize_name("") == ""

    def test_only_title(self):
        assert normalize_name("Mr.") == ""


class TestNamesMatch:
    def test_exact_match(self):
        matched, score = names_match("Spoorthi Vishwanath", "Spoorthi Vishwanath", [])
        assert matched is True
        assert score >= 0.99

    def test_case_insensitive(self):
        matched, _ = names_match("SPOORTHI VISHWANATH", "Spoorthi Vishwanath", [])
        assert matched is True

    def test_abbreviated_name(self):
        matched, _ = names_match("Spoorthi V", "Spoorthi Vishwanath", [])
        assert matched is True  # token overlap: "spoorthi" is shared

    def test_reordered_name(self):
        matched, _ = names_match("V Spoorthi", "Spoorthi V", [])
        assert matched is True  # token overlap handles reordering

    def test_variant_match(self):
        matched, _ = names_match("S. Vishwanath", "Spoorthi Vishwanath", ["S. Vishwanath"])
        assert matched is True

    def test_completely_different_name(self):
        matched, score = names_match("Priya Sharma", "Spoorthi Vishwanath", [])
        assert matched is False
        assert score < 0.7

    def test_with_title_prefix(self):
        matched, _ = names_match("Mr. Spoorthi Vishwanath", "Spoorthi Vishwanath", [])
        assert matched is True

    def test_empty_extracted(self):
        matched, score = names_match("", "Spoorthi", [])
        assert matched is False
        assert score == 0.0


class TestExtractNameFromData:
    def test_primary_name_field(self):
        assert _extract_name_from_data({"name": "Spoorthi"}) == "Spoorthi"

    def test_employee_name_field(self):
        assert _extract_name_from_data({"employeeName": "Spoorthi V"}) == "Spoorthi V"

    def test_priority_order(self):
        data = {"employeeName": "Employee", "name": "Primary"}
        assert _extract_name_from_data(data) == "Primary"  # "name" comes first in NAME_FIELDS

    def test_none_when_missing(self):
        assert _extract_name_from_data({"type": "form_16"}) is None

    def test_ignores_empty_strings(self):
        assert _extract_name_from_data({"name": "", "employeeName": "Actual"}) == "Actual"


class TestExtractPanFromData:
    def test_pan_field(self):
        assert _extract_pan_from_data({"pan": "ABCDE1234F"}) == "ABCDE1234F"

    def test_pan_number_field(self):
        assert _extract_pan_from_data({"panNumber": "abcde1234f"}) == "ABCDE1234F"

    def test_none_when_missing(self):
        assert _extract_pan_from_data({"type": "form_16"}) is None

    def test_ignores_short_values(self):
        assert _extract_pan_from_data({"pan": "ABC"}) is None


class TestVerifyOwnership:
    @pytest.mark.asyncio
    @patch("services.document_ownership_service.firestore_service")
    async def test_no_identity_fields_returns_unverified(self, mock_fs):
        result = await verify_ownership("user1", {"type": "form_16"})
        assert result.status == "unverified"
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    @patch("services.document_ownership_service.firestore_service")
    async def test_no_profile_auto_learns(self, mock_fs):
        mock_fs.get_user_root.return_value = {}
        mock_fs.update_user_root.return_value = True

        result = await verify_ownership("user1", {"name": "Spoorthi V", "pan": "ABCDE1234F"})

        assert result.status == "self"
        assert result.confidence == 0.8
        assert result.detected_name == "Spoorthi V"
        mock_fs.update_user_root.assert_called_once()

    @pytest.mark.asyncio
    @patch("services.document_ownership_service.firestore_service")
    @patch("services.document_ownership_service.decrypt_value")
    async def test_pan_match_returns_self(self, mock_decrypt, mock_fs):
        mock_fs.get_user_root.return_value = {
            "identityProfile": {
                "fullName": "Spoorthi Vishwanath",
                "nameVariants": [],
                "pan": "enc$encrypted_pan",
                "profileSource": "explicit",
            }
        }
        mock_decrypt.return_value = "ABCDE1234F"

        result = await verify_ownership("user1", {"name": "Spoorthi V", "pan": "ABCDE1234F"})

        assert result.status == "self"
        assert result.confidence == 1.0

    @pytest.mark.asyncio
    @patch("services.document_ownership_service.firestore_service")
    @patch("services.document_ownership_service.decrypt_value")
    async def test_pan_mismatch_returns_third_party(self, mock_decrypt, mock_fs):
        mock_fs.get_user_root.return_value = {
            "identityProfile": {
                "fullName": "Spoorthi",
                "nameVariants": [],
                "pan": "enc$encrypted_pan",
                "profileSource": "explicit",
            }
        }
        mock_decrypt.return_value = "ABCDE1234F"

        result = await verify_ownership("user1", {"name": "Priya Sharma", "pan": "ZZZZZ9999Z"})

        assert result.status == "third_party"
        assert result.confidence == 1.0
        assert "Priya Sharma" in result.warning_message

    @pytest.mark.asyncio
    @patch("services.document_ownership_service.firestore_service")
    async def test_name_fuzzy_match_returns_self(self, mock_fs):
        mock_fs.get_user_root.return_value = {
            "identityProfile": {
                "fullName": "Spoorthi Vishwanath",
                "nameVariants": [],
                "pan": None,
                "profileSource": "explicit",
            }
        }

        result = await verify_ownership("user1", {"name": "SPOORTHI VISHWANATH"})

        assert result.status == "self"

    @pytest.mark.asyncio
    @patch("services.document_ownership_service.firestore_service")
    async def test_name_mismatch_returns_third_party(self, mock_fs):
        mock_fs.get_user_root.return_value = {
            "identityProfile": {
                "fullName": "Spoorthi Vishwanath",
                "nameVariants": [],
                "pan": None,
                "profileSource": "explicit",
            }
        }

        result = await verify_ownership("user1", {"name": "Priya Sharma"})

        assert result.status == "third_party"
        assert "Priya Sharma" in result.warning_message
```

- [ ] **Step 2: Run tests to verify they pass**

```bash
cd /Users/spoorthiv/Desktop/Clarity && python -m pytest backend/tests/test_document_ownership_service.py -v
```

Expected: All tests PASS.

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_document_ownership_service.py
git commit -m "test(vault): add ownership verification service tests"
```

---

## Task 4: Add Identity Profile API Endpoints

**Files:**
- Modify: `backend/routes/user.py`

- [ ] **Step 1: Read current user.py**

Read `backend/routes/user.py` to confirm current state.

- [ ] **Step 2: Add IdentityProfilePayload model and endpoints**

Add after the existing imports (around line 10), add an import:

```python
from services.security_service import encrypt_value, decrypt_value
```

Add after the last endpoint (`get_me`, around line 177):

```python
class IdentityProfilePayload(BaseModel):
    fullName: str = Field(..., min_length=1, max_length=200)
    pan: Optional[str] = Field(None, pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]$")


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
```

- [ ] **Step 3: Commit**

```bash
git add backend/routes/user.py
git commit -m "feat(user): add identity profile GET/PUT endpoints"
```

---

## Task 5: Integrate Phase 2.5 into Pipeline

**Files:**
- Modify: `backend/services/document_pipeline_service.py`

- [ ] **Step 1: Read current pipeline service**

Read `backend/services/document_pipeline_service.py` lines 95-136 to confirm Phase 2 → Phase 3 boundary.

- [ ] **Step 2: Add ownership import at top of file**

Add to the imports section at the top of the file:

```python
from services.document_ownership_service import verify_ownership
```

- [ ] **Step 3: Insert Phase 2.5 between parse and embed**

In `run_post_classification_pipeline()`, after the parsing block ends (after `structured_data = {}` on line 113) and before `# Phase 3: Embedding` on line 116, insert:

```python
        # Phase 2.5: Ownership Verification
        try:
            ownership_result = await verify_ownership(uid, structured_data)
            ownership_fields = {
                "ownershipStatus": ownership_result.status,
                "ownershipConfidence": ownership_result.confidence,
                "ownershipVerifiedAt": datetime.utcnow().isoformat() + "Z",
            }
            if ownership_result.detected_name:
                from services.security_service import encrypt_value
                ownership_fields["detectedOwnerName"] = encrypt_value(ownership_result.detected_name)
            if ownership_result.warning_message:
                ownership_fields["ownershipWarning"] = ownership_result.warning_message
            document_vault_service.update_document(uid, doc_id, ownership_fields)
            logger.info(f"Ownership check for {doc_id}: {ownership_result.status} (confidence={ownership_result.confidence})")
        except Exception as own_err:
            logger.warning(f"Ownership verification failed for {doc_id} (non-fatal): {own_err}")
```

Also add `from datetime import datetime` to the imports if not already present.

- [ ] **Step 4: Pass ownershipStatus to embedder**

Modify the embedder call to include ownershipStatus. Right after the ownership verification block and before the `document_embedder.embed_document()` call, add ownership status to structured_data for the embedder:

```python
        # Include ownership in embedding metadata
        ownership_status = ownership_result.status if 'ownership_result' in dir() else "unverified"
```

Then in the `embed_document()` call, we'll handle this in Task 8 (embedder modification).

- [ ] **Step 5: Commit**

```bash
git add backend/services/document_pipeline_service.py
git commit -m "feat(vault): integrate Phase 2.5 ownership verification into pipeline"
```

---

## Task 6: Include Ownership in Vault API Responses

**Files:**
- Modify: `backend/routes/vault.py`

- [ ] **Step 1: Read the document detail/status endpoints in vault.py**

Read `backend/routes/vault.py` to find where document data is returned to the client — specifically the document detail endpoint and the upload status response.

- [ ] **Step 2: Add ownership fields to document responses**

Find the endpoint(s) that return individual document data (typically a GET `/document/{doc_id}` or similar). Ensure these fields are included in the response dict when present on the Firestore document:

```python
# In the document response construction, include:
"ownershipStatus": doc.get("ownershipStatus"),
"ownershipWarning": doc.get("ownershipWarning"),
"detectedOwnerName": doc.get("detectedOwnerName"),  # encrypted, frontend can display if decrypted
"ownershipConfidence": doc.get("ownershipConfidence"),
```

If the routes return `doc` directly from Firestore (common pattern), these fields will already be included automatically since Firestore returns all fields. In that case, just verify by reading the route and confirming documents are returned as-is.

- [ ] **Step 3: Commit**

```bash
git add backend/routes/vault.py
git commit -m "feat(vault): include ownership fields in document API responses"
```

---

## Task 7: Filter Insights by Ownership

**Files:**
- Modify: `backend/services/vault_insights_service.py`
- Modify: `backend/services/vault_alerts_service.py`
- Modify: `backend/services/cross_document_intelligence_service.py`

- [ ] **Step 1: Read vault_insights_service.py _get_parsed_documents method**

Read `backend/services/vault_insights_service.py` lines 17-23 to see the current filter.

- [ ] **Step 2: Add ownership filter to vault_insights_service.py**

Modify `_get_parsed_documents()` (line 17-23) to exclude third-party documents:

Change:
```python
    def _get_parsed_documents(self, uid: str) -> List[Dict[str, Any]]:
        """Fetch all completed documents with structuredData."""
        all_docs = document_vault_service.list_documents(uid)
        return [
            doc for doc in all_docs
            if doc.get("parseStatus") == "completed" and doc.get("structuredData")
        ]
```

To:
```python
    def _get_parsed_documents(self, uid: str) -> List[Dict[str, Any]]:
        """Fetch all completed documents with structuredData, excluding third-party."""
        all_docs = document_vault_service.list_documents(uid)
        return [
            doc for doc in all_docs
            if doc.get("parseStatus") == "completed"
            and doc.get("structuredData")
            and doc.get("ownershipStatus") != "third_party"
        ]
```

- [ ] **Step 3: Read vault_alerts_service.py get_alerts method**

Read `backend/services/vault_alerts_service.py` lines 23-57 to see how documents are fetched.

- [ ] **Step 4: Add ownership filter to vault_alerts_service.py**

In `get_alerts()`, find where documents are fetched (the `list_documents` call). Add a filter after fetching to exclude third-party:

After the line that fetches documents (e.g., `docs = document_vault_service.list_documents(uid)`), add:

```python
        docs = [d for d in docs if d.get("ownershipStatus") != "third_party"]
```

- [ ] **Step 5: Read cross_document_intelligence_service.py _get_docs_by_type_and_fy method**

Read `backend/services/cross_document_intelligence_service.py` lines 67-84.

- [ ] **Step 6: Add ownership filter to cross_document_intelligence_service.py**

In `_get_docs_by_type_and_fy()`, add the same filter after the existing `parseStatus` and `structuredData` checks. Find the list comprehension or filter and add:

```python
and doc.get("ownershipStatus") != "third_party"
```

- [ ] **Step 7: Commit**

```bash
git add backend/services/vault_insights_service.py backend/services/vault_alerts_service.py backend/services/cross_document_intelligence_service.py
git commit -m "feat(vault): exclude third-party documents from insights, alerts, and cross-doc intelligence"
```

---

## Task 8: Add Ownership to Embedding Metadata

**Files:**
- Modify: `backend/services/document_embedder.py`

- [ ] **Step 1: Read document_embedder.py metadata construction**

Read `backend/services/document_embedder.py` lines 50-61 to see current metadata.

- [ ] **Step 2: Add ownershipStatus to embed_document parameters and metadata**

In the `embed_document()` method signature, add an optional `ownership_status` parameter:

```python
def embed_document(self, uid, doc_id, structured_data, raw_text, precomputed_chunks=None, chunk_source="default", ownership_status="unverified"):
```

In the metadata dict construction (around line 50-61), add:

```python
            "ownershipStatus": ownership_status,
```

- [ ] **Step 3: Update the pipeline call to pass ownership_status**

In `document_pipeline_service.py`, update the `embed_document()` call to pass the ownership status. Modify the call (around line 121-128) to include:

```python
        document_embedder.embed_document(
            uid,
            doc_id,
            structured_data,
            raw_text,
            precomputed_chunks=precomputed_chunks,
            chunk_source=chunk_source,
            ownership_status=ownership_result.status if parse_result and 'ownership_result' in locals() else "unverified",
        )
```

- [ ] **Step 4: Commit**

```bash
git add backend/services/document_embedder.py backend/services/document_pipeline_service.py
git commit -m "feat(vault): include ownershipStatus in Pinecone embedding metadata"
```

---

## Task 9: Final Integration Test

- [ ] **Step 1: Run all existing tests to ensure no regressions**

```bash
cd /Users/spoorthiv/Desktop/Clarity && python -m pytest backend/tests/ -v --timeout=60 2>&1 | tail -30
```

Expected: All existing tests still pass.

- [ ] **Step 2: Run the ownership-specific tests**

```bash
cd /Users/spoorthiv/Desktop/Clarity && python -m pytest backend/tests/test_document_ownership_service.py -v
```

Expected: All ownership tests pass.

- [ ] **Step 3: Verify imports work end-to-end**

```bash
cd /Users/spoorthiv/Desktop/Clarity && python -c "from services.document_ownership_service import verify_ownership, OwnershipResult, normalize_name, names_match; print('All imports OK')"
```

Expected: `All imports OK`

- [ ] **Step 4: Final commit with all changes**

```bash
git status
```

If any uncommitted changes remain, stage and commit them.
