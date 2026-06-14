"""Tests for document ownership verification service."""

import sys
from unittest.mock import MagicMock, patch

import pytest

# Mock heavy dependencies before importing the service under test
_mock_security = MagicMock()
_mock_security.encrypt_value = MagicMock(return_value="enc$encrypted")
_mock_security.decrypt_value = MagicMock(return_value="ABCDE1234F")
sys.modules.setdefault("services.security_service", _mock_security)

_mock_firestore = MagicMock()
sys.modules.setdefault("services.firestore_service", _mock_firestore)

from services.document_ownership_service import (  # noqa: E402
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
        matched, _ = names_match("Spoorthi Vishwanath", "Spoorthi Vishwanath Kumar", [])
        assert matched is True  # token overlap: "spoorthi" and "vishwanath" both shared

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
