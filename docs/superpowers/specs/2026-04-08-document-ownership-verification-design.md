# Document Ownership Verification

**Date:** 2026-04-08
**Status:** Design approved, pending implementation

## Problem

The vault accepts any uploaded document without verifying it belongs to the authenticated user. A user can upload their friend's salary slip, sister's Form 16, or anyone else's financial documents — and the system treats them identically to the user's own documents. This causes:

- Incorrect net worth calculations (someone else's salary inflating yours)
- Wrong tax readiness summaries (Form 16 from a different PAN)
- Misleading cross-document reconciliation (TDS mismatch because docs are from different people)
- No visibility into which documents are actually yours vs. someone else's

## Solution Summary

Add a post-extraction ownership verification step that compares extracted identity fields (name, PAN) against the user's identity profile. Documents that don't match are accepted but tagged as "third_party", shown with a warning toast, given a badge in the vault, and excluded from personal financial insights.

## Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Block vs. warn | Warn + tag (not block) | Indian households commonly manage family finances together |
| Identity anchors | Name (fuzzy) + PAN (exact) | PAN appears on most Indian financial docs; name is universal |
| Profile source | Explicit + auto-learn | Belt and suspenders — user sets it, system confirms from docs |
| Name matching | Fuzzy (difflib.SequenceMatcher) | Handles Indian name inconsistencies without extra dependencies |
| Pipeline placement | Post-extraction (Phase 2.5) | Extraction already has the data; no extra LLM calls needed |
| Warning UX | Inline toast at upload + badge in vault | Non-intrusive, clear visibility |
| Third-party in insights | Excluded by default | Prevents wrong financial calculations |

## 1. Identity Profile

### Storage

New fields on the user's Firestore document (`users/{uid}`):

```
identityProfile: {
  fullName: string              // "Spoorthi Vishwanath" — set by user or auto-learned
  nameVariants: string[]        // ["Spoorthi V", "V Spoorthi"] — accumulated from verified docs
  pan: string                   // encrypted (AES-256), set by user or auto-learned
  profileSource: string         // "explicit" | "auto_learned" | "both"
  lastUpdatedAt: timestamp
}
```

### Population

- **Explicit:** User enters name + PAN in profile/settings via a new API endpoint (`PUT /api/user/identity-profile`)
- **Auto-learn:** If no identity profile exists when a document is parsed, the first document's extracted name + PAN become the anchor. User gets a confirmation message: "We've set your identity as [Name] (PAN: [masked]). You can change this in settings."
- **Variant accumulation:** Subsequent uploads that match (by PAN or fuzzy name) add new name formats to `nameVariants` for better future matching

### API Endpoint

```
PUT /api/user/identity-profile
Body: { fullName: string, pan?: string }
Response: { success: true, identityProfile: { ... } }
```

PAN is encrypted before storage using the existing `security_service.py` encryption.

## 2. Ownership Verification Engine

### New Service: `document_ownership_service.py`

Single public method:

```python
async def verify_ownership(uid: str, structured_data: dict) -> OwnershipResult
```

Returns:

```python
@dataclass
class OwnershipResult:
    status: str            # "self" | "third_party" | "unverified"
    confidence: float      # 0.0 - 1.0
    detected_name: str     # name found in document (or None)
    warning_message: str   # human-readable warning (or None)
```

### Matching Algorithm

```
1. Extract name + PAN from structuredData
   - Name fields: "name", "employeeName", "holderName", "accountHolderName",
     "insuredName", "policyholderName", "investorName", "applicantName"
   - PAN fields: "pan", "panNumber", "panOfHolder", "employeePan"

2. Fetch user's identityProfile from Firestore

3. If no profile exists:
   → Auto-learn: set this document's identity as the anchor
   → Return status="self", confidence=0.8
   → Send confirmation message to user

4. If profile exists:
   a. PAN check (if both available): exact match after decryption
      → Match → status="self", confidence=1.0 (strongest signal, done)
      → Mismatch → status="third_party", confidence=1.0 (definitive, done)

   b. Name check (if no PAN comparison possible):
      → Normalize: lowercase, strip whitespace, remove titles (Mr/Mrs/Dr/Shri/Smt)
      → Compare against fullName + all nameVariants
      → difflib.SequenceMatcher ratio >= 0.7 → "self"
      → Token overlap fallback: if >=50% of name tokens match → "self"
        (handles "Spoorthi V" vs "V Spoorthi Vishwanath")
      → Below both thresholds → "third_party"

   c. If neither name nor PAN extractable:
      → status="unverified", confidence=0.0

5. If match: add any new name variant to nameVariants list

6. Return OwnershipResult
```

### Name Normalization

```python
TITLE_PREFIXES = ["mr", "mrs", "ms", "dr", "shri", "smt", "kumari", "sri", "prof"]

def normalize_name(name: str) -> str:
    name = name.lower().strip()
    tokens = name.split()
    tokens = [t for t in tokens if t not in TITLE_PREFIXES]
    return " ".join(tokens)
```

### Fuzzy Match Implementation

Uses Python standard library `difflib.SequenceMatcher` — no new dependencies.

```python
from difflib import SequenceMatcher

def names_match(extracted: str, profile_name: str, variants: list[str]) -> tuple[bool, float]:
    candidates = [profile_name] + variants
    best_ratio = 0.0

    for candidate in candidates:
        ratio = SequenceMatcher(None, normalize_name(extracted), normalize_name(candidate)).ratio()
        best_ratio = max(best_ratio, ratio)

        # Token overlap fallback
        ext_tokens = set(normalize_name(extracted).split())
        cand_tokens = set(normalize_name(candidate).split())
        if ext_tokens and cand_tokens:
            overlap = len(ext_tokens & cand_tokens) / min(len(ext_tokens), len(cand_tokens))
            best_ratio = max(best_ratio, overlap)

    return best_ratio >= 0.7, best_ratio
```

## 3. Pipeline Integration

### Modified Pipeline Flow

```
Phase 0: Deduplication        (unchanged)
Phase 1: Classification       (unchanged)
Phase 2: Extraction            (unchanged)
Phase 2.5: Ownership Verify    ← NEW
Phase 3: Embedding             (unchanged)
Phase 4: Cross-doc linking     (unchanged)
```

### Phase 2.5 in `document_pipeline_service.py`

After extraction succeeds:

```python
# Phase 2.5: Ownership verification
ownership_result = await ownership_service.verify_ownership(uid, structured_data)
update_fields = {
    "ownershipStatus": ownership_result.status,
    "ownershipConfidence": ownership_result.confidence,
    "detectedOwnerName": encrypt(ownership_result.detected_name) if ownership_result.detected_name else None,
    "ownershipVerifiedAt": firestore.SERVER_TIMESTAMP,
}
# Update Firestore document
await vault_service.update_document(uid, doc_id, update_fields)
```

### Firestore Document — New Fields

Added to each vault document (`users/{uid}/vault_documents/{doc_id}`):

```
ownershipStatus: "self" | "third_party" | "unverified"
ownershipConfidence: float (0.0 - 1.0)
detectedOwnerName: string (encrypted)
ownershipVerifiedAt: timestamp
```

### API Response Change

The document status/detail endpoint includes ownership info:

```json
{
  "parseStatus": "completed",
  "ownershipStatus": "third_party",
  "ownershipWarning": "This document appears to belong to Priya Sharma, not Spoorthi Vishwanath.",
  "detectedOwnerName": "Priya Sharma"
}
```

The `ownershipWarning` field is only populated when `ownershipStatus == "third_party"`. The frontend uses this to display an inline toast notification.

## 4. Insights Exclusion

Third-party documents are excluded from all personal financial calculations by default.

### Affected Services

| Service | Change |
|---------|--------|
| `vault_insights_service.py` | Filter queries to `ownershipStatus == "self"` for net worth, tax readiness, cashflow |
| `vault_alerts_service.py` | Filter to `ownershipStatus == "self"` for insurance expiry, tax deadline alerts |
| `cross_document_intelligence_service.py` | Only cross-reference docs with same `ownershipStatus` |
| `vault_agent.py` / RAG queries | Add metadata filter `ownershipStatus: "self"` to Pinecone queries in `user_{uid}` namespace |

### Embedding Metadata

When documents are embedded in Phase 3, include `ownershipStatus` in Pinecone metadata so vector searches can filter:

```python
metadata = {
    ...existing_metadata,
    "ownershipStatus": ownership_result.status
}
```

## 5. Frontend Changes (Minimal)

### Upload Toast
When API response includes `ownershipWarning`, display an inline toast:
- Color: amber/warning
- Text: the `ownershipWarning` message
- Duration: persistent until dismissed (not auto-dismiss)

### Vault Document Card
When `ownershipStatus == "third_party"`, show a badge:
- Small tag/chip: "Third-party" in amber
- Tooltip: "This document belongs to [detectedOwnerName]"

### No separate tab/section needed — just the badge on the card is sufficient for v1.

## 6. Edge Cases

| Scenario | Behavior |
|----------|----------|
| First-ever upload, no profile | Auto-learn identity from document, tag as "self" |
| Document has no name/PAN fields (e.g., generic receipt) | Tag as "unverified" |
| User changes their name in profile after uploads | Existing docs NOT re-verified (future: add a "re-verify all" button) |
| Joint account bank statement (two names) | Extract primary holder name (first name field found); if multiple name fields exist in structuredData, match if any one matches user profile |
| Married name vs. maiden name | Fuzzy match may catch it; user can add variants manually |
| Same name, different PAN | PAN mismatch = "third_party" (PAN overrides name) |
| PAN matches but name is completely different | PAN match = "self" (PAN is authoritative) |

## 7. Files to Create/Modify

### New Files
- `backend/services/document_ownership_service.py` — ownership verification engine

### Modified Files
- `backend/services/document_pipeline_service.py` — add Phase 2.5
- `backend/services/document_vault_service.py` — support new fields
- `backend/models/vault.py` — add ownership fields to schema
- `backend/routes/vault.py` — include ownership in API responses
- `backend/routes/user.py` (or new) — identity profile endpoint
- `backend/services/vault_insights_service.py` — filter by ownership
- `backend/services/vault_alerts_service.py` — filter by ownership
- `backend/services/cross_document_intelligence_service.py` — filter by ownership
- `backend/services/document_embedder.py` — include ownershipStatus in metadata
- Frontend: upload handler (toast) + document card component (badge)

## 8. No New Dependencies

- Name matching: `difflib.SequenceMatcher` (Python standard library)
- Encryption: existing `security_service.py`
- Firestore: existing SDK
- No new pip packages required
