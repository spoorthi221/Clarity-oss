## Rules

- ALWAYS search the web for the newest documentation before making any change
- Only implement if you are 100% sure it will work

# Clarity — Claude Code Instructions

## What This Product Is

Clarity is an Indian personal finance and market intelligence platform with three distinct layers:

1. **Document Vault** — Upload Indian financial documents (ITR, bank statements, insurance, EPF, etc.), extract structured data, ask questions about them
2. **Indian Market Intelligence** — NSE/BSE data, fundamentals, insider trades, news, RAG over historical market data (2020–2024)
3. **Workbench** — Research-to-report workflows, spreadsheet/DCF analysis, financial modeling that finance analysts normally do manually

These layers are tied together by a **unified agent**: a single Claude agent that has every tool and picks the right one per query. A lightweight, no-LLM router + classifier sits in front of it, and post-response guardrails sit behind it. (Earlier versions hard-routed each query to a narrow specialist agent; that path still exists for backward-compat but is no longer the default.)

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI |
| LLM | Anthropic Claude (Haiku for fast/cheap, Sonnet/Opus for complex) |
| Vector DB | Pinecone (namespaced: `nse_data`, `news_data`, `user_{uid}`) |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` (384d, local) |
| Document parsing | Docling (primary OCR) + Claude binary fallback |
| User document store | Firebase Firestore + Firebase Storage |
| Cache | Redis (20-min TTL for news, 1hr for market data) |
| Live market data | yfinance, NSE India APIs, Dhan (fallback) |
| News | Tavily web search + scrapers (Moneycontrol, ET, BS, Mint) |

---

## Architecture Overview

### Layer 1 — Document Vault Pipeline

Every uploaded document runs 4 phases (`document_pipeline_service.py`):

```
Phase 0: Deduplication   (SHA-256 hash → reject if duplicate)
Phase 1: Classification  (Claude Haiku → documentType + taxonomy folder)
Phase 2: Extraction      (Docling → Claude text → structured JSON + confidence scores)
Phase 3: Embedding       (Sentence Transformers → Pinecone namespace user_{uid})
```

`parseStatus` progression: `pending → classifying → extracting → completed | failed | rejected`

**Never set `parseStatus: "completed"` in the classifier.** Only the parser sets it.

### Layer 2 — Indian Market Intelligence (RAG + Live)

**Historical knowledge base** (pre-ingested into Pinecone):
- `nse_data` namespace — NSE corporate announcements, bulk/block deals, FII/DII flows (2020–2024)
- `news_data` namespace — Financial news from Moneycontrol, ET, Business Standard, Mint (2020–2024)

**Live data** (real-time API calls):
- `indian_market_service.py` — fundamentals, insider trades, shareholding, historical OHLCV (yfinance)
- `nse_insider_service.py` — SEBI PIT filings (official insider trading disclosures)
- `nse_extended_service.py` — corporate actions, price history, shareholding patterns
- `news_market_service.py` — news aggregation via Tavily, cached in Redis (20min TTL)

The RAG tool (`agent/tools/rag.py`) queries Pinecone and supports context filters: `historical`, `technical`, `fundamental`, `news`, `general`.

### Layer 3 — Workbench / Workflows

Managed by `workbench_service.py`. Two main workflow types:
- `research_to_report` — NSE/BSE data → analysis → equity research report (Word/PDF/MD)
- `spreadsheet_analysis` — build comp tables and DCF models as Excel

Each workflow has steps: `gather_data → analyze → draft_report → review_export`. Estimated 15–40 min per workflow.

### Agent Layer

A query flows through four stages. The first two are deterministic (no LLM — cheap and instant); the third does the reasoning; the fourth checks the output.

**1. Router** (`agent/router.py`) — regex only. Picks the path `"vault"` (10 tools, personal-finance CFO) vs `"market"` (12 tools, market intelligence). If both vault and market signals appear, market wins (it can also answer basic doc questions).

**2. Classifier** (`agent/query_classifier.py`) — phrase/keyword scoring → a `QueryType`, used for prefetch and special handling (not for picking a specialist anymore). Uses multi-word phrases (score higher), negative keywords (prevent misclassification), and priority ordering:

| QueryType | Purpose |
|---|---|
| `MORNING_BRIEF` | Pre-market / overnight summary (prefetches the brief) |
| `DATA_QUERY` / `HISTORICAL_QUERY` | Live market data / "last time…" lookups |
| `NEWS_QUERY` | "Why did X happen" |
| `SETUP_QUERY` / `CALCULATION_QUERY` | Trade setups, risk/probability |
| `PORTFOLIO_QUERY` / `VAULT_QUERY` / `CLARITY_AI_QUERY` | Personal portfolio + document/CFO actions |
| `EDUCATION_QUERY` | Concept explanations (answered without tools) |
| `COMBO` | Multi-intent — runs `market` + `news` in parallel |
| `CASUAL` | Greetings / no tools needed |

**3. Unified agent** (`agent/sub_agents/unified_agent.py`) — `supervisor.py` routes every query here. One Claude Sonnet agent (temp 0.3) with **all** tools (`CLARITY_TOOLS` + vault manager + reminders). It runs a ReAct loop (`langgraph.create_react_agent`): think → call tool → read result → repeat → answer. Claude decides which tools to call — no hard routing. System prompt = the v8 market + vault addons (`agent/clarity_v8_prompt.py`).

Every agent's prompt is auto-prepended (`sub_agents/base.py`) with `INDIA_CONTEXT_PREAMBLE` (₹, lakhs/crores, Indian tax/FY, SEBI/RBI, NSE symbols) and `TOOL_USE_GUIDANCE` (don't call tools for general concept questions). These fragments are byte-identical across calls so the LLM prefix cache stays warm. They were added/tuned from a 155-test stress run (2026-04-29) that exposed US-tax-date defaulting and wasteful tool calls.

**4. Guardrails** — applied after the response:
- `agent/response_validator.py` — intentionally thin: checks **only** that index prices (NIFTY/BANKNIFTY/SENSEX) trace back to a tool output. All other narrative/analysis is trusted so the model can answer freely.
- `agent/judge_llm.py` — a second LLM that scores tool usage and flags hallucinations / inaccurate numbers, returning issues + severity + fixes.

> **Legacy:** the old per-`QueryType` specialist agents (`MarketAgent`, `NewsAgent`, etc.) and `IndianMarketSpecialist` (`agents/indian_market_specialist.py`, Pinecone `nse_data` + `news_data`, max 7 chunks, source citations required) still exist in `SUB_AGENT_REGISTRY` for backward-compat, but the unified agent is the active path.

---

## Indian Market — Why It's Different From Generic AI

Most LLMs struggle with India-specific context:
- NSE/BSE terminology (circuit filters, SME IPOs, T2T stocks, SEBI circulars, PIT regulations)
- FII/DII flow interpretation in Indian market context
- Indian corporate action formats (record dates, ex-dates in DD-MMM-YYYY)
- SEBI filing formats vs SEC formats

The historical RAG system exists specifically to ground responses in actual Indian market data rather than hallucinated global context.

---

## Document Vault — India-Specific Details

### The 3-File Sync Rule
When adding a new document type, **all three must be updated together**:
1. `EXTRACTION_SCHEMAS` in `document_parser_service.py`
2. `VALID_DOCUMENT_TYPES` in `document_classifier_service.py`
3. `type_to_key` in `_map_to_taxonomy()` in `document_classifier_service.py`

Missing any one of these causes silent failures (wrong folder assignment or empty extraction).

### Key Indian Document Types (Non-Obvious)
- `cams_statement` / `cas_statement` — MF portfolio from CAMS/KFintech consolidators
- `form_26as` — Annual IT dept TDS statement (all deductors, not just employer)
- `form_16a` — TDS certificate for non-salary income (banks issue for FD interest)
- `form_15g` / `form_15h` — Declarations to avoid TDS on FD interest (15H = senior citizen)
- `epf_statement` — EPFO UAN passbook
- `nps_statement` — PFRDA National Pension System
- `broker_contract_note` — Trade confirmation (Zerodha/Groww/Upstox etc.)
- `challan_280` — Income tax payment challan
- `itr_acknowledgement` — ITR-V filing confirmation
- `sgb_certificate` — Sovereign Gold Bond (RBI, 2.5% annual interest, 8yr maturity, LTCG exempt)
- `home_loan_interest_certificate` — Bank issues annually for Section 24(b) deduction in ITR
- `esop_letter` — ESOP grant/vesting (heavily relevant for Bangalore/Hyderabad tech employees)

### Extraction Schema Rules
- Currency: plain numbers, no ₹ symbol — `totalInterestPaid: 45000.0`
- Dates: ISO `YYYY-MM-DD` where possible
- Lists: `transactions`, `vestingSchedule`, `schedule` are lists of objects
- Null for genuinely missing fields — never invent data

### Field Validation & Confidence (Per-Field, Not Overall)
`_validate_extraction()` returns per-field confidence stored in `extractionConfidence` on Firestore:
- `1.0` — passes regex validator
- `0.5` — present, found in raw text
- `0.4` — present but failed regex (suspicious)
- `0.0` — null/missing

Indian regex patterns:
- PAN: `[A-Z]{5}[0-9]{4}[A-Z]`
- IFSC: `[A-Z]{4}0[A-Z0-9]{6}`
- TAN: `[A-Z]{4}[0-9]{5}[A-Z]`
- GSTIN: `\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]`
- EPIC (Voter ID): `[A-Z]{3}\d{7}`
- UAN/PRAN: 12 digits

### Taxonomy Mapping (3-Tier Lookup)
`_map_to_taxonomy()` in `document_classifier_service.py`:
1. Exact match via `CATEGORY_TO_KEY`
2. Case-insensitive fallback
3. Infer from `documentType` via `type_to_key`

Subcategory must exist in `folders` list, else defaults to `folders[0]`.

---

## Coding Conventions

- **Temperature 0.0** for all extraction and classification — never change
- **Docling first, Claude binary fallback** — always try Docling before sending raw bytes
- **Structured data keys**: `camelCase` (matches Firestore/frontend)
- **Deduplication is non-fatal** — hash check failures must not block the pipeline
- `max_tokens=700` for classifier (Haiku), `max_tokens=4000` for extractor
- Firebase Storage paths are blob paths, not download URLs
- Pinecone namespaces: `nse_data`, `news_data`, `user_{uid}` — never mix them

## Common Mistakes to Avoid

1. `parseStatus: "completed"` in classifier — **only the parser sets this**
2. Head+tail text truncation — use section-aware line-boundary truncation (`_prepare_text_for_llm`)
3. Adding a doc type to one file without updating the other two (`EXTRACTION_SCHEMAS`, `VALID_DOCUMENT_TYPES`, `type_to_key`)
4. Duplicate keys in `COLLECTION_TAXONOMY` — Python silently keeps the last value
5. Flattening `extractionConfidence` to a single score — it's per-field
6. Querying Pinecone without namespace — always pass `namespace=` explicitly

---

## File Map

```
backend/
  agent/
    supervisor.py                  # Routes queries to sub-agents
    sub_agents/
      market_agent.py              # Stock quotes, indices, charts
      news_agent.py                # Market news & sentiment
      research_agent.py            # Stock analysis, reports
      trading_agent.py             # Chart patterns, setups, risk
      vault_agent.py               # Personal document queries
      workbench_agent.py           # Workflow execution
    tools/
      rag.py                       # Pinecone knowledge base search
      market_data.py               # Index/snapshot/stock search
      historical.py                # OHLCV history
      research_report.py           # Report generation
      moneycontrol.py              # Moneycontrol scraper
      news_search.py               # News search
  agents/
    indian_market_specialist.py    # Deep NSE/BSE specialist (nse_data + news_data RAG)
  ingestion/
    scrapers/
      nse_scraper.py               # NSE announcements, bulk deals, FII/DII (2020-2024)
      news_scraper.py              # Moneycontrol, ET, BS, Mint archive
    processors/
      document_processor.py       # Clean, chunk, metadata for embedding
    embed_and_upload.py            # Batch embed → Pinecone upsert
  run_ingestion.py                 # Ingestion orchestrator (scrape → process → embed)
  services/
    document_pipeline_service.py   # 4-phase vault pipeline
    document_classifier_service.py # Phase 1: classification + taxonomy
    document_parser_service.py     # Phase 2: extraction + validation
    document_embedder.py           # Phase 3: embed → Pinecone user_{uid}
    document_vault_service.py      # Firestore CRUD, find_by_hash
    docling_service.py             # Docling OCR wrapper
    indian_market_service.py       # Live fundamentals, insider, shareholding
    nse_insider_service.py         # SEBI PIT insider filings
    nse_extended_service.py        # Corporate actions, price history
    free_market_service.py         # Yahoo Finance indices + quotes
    news_market_service.py         # Tavily news aggregation (Redis cached)
    hybrid_search_service.py       # Vector + BM25 + RRF fusion search
    search_service.py              # Unified search (news + vault + market)
    workbench_service.py           # Workflow definitions, sessions, steps
    stock_research_service.py      # Multi-source research synthesis
    vault_insights_service.py      # Net worth, tax readiness, cashflow
    vault_alerts_service.py        # Insurance expiry, tax deadlines
  models/
    vault.py                       # Pydantic models (VaultDocumentSchema etc.)
  routes/
    vault.py                       # Document vault API
    chat.py                        # Chat API (streaming, multimodal)
    indian_market.py               # /api/market/* endpoints
    research.py                    # /api/research/* endpoints
    workbench.py                   # /workbench/* endpoints
pipeline/
  embedder.py                      # sentence-transformers (all-MiniLM-L6-v2, 384d)
  pinecone_upserter.py             # Pinecone batch upsert + query
  nse_processor.py                 # Legacy NSE CSV → semantic chunks
  bse_processor.py                 # Legacy BSE CSV → semantic chunks
```

---

## ITR Season Context (Feb–July = Peak Usage)

The highest-value vault workflow is ITR pre-filling. A user uploading:
- Form 16 + Form 16A → employer + other TDS
- Form 26AS → cross-check all TDS
- Capital gains statement → Schedule CG
- Home loan interest certificate → Section 24(b)
- Investment proofs → Section 80C/80D

...has pre-filled most of their ITR. Features connecting these documents are high priority.

## Market Intelligence Context

The RAG system is the moat vs. generic AI tools. When a user asks "why did HDFC Bank fall in Q3 2022?" — the answer should come from actual NSE announcements and news from that period, not from Claude's training data which has gaps and errors on India-specific events. Always prefer RAG context over model knowledge for Indian market queries.
