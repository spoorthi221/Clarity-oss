# LLM PII Protection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add regex-based PII masking to Clarity's chat pipeline so Indian PII (PAN, Aadhaar, bank accounts, etc.) is masked before reaching Claude and before reaching the user.

**Architecture:** A standalone `PIIFilterService` with compiled regex patterns for 9 Indian PII types. Integrated at two points in `react_agent.py`: input masking (after guardrails, before Claude) and output masking (in `check_output_guardrails`, before user). Audit logging via the existing `audit_service`.

**Tech Stack:** Python `re` module (compiled patterns), Pydantic-free (plain class), existing audit service

---

## File Structure

| File | Responsibility |
|---|---|
| `backend/services/pii_filter_service.py` (NEW) | `PIIFilterService` class — regex patterns, `mask_text()`, `has_pii()`, singleton |
| `backend/tests/test_pii_filter_service.py` (NEW) | Unit tests for all 9 patterns, masking, false positive avoidance |
| `backend/agent/react_agent.py` (MODIFY) | Add PII masking after input guardrails (~line 498, ~line 759) and in output guardrails (~line 291) |

---

### Task 1: PIIFilterService — Core Patterns + mask_text()

**Files:**
- Create: `backend/services/pii_filter_service.py`
- Create: `backend/tests/test_pii_filter_service.py`

- [ ] **Step 1: Write failing tests for PII detection and masking**

Create `backend/tests/test_pii_filter_service.py`:

```python
"""Tests for PII filter service."""
import pytest


# === PAN Tests ===

def test_pan_detected():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("My PAN is ABCDE1234F")
    assert "[PAN_" in masked
    assert "ABCDE1234F" not in masked
    assert len(detections) == 1
    assert detections[0]["type"] == "PAN"


def test_pan_mask_format():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("PAN: BXYPG5678K")
    assert "[PAN_***5678K]" in masked


def test_pan_multiple():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("PAN1: ABCDE1234F and PAN2: FGHIJ5678K")
    assert "ABCDE1234F" not in masked
    assert "FGHIJ5678K" not in masked
    assert len(detections) == 2


# === Aadhaar Tests ===

def test_aadhaar_with_spaces():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("Aadhaar: 1234 5678 9012")
    assert "[AADHAAR_" in masked
    assert "1234 5678 9012" not in masked
    assert detections[0]["type"] == "AADHAAR"


def test_aadhaar_with_dashes():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("Aadhaar: 1234-5678-9012")
    assert "[AADHAAR_" in masked


def test_aadhaar_no_separator():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("Aadhaar: 123456789012")
    assert "[AADHAAR_" in masked


def test_aadhaar_mask_format():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("ID: 1234 5678 9012")
    assert "[AADHAAR_****9012]" in masked


# === Credit Card Tests ===

def test_card_detected():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("Card: 4111 1111 1111 1234")
    assert "[CARD_" in masked
    assert "4111 1111 1111 1234" not in masked
    assert detections[0]["type"] == "CARD"


def test_card_mask_format():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("Card: 4111-1111-1111-1234")
    assert "[CARD_****1234]" in masked


# === Bank Account Tests ===

def test_bank_account_11_digits():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("Account: 12345678901")
    assert "[ACCT_" in masked
    assert detections[0]["type"] == "BANK_ACCOUNT"


def test_bank_account_17_digits():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("Account: 12345678901234567")
    assert "[ACCT_" in masked


def test_bank_account_mask_format():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("A/C: 00123456786789")
    assert "[ACCT_****6789]" in masked


# === False Positive Tests ===

def test_phone_number_not_masked():
    """10-digit phone numbers should NOT trigger bank account detection."""
    from services.pii_filter_service import pii_filter
    text = "Call me at 9876543210"
    masked, detections = pii_filter.mask_text(text)
    assert masked == text
    assert len(detections) == 0


def test_stock_price_not_masked():
    """Stock prices (4-5 digits) should NOT trigger any detection."""
    from services.pii_filter_service import pii_filter
    text = "NIFTY is at 22450 and SENSEX at 73200"
    masked, detections = pii_filter.mask_text(text)
    assert masked == text
    assert len(detections) == 0


def test_short_number_not_masked():
    """Numbers under 11 digits should not trigger bank account."""
    from services.pii_filter_service import pii_filter
    text = "Order ID: 1234567890"
    masked, detections = pii_filter.mask_text(text)
    # 10 digits — should not match bank account
    bank_detections = [d for d in detections if d["type"] == "BANK_ACCOUNT"]
    assert len(bank_detections) == 0


# === GSTIN Tests ===

def test_gstin_detected():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("GSTIN: 27AADCB2230M1ZT")
    assert "[GSTIN_" in masked
    assert "27AADCB2230M1ZT" not in masked


# === UAN Tests ===

def test_uan_with_keyword():
    """UAN should only match when preceded by keyword."""
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("UAN: 100123456789")
    assert "[UAN_" in masked
    assert detections[0]["type"] == "UAN"


def test_uan_epf_keyword():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("EPF 100123456789")
    assert "[UAN_" in masked


# === Passport Tests ===

def test_passport_detected():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("Passport: J1234567")
    assert "[PASSPORT_" in masked


# === Voter ID Tests ===

def test_voter_id_detected():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("EPIC: ABC1234567")
    assert "[VOTERID_" in masked


def test_voter_id_before_passport():
    """Voter ID (3 letters + 7 digits) should not be partially matched as passport."""
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("Voter ID: ABC1234567")
    types = [d["type"] for d in detections]
    assert "VOTERID" in types
    assert "PASSPORT" not in types


# === IFSC Conditional Tests ===

def test_ifsc_alone_not_masked():
    """IFSC by itself should NOT be masked (could be market context)."""
    from services.pii_filter_service import pii_filter
    text = "Bank: SBIN0001234"
    masked, detections = pii_filter.mask_text(text)
    ifsc_detections = [d for d in detections if d["type"] == "IFSC"]
    assert len(ifsc_detections) == 0


def test_ifsc_with_pan_both_masked():
    """IFSC should be masked when PAN is also present."""
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("PAN: ABCDE1234F, IFSC: SBIN0001234")
    types = [d["type"] for d in detections]
    assert "PAN" in types
    assert "IFSC" in types
    assert "SBIN0001234" not in masked


# === has_pii Tests ===

def test_has_pii_true():
    from services.pii_filter_service import pii_filter
    assert pii_filter.has_pii("My PAN is ABCDE1234F") is True


def test_has_pii_false():
    from services.pii_filter_service import pii_filter
    assert pii_filter.has_pii("What is NIFTY at today?") is False


# === Edge Cases ===

def test_empty_string():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("")
    assert masked == ""
    assert detections == []


def test_no_pii_unchanged():
    from services.pii_filter_service import pii_filter
    text = "Tell me about HDFC Bank stock performance"
    masked, detections = pii_filter.mask_text(text)
    assert masked == text
    assert detections == []


def test_multiple_pii_types():
    """Message with PAN + Aadhaar should mask both."""
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text(
        "PAN: ABCDE1234F and Aadhaar: 1234 5678 9012"
    )
    types = [d["type"] for d in detections]
    assert "PAN" in types
    assert "AADHAAR" in types
    assert "ABCDE1234F" not in masked
    assert "1234 5678 9012" not in masked


def test_detections_have_no_original_value():
    """Detections must never contain the raw PII value."""
    from services.pii_filter_service import pii_filter
    _, detections = pii_filter.mask_text("PAN: ABCDE1234F")
    for d in detections:
        assert "original" not in d
        assert "ABCDE1234F" not in str(d)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_pii_filter_service.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'services.pii_filter_service'`

- [ ] **Step 3: Implement PIIFilterService**

Create `backend/services/pii_filter_service.py`:

```python
"""
PII Filter Service
Regex-based detection and masking of Indian PII patterns.
Masks PAN, Aadhaar, bank accounts, cards, IFSC, UAN, passport, voter ID, GSTIN.
"""

import re
import logging
from typing import List, Dict, Tuple, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pattern definitions: (name, compiled_regex, mask_prefix, tail_length)
# Order matters: longer/more-specific patterns first to avoid partial matches.
# ---------------------------------------------------------------------------

_PATTERNS: List[Tuple[str, re.Pattern, str, int]] = []


def _add(name: str, pattern: str, prefix: str, tail: int, flags: int = 0) -> None:
    _PATTERNS.append((name, re.compile(pattern, flags), prefix, tail))


# GSTIN — 15 chars, very specific (check before PAN to avoid substring match)
_add("GSTIN", r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", "GSTIN", 4)

# Voter ID (EPIC) — 3 letters + 7 digits (check before passport)
_add("VOTERID", r"\b[A-Z]{3}\d{7}\b", "VOTERID", 4)

# PAN — 5 letters + 4 digits + 1 letter
_add("PAN", r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", "PAN", 5)

# Aadhaar — 12 digits with optional spaces/dashes
_add("AADHAAR", r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "AADHAAR", 4)

# Credit/Debit Card — 16 digits in groups of 4
_add("CARD", r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "CARD", 4)

# UAN — context-required: keyword + 12 digits
_add("UAN", r"(?:UAN|EPF|PF)[\s:]*(\d{12})\b", "UAN", 4, re.IGNORECASE)

# Bank Account — 11-18 digits (excludes phone numbers at 10)
_add("BANK_ACCOUNT", r"\b\d{11,18}\b", "ACCT", 4)

# Passport — 1 letter + 7 digits
_add("PASSPORT", r"\b[A-Z]\d{7}\b", "PASSPORT", 4)

# IFSC — conditional (only masked when other PII present)
# Not in _PATTERNS — handled separately
_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")


def _mask_value(raw: str, prefix: str, tail: int) -> str:
    """Build mask token: [PREFIX_***TAIL]"""
    # Strip spaces/dashes for tail extraction
    clean = re.sub(r"[\s-]", "", raw)
    tail_chars = clean[-tail:] if len(clean) >= tail else clean
    stars = "*" * max(len(clean) - tail, 3)
    return f"[{prefix}_{stars}{tail_chars}]"


class PIIFilterService:
    """Detect and mask Indian PII patterns in text."""

    def mask_text(self, text: str) -> Tuple[str, List[Dict]]:
        """Scan text for PII, replace with masked tokens.

        Returns:
            (masked_text, detections) where detections is a list of dicts
            with keys: type, masked, position. Never includes original value.
        """
        if not text:
            return text, []

        detections: List[Dict] = []
        result = text

        for name, pattern, prefix, tail in _PATTERNS:
            matches = list(pattern.finditer(result))
            if not matches:
                continue

            # Process matches in reverse order to preserve positions
            for match in reversed(matches):
                # For UAN pattern, the actual number is in group 1
                if name == "UAN" and match.lastindex and match.lastindex >= 1:
                    raw = match.group(1)
                    mask = _mask_value(raw, prefix, tail)
                    # Replace the whole match (keyword + number)
                    replacement = match.group(0).replace(raw, mask)
                    result = result[:match.start()] + replacement + result[match.end():]
                else:
                    raw = match.group(0)
                    mask = _mask_value(raw, prefix, tail)
                    result = result[:match.start()] + mask + result[match.end():]

                detections.append({
                    "type": name,
                    "masked": mask,
                    "position": (match.start(), match.end()),
                })

        # IFSC — conditional: only mask if other PII was already found
        if detections:
            ifsc_matches = list(_IFSC_RE.finditer(result))
            for match in reversed(ifsc_matches):
                raw = match.group(0)
                # Skip if this position was already masked (e.g., part of GSTIN)
                if raw.startswith("["):
                    continue
                mask = _mask_value(raw, "IFSC", 4)
                result = result[:match.start()] + mask + result[match.end():]
                detections.append({
                    "type": "IFSC",
                    "masked": mask,
                    "position": (match.start(), match.end()),
                })

        return result, detections

    def has_pii(self, text: str) -> bool:
        """Quick check — True if any PII pattern matches."""
        if not text:
            return False
        for _, pattern, _, _ in _PATTERNS:
            if pattern.search(text):
                return True
        return False


# Singleton
pii_filter = PIIFilterService()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_pii_filter_service.py -v`
Expected: All 28 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/pii_filter_service.py backend/tests/test_pii_filter_service.py
git commit -m "feat(security): add PIIFilterService with Indian PII regex masking"
```

---

### Task 2: Integrate PII Masking into Chat Input (react_agent.py)

**Files:**
- Modify: `backend/agent/react_agent.py:498` (after input guardrails, non-streaming path)
- Modify: `backend/agent/react_agent.py:759` (after input guardrails, streaming path)

- [ ] **Step 1: Add PII masking to the non-streaming chat() method**

In `backend/agent/react_agent.py`, after the input guardrails block (after line 497 — the `return` inside the `if guardrail_result == GuardrailResult.BLOCK:` block), insert:

```python
        # ---- STEP 1.5: PII Masking ----
        from services.pii_filter_service import pii_filter
        masked_message, pii_detections = pii_filter.mask_text(message)
        if pii_detections:
            try:
                import asyncio as _pii_asyncio
                from services.audit_service import AuditLogEntry, audit_service
                from datetime import datetime as _pii_dt
                import uuid as _pii_uuid
                _pii_asyncio.create_task(audit_service.log(AuditLogEntry(
                    event_type="security.pii_detected",
                    user_id=user_id,
                    ip_address="internal",
                    action="update",
                    result="success",
                    metadata={
                        "types": [d["type"] for d in pii_detections],
                        "direction": "input",
                        "count": len(pii_detections),
                    },
                    timestamp=_pii_dt.utcnow(),
                    request_id=str(_pii_uuid.uuid4())[:8],
                )))
            except Exception:
                pass  # Audit failure must never block chat
            logger.info(f"PII masked in input: {[d['type'] for d in pii_detections]}")
        message = masked_message
```

This goes BEFORE the response cache check (line 499) so the cache key uses the masked message.

- [ ] **Step 2: Add PII masking to the streaming chat_stream() method**

In `backend/agent/react_agent.py`, after the streaming input guardrails block (after line 759 — the `return` inside the `if guardrail_result == GuardrailResult.BLOCK:` block), insert the same PII masking block:

```python
        # ---- PII Masking (streaming path) ----
        from services.pii_filter_service import pii_filter
        masked_message, pii_detections = pii_filter.mask_text(message)
        if pii_detections:
            try:
                import asyncio as _pii_asyncio
                from services.audit_service import AuditLogEntry, audit_service
                from datetime import datetime as _pii_dt
                import uuid as _pii_uuid
                _pii_asyncio.create_task(audit_service.log(AuditLogEntry(
                    event_type="security.pii_detected",
                    user_id=user_id,
                    ip_address="internal",
                    action="update",
                    result="success",
                    metadata={
                        "types": [d["type"] for d in pii_detections],
                        "direction": "input",
                        "count": len(pii_detections),
                    },
                    timestamp=_pii_dt.utcnow(),
                    request_id=str(_pii_uuid.uuid4())[:8],
                )))
            except Exception:
                pass
            logger.info(f"PII masked in streaming input: {[d['type'] for d in pii_detections]}")
        message = masked_message
```

- [ ] **Step 3: Verify the module imports work**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "from services.pii_filter_service import pii_filter; print(pii_filter.has_pii('PAN ABCDE1234F'))"`
Expected: `True`

- [ ] **Step 4: Commit**

```bash
git add backend/agent/react_agent.py
git commit -m "feat(security): integrate PII masking into chat input pipeline"
```

---

### Task 3: Integrate PII Masking into Chat Output (react_agent.py)

**Files:**
- Modify: `backend/agent/react_agent.py:261-293` (check_output_guardrails function)

- [ ] **Step 1: Add PII masking as step 4 in check_output_guardrails()**

In `backend/agent/react_agent.py`, in the `check_output_guardrails()` function, AFTER the whitespace cleanup (line 291: `cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)`) and BEFORE the `return cleaned, metrics` (line 293), insert:

```python
    # 4. Mask any PII in response
    from services.pii_filter_service import pii_filter
    cleaned, output_pii = pii_filter.mask_text(cleaned)
    if output_pii:
        metrics["pii_masked_in_output"] = [d["type"] for d in output_pii]
```

Also update the docstring (line 267-270) to reflect the 4-step pipeline:

```python
    """
    Clean agent output. 4-step pipeline:
      1. Strip thinking blocks
      2. Strip tool preambles
      3. Append SEBI disclaimer
      4. Mask any PII in response

    Returns (cleaned_text, metrics_dict).
    """
```

- [ ] **Step 2: Verify existing tests still pass**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_pii_filter_service.py -v`
Expected: All 28 tests PASS

- [ ] **Step 3: Commit**

```bash
git add backend/agent/react_agent.py
git commit -m "feat(security): integrate PII masking into chat output guardrails"
```

---

### Task 4: Full Suite Verification

**Files:**
- No new files — verification only

- [ ] **Step 1: Run all PII filter tests**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_pii_filter_service.py -v`
Expected: All 28 tests PASS

- [ ] **Step 2: Run audit tests (regression check)**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_audit_service.py tests/test_audit_middleware.py -v`
Expected: All audit tests PASS

- [ ] **Step 3: Run pre-existing tests (regression check)**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -m pytest tests/test_router.py tests/test_storage_path_guard.py -v`
Expected: All PASS, 0 regressions

- [ ] **Step 4: Verify import chain works end-to-end**

Run: `cd /Users/spoorthiv/Desktop/Clarity/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

---

## Summary

| Task | What it produces | Files |
|---|---|---|
| 1 | PIIFilterService + 28 unit tests | `pii_filter_service.py`, `test_pii_filter_service.py` |
| 2 | Chat input PII masking + audit logging | `react_agent.py` (2 insertion points) |
| 3 | Chat output PII masking | `react_agent.py` (1 insertion point) |
| 4 | Full suite verification | No files — regression check |
