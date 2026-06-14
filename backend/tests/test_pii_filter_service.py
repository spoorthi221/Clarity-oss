"""Tests for PII filter service."""
import pytest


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

def test_phone_number_not_masked():
    from services.pii_filter_service import pii_filter
    text = "Call me at 9876543210"
    masked, detections = pii_filter.mask_text(text)
    assert masked == text
    assert len(detections) == 0

def test_stock_price_not_masked():
    from services.pii_filter_service import pii_filter
    text = "NIFTY is at 22450 and SENSEX at 73200"
    masked, detections = pii_filter.mask_text(text)
    assert masked == text
    assert len(detections) == 0

def test_short_number_not_masked():
    from services.pii_filter_service import pii_filter
    text = "Order ID: 1234567890"
    masked, detections = pii_filter.mask_text(text)
    bank_detections = [d for d in detections if d["type"] == "BANK_ACCOUNT"]
    assert len(bank_detections) == 0

def test_gstin_detected():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("GSTIN: 27AADCB2230M1ZT")
    assert "[GSTIN_" in masked
    assert "27AADCB2230M1ZT" not in masked

def test_uan_with_keyword():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("UAN: 100123456789")
    assert "[UAN_" in masked
    assert detections[0]["type"] == "UAN"

def test_uan_epf_keyword():
    from services.pii_filter_service import pii_filter
    masked, _ = pii_filter.mask_text("EPF 100123456789")
    assert "[UAN_" in masked

def test_passport_detected():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("Passport: J1234567")
    assert "[PASSPORT_" in masked

def test_voter_id_detected():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("EPIC: ABC1234567")
    assert "[VOTERID_" in masked

def test_voter_id_before_passport():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("Voter ID: ABC1234567")
    types = [d["type"] for d in detections]
    assert "VOTERID" in types
    assert "PASSPORT" not in types

def test_ifsc_alone_not_masked():
    from services.pii_filter_service import pii_filter
    text = "Bank: SBIN0001234"
    masked, detections = pii_filter.mask_text(text)
    ifsc_detections = [d for d in detections if d["type"] == "IFSC"]
    assert len(ifsc_detections) == 0

def test_ifsc_with_pan_both_masked():
    from services.pii_filter_service import pii_filter
    masked, detections = pii_filter.mask_text("PAN: ABCDE1234F, IFSC: SBIN0001234")
    types = [d["type"] for d in detections]
    assert "PAN" in types
    assert "IFSC" in types
    assert "SBIN0001234" not in masked

def test_has_pii_true():
    from services.pii_filter_service import pii_filter
    assert pii_filter.has_pii("My PAN is ABCDE1234F") is True

def test_has_pii_false():
    from services.pii_filter_service import pii_filter
    assert pii_filter.has_pii("What is NIFTY at today?") is False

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
    from services.pii_filter_service import pii_filter
    _, detections = pii_filter.mask_text("PAN: ABCDE1234F")
    for d in detections:
        assert "original" not in d
        assert "ABCDE1234F" not in str(d)
