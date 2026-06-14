"""
Security Service — Password hashing, PII encryption, vault access PIN
=====================================================================
Handles all security-critical operations for Clarity.
"""

import hashlib
import hmac
import os
import base64
import logging
import secrets
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Password Hashing (bcrypt via hashlib fallback to PBKDF2 if bcrypt unavailable)
# ---------------------------------------------------------------------------

try:
    import bcrypt
    _BCRYPT_AVAILABLE = True
except ImportError:
    _BCRYPT_AVAILABLE = False
    logger.warning("bcrypt not installed — using PBKDF2-SHA256 fallback for password hashing")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt (preferred) or PBKDF2-SHA256 fallback."""
    if _BCRYPT_AVAILABLE:
        salt = bcrypt.gensalt(rounds=12)
        hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
        return hashed.decode("utf-8")
    else:
        # PBKDF2-SHA256 fallback
        salt = os.urandom(32)
        key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
        return f"pbkdf2${base64.b64encode(salt).decode()}${base64.b64encode(key).decode()}"


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its hash."""
    if not hashed:
        return False

    # Handle legacy plaintext passwords (migration path)
    if not hashed.startswith(("$2b$", "$2a$", "pbkdf2$")):
        # Plaintext comparison for existing users — flag for migration
        logger.warning("SECURITY: Plaintext password detected — user needs password migration")
        return hmac.compare_digest(password, hashed)

    if _BCRYPT_AVAILABLE and hashed.startswith(("$2b$", "$2a$")):
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

    if hashed.startswith("pbkdf2$"):
        parts = hashed.split("$")
        if len(parts) != 3:
            return False
        salt = base64.b64decode(parts[1])
        stored_key = base64.b64decode(parts[2])
        new_key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
        return hmac.compare_digest(new_key, stored_key)

    return False


# ---------------------------------------------------------------------------
# PII Field Encryption (AES-256 via Fernet / cryptography)
# ---------------------------------------------------------------------------

try:
    from cryptography.fernet import Fernet
    _FERNET_AVAILABLE = True
except ImportError:
    _FERNET_AVAILABLE = False
    logger.warning("cryptography not installed — PII encryption disabled")

# Encryption key from env (MUST be set in all environments for PII safety)
_ENCRYPTION_KEY = os.environ.get("CLARITY_ENCRYPTION_KEY", "")
_APP_ENV = os.environ.get("APP_ENV", "development").lower()

# Validate encryption is available on startup
if not _FERNET_AVAILABLE:
    if _APP_ENV not in ("development", "dev", "local", "test"):
        raise RuntimeError(
            "SECURITY FATAL: 'cryptography' package is required for PII encryption. "
            "Install it: pip install cryptography"
        )
if not _ENCRYPTION_KEY:
    if _APP_ENV not in ("development", "dev", "local", "test"):
        raise RuntimeError(
            "SECURITY FATAL: CLARITY_ENCRYPTION_KEY environment variable must be set. "
            "Generate one with: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        )
    else:
        logger.warning(
            "CLARITY_ENCRYPTION_KEY not set — PII stored unencrypted. "
            "This is ONLY acceptable in development. Set the key before deploying."
        )

_fernet_instance: Optional[Any] = None

def _get_fernet() -> Optional[Any]:
    """Get Fernet instance for PII encryption."""
    global _fernet_instance
    if _fernet_instance is not None:
        return _fernet_instance
    if not _FERNET_AVAILABLE or not _ENCRYPTION_KEY:
        return None
    try:
        _fernet_instance = Fernet(_ENCRYPTION_KEY.encode("utf-8"))
        return _fernet_instance
    except Exception as e:
        logger.error(f"Invalid encryption key format: {type(e).__name__}")
        return None


def encrypt_value(value: str) -> str:
    """Encrypt a sensitive value. Returns prefixed ciphertext.

    In production, raises if encryption is unavailable (fail-closed).
    In dev, falls back to plaintext with a warning.
    """
    if not value:
        return value
    f = _get_fernet()
    if not f:
        if _APP_ENV not in ("development", "dev", "local", "test"):
            raise RuntimeError("Cannot store PII: encryption key not configured")
        return value
    try:
        encrypted = f.encrypt(value.encode("utf-8"))
        return f"enc${encrypted.decode('utf-8')}"
    except Exception as e:
        logger.error(f"Encryption failed: {type(e).__name__}")
        if _APP_ENV not in ("development", "dev", "local", "test"):
            raise RuntimeError("PII encryption failed — refusing to store plaintext") from e
        return value


def decrypt_value(value: str) -> str:
    """Decrypt a value. Returns plaintext if not encrypted or decryption unavailable."""
    if not value or not value.startswith("enc$"):
        return value
    f = _get_fernet()
    if not f:
        return value
    try:
        ciphertext = value[4:]  # Strip "enc$" prefix
        return f.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except Exception as e:
        logger.error(f"Decryption failed: {e}")
        return value


# Sensitive fields that should be encrypted in structuredData
PII_FIELDS = {
    "pan", "panNumber", "panOfHolder",
    "aadhaarNumber", "aadhaar",
    "accountNumber", "bankAccountNumber",
    "cardNumber", "creditCardNumber", "debitCardNumber",
    "ifsc", "ifscCode",
    "tanOfEmployer", "tan",
    "passportNumber", "licenseNumber", "epicNumber",
    "uan", "pran",
}


def encrypt_pii_fields(data: Dict[str, Any]) -> Dict[str, Any]:
    """Encrypt sensitive PII fields in a dictionary (shallow + one level deep in lists)."""
    if not data or not _get_fernet():
        return data

    result = dict(data)
    for key, value in result.items():
        if key in PII_FIELDS and isinstance(value, str) and not value.startswith("enc$"):
            result[key] = encrypt_value(value)
        elif isinstance(value, dict):
            result[key] = encrypt_pii_fields(value)
        elif isinstance(value, list):
            result[key] = [
                encrypt_pii_fields(item) if isinstance(item, dict) else item
                for item in value
            ]
    return result


def decrypt_pii_fields(data: Dict[str, Any]) -> Dict[str, Any]:
    """Decrypt sensitive PII fields in a dictionary."""
    if not data:
        return data

    result = dict(data)
    for key, value in result.items():
        if key in PII_FIELDS and isinstance(value, str) and value.startswith("enc$"):
            result[key] = decrypt_value(value)
        elif isinstance(value, dict):
            result[key] = decrypt_pii_fields(value)
        elif isinstance(value, list):
            result[key] = [
                decrypt_pii_fields(item) if isinstance(item, dict) else item
                for item in value
            ]
    return result


def mask_pii(value: str, visible_chars: int = 4) -> str:
    """Mask a PII value, showing only last N characters. E.g., 'ABCDE1234F' -> '******34F'."""
    if not value or len(value) <= visible_chars:
        return "*" * len(value) if value else ""
    return "*" * (len(value) - visible_chars) + value[-visible_chars:]


# ---------------------------------------------------------------------------
# Vault Access PIN
# ---------------------------------------------------------------------------

def generate_vault_pin() -> str:
    """Generate a 6-digit vault access PIN."""
    return "".join([str(secrets.randbelow(10)) for _ in range(6)])


def hash_vault_pin(pin: str) -> str:
    """Hash a vault PIN using the same password hashing mechanism."""
    return hash_password(pin)


def verify_vault_pin(pin: str, hashed_pin: str) -> bool:
    """Verify a vault PIN against its hash."""
    return verify_password(pin, hashed_pin)


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

class SecurityService:
    """Centralized security service."""

    hash_password = staticmethod(hash_password)
    verify_password = staticmethod(verify_password)
    encrypt_value = staticmethod(encrypt_value)
    decrypt_value = staticmethod(decrypt_value)
    encrypt_pii_fields = staticmethod(encrypt_pii_fields)
    decrypt_pii_fields = staticmethod(decrypt_pii_fields)
    mask_pii = staticmethod(mask_pii)
    generate_vault_pin = staticmethod(generate_vault_pin)
    hash_vault_pin = staticmethod(hash_vault_pin)
    verify_vault_pin = staticmethod(verify_vault_pin)


security_service = SecurityService()
