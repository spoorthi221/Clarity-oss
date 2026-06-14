# Week 2 Started: Data Moat Construction 🏗️

## What We're Building

Your **competitive advantage** - a proprietary database of Indian market knowledge that GPT/Claude don't have.

**Goal:** 10,000+ Indian market documents embedded and indexed

---

## Files Created

### Data Scraping (`backend/ingestion/scrapers/`)
1. **`nse_scraper.py`** - NSE India data scraper
   - Corporate announcements
   - Market circulars
   - FII/DII flows
   - Bulk deals
   - Rate-limited, resumable, production-ready

### Data Processing (`backend/ingestion/processors/`)
2. **`document_processor.py`** - Clean and chunk documents
   - HTML cleaning
   - Semantic chunking
   - Metadata extraction
   - ID generation

### Embedding Pipeline (`backend/ingestion/`)
3. **`embed_and_upload.py`** - Embed and upload to Pinecone
   - Batch embedding
   - Pinecone upload
   - Progress tracking
   - Error handling

### Orchestrator
4. **`run_ingestion.py`** - Command-line tool to run pipeline
   - Scrape → Process → Embed → Upload
   - Test mode
   - Multiple sources

---

## How to Use

### Option 1: Test Mode (Recommended First)

Scrape just 1 day to test the pipeline:

```bash
cd /Users/spoorthiv/Desktop/Clarity/backend

# Test NSE scraping (1 day)
python run_ingestion.py --source nse --test

# Expected output:
# 📥 STEP 1: Scraping NSE data...
# ✅ Scraping complete: {...}
# 📊 STEP 2: Processing and uploading...
# ✅ Upload complete: {...}
```

### Option 2: Full Historical Scrape

Scrape multiple years of data:

```bash
# Scrape from 2020 to now
python run_ingestion.py --source nse --start-date 2020-01-01

# Scrape specific date range
python run_ingestion.py --source nse --start-date 2024-01-01 --end-date 2024-12-31
```

### Option 3: Incremental (Daily)

Add this to a cron job for daily updates:

```bash
# Run daily at market close (4 PM IST)
python run_ingestion.py --source nse --start-date $(date +%Y-%m-%d)
```

---

## Data Sources (Week 2 Plan)

### Day 1: NSE Data ✅ (Today)
**Status:** Code complete, ready to test

**Data types:**
- Corporate announcements (dividends, results, actions)
- Market circulars (rule changes, new products)
- FII/DII flows (institutional money flow)
- Bulk deals (insider/institutional activity)

**Expected yield:** ~2,000-3,000 documents (2020-2024)

### Day 2: News Archives 📋 (Tomorrow)
**Coming next:** News scraper

**Sources:**
- Moneycontrol archives
- Economic Times
- Business Standard
- Mint

**Expected yield:** ~5,000 articles (major market events)

### Day 3: Regulatory Docs 📋
**Sources:**
- SEBI circulars
- RBI monetary policy
- Budget documents
- Key regulatory changes

**Expected yield:** ~1,000 documents

### Day 4-5: Processing & Quality
- Review data quality
- Fix any issues
- Populate specialist namespaces
- Test retrieval

---

## Pipeline Architecture

```
1. SCRAPE
   ├─ NSE API calls (rate-limited)
   ├─ Save to JSONL (incremental)
   └─ Track progress (resume capability)
      ↓
2. PROCESS
   ├─ Load JSONL files
   ├─ Extract text
   ├─ Clean (remove HTML, normalize)
   ├─ Chunk (500 tokens, 50 overlap)
   └─ Add metadata (source, date, type)
      ↓
3. EMBED
   ├─ Batch embedding (100 at a time)
   ├─ Generate 768-dim vectors
   └─ Handle errors gracefully
      ↓
4. UPLOAD
   ├─ Pinecone upsert
   ├─ Namespace by source
   ├─ Rich metadata
   └─ Progress tracking
```

---

## Data Structure

### Raw Document (from scraper)
```json
{
  "symbol": "RELIANCE",
  "company": "Reliance Industries Ltd",
  "subject": "Board meeting for Q4 results",
  "date": "2024-04-15",
  "category": "board_meeting",
  "source": "NSE_CORPORATE_ANNOUNCEMENT",
  "scraped_at": "2024-02-22T21:30:00"
}
```

### Processed Chunk (after processing)
```json
{
  "id": "abc123def456",
  "text": "Reliance Industries Ltd | Board meeting for Q4 results | board_meeting",
  "metadata": {
    "source": "NSE_CORPORATE_ANNOUNCEMENT",
    "symbol": "RELIANCE",
    "company": "Reliance Industries Ltd",
    "date": "2024-04-15",
    "category": "board_meeting",
    "chunk_index": 0,
    "total_chunks": 1
  }
}
```

### Pinecone Vector (after embedding)
```json
{
  "id": "abc123def456",
  "values": [0.123, -0.456, ...], // 768 dimensions
  "metadata": {
    "source": "NSE_CORPORATE_ANNOUNCEMENT",
    "symbol": "RELIANCE",
    "company": "Reliance Industries Ltd",
    "date": "2024-04-15",
    "text_preview": "Reliance Industries Ltd | Board meeting for...",
    "uploaded_at": "2024-02-22T21:35:00"
  }
}
```

---

## Pinecone Namespaces

Data will be organized by source:

```
clarity-knowledge-base (index)
├─ nse_data (namespace)
│  ├─ Corporate announcements
│  ├─ Market circulars
│  ├─ FII/DII flows
│  └─ Bulk deals
│
├─ news_data (namespace)
│  ├─ Moneycontrol articles
│  ├─ ET articles
│  └─ BS articles
│
├─ regulatory_data (namespace)
│  ├─ SEBI circulars
│  ├─ RBI policies
│  └─ Budget docs
│
└─ (Future: specialist-specific namespaces)
```

---

## Monitoring Progress

### Check Scraping Progress
```bash
# View progress file
cat ingestion/data/nse/scraping_progress.json

# View stats
cat ingestion/data/nse/scraping_stats.json
```

### Check Output Files
```bash
# List scraped files
ls -lh ingestion/data/nse/*.jsonl

# Count documents
wc -l ingestion/data/nse/*.jsonl

# Preview data
head ingestion/data/nse/corporate_announcements.jsonl
```

---

## What Makes This Data Valuable

### 1. **India-Specific**
- NSE/BSE data not in GPT/Claude's training
- Indian regulatory context
- INR-denominated financials

### 2. **Time-Stamped**
- Every document has exact date
- Can build timelines
- Historical pattern matching

### 3. **Structured Metadata**
- Symbol, company, category tagged
- Easy filtering and search
- Multi-dimensional retrieval

### 4. **Source-Attributed**
- Every fact has a source
- Verifiable information
- Build trust through citations

---

## Next Steps

### Today (If you have time)
1. **Test the NSE scraper**
   ```bash
   python run_ingestion.py --source nse --test
   ```

2. **Check the output**
   ```bash
   ls ingestion/data/nse/
   ```

3. **Verify Pinecone upload** (if configured)
   - Log into Pinecone console
   - Check `nse_data` namespace
   - Verify vectors uploaded

### Tomorrow (Day 2)
1. **Build news scraper**
   - I can help you create `news_scraper.py`
   - Target: Moneycontrol + ET archives
   - Expected: 5,000+ articles

2. **Run full NSE scrape** (background)
   ```bash
   # Scrape 2020-2024 (takes ~1-2 hours)
   nohup python run_ingestion.py --source nse --start-date 2020-01-01 &
   ```

### Rest of Week 2
- **Day 3:** Regulatory scraper
- **Day 4:** Data quality review
- **Day 5:** Specialist namespace setup

---

## Expected Results (End of Week 2)

| Data Source | Documents | Vectors | Namespace |
|-------------|-----------|---------|-----------|
| NSE | 2,500 | 3,000 | `nse_data` |
| News | 5,000 | 8,000 | `news_data` |
| Regulatory | 1,000 | 1,500 | `regulatory_data` |
| **TOTAL** | **8,500** | **12,500** | **3 namespaces** |

*Goal: 10,000+ documents ✅*

---

## Troubleshooting

### NSE API Rate Limits
If you get 429 errors:
- Current: 1 req/sec
- Increase delay in `nse_scraper.py`: `rate_limit_delay=2.0`

### Pinecone Not Configured
```bash
# Check .env
grep PINECONE .env

# If not set:
PINECONE_API_KEY=your_key_here
PINECONE_INDEX_NAME=clarity-knowledge-base
```

### Embedding Errors
```bash
# Check embedder is working
python -c "
from pipeline.embedder import DocumentEmbedder
embedder = DocumentEmbedder()
vec = embedder.embed_text('test')
print(f'Embedding dimension: {len(vec)}')
"
```

---

## Why This Matters

**This data is your moat.**

- GPT/Claude were trained on web data (mostly pre-2023)
- They don't have:
  - Recent NSE announcements
  - FII/DII flow patterns
  - Indian regulatory changes
  - Moneycontrol/ET archives

**When a user asks: "What happened last time FII outflow exceeded ₹5,000 cr?"**

- GPT/Claude: Generic answer or "I don't have that data"
- Clarity: **Exact historical precedents from your database** ✅

---

**Status:** Week 2, Day 1 complete - NSE scraper ready
**Next:** Build news scraper (Day 2)
**Need help?** I can assist with news scraper or debugging any issues

---

**Want to start the scraper now? Run:**
```bash
python run_ingestion.py --source nse --test
```
