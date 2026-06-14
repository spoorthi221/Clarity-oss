"""
Backend configuration module - loads from .env and provides settings
"""

from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # App
    app_name: str = "Clarity"
    app_env: str = "development"
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    
    # LLM — model routing
    # Default provider is DeepSeek V4 (via Anthropic-compat endpoint).
    # Set LLM_PROVIDER=anthropic to switch back; ANTHROPIC_API_KEY also used for vision OCR fallback.
    llm_provider: str = "deepseek"
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/anthropic"
    anthropic_api_key: str = ""
    llm_model: str = "deepseek-v4-pro"
    llm_model_light: str = "deepseek-v4-flash"
    llm_max_tokens: int = 2000
    llm_temperature: float = 0.3
    
    # Firebase
    firebase_project_id: str = ""
    firebase_private_key: str = ""
    firebase_client_email: str = ""
    
    # Pinecone
    pinecone_api_key: str = ""
    pinecone_environment: str = "gcp-starter"
    pinecone_index_name: str = "clarity-knowledge-base"
    pinecone_dimension: int = 768
    
    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    
    # Market Data APIs
    nse_api_base_url: str = "https://www.nseindia.com/api"
    bse_api_base_url: str = "https://www.bseindia.com/api"
    news_api_key: Optional[str] = None
    
    # Zerodha Kite Connect
    kite_api_key: str = ""
    kite_api_secret: str = ""
    kite_access_token: Optional[str] = None
    
    # Retrieval & RAG
    retrieval_top_k: int = 5
    retrieval_min_confidence: float = 0.6
    retrieval_max_context_tokens: int = 4000
    
    # Rate Limiting
    free_tier_daily_queries: int = 10
    free_tier_per_minute: int = 2
    paid_tier_per_minute: int = 10
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

# Load settings - will use .env or environment variables
settings = Settings()
