import importlib.util
from pathlib import Path

import pytest


_MODULE_PATH = Path(__file__).resolve().parents[1] / "services" / "storage_path_guard.py"
_SPEC = importlib.util.spec_from_file_location("storage_path_guard", _MODULE_PATH)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)

ensure_user_scoped_storage_path = _MODULE.ensure_user_scoped_storage_path
normalize_storage_object_path = _MODULE.normalize_storage_object_path


def test_normalize_plain_path():
    assert normalize_storage_object_path("/vault/user_123/uploads/doc.pdf") == "vault/user_123/uploads/doc.pdf"


def test_normalize_gs_url():
    assert (
        normalize_storage_object_path("gs://clarity-bucket/vault/user_123/uploads/doc.pdf")
        == "vault/user_123/uploads/doc.pdf"
    )


def test_normalize_firebase_download_url():
    url = (
        "https://firebasestorage.googleapis.com/v0/b/clarity-bucket/o/"
        "vault%2Fuser_123%2Fuploads%2Fdoc.pdf?alt=media"
    )
    assert normalize_storage_object_path(url) == "vault/user_123/uploads/doc.pdf"


def test_user_scoped_storage_path_accepts_own_prefix():
    assert (
        ensure_user_scoped_storage_path("user_123", "vault/user_123/uploads/doc.pdf")
        == "vault/user_123/uploads/doc.pdf"
    )


def test_user_scoped_storage_path_rejects_other_user_path():
    with pytest.raises(ValueError):
        ensure_user_scoped_storage_path("user_123", "vault/user_999/uploads/doc.pdf")


def test_user_scoped_storage_path_rejects_legacy_shared_inbox():
    with pytest.raises(ValueError):
        ensure_user_scoped_storage_path("user_123", "vault/_inbox/doc.pdf")
