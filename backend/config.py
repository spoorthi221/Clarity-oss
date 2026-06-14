"""
Clarity Backend Configuration
Manages all environment variables and settings
"""

import os
import logging
from pydantic_settings import BaseSettings
from typing import Optional

# Agent architecture version. Set to "v2" to use the new router + two-agent system.
AGENT_ARCHITECTURE = os.getenv("AGENT_ARCHITECTURE", "v1")

_config_logger = logging.getLogger(__name__)

class Settings(BaseSettings):
    # App
    app_name: str = "Clarity"
    app_env: str = "development"
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    
    # LLM — model routing (complex queries → powerful model, simple ones → light model)
    # Provider: "deepseek" (default) routes via Anthropic SDK at https://api.deepseek.com/anthropic.
    #           "anthropic" uses real Anthropic API (legacy / for vision OCR fallback).
    llm_provider: str = "deepseek"
    deepseek_api_key: Optional[str] = None
    deepseek_base_url: str = "https://api.deepseek.com/anthropic"

    # Anthropic key is now optional — only needed for vision OCR fallback path
    # (document_parser_service.py when Docling fails on a scanned PDF) or when
    # llm_provider="anthropic". Most call sites resolve this through services.llm_client.
    anthropic_api_key: Optional[str] = None

    # Default model IDs — swap to claude-* if llm_provider="anthropic"
    llm_model: str = "deepseek-v4-pro"
    llm_model_light: str = "deepseek-v4-flash"
    llm_max_tokens: int = 2000
    llm_temperature: float = 0.3
    
    # Firebase
    firebase_project_id: str
    firebase_private_key: str
    firebase_client_email: str
    
    # Pinecone
    pinecone_api_key: str
    pinecone_environment: str = "gcp-starter"
    pinecone_index_name: str = "clarity-knowledge-base"
    pinecone_dimension: int = 384  # Matches all-MiniLM-L6-v2 embedder
    
    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    
    # Email Configuration
    email_provider: str = "sendgrid"  # sendgrid or smtp
    sendgrid_api_key: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    sender_email: str = "noreply@clarity.ai"
    sender_name: str = "Clarity"
    
    # MSG91 SMS Configuration
    msg91_api_key: Optional[str] = None
    msg91_route: str = "4"  # Transactional SMS route
    msg91_template_id: Optional[str] = None  # MSG91 template ID for DLT compliance
    
    # JWT Configuration
    jwt_secret_key: str = "change-me-in-production"  # Override via JWT_SECRET_KEY env var
    jwt_algorithm: str = "HS256"
    jwt_expiry_hours: int = 24

    # OTP Configuration
    otp_expiry_minutes: int = 10
    otp_length: int = 6
    
    # Market Data APIs
    nse_api_base_url: str = "https://www.nseindia.com/api"
    bse_api_base_url: str = "https://www.bseindia.com/api"
    news_api_key: Optional[str] = None

    # Live data (no daily auth) — optional alternatives to Zerodha
    truedata_user: Optional[str] = None
    truedata_password: Optional[str] = None
    # Global DataFeeds: access key + base URL (e.g. https://api.globaldatafeeds.in:port)
    gdf_access_key: Optional[str] = None
    gdf_base_url: Optional[str] = None

    # Dhan (live data — optional; Yahoo Finance is fallback)
    dhan_api_key: Optional[str] = None
    dhan_api_secret: Optional[str] = None
    dhan_client_id: Optional[str] = None
    dhan_access_token: Optional[str] = None

    # Frontend URL
    frontend_url: str = "http://localhost:3000"
    
    # Retrieval & RAG
    retrieval_top_k: int = 5
    retrieval_min_confidence: float = 0.6
    retrieval_max_context_tokens: int = 4000
    hybrid_search_vector_weight: float = 0.4
    hybrid_search_keyword_weight: float = 0.6
    hybrid_search_rrf_k: int = 60
    
    # Rate Limiting
    free_tier_daily_queries: int = 10
    free_tier_per_minute: int = 2
    paid_tier_per_minute: int = 10

    # Admin access (audit-log queries, privileged endpoints).
    # Comma-separated list of Firebase user IDs. Empty = no admins.
    admin_user_ids: str = ""
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"  # Ignore extra environment variables not defined in the model

    def validate(self) -> bool:
        """
        Validate that required API keys and configuration values are present.
        Logs WARNING for each missing key. Does not crash the app.
        Returns True if all required keys are present, False otherwise.

        SECURITY: In production environments, raises ValueError if the JWT
        secret is still set to the insecure default.
        """
        all_valid = True

        # --- JWT secret: mandatory in production ---
        _dev_envs = ("development", "dev", "local", "test")
        if self.app_env.lower() not in _dev_envs:
            if self.jwt_secret_key == "change-me-in-production":
                raise ValueError(
                    "SECURITY ERROR: JWT_SECRET_KEY is still set to the insecure default "
                    "'change-me-in-production'. Set a strong, random JWT_SECRET_KEY "
                    "environment variable before running in production."
                )
        elif self.jwt_secret_key == "change-me-in-production":
            _config_logger.warning(
                "JWT_SECRET_KEY is using the insecure default. "
                "This is acceptable in development but MUST be changed for production."
            )

        # Active LLM provider determines which key is required.
        provider = (self.llm_provider or "deepseek").strip().lower()
        if provider == "anthropic":
            llm_key_attr = "anthropic_api_key"
            llm_key_msg = "ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic"
        else:
            llm_key_attr = "deepseek_api_key"
            llm_key_msg = "DEEPSEEK_API_KEY is required for LLM classification, extraction, and chat"

        required_keys = {
            llm_key_attr: llm_key_msg,
            "firebase_project_id": "FIREBASE_PROJECT_ID is required for Firestore and Storage",
            "firebase_private_key": "FIREBASE_PRIVATE_KEY is required for Firebase authentication",
            "firebase_client_email": "FIREBASE_CLIENT_EMAIL is required for Firebase authentication",
            "pinecone_api_key": "PINECONE_API_KEY is required for vector search and embeddings",
        }

        for attr, message in required_keys.items():
            value = getattr(self, attr, None)
            if not value or (isinstance(value, str) and not value.strip()):
                _config_logger.warning(f"MISSING CONFIG: {message} (env var: {attr.upper()})")
                all_valid = False

        if all_valid:
            _config_logger.info("Configuration validation passed: all required keys present")
        else:
            _config_logger.warning(
                "Configuration validation completed with missing keys. "
                "Some features may not work correctly."
            )

        return all_valid


    def validate_production_config(self) -> list:
        """
        Check for common production misconfigurations.
        Returns a list of issue descriptions (empty if all checks pass).
        """
        issues = []
        _dev_envs = ("development", "dev", "local", "test")
        is_prod = self.app_env.lower() not in _dev_envs

        # JWT secret must not be default
        if self.jwt_secret_key == "change-me-in-production":
            if is_prod:
                issues.append(
                    "JWT_SECRET_KEY is still set to the insecure default 'change-me-in-production'. "
                    "Set a strong, random secret before deploying."
                )
            else:
                issues.append(
                    "JWT_SECRET_KEY is using the insecure default (acceptable in dev only)."
                )

        # Frontend URL should not be localhost in production
        if is_prod and "localhost" in self.frontend_url:
            issues.append(
                f"FRONTEND_URL is set to '{self.frontend_url}' which contains localhost. "
                "Set FRONTEND_URL to your production frontend URL."
            )

        return issues


settings = Settings()
settings.validate()
