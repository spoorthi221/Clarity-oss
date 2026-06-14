# Phase 1 Quick Reference Card

## 🚀 5-Minute Setup

```bash
# 1. Place data
cp ~/Downloads/nse_*.csv data/raw/nse/
cp ~/Downloads/bse_*.csv data/raw/bse/

# 2. Configure .env
echo "PINECONE_API_KEY=your_key_here" >> .env

# 3. Activate
source backend/venv/bin/activate

# 4. Run
python -m pipeline.ingestion
```

---

## 📊 File Structure

```
data/
├── raw/nse/          ← Your NSE CSV files
├── raw/bse/          ← Your BSE CSV files
├── processed/        ← Created automatically (chunks)
└── embeddings/       ← Created automatically (vectors)
```

---

## 🔧 Commands

| Task | Command |
|------|---------|
| Run all | `python -m pipeline.ingestion` |
| Process only | `python -m pipeline.nse_processor && python -m pipeline.bse_processor` |
| Embed only | `python -m pipeline.embedder` |
| Upload only | `python -m pipeline.pinecone_upserter` |
| Validate | `python test_pipeline.py` |

---

## 📡 API Endpoints

```bash
# Search vectors
curl -X POST http://localhost:8000/retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "NSE data", "top_k": 5}'

# Check status
curl http://localhost:8000/retrieve/health
```

---

## ⚙️ Configuration (.env)

```
PINECONE_API_KEY=pk_xxx
PINECONE_INDEX_NAME=clarity-knowledge-base
EMBEDDING_MODEL=all-MiniLM-L6-v2
CHUNK_SIZE=512
```

---

## 📈 Pipeline Stages

| Stage | Input | Output | Time |
|-------|-------|--------|------|
| 1 | CSV files | Chunks (JSON) | 30s per file |
| 2 | Chunks | Embeddings | 1-2 min per 1K |
| 3 | Embeddings | Pinecone | 1-5 min |

---

## ✅ Success Checklist

- [ ] CSV files in `data/raw/nse/` and `data/raw/bse/`
- [ ] `PINECONE_API_KEY` in `.env`
- [ ] `test_pipeline.py` passes
- [ ] `data/processed/` has JSON chunks
- [ ] `data/embeddings/` has embedding files
- [ ] `/retrieve/health` returns `"status": "ready"`
- [ ] `/retrieve` returns search results

---

## 🐛 Common Issues

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError` | Use `-m flag: python -m pipeline.ingestion` |
| `No CSV files` | Check path: `data/raw/nse/` not `raw/nse/` |
| `PINECONE_API_KEY not set` | Add to `.env` and restart |
| `Out of memory` | Reduce `BATCH_SIZE` in `pipeline/config.py` |

---

## 📚 Documentation Map

| Document | Purpose |
|----------|---------|
| `PHASE_1_PIPELINE_GUIDE.md` | Detailed step-by-step |
| `PHASE_1_DATA_SETUP.md` | Data directory setup |
| `PHASE_1_COMPLETE.md` | Full overview |
| Code docstrings | Function details |

---

**Run `python test_pipeline.py` first to validate your setup!**
