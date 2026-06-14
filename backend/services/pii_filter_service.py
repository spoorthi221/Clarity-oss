"""
PII Filter Service
Regex-based detection and masking of Indian PII patterns.
Masks PAN, Aadhaar, bank accounts, cards, IFSC, UAN, passport, voter ID, GSTIN.
"""

import re
import logging
from typing import List, Dict, Tuple, Optional

logger = logging.getLogger(__name__)

# (name, compiled_pattern, prefix, tail_shown, stars_count, flags)
# tail_shown  — how many trailing clean chars to display
# stars_count — how many '*' to prepend in the mask
_PATTERNS: List[Tuple[str, re.Pattern, str, int, int]] = []


def _add(
    name: str,
    pattern: str,
    prefix: str,
    tail: int,
    stars: int,
    flags: int = 0,
) -> None:
    _PATTERNS.append((name, re.compile(pattern, flags), prefix, tail, stars))


# Order matters: longer/more-specific patterns first
_add("GSTIN",       r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]",                       "GSTIN",    4, 4)
_add("VOTERID",     r"\b[A-Z]{3}\d{7}\b",                                                "VOTERID",  4, 4)
_add("PAN",         r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",                                       "PAN",      5, 3)
# CARD (16 digits) must precede AADHAAR (12 digits) so the first 12 digits of a card
# are not consumed by AADHAAR before the full 16-digit card is matched.
_add("CARD",        r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",                     "CARD",     4, 4)
# UAN must precede AADHAAR: the 12-digit UAN number would otherwise match AADHAAR.
_add("UAN",         r"(?:UAN|EPF|PF)[\s:]*(\d{12})\b",                                  "UAN",      4, 4, re.IGNORECASE)
# Negative lookahead ensures AADHAAR does not match when followed by more digits
# (which would indicate a card or bank account).
_add("AADHAAR",     r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}(?![\s-]?\d)",                      "AADHAAR",  4, 4)
_add("BANK_ACCOUNT",r"\b\d{11,18}\b",                                                    "ACCT",     4, 4)
_add("PASSPORT",    r"\b[A-Z]\d{7}\b",                                                   "PASSPORT", 4, 4)

_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")


def _mask_value(raw: str, prefix: str, tail: int, stars: int) -> str:
    """Return a masked token like [PREFIX_***TAIL]."""
    clean = re.sub(r"[\s-]", "", raw)
    tail_chars = clean[-tail:] if len(clean) >= tail else clean
    star_str = "*" * stars
    return f"[{prefix}_{star_str}{tail_chars}]"


class PIIFilterService:
    def mask_text(self, text: str) -> Tuple[str, List[Dict]]:
        """
        Scan *text* for Indian PII, replace each match with a safe token,
        and return (masked_text, detections).

        Detections contain: type, masked, position — never the original value.
        """
        if not text:
            return text, []

        detections: List[Dict] = []
        result = text

        for name, pattern, prefix, tail, stars in _PATTERNS:
            matches = list(pattern.finditer(result))
            if not matches:
                continue

            # Process in reverse to preserve string positions after replacements
            for match in reversed(matches):
                if name == "UAN" and match.lastindex and match.lastindex >= 1:
                    # UAN pattern captures the 12-digit number in group 1
                    raw = match.group(1)
                    mask = _mask_value(raw, prefix, tail, stars)
                    replacement = match.group(0).replace(raw, mask)
                    result = result[:match.start()] + replacement + result[match.end():]
                else:
                    raw = match.group(0)
                    mask = _mask_value(raw, prefix, tail, stars)
                    result = result[:match.start()] + mask + result[match.end():]

                detections.append({
                    "type": name,
                    "masked": mask,
                    "position": (match.start(), match.end()),
                })

        # IFSC is only masked when other PII is already present in the document
        if detections:
            ifsc_matches = list(_IFSC_RE.finditer(result))
            for match in reversed(ifsc_matches):
                raw = match.group(0)
                # Skip tokens that have already been replaced (they start with '[')
                if raw.startswith("["):
                    continue
                mask = _mask_value(raw, "IFSC", 4, 4)
                result = result[:match.start()] + mask + result[match.end():]
                detections.append({
                    "type": "IFSC",
                    "masked": mask,
                    "position": (match.start(), match.end()),
                })

        return result, detections

    def has_pii(self, text: str) -> bool:
        """Return True if *text* contains any detectable PII pattern."""
        if not text:
            return False
        for _, pattern, _, _, _ in _PATTERNS:
            if pattern.search(text):
                return True
        return False


pii_filter = PIIFilterService()
