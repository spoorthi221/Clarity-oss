from __future__ import annotations

from urllib.parse import unquote, urlparse


def normalize_storage_object_path(storage_url: str) -> str:
    """
    Normalize a Firebase Storage location into an object path.

    Supported inputs:
    - "vault/<uid>/file.pdf"
    - "/vault/<uid>/file.pdf"
    - "gs://<bucket>/vault/<uid>/file.pdf"
    - "https://firebasestorage.googleapis.com/.../o/vault%2F<uid>%2Ffile.pdf?alt=media"
    """
    value = (storage_url or "").strip()
    if not value:
        raise ValueError("storageUrl is required")

    path = value

    if value.startswith("gs://"):
        without_scheme = value[len("gs://") :]
        parts = without_scheme.split("/", 1)
        if len(parts) != 2 or not parts[1].strip():
            raise ValueError("storageUrl must include an object path")
        path = parts[1]
    elif value.startswith("http://") or value.startswith("https://"):
        parsed = urlparse(value)
        if "/o/" in parsed.path:
            encoded_object = parsed.path.split("/o/", 1)[1]
            path = unquote(encoded_object)
        else:
            path = parsed.path

    path = path.strip().lstrip("/").replace("\\", "/")
    while "//" in path:
        path = path.replace("//", "/")

    if not path:
        raise ValueError("storageUrl must include a valid object path")

    return path


def ensure_user_scoped_storage_path(uid: str, storage_url: str) -> str:
    """
    Enforce that storage objects are scoped to the authenticated user.

    This prevents users from registering arbitrary paths and then using backend
    admin privileges to read/delete other users' files.
    """
    user_id = (uid or "").strip()
    if not user_id:
        raise ValueError("User id is required")

    path = normalize_storage_object_path(storage_url)
    allowed_prefixes = (
        f"vault/{user_id}/",
        f"users/{user_id}/vault/",
    )
    if not any(path.startswith(prefix) for prefix in allowed_prefixes):
        raise ValueError(
            "storageUrl must be under your own vault namespace "
            f"({allowed_prefixes[0]}...)"
        )

    return path
