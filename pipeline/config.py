"""
Pipeline Configuration - Centralized settings for data ingestion
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_ROOT = PROJECT_ROOT / "data"
DATA_RAW = DATA_ROOT / "raw"
DATA_PROCESSED = DATA_ROOT / "processed"
DATA_EMBEDDINGS = DATA_ROOT / "embeddings"

DATA_RAW_NSE = DATA_RAW / "nse"
DATA_RAW_BSE = DATA_RAW / "bse"
DATA_RAW_DOCUMENTS = DATA_RAW / "documents"

DATA_PROCESSED_NSE = DATA_PROCESSED / "nse_chunks"
DATA_PROCESSED_BSE = DATA_PROCESSED / "bse_chunks"
DATA_PROCESSED_DOCUMENTS = DATA_PROCESSED / "document_chunks"

# Pinecone Configuration
try:
    # Prefer backend settings as single source of truth.
    from backend.config import settings as backend_settings

    PINECONE_API_KEY = backend_settings.pinecone_api_key
    PINECONE_ENVIRONMENT = backend_settings.pinecone_environment
    PINECONE_INDEX_NAME = backend_settings.pinecone_index_name
    PINECONE_DIMENSION = backend_settings.pinecone_dimension
except Exception:
    # Fallback for standalone pipeline scripts.
    PINECONE_API_KEY = os.getenv("PINECONE_API_KEY", "your-api-key-here")
    PINECONE_ENVIRONMENT = os.getenv("PINECONE_ENVIRONMENT", "gcp-starter")
    PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "clarity-knowledge-base")
    PINECONE_DIMENSION = int(os.getenv("PINECONE_DIMENSION", 384))

# Embedding Configuration
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 512))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 50))

# Processing Configuration
BATCH_SIZE = 32
MAX_WORKERS = 4

# Create directories if they don't exist
for path in [DATA_RAW, DATA_PROCESSED, DATA_EMBEDDINGS, 
             DATA_RAW_NSE, DATA_RAW_BSE, DATA_RAW_DOCUMENTS,
             DATA_PROCESSED_NSE, DATA_PROCESSED_BSE, DATA_PROCESSED_DOCUMENTS]:
    path.mkdir(parents=True, exist_ok=True)
