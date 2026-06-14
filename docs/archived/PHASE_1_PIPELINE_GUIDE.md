# Phase 1 Backend Pipeline - Quick Start Guide

## 🎯 What You Now Have

Complete backend pipeline for data ingestion:

```
pipeline/
├── __init__.py              # Package initialization
├── config.py                # Configuration & paths
├── nse_processor.py         # NSE data → chunks
├── bse_processor.py         # BSE data → chunks
├── embedder.py              # Chunks → embeddings
├── pinecone_upserter.py     # Embeddings → Pinecone
└── ingestion.py             # Orchestrator (runs all stages)
```

## 📋 Step 1: Prepare Your Environment

### 1.1 Update `.env` File

Add these variables to `/Users/spoorthiv/Desktop/Clarity/.env`:

```bash
# Existing variables
ANTHROPIC_API_KEY=your_key_here
FIREBASE_PROJECT_ID=your_project
FIREBASE_PRIVATE_KEY=your_key

# NEW - Pinecone Configuration
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_ENVIRONMENT=gcp-starter
PINECONE_INDEX_NAME=clarity-knowledge-base
PINECONE_DIMENSION=384

# NEW - Embedding Configuration
EMBEDDING_MODEL=all-MiniLM-L6-v2
CHUNK_SIZE=512
CHUNK_OVERLAP=50
```

### 1.2 Get Pinecone API Key (Free Tier)

```bash
1. Go to https://app.pinecone.io/
2. Sign up for free account
3. Create new project
4. Go to API Keys section
5. Copy your API key
6. Paste into .env as PINECONE_API_KEY
```

## 📂 Step 2: Place Your Data Files

Move your NSE/BSE CSV files to the correct directories:

```bash
# NSE Data
cp ~/Downloads/nse_*.csv /Users/spoorthiv/Desktop/Clarity/data/raw/nse/

# BSE Data
cp ~/Downloads/bse_*.csv /Users/spoorthiv/Desktop/Clarity/data/raw/bse/

# Documents (optional for Phase 1)
cp ~/Downloads/*.pdf /Users/spoorthiv/Desktop/Clarity/data/raw/documents/
```

**Expected CSV columns:** `Date, Open, High, Low, Close, Volume`

## 🚀 Step 3: Run the Pipeline

### Option A: Run Full Pipeline at Once

```bash
cd /Users/spoorthiv/Desktop/Clarity

# Activate backend virtualenv
source backend/venv/bin/activate

# Run the full ingestion pipeline
python -m pipeline.ingestion
```

This runs all 3 stages:
1. **Processing:** NSE/BSE data → chunks
2. **Embedding:** Chunks → 384-d vectors
3. **Upload:** Vectors → Pinecone

### Option B: Run Stages Individually

```bash
cd /Users/spoorthiv/Desktop/Clarity
source backend/venv/bin/activate

# Stage 1: Process NSE/BSE data
python -m pipeline.nse_processor
python -m pipeline.bse_processor

# Stage 2: Generate embeddings
python -m pipeline.embedder

# Stage 3: Upload to Pinecone
python -m pipeline.pinecone_upserter
```

### Option C: Interactive Python Shell

```bash
cd /Users/spoorthiv/Desktop/Clarity
source backend/venv/bin/activate
python

# Then in Python:
from pipeline.ingestion import IngestionPipeline
pipeline = IngestionPipeline()
pipeline.run_full_pipeline()
```

## 📊 What Each Stage Does

### Stage 1: NSE/BSE Processing

```
Input: CSV files in data/raw/nse/, data/raw/bse/
↓
Process: Convert each row to text, chunk by 30 days
↓
Output: JSON files in data/processed/nse_chunks/, data/processed/bse_chunks/
```

**Example chunk:**
```json
{
  "text": "NSE Market Data for RELIANCE\nPeriod: 2024-01-01 to 2024-01-30\n...",
  "metadata": {
    "source": "NSE",
    "ticker": "RELIANCE",
    "start_date": "2024-01-01",
    "end_date": "2024-01-30",
    "avg_close": 2875.50,
    "data_type": "market_data"
  }
}
```

### Stage 2: Embedding Generation

```
Input: JSON chunks from data/processed/
↓
Process: Convert text → 384-dim vectors using all-MiniLM-L6-v2
↓
Output: Embeddings in data/embeddings/ (large files!)
```

**Time estimate:**
- 1K chunks: ~10 seconds
- 10K chunks: ~1-2 minutes
- 100K chunks: ~10-15 minutes

### Stage 3: Pinecone Upload

```
Input: Embeddings from data/embeddings/
↓
Process: Batch upsert (100 vectors/batch) to Pinecone
↓
Output: Vectors queryable in Pinecone index
```

## ✅ Verify Success

### Check Processed Data

```bash
# Should have JSON files
ls data/processed/nse_chunks/
ls data/processed/bse_chunks/

# View a sample chunk
cat data/processed/nse_chunks/RELIANCE_chunks.json | head -50
```

### Check Embeddings

```bash
# Should have embedding files
ls data/embeddings/

# Check file size (should be large)
du -h data/embeddings/nse_embeddings.json
```

### Check Pinecone Connection

```bash
# Start backend
cd /Users/spoorthiv/Desktop/Clarity/backend
source venv/bin/activate
uvicorn main:app --reload

# In another terminal, check retrieval health
curl http://localhost:8000/retrieve/health

# Should return:
# {"status": "ready", "index": "clarity-knowledge-base", "dimension": 384, ...}
```

### Test Retrieval

```bash
# Query the vector database
curl -X POST http://localhost:8000/retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "NSE market data", "top_k": 3}'

# Should return similar documents with scores and metadata
```

## 🔧 Troubleshooting

### Problem: "Pinecone API key not set"
**Solution:** Add `PINECONE_API_KEY` to `.env` file

### Problem: "No CSV files found"
**Solution:** Check files are in `/data/raw/nse/` and `/data/raw/bse/`

### Problem: "Module not found: pipeline"
**Solution:** 
```bash
cd /Users/spoorthiv/Desktop/Clarity
python -m pipeline.ingestion  # Use -m flag
```

### Problem: "Connection refused"
**Solution:** Make sure backend is running: `uvicorn main:app --reload`

### Problem: Out of memory during embedding
**Solution:** Reduce `BATCH_SIZE` in `pipeline/config.py`

## 📈 Performance Tips

| Component | Optimization |
|-----------|--------------|
| **Embedding** | Use smaller `BATCH_SIZE` if OOM errors |
| **Processing** | Increase `chunk_size` for fewer chunks |
| **Pinecone** | Use `batch_size=500` for faster uploads |

## 📝 What Gets Created

```
data/
├── raw/
│   ├── nse/              ← Your input CSV files
│   ├── bse/              ← Your input CSV files
│   └── documents/        ← Your PDF files
├── processed/
│   ├── nse_chunks/       ← Step 1 output: 100-500 MB
│   ├── bse_chunks/       ← Step 1 output: 100-500 MB
│   └── document_chunks/  ← Step 1 output (if docs)
└── embeddings/
    ├── nse_embeddings.json       ← Step 2 output: 200-1000 MB
    ├── bse_embeddings.json       ← Step 2 output: 200-1000 MB
    └── documents_embeddings.json ← Step 2 output (if docs)
```

## 🔗 Backend Endpoints (Phase 1)

### Retrieval Endpoint

```bash
POST /retrieve
Content-Type: application/json

{
  "query": "NSE stock market data",
  "top_k": 5
}

Response:
{
  "query": "NSE stock market data",
  "results": [
    {
      "id": "nse_0",
      "score": 0.8234,
      "source": "NSE",
      "ticker": "RELIANCE",
      "date_range": "2024-01-01 to 2024-01-30",
      "text_preview": "NSE Market Data for RELIANCE..."
    },
    ...
  ],
  "total_count": 5
}
```

### Health Check

```bash
GET /retrieve/health

Response:
{
  "status": "ready",
  "index": "clarity-knowledge-base",
  "dimension": 384,
  "message": "Vector database connected"
}
```

## 📚 Next Steps After Phase 1

Once embeddings are uploaded to Pinecone:

1. **Phase 2:** Implement query classifier
2. **Phase 2:** Build LLM integration (Anthropic)
3. **Phase 2:** Wire retrieval + LLM together
4. **Phase 3:** Add real-time market data
5. **Phase 4:** Build frontend integration

## 🎓 Understanding the Pipeline

### Data Flow

```
CSV Files (NSE/BSE)
      ↓
  Process (chunk by 30 days)
      ↓
  JSON Chunks (with metadata)
      ↓
  Embed (generate vectors)
      ↓
  Embeddings JSON (id, vector, metadata)
      ↓
  Upload (batch upsert)
      ↓
  Pinecone Index (queryable vectors)
      ↓
  Backend Retrieval Endpoint
      ↓
  Frontend UI
```

### Example Query Journey

```
User: "What is the NSE data for RELIANCE?"
      ↓
/retrieve endpoint
      ↓
Embed user query → 384-d vector
      ↓
Query Pinecone for top-5 similar
      ↓
Return: [chunk1, chunk2, chunk3, ...]
      ↓
Phase 2: Pass to LLM for explanation
      ↓
Return answer with sources
```

## 💾 File Size Estimates

| Stage | Example | File Size |
|-------|---------|-----------|
| CSV Input | 10 stocks × 10 years | 50 MB |
| Processed Chunks | ~2,000 chunks | 100 MB |
| Embeddings | 2,000 × 384-d vectors | 3 MB |
| Pinecone Index | Queryable | Instant |

---

**Ready to ingest your data? Run `/pipeline/ingestion.py` now!** 🚀
