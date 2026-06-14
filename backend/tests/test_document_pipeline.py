"""
Comprehensive tests for the document pipeline: classify -> parse -> embed -> link.

These services import heavy dependencies (Firebase, Anthropic, Pinecone,
sentence-transformers) at module level.  We mock everything at the module
level *before* importing the services under test.
"""

import sys
import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

import pytest

# ---------------------------------------------------------------------------
# Module-level mocks — must be installed BEFORE importing the services.
# ---------------------------------------------------------------------------

# Mock firebase_admin and its storage sub-module
_mock_firebase_admin = MagicMock()
_mock_firebase_storage = MagicMock()
_mock_firebase_admin.storage = _mock_firebase_storage
sys.modules.setdefault("firebase_admin", _mock_firebase_admin)
sys.modules.setdefault("firebase_admin.storage", _mock_firebase_storage)

# Mock google.cloud.firestore (needed by document_vault_service)
_mock_gc_firestore = MagicMock()
sys.modules.setdefault("google.cloud", MagicMock())
sys.modules.setdefault("google.cloud.firestore", _mock_gc_firestore)

# Mock firebase_admin_setup (used by document_vault_service)
_mock_firebase_admin_setup = MagicMock()
_mock_firebase_admin_setup.get_firestore_db.return_value = MagicMock()
sys.modules.setdefault("firebase_admin_setup", _mock_firebase_admin_setup)

# Mock anthropic (used by classifier and parser)
_mock_anthropic_module = MagicMock()
sys.modules.setdefault("anthropic", _mock_anthropic_module)

# Mock pypdf (used by classifier for PDF truncation)
sys.modules.setdefault("pypdf", MagicMock())

# Mock docling and docling_core (used by parser)
sys.modules.setdefault("docling", MagicMock())
sys.modules.setdefault("docling.datamodel", MagicMock())
sys.modules.setdefault("docling.datamodel.base_models", MagicMock())
sys.modules.setdefault("docling.datamodel.pipeline_options", MagicMock())
sys.modules.setdefault("docling.document_converter", MagicMock())
sys.modules.setdefault("docling_core", MagicMock())
sys.modules.setdefault("docling_core.transforms", MagicMock())
sys.modules.setdefault("docling_core.transforms.chunker", MagicMock())

# Mock pipeline modules (used by document_embedder)
_mock_pinecone_upserter = MagicMock()
_mock_embedder_module = MagicMock()
sys.modules.setdefault("pipeline", MagicMock())
sys.modules.setdefault("pipeline.pinecone_upserter", _mock_pinecone_upserter)
sys.modules.setdefault("pipeline.embedder", _mock_embedder_module)

# Mock sentence_transformers
sys.modules.setdefault("sentence_transformers", MagicMock())

# Mock pydantic_settings (used by config.py)
sys.modules.setdefault("pydantic_settings", MagicMock())

# Mock config.settings with required attributes
_mock_settings = MagicMock()
_mock_settings.anthropic_api_key = "test-key"
_mock_settings.llm_model = "claude-sonnet-4-6"
_mock_settings.llm_model_light = "claude-haiku-4-5-20251001"
_mock_config = MagicMock()
_mock_config.settings = _mock_settings
sys.modules.setdefault("config", _mock_config)

# Mock security service (used by parser for PII encryption)
_mock_security = MagicMock()
_mock_security.encrypt_pii_fields = lambda data: data  # pass-through
_mock_security.encrypt_value = lambda v: v  # pass-through
sys.modules.setdefault("services.security_service", _mock_security)

# Mock gamification_service
_mock_gamification_module = MagicMock()
sys.modules.setdefault("services.gamification_service", _mock_gamification_module)

# Now we can safely import
from services.document_classifier_service import DocumentClassifierService
from services.document_parser_service import DocumentParserService, ParsedDocumentResult
from services.document_embedder import DocumentEmbedderService
from services.document_pipeline_service import DocumentPipelineService
from services.retry_utils import retry_async, _is_transient_error


# ===========================================================================
# Fixtures
# ===========================================================================

@pytest.fixture
def classifier():
    """Fresh classifier with mocked Anthropic client."""
    svc = DocumentClassifierService.__new__(DocumentClassifierService)
    svc.client = AsyncMock()
    svc.model = "claude-haiku-4-5-20251001"
    return svc


@pytest.fixture
def parser():
    """Fresh parser with mocked Anthropic client."""
    svc = DocumentParserService.__new__(DocumentParserService)
    svc.client = AsyncMock()
    svc.model = "claude-sonnet-4-6"
    return svc


@pytest.fixture
def embedder():
    """Fresh embedder with mocked Pinecone and Embedder."""
    svc = DocumentEmbedderService.__new__(DocumentEmbedderService)
    svc.upserter = MagicMock()
    svc.upserter.index = MagicMock()
    svc.embedder = MagicMock()
    # Return a 384-dim zero vector for every embed call
    svc.embedder.embed_text.return_value = [0.0] * 384
    return svc


@pytest.fixture
def pipeline():
    """Fresh pipeline service."""
    return DocumentPipelineService()


# ===========================================================================
# 1. Classification Tests
# ===========================================================================

class TestClassification:
    """Tests for DocumentClassifierService._map_to_taxonomy and classify_document."""

    def test_classify_form16(self, classifier):
        """form_16 -> Tax Documents collection, Form 16 folder."""
        classification = {
            "documentType": "form_16",
            "category": "Tax Documents",
            "subcategory": "Form 16",
            "confidence": 0.95,
            "tags": ["tax", "salary"],
            "summary": "Form 16 from employer"
        }
        key, name, folder = classifier._map_to_taxonomy(classification)
        assert key == "tax"
        assert name == "Tax Documents"
        assert folder == "Form 16"

    def test_classify_bank_statement(self, classifier):
        """bank_statement -> Banking collection, Statements folder."""
        classification = {
            "documentType": "bank_statement",
            "category": "Banking",
            "subcategory": "Statements",
        }
        key, name, folder = classifier._map_to_taxonomy(classification)
        assert key == "banking"
        assert name == "Banking"
        assert folder == "Statements"

    def test_classify_insurance_policy(self, classifier):
        """insurance_policy -> Insurance collection."""
        classification = {
            "documentType": "insurance_policy",
            "category": "Insurance",
            "subcategory": "Health Insurance",
        }
        key, name, folder = classifier._map_to_taxonomy(classification)
        assert key == "insurance"
        assert name == "Insurance"
        assert folder == "Health Insurance"

    def test_classify_pan_card(self, classifier):
        """pan_card -> Identity & KYC collection, PAN folder."""
        classification = {
            "documentType": "pan_card",
            "category": "Identity & KYC",
            "subcategory": "PAN",
        }
        key, name, folder = classifier._map_to_taxonomy(classification)
        assert key == "identity"
        assert name == "Identity & KYC"
        assert folder == "PAN"

    def test_classify_rejected_non_financial(self, classifier):
        """REJECTED_NON_FINANCIAL returns 'other' via type_to_key fallback
        (the category won't match anything in CATEGORY_TO_KEY)."""
        classification = {
            "documentType": "REJECTED_NON_FINANCIAL",
            "category": "",
            "subcategory": "",
        }
        key, name, folder = classifier._map_to_taxonomy(classification)
        # 'REJECTED_NON_FINANCIAL' not in type_to_key, so falls to default 'other'
        assert key == "other"

    def test_taxonomy_fallback_to_first_folder(self, classifier):
        """When subcategory is not in the valid folders list, default to folders[0]."""
        classification = {
            "documentType": "form_16",
            "category": "Tax Documents",
            "subcategory": "Nonexistent Folder",
        }
        key, name, folder = classifier._map_to_taxonomy(classification)
        assert key == "tax"
        # folders[0] for tax is "ITR Returns"
        assert folder == "ITR Returns"

    def test_taxonomy_case_insensitive_fallback(self, classifier):
        """Category matching should work case-insensitively."""
        classification = {
            "documentType": "bank_statement",
            "category": "banking",  # lowercase, not exact match
            "subcategory": "Statements",
        }
        key, name, folder = classifier._map_to_taxonomy(classification)
        assert key == "banking"
        assert name == "Banking"

    def test_taxonomy_infer_from_document_type(self, classifier):
        """When category is missing/wrong, infer collection_key from documentType."""
        classification = {
            "documentType": "epf_statement",
            "category": "WRONG CATEGORY",
            "subcategory": "EPF / UAN",
        }
        key, name, folder = classifier._map_to_taxonomy(classification)
        assert key == "investments"
        assert name == "Investments"
        assert folder == "EPF / UAN"

    @pytest.mark.asyncio
    async def test_classification_updates_firestore(self, classifier):
        """classify_document should update Firestore with classification metadata."""
        # Mock _classify_with_llm to return a known classification
        classifier._classify_with_llm = AsyncMock(return_value={
            "documentType": "form_16",
            "category": "Tax Documents",
            "subcategory": "Form 16",
            "confidence": 0.95,
            "tags": ["tax", "tds"],
            "summary": "Annual TDS certificate",
        })

        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True
        mock_vault.get_or_create_collection.return_value = "col_tax_123"
        mock_vault.get_or_create_folder.return_value = "fol_f16_456"

        mock_gamification = MagicMock()
        mock_gamification.award_upload_points.return_value = {"points": 10}

        mock_bucket = MagicMock()
        mock_blob = MagicMock()
        mock_blob.download_as_bytes.return_value = b"fake pdf bytes"
        mock_bucket.blob.return_value = mock_blob

        with patch("services.document_classifier_service.document_vault_service", mock_vault), \
             patch("services.document_classifier_service.gamification_service", mock_gamification), \
             patch("services.document_classifier_service.storage") as mock_storage, \
             patch("services.document_classifier_service.ensure_user_scoped_storage_path", return_value="vault/uid1/doc.pdf"):
            mock_storage.bucket.return_value = mock_bucket

            result = await classifier.classify_document("uid1", "doc1", "vault/uid1/doc.pdf", "application/pdf")

        # Verify Firestore update was called with correct fields
        update_calls = mock_vault.update_document.call_args_list
        # First call: set parseStatus to classifying
        assert update_calls[0][0] == ("uid1", "doc1", {"parseStatus": "classifying"})
        # Second call: classification metadata
        second_update = update_calls[1][0][2]
        assert second_update["documentType"] == "form_16"
        assert second_update["collectionId"] == "col_tax_123"
        assert second_update["folderId"] == "fol_f16_456"
        assert second_update["autoClassified"] is True
        assert second_update["parseStatus"] == "extracting"
        assert second_update["tags"] == ["tax", "tds"]
        assert second_update["summary"] == "Annual TDS certificate"

    @pytest.mark.asyncio
    async def test_classify_document_returns_merged_result(self, classifier):
        """classify_document returns classification dict merged with collection/folder IDs."""
        classifier._classify_with_llm = AsyncMock(return_value={
            "documentType": "salary_slip",
            "category": "Financial Statements",
            "subcategory": "Mutual Funds",
            "confidence": 0.8,
            "tags": ["salary"],
            "summary": "Monthly salary slip",
        })

        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True
        mock_vault.get_or_create_collection.return_value = "col_fin"
        mock_vault.get_or_create_folder.return_value = "fol_mf"

        mock_bucket = MagicMock()
        mock_blob = MagicMock()
        mock_blob.download_as_bytes.return_value = b"salary bytes"
        mock_bucket.blob.return_value = mock_blob

        with patch("services.document_classifier_service.document_vault_service", mock_vault), \
             patch("services.document_classifier_service.gamification_service", MagicMock()), \
             patch("services.document_classifier_service.storage") as mock_storage, \
             patch("services.document_classifier_service.ensure_user_scoped_storage_path", return_value="vault/uid1/slip.pdf"):
            mock_storage.bucket.return_value = mock_bucket
            result = await classifier.classify_document("uid1", "doc2", "vault/uid1/slip.pdf", "application/pdf")

        assert result["collectionId"] == "col_fin"
        assert result["folderId"] == "fol_mf"
        assert result["documentType"] == "salary_slip"


# ===========================================================================
# 2. Financial Year Inference Tests
# ===========================================================================

class TestFinancialYearInference:
    """Tests for DocumentParserService._infer_financial_year (static method)."""

    def test_fy_from_assessment_year(self):
        """assessmentYear='2025-26' -> FY '2024-25'."""
        data = {"assessmentYear": "2025-26"}
        assert DocumentParserService._infer_financial_year(data) == "2024-25"

    def test_fy_from_year_month_after_march(self):
        """year=2024, month=8 (August) -> FY '2024-25'."""
        data = {"year": 2024, "month": "8"}
        assert DocumentParserService._infer_financial_year(data) == "2024-25"

    def test_fy_from_year_month_before_april(self):
        """year=2025, month=1 (January) -> FY '2024-25'."""
        data = {"year": 2025, "month": "1"}
        assert DocumentParserService._infer_financial_year(data) == "2024-25"

    def test_fy_from_direct_field(self):
        """Direct financialYear field is returned as-is."""
        data = {"financialYear": "2023-24"}
        assert DocumentParserService._infer_financial_year(data) == "2023-24"

    def test_fy_from_month_name(self):
        """Month as name string: 'march' with year 2025 -> FY '2024-25'."""
        data = {"year": 2025, "month": "march"}
        assert DocumentParserService._infer_financial_year(data) == "2024-25"

    def test_fy_none_when_no_data(self):
        """Returns None when no relevant fields exist."""
        data = {"employer": "Acme Corp"}
        assert DocumentParserService._infer_financial_year(data) is None


# ===========================================================================
# 3. Embedding Tests
# ===========================================================================

class TestEmbedding:
    """Tests for DocumentEmbedderService._chunk_document and embed_document."""

    def test_chunk_structured_data(self, embedder):
        """First chunk should be JSON-formatted structured data summary."""
        structured = {"type": "form_16", "employer": "Acme Corp", "tds": 50000}
        chunks = embedder._chunk_document(structured, "")
        assert len(chunks) >= 1
        assert chunks[0]["kind"] == "structured_data"
        assert "Document Structured Data Summary:" in chunks[0]["text"]
        assert "Acme Corp" in chunks[0]["text"]

    def test_chunk_raw_text_windows(self, embedder):
        """2500 chars of raw text -> 3+ windows (1000 char, 200 overlap)."""
        raw_text = "a" * 2500
        chunks = embedder._chunk_document({"type": "generic"}, raw_text)

        # First chunk is always structured_data
        raw_chunks = [c for c in chunks if c["kind"] == "raw_text_window"]
        # window size=1000, step=800 -> ceil(2500/800) = 4 windows (positions 0,800,1600,2400)
        assert len(raw_chunks) >= 3
        for c in raw_chunks:
            assert c["kind"] == "raw_text_window"

    def test_chunk_with_docling_chunks(self, embedder):
        """Precomputed chunks used instead of raw text windows."""
        precomputed = ["chunk one text", "chunk two text", "chunk three text"]
        chunks = embedder._chunk_document({"type": "form_16"}, "some raw text", precomputed_chunks=precomputed)

        docling_chunks = [c for c in chunks if c["kind"] == "docling_chunk"]
        assert len(docling_chunks) == 3
        assert docling_chunks[0]["text"] == "chunk one text"
        # No raw_text_window chunks when precomputed are provided
        raw_chunks = [c for c in chunks if c["kind"] == "raw_text_window"]
        assert len(raw_chunks) == 0

    def test_embed_calls_pinecone_with_correct_namespace(self, embedder):
        """embed_document upserts to Pinecone with namespace=user_{uid}."""
        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True

        with patch("services.document_embedder.document_vault_service", mock_vault):
            embedder.embed_document(
                uid="abc123",
                doc_id="doc_99",
                structured_data={"type": "pan_card", "panNumber": "ABCDE1234F"},
                raw_text="Some raw text",
            )

        # Verify Pinecone upsert called with correct namespace
        upsert_calls = embedder.upserter.index.upsert.call_args_list
        assert len(upsert_calls) >= 1
        for call in upsert_calls:
            assert call.kwargs.get("namespace") == "user_abc123" or \
                   call[1].get("namespace") == "user_abc123"

    def test_embed_empty_text_still_embeds_structured(self, embedder):
        """Even with empty raw text, structured data chunk is embedded."""
        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True

        with patch("services.document_embedder.document_vault_service", mock_vault):
            embedder.embed_document(
                uid="user1",
                doc_id="doc_empty",
                structured_data={"type": "receipt", "amount": 500},
                raw_text="",
            )

        # At least 1 chunk (structured data) should be embedded
        upsert_calls = embedder.upserter.index.upsert.call_args_list
        assert len(upsert_calls) >= 1
        vectors = upsert_calls[0][1]["vectors"]
        assert len(vectors) >= 1
        assert vectors[0]["id"] == "doc_empty_chunk_0"


# ===========================================================================
# 4. Pipeline Orchestration Tests
# ===========================================================================

class TestPipelineOrchestration:
    """Tests for DocumentPipelineService.run_document_pipeline."""

    @pytest.mark.asyncio
    async def test_pipeline_happy_path(self, pipeline):
        """classify -> parse -> embed -> link: full happy path."""
        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True
        mock_vault.get_document.return_value = {
            "id": "doc1",
            "documentType": "form_16",
            "financialYear": "2024-25",
            "extractedText": "",
        }
        mock_vault.list_documents.return_value = []  # no docs for linking
        mock_vault.db = MagicMock()

        mock_classifier = AsyncMock()
        mock_classifier.classify_document.return_value = {
            "documentType": "form_16",
            "collectionId": "col1",
            "folderId": "fol1",
        }

        mock_parser = AsyncMock()
        mock_parser.parse_document.return_value = ParsedDocumentResult(
            structured_data={"type": "form_16", "employer": "Acme"},
            raw_text="Form 16 content text",
            chunks=["chunk1", "chunk2"],
            parser_engine="docling+claude",
        )

        mock_embedder = MagicMock()

        with patch("services.document_pipeline_service.document_vault_service", mock_vault), \
             patch("services.document_pipeline_service.document_classifier_service", mock_classifier), \
             patch("services.document_pipeline_service.document_parser_service", mock_parser), \
             patch("services.document_pipeline_service.document_embedder", mock_embedder), \
             patch("services.document_pipeline_service.ensure_user_scoped_storage_path", return_value="vault/uid1/f16.pdf"), \
             patch("services.document_pipeline_service.retry_async", side_effect=_passthrough_retry):

            await pipeline.run_document_pipeline("uid1", "doc1", "vault/uid1/f16.pdf", "application/pdf")

        # Verify classify was called
        mock_classifier.classify_document.assert_called_once_with("uid1", "doc1", "vault/uid1/f16.pdf", "application/pdf")
        # Verify parse was called (documentType != "unknown")
        mock_parser.parse_document.assert_called_once()
        # Verify embed was called
        mock_embedder.embed_document.assert_called_once()

    @pytest.mark.asyncio
    async def test_pipeline_rejection_marks_document_rejected(self, pipeline):
        """REJECTED_NON_FINANCIAL -> vault.update_document sets parseStatus 'rejected'."""
        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True

        mock_classifier = AsyncMock()
        mock_classifier.classify_document.return_value = {
            "documentType": "REJECTED_NON_FINANCIAL",
            "financialRelevance": "REJECTED",
            "rejectionReason": "This is a meme, not a financial document",
        }

        with patch("services.document_pipeline_service.document_vault_service", mock_vault), \
             patch("services.document_pipeline_service.document_classifier_service", mock_classifier), \
             patch("services.document_pipeline_service.document_parser_service", AsyncMock()), \
             patch("services.document_pipeline_service.document_embedder", MagicMock()), \
             patch("services.document_pipeline_service.ensure_user_scoped_storage_path", return_value="vault/uid1/pic.jpg"), \
             patch("services.document_pipeline_service.retry_async", side_effect=_passthrough_retry):

            await pipeline.run_document_pipeline("uid1", "doc_bad", "vault/uid1/pic.jpg", "image/jpeg")

        mock_vault.update_document.assert_called_once_with("uid1", "doc_bad", {
            "parseStatus": "rejected",
            "rejectionReason": "This is a meme, not a financial document",
            "documentType": "REJECTED_NON_FINANCIAL",
        })

    @pytest.mark.asyncio
    async def test_pipeline_classification_failure(self, pipeline):
        """If classify raises, parseStatus is set to 'failed'."""
        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True

        mock_classifier = AsyncMock()
        mock_classifier.classify_document.side_effect = RuntimeError("API unavailable")

        with patch("services.document_pipeline_service.document_vault_service", mock_vault), \
             patch("services.document_pipeline_service.document_classifier_service", mock_classifier), \
             patch("services.document_pipeline_service.document_parser_service", AsyncMock()), \
             patch("services.document_pipeline_service.document_embedder", MagicMock()), \
             patch("services.document_pipeline_service.ensure_user_scoped_storage_path", return_value="vault/uid1/doc.pdf"), \
             patch("services.document_pipeline_service.retry_async", side_effect=_passthrough_retry_raise):

            await pipeline.run_document_pipeline("uid1", "doc_fail", "vault/uid1/doc.pdf", "application/pdf")

        # Pipeline catches the exception and sets failed status
        failed_calls = [
            c for c in mock_vault.update_document.call_args_list
            if c[0][2].get("parseStatus") == "failed"
        ]
        assert len(failed_calls) >= 1

    @pytest.mark.asyncio
    async def test_pipeline_parsing_failure(self, pipeline):
        """If parse raises, parseStatus is set to 'failed'."""
        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True
        mock_vault.get_document.return_value = {"id": "doc2", "extractedText": ""}
        mock_vault.list_documents.return_value = []
        mock_vault.db = MagicMock()

        mock_classifier = AsyncMock()
        mock_classifier.classify_document.return_value = {
            "documentType": "form_16",
            "collectionId": "col1",
            "folderId": "fol1",
        }

        mock_parser = AsyncMock()
        mock_parser.parse_document.side_effect = RuntimeError("Extraction failed")

        async def _retry_that_raises_on_parse(coro_func, *args, max_attempts=3, base_delay=1.0, operation_name="", **kwargs):
            return await coro_func(*args)

        with patch("services.document_pipeline_service.document_vault_service", mock_vault), \
             patch("services.document_pipeline_service.document_classifier_service", mock_classifier), \
             patch("services.document_pipeline_service.document_parser_service", mock_parser), \
             patch("services.document_pipeline_service.document_embedder", MagicMock()), \
             patch("services.document_pipeline_service.ensure_user_scoped_storage_path", return_value="vault/uid1/doc.pdf"), \
             patch("services.document_pipeline_service.retry_async", side_effect=_retry_that_raises_on_parse):

            await pipeline.run_document_pipeline("uid1", "doc2", "vault/uid1/doc.pdf", "application/pdf")

        # Should set failed status
        failed_calls = [
            c for c in mock_vault.update_document.call_args_list
            if c[0][2].get("parseStatus") == "failed"
        ]
        assert len(failed_calls) >= 1

    @pytest.mark.asyncio
    async def test_pipeline_unknown_type_skips_parsing(self, pipeline):
        """If classify returns 'unknown', parse is NOT called, embed IS called."""
        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True
        mock_vault.get_document.return_value = {
            "id": "doc_unk",
            "extractedText": "some text",
        }
        mock_vault.list_documents.return_value = []
        mock_vault.db = MagicMock()

        mock_classifier = AsyncMock()
        mock_classifier.classify_document.return_value = {
            "documentType": "unknown",
            "collectionId": "col_other",
            "folderId": "fol_other",
        }

        mock_parser = AsyncMock()
        mock_embedder = MagicMock()

        with patch("services.document_pipeline_service.document_vault_service", mock_vault), \
             patch("services.document_pipeline_service.document_classifier_service", mock_classifier), \
             patch("services.document_pipeline_service.document_parser_service", mock_parser), \
             patch("services.document_pipeline_service.document_embedder", mock_embedder), \
             patch("services.document_pipeline_service.ensure_user_scoped_storage_path", return_value="vault/uid1/doc.pdf"), \
             patch("services.document_pipeline_service.retry_async", side_effect=_passthrough_retry):

            await pipeline.run_document_pipeline("uid1", "doc_unk", "vault/uid1/doc.pdf", "application/pdf")

        # Parser should NOT have been called
        mock_parser.parse_document.assert_not_called()
        # Embedder should still have been called
        mock_embedder.embed_document.assert_called_once()

    @pytest.mark.asyncio
    async def test_pipeline_embed_receives_precomputed_chunks(self, pipeline):
        """Precomputed chunks from parser are passed to embedder."""
        mock_vault = MagicMock()
        mock_vault.update_document.return_value = True
        mock_vault.get_document.return_value = {"id": "doc_c", "extractedText": ""}
        mock_vault.list_documents.return_value = []
        mock_vault.db = MagicMock()

        mock_classifier = AsyncMock()
        mock_classifier.classify_document.return_value = {"documentType": "bank_statement"}

        expected_chunks = ["chunk_a", "chunk_b"]
        mock_parser = AsyncMock()
        mock_parser.parse_document.return_value = ParsedDocumentResult(
            structured_data={"type": "bank_statement"},
            raw_text="bank text",
            chunks=expected_chunks,
            parser_engine="docling+claude",
        )

        mock_embedder = MagicMock()

        with patch("services.document_pipeline_service.document_vault_service", mock_vault), \
             patch("services.document_pipeline_service.document_classifier_service", mock_classifier), \
             patch("services.document_pipeline_service.document_parser_service", mock_parser), \
             patch("services.document_pipeline_service.document_embedder", mock_embedder), \
             patch("services.document_pipeline_service.ensure_user_scoped_storage_path", return_value="vault/uid1/stmt.pdf"), \
             patch("services.document_pipeline_service.retry_async", side_effect=_passthrough_retry):

            await pipeline.run_document_pipeline("uid1", "doc_c", "vault/uid1/stmt.pdf", "application/pdf")

        embed_call = mock_embedder.embed_document.call_args
        assert embed_call.kwargs.get("precomputed_chunks") == expected_chunks or \
               (len(embed_call[0]) > 4 and embed_call[0][4] == expected_chunks) or \
               embed_call[1].get("precomputed_chunks") == expected_chunks


# ===========================================================================
# 5. Cross-Document Linking Tests
# ===========================================================================

class TestCrossDocumentLinking:
    """Tests for DocumentPipelineService._auto_link_documents."""

    def test_link_form16_to_form26as(self, pipeline):
        """form_16 uploaded, form_26as exists with same FY -> linked."""
        mock_vault = MagicMock()
        mock_vault.list_documents.return_value = [
            {
                "id": "doc_26as",
                "documentType": "form_26as",
                "parseStatus": "completed",
                "financialYear": "2024-25",
                "relatedDocuments": [],
            },
        ]
        # The Firestore batch mock
        mock_batch = MagicMock()
        mock_db = MagicMock()
        mock_db.batch.return_value = mock_batch
        mock_vault.db = mock_db

        current_doc = {
            "id": "doc_f16",
            "documentType": "form_16",
            "financialYear": "2024-25",
            "relatedDocuments": [],
        }

        with patch("services.document_pipeline_service.document_vault_service", mock_vault):
            pipeline._auto_link_documents("uid1", "doc_f16", "form_16", current_doc)

        # batch.update should be called for both forward and reverse links
        mock_batch.commit.assert_called_once()
        update_calls = mock_batch.update.call_args_list
        assert len(update_calls) >= 2  # Forward link on doc_f16, reverse link on doc_26as

        # Verify forward link contains doc_26as
        forward_update = update_calls[0][0][1]  # second arg is the update dict
        forward_links = forward_update.get("relatedDocuments", [])
        assert any(link["docId"] == "doc_26as" for link in forward_links)

    def test_no_link_different_financial_year(self, pipeline):
        """form_16 FY 2024-25, form_26as FY 2023-24 -> NOT linked."""
        mock_vault = MagicMock()
        mock_vault.list_documents.return_value = [
            {
                "id": "doc_26as_old",
                "documentType": "form_26as",
                "parseStatus": "completed",
                "financialYear": "2023-24",
                "relatedDocuments": [],
            },
        ]
        mock_vault.db = MagicMock()

        current_doc = {
            "id": "doc_f16",
            "documentType": "form_16",
            "financialYear": "2024-25",
            "relatedDocuments": [],
        }

        with patch("services.document_pipeline_service.document_vault_service", mock_vault):
            pipeline._auto_link_documents("uid1", "doc_f16", "form_16", current_doc)

        # batch should NOT have been created/committed since no links found
        mock_vault.db.batch.assert_not_called()

    def test_link_reverse_direction(self, pipeline):
        """Linking updates both documents (forward + reverse)."""
        mock_vault = MagicMock()
        mock_vault.list_documents.return_value = [
            {
                "id": "doc_salary",
                "documentType": "salary_slip",
                "parseStatus": "completed",
                "financialYear": "2024-25",
                "relatedDocuments": [],
            },
        ]
        mock_batch = MagicMock()
        mock_db = MagicMock()
        mock_db.batch.return_value = mock_batch
        mock_vault.db = mock_db

        current_doc = {
            "id": "doc_f16",
            "documentType": "form_16",
            "financialYear": "2024-25",
            "relatedDocuments": [],
        }

        with patch("services.document_pipeline_service.document_vault_service", mock_vault):
            pipeline._auto_link_documents("uid1", "doc_f16", "form_16", current_doc)

        mock_batch.commit.assert_called_once()
        update_calls = mock_batch.update.call_args_list

        # Should have at least 2 updates: one for current doc, one for the salary slip
        assert len(update_calls) >= 2

        # Check that the reverse link on doc_salary points back to doc_f16
        # The second update should be for doc_salary (the reverse link)
        reverse_update = update_calls[1][0][1]
        reverse_links = reverse_update.get("relatedDocuments", [])
        assert any(link["docId"] == "doc_f16" for link in reverse_links)

    def test_no_link_for_unrelated_type(self, pipeline):
        """Document type with no rules does nothing."""
        mock_vault = MagicMock()
        mock_vault.db = MagicMock()

        with patch("services.document_pipeline_service.document_vault_service", mock_vault):
            pipeline._auto_link_documents("uid1", "doc_pan", "pan_card", {"id": "doc_pan"})

        # No rules for pan_card, so list_documents should never be called
        mock_vault.list_documents.assert_not_called()

    def test_no_link_to_pending_documents(self, pipeline):
        """Only link to documents with parseStatus=completed."""
        mock_vault = MagicMock()
        mock_vault.list_documents.return_value = [
            {
                "id": "doc_26as_pending",
                "documentType": "form_26as",
                "parseStatus": "extracting",  # Not completed
                "financialYear": "2024-25",
                "relatedDocuments": [],
            },
        ]
        mock_vault.db = MagicMock()

        current_doc = {
            "id": "doc_f16",
            "documentType": "form_16",
            "financialYear": "2024-25",
            "relatedDocuments": [],
        }

        with patch("services.document_pipeline_service.document_vault_service", mock_vault):
            pipeline._auto_link_documents("uid1", "doc_f16", "form_16", current_doc)

        # No links should be created since the 26AS is still extracting
        mock_vault.db.batch.assert_not_called()


# ===========================================================================
# 6. Retry Logic Tests
# ===========================================================================

class TestRetryLogic:
    """Tests for retry_async from services/retry_utils.py."""

    @pytest.mark.asyncio
    async def test_retry_on_transient_error(self):
        """rate_limit error -> retries, succeeds on 2nd attempt."""
        call_count = 0

        async def flaky_fn():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise RuntimeError("rate_limit exceeded")
            return "success"

        result = await retry_async(
            flaky_fn,
            max_attempts=3,
            base_delay=0.01,  # Short delay for tests
            operation_name="test_op",
        )
        assert result == "success"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_no_retry_on_validation_error(self):
        """'bad request' error -> fails immediately, no retry."""
        call_count = 0

        async def bad_fn():
            nonlocal call_count
            call_count += 1
            raise RuntimeError("bad request: invalid document format")

        with pytest.raises(RuntimeError, match="bad request"):
            await retry_async(
                bad_fn,
                max_attempts=3,
                base_delay=0.01,
                operation_name="test_validation",
            )
        # Should have been called only once (no retry)
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_retry_exhaustion(self):
        """All retries fail -> raises the last exception."""
        call_count = 0

        async def always_fails():
            nonlocal call_count
            call_count += 1
            raise RuntimeError("rate_limit exceeded, please wait")

        with pytest.raises(RuntimeError, match="rate_limit"):
            await retry_async(
                always_fails,
                max_attempts=3,
                base_delay=0.01,
                operation_name="test_exhaustion",
            )
        assert call_count == 3

    def test_is_transient_error_rate_limit(self):
        """rate_limit is classified as transient."""
        assert _is_transient_error(RuntimeError("rate_limit exceeded")) is True

    def test_is_transient_error_bad_request(self):
        """bad request is classified as non-transient."""
        assert _is_transient_error(RuntimeError("bad request: malformed JSON")) is False

    def test_is_transient_error_timeout(self):
        """timeout is classified as transient."""
        assert _is_transient_error(RuntimeError("Connection timed out")) is True

    def test_is_transient_error_not_found(self):
        """not found is classified as non-transient."""
        assert _is_transient_error(RuntimeError("resource not found")) is False

    def test_is_transient_error_status_code_429(self):
        """Exception with status_code=429 is transient."""
        exc = RuntimeError("error")
        exc.status_code = 429
        assert _is_transient_error(exc) is True

    def test_is_transient_error_status_code_400(self):
        """Exception with '400' in message is non-transient."""
        assert _is_transient_error(RuntimeError("HTTP 400 client error")) is False


# ===========================================================================
# Helper functions for mocking retry_async
# ===========================================================================

async def _passthrough_retry(coro_func, *args, max_attempts=3, base_delay=1.0, operation_name="", **kwargs):
    """Passthrough retry that just calls the function directly (no retries, no delay)."""
    return await coro_func(*args, **kwargs)


async def _passthrough_retry_raise(coro_func, *args, max_attempts=3, base_delay=1.0, operation_name="", **kwargs):
    """Passthrough retry that calls the function and lets exceptions propagate."""
    return await coro_func(*args, **kwargs)
