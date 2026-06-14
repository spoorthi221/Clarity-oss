# Clarity V2 - Improvement Roadmap

**Status:** V2 System Operational ✅
**Date:** February 23, 2026

This document outlines potential improvements to Clarity V2, categorized by impact and effort.

---

## 🔴 High Impact, Low Effort (Quick Wins)

### 1. **Embedder Singleton Pattern**
**Problem:** Each specialist initializes its own embedder (loads 80MB model 4x)
**Current:** 4 specialists = 4 model loads = 320MB RAM
**Fix:** Make embedder a singleton, share across specialists
**Impact:** 75% memory reduction (320MB → 80MB)
**Effort:** 30 minutes

```python
# core/embedder_singleton.py
_embedder_instance = None
def get_embedder():
    global _embedder_instance
    if _embedder_instance is None:
        _embedder_instance = DocumentEmbedder()
    return _embedder_instance
```

**Location:** `agents/specialist_base.py` line 59

---

### 2. **Streaming Responses**
**Problem:** User waits 5-7s for complete response
**Current:** All-or-nothing response delivery
**Fix:** Stream tokens as generated from Claude
**Impact:** Perceived latency drops from 5-7s to <1s (first token)
**Effort:** 2 hours

```python
# In specialist_base.py
async def answer_stream(self, query: str):
    with self.claude.messages.stream(...) as stream:
        for text in stream.text_stream:
            yield text
```

**Location:** `agents/specialist_base.py`, `routes/clarity_v2.py`

---

### 3. **Parallel Pinecone Namespace Queries**
**Problem:** Namespaces searched sequentially
**Current:** `for namespace in namespaces: results.append(query(namespace))`
**Fix:** Query all namespaces in parallel using asyncio
**Impact:** 2x faster RAG retrieval (2s → 1s)
**Effort:** 1 hour

```python
async def retrieve_context_parallel(self, query: str):
    tasks = [self.pinecone.query_async(vector, ns) for ns in namespaces]
    results = await asyncio.gather(*tasks)
```

**Location:** `agents/specialist_base.py` line 94-102

---

### 4. **Simple Response Templates**
**Problem:** Simple queries ("What is Nifty?") still hit Claude API
**Current:** All education queries use RAG + Claude
**Fix:** Pre-compute 50 common questions, serve from templates
**Impact:** 100% cost reduction for 20% of queries
**Effort:** 3 hours

**Location:** Create `handlers/template_handler.py`

---

### 5. **Semantic Cache (Not Just Exact Match)**
**Problem:** "What is RBI rate?" and "What's the RBI repo rate?" both miss cache
**Current:** Exact string match only
**Fix:** Embed query, check cosine similarity with cached queries (>0.95 = hit)
**Impact:** Cache hit rate 30% → 60%
**Effort:** 4 hours

```python
# core/cache_manager.py
async def get_semantic(self, query: str):
    query_embedding = embedder.embed_text(query)
    # Check similarity with all cached query embeddings
    if max_similarity > 0.95:
        return cached_response
```

---

## 🟡 High Impact, Medium Effort

### 6. **Dynamic Context Window**
**Problem:** Always retrieves 5-10 chunks, regardless of query complexity
**Current:** Fixed `max_context_chunks`
**Fix:** Score chunk relevance, include only chunks above threshold
**Impact:** 30% token cost reduction, better signal-to-noise
**Effort:** 1 day

```python
def retrieve_context_dynamic(self, query: str):
    results = self.pinecone.query(vector, top_k=20)
    # Filter by score threshold
    filtered = [r for r in results if r.score > 0.75]
    return filtered[:10]  # Max 10
```

**Location:** `agents/specialist_base.py`

---

### 7. **Query Analytics Dashboard**
**Problem:** No visibility into user behavior, popular queries, failure modes
**Current:** Logs to files, no aggregation
**Fix:** Track metrics (query type, response time, specialist used, cache hit/miss)
**Impact:** Data-driven optimization decisions
**Effort:** 2 days

**Tools:** Prometheus + Grafana (open source)

```python
# core/metrics.py
from prometheus_client import Counter, Histogram

query_counter = Counter('clarity_queries_total', 'Total queries', ['type', 'specialist'])
response_time = Histogram('clarity_response_seconds', 'Response time')
cache_hits = Counter('clarity_cache_hits', 'Cache hits')
```

**New Files:**
- `core/metrics.py`
- `routes/metrics.py` (expose `/metrics` endpoint)
- `docker-compose.yml` (Prometheus + Grafana)

---

### 8. **Error Tracking (Sentry)**
**Problem:** Errors logged to files, no aggregation or alerts
**Current:** `logger.error()` to local files
**Fix:** Integrate Sentry for error tracking, grouping, alerts
**Impact:** Faster bug detection and resolution
**Effort:** 1 day

```python
# In main.py
import sentry_sdk
sentry_sdk.init(dsn=os.getenv("SENTRY_DSN"))
```

**Cost:** Free tier: 5,000 errors/month

---

### 9. **Specialist Collaboration**
**Problem:** Complex queries only use 1 specialist
**Current:** Query → Single specialist
**Fix:** For complex queries, consult multiple specialists, synthesize
**Impact:** Better answers for multi-faceted questions
**Effort:** 3 days

**Example:**
- Query: "How will RBI rate cut affect HDFC Bank?"
- Consult: Macro Policy Specialist (rate cut impact) + Fundamental Analyst (HDFC)
- Synthesize both perspectives

**Location:** `core/specialist_manager.py`

---

### 10. **Confidence Scoring**
**Problem:** All responses return confidence=0.95 (hardcoded)
**Current:** Static confidence in `routes/clarity_v2.py` line 169
**Fix:** Calculate confidence based on:
  - Chunk relevance scores
  - Number of supporting sources
  - Query ambiguity
**Impact:** User knows when to trust vs. verify
**Effort:** 2 days

```python
def calculate_confidence(chunks, response):
    avg_score = mean([c.score for c in chunks])
    citation_count = len(re.findall(r'\[Source \d+\]', response))
    confidence = (avg_score * 0.7) + (min(citation_count / 5, 1) * 0.3)
    return confidence
```

---

## 🟢 High Impact, High Effort

### 11. **Historical Data Archive Scraping**
**Problem:** Only 388 vectors in Pinecone (target: 10,000+)
**Current:** RSS feeds only provide recent data
**Fix:** Build archive scrapers for historical data
**Impact:** 10x data coverage → better answer quality
**Effort:** 2 weeks

**Sources to scrape:**
- NSE HTML archives (2020-2026)
- SEBI circulars archive
- RBI policy documents archive
- Economic Times archives (paid API or scraping)
- Company quarterly results (BSE/NSE)

**Location:** `ingestion/scrapers/archive_scraper.py`

---

### 12. **Verification Layer**
**Problem:** No fact-checking, specialists can make subtle errors
**Current:** Trust specialist response
**Fix:** Cross-check key claims against authoritative sources
**Impact:** 99.9% factual accuracy
**Effort:** 3 weeks

**Architecture:**
1. Extract factual claims from response
2. Generate verification queries
3. Check against multiple sources
4. Flag low-confidence claims

**New Module:** `verification/fact_checker.py`

---

### 13. **Multi-Turn Conversation Context**
**Problem:** Each query treated independently
**Current:** Stateless Q&A
**Fix:** Maintain conversation history, resolve references
**Impact:** Natural conversation flow
**Effort:** 2 weeks

**Example:**
- User: "What is HDFC Bank's moat?"
- Clarity: [Explains moat]
- User: "How does it compare to ICICI?" ← Needs context
- Clarity: [Understands "it" refers to HDFC moat]

**Location:** `core/conversation_manager.py`

---

### 14. **Real-Time Market Data Integration**
**Problem:** No real-time price data
**Current:** Only historical announcements and news
**Fix:** Integrate live market data APIs (NSE, BSE, or paid providers)
**Impact:** Handle "What is Nifty now?" queries
**Effort:** 1 week

**APIs:**
- NSE API (free, rate-limited)
- BSE API
- Alpha Vantage (paid, $50/mo)
- Zerodha Kite (requires brokerage account)

**Location:** `services/live_market_data.py`

---

## 🔵 Medium Impact (Nice to Have)

### 15. **Response Caching Pre-warming**
**Problem:** First user of the day has cold cache
**Fix:** Pre-compute top 100 queries daily at 5 AM
**Impact:** 100% cache hit for common queries
**Effort:** 1 day

---

### 16. **A/B Testing Infrastructure**
**Problem:** No way to test prompt improvements
**Fix:** Serve different prompts to different users, track quality
**Effort:** 3 days

---

### 17. **User Feedback Loop**
**Problem:** No way to know if answer was helpful
**Fix:** Add 👍/👎 feedback, track quality over time
**Effort:** 2 days

---

### 18. **Query Reformulation**
**Problem:** Poorly phrased queries get poor results
**Fix:** Reformulate ambiguous queries before retrieval
**Effort:** 3 days

---

### 19. **Chunk Re-ranking**
**Problem:** Pinecone returns results by vector similarity, not always most relevant
**Fix:** Use cross-encoder to re-rank retrieved chunks
**Impact:** Better context → better answers
**Effort:** 2 days

**Model:** `cross-encoder/ms-marco-MiniLM-L-6-v2`

---

### 20. **API Rate Limiting**
**Problem:** No protection against abuse
**Fix:** Redis-based rate limiting (100 requests/hour per user)
**Effort:** 1 day

---

## 🟣 Code Quality & DevOps

### 21. **Comprehensive Test Suite**
**Current:** Only integration test
**Fix:** Unit tests, integration tests, E2E tests
**Target:** 80% code coverage
**Effort:** 1 week

---

### 22. **CI/CD Pipeline**
**Current:** Manual deployment
**Fix:** GitHub Actions for:
  - Run tests on PR
  - Lint code
  - Deploy to staging
  - Deploy to prod (on main branch)
**Effort:** 2 days

---

### 23. **Docker Compose for Local Dev**
**Current:** Manual setup of Redis, Pinecone, etc.
**Fix:** `docker-compose up` starts everything
**Effort:** 1 day

---

### 24. **API Documentation**
**Current:** No docs
**Fix:** Auto-generate with FastAPI's Swagger UI
**Effort:** 2 hours

---

## 📊 Recommended Priority Order

### **Sprint 1 (Week 1): Performance Quick Wins**
1. ✅ Embedder singleton (30min)
2. ✅ Parallel Pinecone queries (1hr)
3. ✅ Streaming responses (2hrs)
4. ✅ Simple response templates (3hrs)
5. ✅ Semantic cache (4hrs)

**Total:** 2 days
**Impact:** 2x faster, 50% cost reduction

---

### **Sprint 2 (Week 2): Observability**
6. ✅ Query analytics (Prometheus + Grafana) (2 days)
7. ✅ Error tracking (Sentry) (1 day)
8. ✅ API documentation (2 hours)

**Total:** 3 days
**Impact:** Visibility, faster debugging

---

### **Sprint 3 (Week 3): Quality Improvements**
9. ✅ Dynamic context window (1 day)
10. ✅ Confidence scoring (2 days)
11. ✅ Chunk re-ranking (2 days)

**Total:** 5 days
**Impact:** Better answer quality

---

### **Sprint 4 (Week 4): Data Expansion**
12. ✅ Historical archive scraping (2 weeks)

**Total:** 2 weeks
**Impact:** 10x more data

---

### **Future Sprints**
- Specialist collaboration
- Multi-turn conversations
- Verification layer
- Real-time market data

---

## 💰 Cost-Benefit Analysis

### **Current Costs (per 1,000 queries):**
- Claude Opus 4.6: ~$30 (2,000 tokens avg)
- Pinecone: ~$1
- Infrastructure: ~$2
- **Total: ~$33/1k queries**

### **After Quick Wins (Sprint 1):**
- Template responses: 20% free
- Semantic cache: 60% hit rate
- Streaming: Same cost, better UX
- **Total: ~$13/1k queries (60% reduction)**

### **After All Improvements:**
- **Total: ~$8/1k queries (75% reduction)**

---

## 🎯 Success Metrics

### **Performance:**
- ✅ Response time: 5-7s → 2-3s (streaming: <1s first token)
- ✅ Cache hit rate: 30% → 60%
- ✅ Cost per query: $0.033 → $0.008

### **Quality:**
- ✅ Answer accuracy: 95% → 99%
- ✅ Confidence scoring: Static → Dynamic
- ✅ User satisfaction: Track with 👍/👎

### **Scale:**
- ✅ Database size: 388 vectors → 10,000+ vectors
- ✅ Data sources: 2 (NSE, News) → 6+ (SEBI, RBI, BSE, archives)

---

## 🚀 Next Steps

1. **Choose a sprint** from the roadmap above
2. **Review with team** (if applicable)
3. **Start with Sprint 1** (Performance Quick Wins) - highest ROI
4. **Track metrics** before/after each sprint
5. **Iterate** based on user feedback

---

**Status:** Ready to execute ✅
**First Recommended Action:** Embedder singleton (30 min, 75% memory reduction)
