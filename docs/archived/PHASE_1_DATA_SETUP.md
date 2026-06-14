# Phase 1: Data Ingestion Setup Guide

## 🎯 What's Phase 1?

Phase 1 focuses on building the **data ingestion pipeline** – the foundation for Clarity's knowledge base.

**Timeline:** 2 weeks (Weeks 1–2)  
**Goal:** Ingest NSE/BSE data, PDFs, and documents into Pinecone vector database  
**Success Metric:** 1K-5K vectors in Pinecone + metadata in Firestore

---

## 📂 Where to Store Your NSE/BSE Datasets

### Directory Structure

Create the following folders in your project:

```
/Users/spoorthiv/Desktop/Clarity/
├── data/                          # ← NEW: All data files
│   ├── raw/                       # Raw downloaded files
│   │   ├── nse/                   # NSE datasets (you put yours here)
│   │   ├── bse/                   # BSE datasets (you put yours here)
│   │   └── documents/             # PDFs, reports, policies
│   ├── processed/                 # Processed/chunked data
│   │   ├── nse_chunks/
│   │   ├── bse_chunks/
│   │   └── document_chunks/
│   └── embeddings/                # Embeddings (before upload to Pinecone)
│
├── backend/
│   ├── main.py
│   ├── requirements.txt
│   └── venv/
│
├── frontend/
│   ├── app/
│   └── components/
│
└── pipeline/                      # Data processing scripts (Phase 1)
    ├── ingestion.py               # Main ingestion orchestrator
    ├── nse_processor.py           # NSE data processor
    ├── bse_processor.py           # BSE data processor
    ├── document_processor.py       # PDF/document processor
    ├── embedder.py                # Embedding generator
    └── pinecone_upserter.py       # Upload to vector DB
```

### Step 1: Create the Data Directories

```bash
cd /Users/spoorthiv/Desktop/Clarity

# Create directory structure
mkdir -p data/raw/nse
mkdir -p data/raw/bse
mkdir -p data/raw/documents
mkdir -p data/processed/nse_chunks
mkdir -p data/processed/bse_chunks
mkdir -p data/processed/document_chunks
mkdir -p data/embeddings
```

### Step 2: Place Your NSE/BSE Datasets

**Move your downloaded files here:**

```bash
# If you have CSV/Excel files
cp ~/Downloads/nse_data.csv /Users/spoorthiv/Desktop/Clarity/data/raw/nse/
cp ~/Downloads/bse_data.csv /Users/spoorthiv/Desktop/Clarity/data/raw/bse/

# Or if you have multiple files
cp ~/Downloads/NSE/*.csv /Users/spoorthiv/Desktop/Clarity/data/raw/nse/
cp ~/Downloads/BSE/*.csv /Users/spoorthiv/Desktop/Clarity/data/raw/bse/
```

---

## 🔄 Phase 1 Development Checklist

### Week 1: Data Processing
- [ ] **Day 1-2:** Create data ingestion pipeline skeleton
  - [ ] NSE data loader
  - [ ] BSE data loader
  - [ ] Document loader
  
- [ ] **Day 3-4:** Implement chunking & preprocessing
  - [ ] Split data into semantic chunks (512-1024 tokens)
  - [ ] Add metadata (source, date, ticker, etc.)
  - [ ] Handle missing/invalid data
  
- [ ] **Day 5:** Testing
  - [ ] Test with sample NSE/BSE files
  - [ ] Validate chunk quality

### Week 2: Embeddings & Upload
- [ ] **Day 1-2:** Generate embeddings
  - [ ] Set up embedding model (768-dimension)
  - [ ] Generate embeddings for all chunks
  - [ ] Store locally in `data/embeddings/`
  
- [ ] **Day 3-4:** Upload to Pinecone
  - [ ] Create Pinecone index
  - [ ] Upsert vectors with metadata
  - [ ] Test retrieval
  
- [ ] **Day 5:** Integration
  - [ ] Wire backend to Pinecone
  - [ ] Test end-to-end retrieval

---

## 📊 What Datasets Are Needed?

### NSE Data (National Stock Exchange)
**Download from:** https://www.nseindia.com/

Ideal format: Daily OHLCV data
- **Columns:** Date, Open, High, Low, Close, Volume
- **Format:** CSV or Parquet
- **Historical Range:** 10-20 years (or as much as available)
- **Storage:** `/data/raw/nse/`

### BSE Data (Bombay Stock Exchange)
**Download from:** https://www.bseindia.com/

Same format as NSE
- **Storage:** `/data/raw/bse/`

### Documents (RBI, Earnings Reports, Policies)
**Collect from:**
- RBI policy documents
- Quarterly earnings reports
- Market analysis reports
- News archives

- **Format:** PDF, TXT, or MD
- **Storage:** `/data/raw/documents/`

---

## 🛠️ Technology Stack for Phase 1

| Component | Tool | Purpose |
|-----------|------|---------|
| **Embedding Model** | Sentence Transformers (all-MiniLM-L6-v2) | Generate 768-d vectors |
| **Vector DB** | Pinecone | Store & retrieve embeddings |
| **Chunking** | LangChain TextSplitter | Split documents semantically |
| **Data Format** | Parquet | Efficient storage |
| **Orchestration** | Python scripts (Phase 1) → Airflow (Phase 3) | Run ingestion jobs |

---

## 📝 .env Variables for Phase 1

Add these to your `.env` file (in `backend/.env`):

```bash
# Existing (from Phase 0)
ANTHROPIC_API_KEY=your_key_here
FIREBASE_PROJECT_ID=your_project
FIREBASE_PRIVATE_KEY=your_key

# New for Phase 1
PINECONE_API_KEY=your_pinecone_key
PINECONE_ENVIRONMENT=gcp-starter
PINECONE_INDEX_NAME=clarity-knowledge-base
PINECONE_DIMENSION=768

# Data Paths
DATA_RAW_NSE_PATH=/Users/spoorthiv/Desktop/Clarity/data/raw/nse
DATA_RAW_BSE_PATH=/Users/spoorthiv/Desktop/Clarity/data/raw/bse
DATA_RAW_DOCUMENTS_PATH=/Users/spoorthiv/Desktop/Clarity/data/raw/documents
DATA_PROCESSED_PATH=/Users/spoorthiv/Desktop/Clarity/data/processed
DATA_EMBEDDINGS_PATH=/Users/spoorthiv/Desktop/Clarity/data/embeddings

# Embedding Config
EMBEDDING_MODEL=all-MiniLM-L6-v2
CHUNK_SIZE=512
CHUNK_OVERLAP=50
```

---

## 🚀 Quick Start: Phase 1 Development

### 1. Get Pinecone API Key

```bash
# Go to https://app.pinecone.io/
# Create free tier account
# Create index: clarity-knowledge-base (768 dimensions)
# Copy API key to .env
```

### 2. Install Dependencies

```bash
cd /Users/spoorthiv/Desktop/Clarity/backend
pip install pinecone-client sentence-transformers langchain python-dotenv
```

### 3. Create NSE Processor

```bash
# This will be your first script to write
# See: backend/pipeline/nse_processor.py (template below)
```

---

## 📋 Phase 1 Code Structure (To Build)

### `pipeline/nse_processor.py` (Template)

```python
"""NSE Data Processor - Convert CSV to embeddings"""

import pandas as pd
from pathlib import Path
import logging

class NSEProcessor:
    def __init__(self, data_path: str):
        self.data_path = Path(data_path)
        self.logger = logging.getLogger(__name__)
    
    def load_csv(self, filename: str) -> pd.DataFrame:
        """Load NSE CSV file"""
        df = pd.read_csv(self.data_path / filename)
        self.logger.info(f"Loaded {len(df)} rows from {filename}")
        return df
    
    def chunk_data(self, df: pd.DataFrame, chunk_size: int = 30) -> list:
        """Convert rows to text chunks"""
        chunks = []
        for idx in range(0, len(df), chunk_size):
            chunk_df = df.iloc[idx:idx+chunk_size]
            text = self._df_to_text(chunk_df)
            chunks.append({
                'text': text,
                'metadata': {
                    'source': 'NSE',
                    'start_date': chunk_df['Date'].min(),
                    'end_date': chunk_df['Date'].max(),
                    'ticker': chunk_df['Symbol'].iloc[0] if 'Symbol' in chunk_df else 'UNKNOWN'
                }
            })
        return chunks
    
    def _df_to_text(self, df: pd.DataFrame) -> str:
        """Convert dataframe to readable text"""
        rows = []
        for _, row in df.iterrows():
            rows.append(f"Date: {row['Date']}, Close: {row['Close']}, Volume: {row['Volume']}")
        return "\n".join(rows)
```

### `pipeline/embedder.py` (Template)

```python
"""Embedding Generator - Convert text to vectors"""

from sentence_transformers import SentenceTransformer
import numpy as np

class Embedder:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model = SentenceTransformer(model_name)
    
    def embed_text(self, text: str) -> list:
        """Generate 768-d embedding for text"""
        embedding = self.model.encode(text)
        return embedding.tolist()
    
    def embed_batch(self, texts: list) -> list:
        """Batch embed multiple texts"""
        embeddings = self.model.encode(texts)
        return [e.tolist() for e in embeddings]
```

### `pipeline/pinecone_upserter.py` (Template)

```python
"""Pinecone Upserter - Upload vectors to Pinecone"""

from pinecone import Pinecone
import uuid

class PineconeUpserter:
    def __init__(self, api_key: str, index_name: str):
        pc = Pinecone(api_key=api_key)
        self.index = pc.Index(index_name)
    
    def upsert_vectors(self, chunks: list, embeddings: list) -> int:
        """Upsert vectors to Pinecone"""
        vectors = []
        for chunk, embedding in zip(chunks, embeddings):
            vectors.append({
                'id': str(uuid.uuid4()),
                'values': embedding,
                'metadata': chunk['metadata']
            })
        
        # Upsert in batches
        upsert_response = self.index.upsert(vectors=vectors)
        return upsert_response['upserted_count']
```

---

## ✅ Success Criteria for Phase 1

By end of Phase 1, you should have:

- ✅ NSE/BSE data in `data/raw/`
- ✅ Processed chunks in `data/processed/`
- ✅ Embeddings in `data/embeddings/`
- ✅ 1K-5K vectors in Pinecone
- ✅ Metadata indexed in Firestore
- ✅ Backend `/retrieve` endpoint returns top-k similar chunks

---

## 🔗 Related Files

- **`backend/config.py`** – Add Pinecone settings
- **`backend/main.py`** – Add `/retrieve` endpoint
- **`docs/clarity_rag_pipeline.pdf`** – Detailed architecture
- **`.env`** – Pinecone credentials

---

## 📞 Quick Reference

| Task | File | Lines |
|------|------|-------|
| Load NSE data | `pipeline/nse_processor.py` | Create |
| Generate embeddings | `pipeline/embedder.py` | Create |
| Upload to Pinecone | `pipeline/pinecone_upserter.py` | Create |
| Wire to backend | `backend/main.py` | Add `/retrieve` |
| Test retrieval | `backend/main.py` | Add test endpoint |

---

## 🎉 Next Steps

1. **Today:** Create `/data/` directories and place your NSE/BSE files
2. **Tomorrow:** Get Pinecone API key and create index
3. **This Week:** Implement NSE/BSE processors
4. **Next Week:** Generate embeddings and upload to Pinecone

**Ready to start Phase 1? Let's go! 🚀**
