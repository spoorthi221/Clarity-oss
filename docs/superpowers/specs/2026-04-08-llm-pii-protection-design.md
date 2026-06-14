# LLM PII Protection — Design Spec

**Date:** 2026-04-08
**Status:** Approved
**Scope:** Sub-project B of Clarity Security Hardening

---

## Goal

Prevent user PII from reaching Claude's API during chat interactions. When a user pastes a PAN, Aadhaar, bank account number, or other sensitive Indian identifier into chat, mask it before it reaches Claude. Also mask any PII Claude echoes back in responses.

This does NOT cover document extraction (accepted risk — extraction requires raw PII to parse documents correctly; encryption happens post-extraction).

---

## Approach: Standalone PIIFilterService

A dedicated service with regex-based detection of Indian PII patterns. Integrated into the existing chat agent flow at two points: input (before Claude) and output (before user).

---

## PII Patterns

| PII Type | Regex | Mask Format | Notes |
|---|---|---|---|
| PAN | `[A-Z]{5}[0-9]{4}[A-Z]` | `[PAN_***1234F]` (last 5 chars) | 10-char fixed format |
| Aadhaar | `\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b` | `[AADHAAR_****9012]` (last 4 digits) | 12 digits, may have spaces/dashes |
| Credit/Debit Card | `\b(?:\d{4}[\s-]?){3}\d{4}\b` | `[CARD_****1234]` (last 4 digits) | 16 digits grouped in 4s |
| Bank Account | `\b\d{11,18}\b` | `[ACCT_****6789]` (last 4 digits) | 11-18 digits; shorter numbers excluded to avoid false positives on prices/phones |
| IFSC | `[A-Z]{4}0[A-Z0-9]{6}` | `[IFSC_***1234]` (last 4 chars) | Only masked when co-occurring with another PII type in the same message |
| UAN (EPF) | `(?:UAN|EPF|PF)[\s:]*\d{12}` | `[UAN_****6789]` (last 4 digits) | Context-required: must be preceded by UAN/EPF/PF keyword |
| Passport | `[A-Z]\d{7}` | `[PASSPORT_***4567]` (last 4 chars) | 8-char format |
| Voter ID (EPIC) | `[A-Z]{3}\d{7}` | `[VOTERID_***4567]` (last 4 chars) | 10-char format |
| GSTIN | `\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]` | `[GSTIN_***M1ZT]` (last 4 chars) | 15-char format |

### False Positive Mitigation

- **Bank account (11-18 digits):** Threshold at 11 digits. Stock prices (4-5 digits), phone numbers (10 digits), and timestamps won't match.
- **IFSC:** Only masked when another PII type (PAN, Aadhaar, account) is also found in the same message. IFSC codes alone in market context are harmless.
- **UAN:** Context-required — must be preceded by "UAN", "EPF", or "PF" keyword.
- **PAN:** Fixed 10-char `AAAAA0000A` format is distinctive enough to avoid false positives with stock tickers (which are 2-5 uppercase chars).
- **Passport (`[A-Z]\d{7}`):** Could match some codes. Low risk — passport numbers rarely appear in finance chat. Must be checked AFTER Voter ID (`[A-Z]{3}\d{7}`) to avoid partial matches on the longer pattern.

---

## PIIFilterService

**File:** `backend/services/pii_filter_service.py`

```python
class PIIFilterService:
    def mask_text(self, text: str) -> tuple[str, list[dict]]:
        """Scan text, replace PII with masked tokens.
        Returns (masked_text, detections).
        detections = [{"type": "PAN", "masked": "[PAN_***1234F]", "position": (5, 15)}]
        """

    def has_pii(self, text: str) -> bool:
        """Quick boolean check — True if any PII pattern matches."""
```

**Behavior:**
- `mask_text()` applies all pattern regexes in sequence, replaces matches with masked tokens, returns the cleaned text and a list of detections
- Detections list never includes the original value — only the type, masked form, and position (for audit purposes, no PII in logs)
- `has_pii()` short-circuits on first match for performance
- Patterns are compiled once at class init (`re.compile` with flags)
- IFSC conditional: only triggers if the detections list already contains another PII type before IFSC check runs

**Singleton:** `pii_filter = PIIFilterService()`

---

## Integration Points

### Input: Before Claude (react_agent.py)

In `react_agent.py`, inside the `chat()` method, AFTER input guardrails pass (line ~488) and BEFORE the message is used to build context/call Claude (line ~514):

```python
# ---- STEP 1.5: PII Masking ----
from services.pii_filter_service import pii_filter
masked_message, pii_detections = pii_filter.mask_text(message)
if pii_detections:
    # Log PII detection via audit service (fire-and-forget)
    asyncio.create_task(audit_service.log(AuditLogEntry(
        event_type="security.pii_detected",
        user_id=user_id,
        ip_address="internal",
        action="update",
        result="success",
        metadata={"types": [d["type"] for d in pii_detections], "direction": "input", "count": len(pii_detections)},
        timestamp=datetime.utcnow(),
        request_id=str(uuid.uuid4())[:8],
    )))
message = masked_message  # Use masked version for all downstream processing
```

The masked message propagates to context_messages, Claude API call, and response cache key.

### Output: Before User (react_agent.py)

In `check_output_guardrails()` (line ~261), add PII masking as step 4 (after SEBI disclaimer, before returning):

```python
# 4. Mask any PII in response
from services.pii_filter_service import pii_filter
cleaned, _ = pii_filter.mask_text(cleaned)
```

This catches cases where Claude echoes back a PAN from vault document context or generates a realistic-looking PII pattern.

---

## Audit Integration

When PII is detected in input, emit an audit log entry:
- `event_type`: `"security.pii_detected"`
- `metadata.types`: list of PII types found (e.g., `["PAN", "AADHAAR"]`)
- `metadata.direction`: `"input"` or `"output"`
- `metadata.count`: number of PII instances masked
- No original values stored — only type counts

Uses the audit service built in Sub-project A.

---

## Files Changed

### New Files (1)

| File | Purpose |
|---|---|
| `backend/services/pii_filter_service.py` | `PIIFilterService` class with regex patterns, `mask_text()`, `has_pii()`, singleton |

### Modified Files (1)

| File | Change |
|---|---|
| `backend/agent/react_agent.py` | Add PII masking step after input guardrails (~line 498). Add PII masking step in `check_output_guardrails()` (~line 291). |

### Test Files (1)

| File | Purpose |
|---|---|
| `backend/tests/test_pii_filter_service.py` | Unit tests for detection, masking, false positive avoidance |

---

## Design Decisions

1. **Regex over LLM detection** — Indian PII formats are well-defined fixed patterns. Regex is faster, cheaper, deterministic, and doesn't send PII to an API to detect PII.

2. **Mask-and-proceed over block** — Users may legitimately reference their PAN when asking vault questions. Masking preserves the query intent while protecting the identifier.

3. **No original values in detections** — The detections list stores type, masked form, and position — never the raw value. This means audit logs and error messages are PII-free.

4. **IFSC conditional masking** — IFSC codes (`SBIN0001234`) look like market data codes. Only masking when another PII type co-occurs prevents false positives in market queries.

5. **11-digit bank account threshold** — Excludes phone numbers (10 digits) and stock prices (4-5 digits) while catching Indian bank accounts (11-17 digits typical).

6. **Document extraction excluded** — Extraction needs raw PII to parse it. The encrypt-after-extraction flow in `document_parser_service.py` is the right tradeoff. This is documented as an accepted risk.

---

## Out of Scope (v1)

- PII detection in document extraction pipeline (accepted risk)
- ML/LLM-based PII detection (regex covers Indian formats well)
- PII detection in multimodal inputs (images/PDFs sent to chat)
- User notification when PII is masked ("we masked your PAN for security")
- Configurable PII sensitivity levels

---

## Testing Strategy

- Unit tests for each PII pattern: valid match, edge cases, boundary values
- Unit tests for masking format: correct last-N chars preserved
- False positive tests: stock prices, phone numbers, timestamps, ticker symbols should NOT trigger
- IFSC conditional test: IFSC alone = no mask; IFSC + PAN = both masked
- UAN context test: bare 12-digit number = no mask; "UAN: 123456789012" = masked
- Integration test: full `mask_text()` with a message containing multiple PII types
- `has_pii()` test: returns True/False correctly
- Empty/short string edge cases
