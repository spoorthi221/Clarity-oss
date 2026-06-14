# Tool Prompt Rewrite — Design Spec

## Problem

Claude picks the wrong tool ~30% of the time across 3 failure modes:
1. **Market tool confusion** — uses `web_search` when `moneycontrol` would be better, or `news_search` when `web_search` is needed
2. **Vault tool confusion** — picks wrong vault tool (search vs manage vs intelligence)
3. **Over-calling** — calls 3-4 tools when 1 would answer the question

Root cause: tool descriptions are doing 3 jobs (selection, usage, formatting) and doing none well. They also conflict with the system prompt's tool strategy section.

## Solution

Coordinated rewrite of:
1. All 15 tool `description` strings — focused purely on **selection** (when to use, what it returns, what NOT to use it for)
2. System prompt `MARKET_AGENT_ADDON` and `VAULT_AGENT_ADDON` tool strategy sections — focused on **orchestration** (which tools to combine for which query pattern)

No overlap between the two. Descriptions answer "Am I the right tool?" System prompt answers "Which tools should I combine?"

## Design Principles

- Max 40 words per description
- Template: WHEN to use | WHAT it returns | NOT for X
- No emojis, no markdown, no usage examples, no formatting instructions
- Negative triggers ("Not for X") to create clear lanes between overlapping tools
- System prompt gets "one tool is usually enough" anti-over-calling nudge

## Files to Modify

1. `backend/agent/tools/moneycontrol.py` — description field
2. `backend/agent/tools/market_data.py` — description field
3. `backend/agent/tools/web_search.py` — description field
4. `backend/agent/tools/news_search.py` — description field
5. `backend/agent/tools/morning_brief.py` — description field
6. `backend/agent/tools/research_report.py` — description field
7. `backend/agent/tools/rag.py` — description field
8. `backend/agent/tools/historical.py` — description field
9. `backend/agent/tools/setup_detector.py` — description field
10. `backend/agent/tools/risk_calculator.py` — description field
11. `backend/agent/tools/document_retrieval.py` — description field
12. `backend/agent/tools/upload_to_vault.py` — description field
13. `backend/agent/tools/vault_document_manager.py` — description field
14. `backend/agent/tools/vault_intelligence.py` — description field
15. `backend/agent/tools/create_reminder.py` — description field
16. `backend/agent/clarity_v8_prompt.py` — MARKET_AGENT_ADDON + VAULT_AGENT_ADDON tool strategy sections

## New Tool Descriptions (all 15)

### Market Tools

**moneycontrol:**
"Current stock quotes, company financials, and index levels for Indian NSE/BSE stocks. Try this first for any stock price or metric. Not for news articles or historical patterns."

**get_market_data:**
"Fallback market data via yfinance when moneycontrol fails. Also use for full market snapshots and index overviews. Not for individual stock quotes — try moneycontrol first."

**web_search:**
"Search the live internet for anything not available from other tools — global events, holidays, regulatory updates, general knowledge. Not for stock prices (use moneycontrol) or cached Indian news (use search_market_news)."

**search_market_news:**
"Cached Indian financial news updated every 10 minutes. Categories: indian_market, global_markets, commodities, rbi_sebi, earnings, fii_dii. Not for real-time web results (use web_search) or stock prices (use moneycontrol)."

**get_morning_brief:**
"Pre-market daily brief: FII/DII flows, global cues, sector rotation, key NIFTY/BankNIFTY levels, sentiment, economic calendar. No input needed. Use when user asks about morning prep, overnight moves, or daily overview."

### Research Tools

**generate_research_report:**
"Full AI equity research report with BUY/HOLD/SELL rating, target price, valuation, risks, and thesis. Use when user wants a 'research report' or 'detailed analysis' of a specific stock."

**search_knowledge_base:**
"Search Pinecone RAG for historical Indian market data (NSE announcements, news, FII/DII flows, 2020-2024). Use for context the LLM doesn't know — past events, specific dates, old corporate actions. Not for live data."

**get_historical_context:**
"Historical pattern analysis for Indian market events — crashes, RBI policy changes, elections, corrections. Returns what happened and forward returns. Not for live prices or current news."

### Trading Tools

**detect_setup:**
"Scan real-time technical conditions for a stock or index — VWAP bounce, breakout, reversal, support test. Returns conditions met with checklist. Use when user asks about a trade setup or entry."

**calculate_risk:**
"Position sizing and risk math given entry, stop-loss, and optional target. Returns max loss in rupees, quantity, and risk-reward ratio. Use after detect_setup or when user provides trade parameters."

### Vault Tools

**search_user_documents:**
"Keyword search across the user's uploaded vault documents. Returns summaries and structured data from matching docs. Use when user asks about a specific document or wants to find something in their uploads. Not for aggregate analysis (use vault_intelligence)."

**upload_to_document_vault:**
"Save an attached file to the user's vault and trigger AI classification and extraction. Only use when the user explicitly asks to save, upload, or add an attachment. The storage_url is in the message metadata."

**manage_vault_documents:**
"List, get details, update metadata, delete, or get stats for vault documents. Use for CRUD operations — 'show my documents', 'delete this', 'tag this as FY2025'. Not for searching content (use search_user_documents) or financial analysis (use vault_intelligence)."

**vault_intelligence:**
"All financial analysis over the user's vault: net worth, insurance, tax readiness, cashflow, alerts, TDS reconciliation, total income, deductions, anomalies, ITR pre-fill, goals, year comparison, family finance. Use for any analytical question about the user's finances."

**create_reminder:**
"Create a reminder for the user to upload a document or complete a financial task. Parses natural language dates. Use when user says 'remind me' or 'I'll do it later'."

## New System Prompt Tool Strategy Sections

### MARKET_AGENT_ADDON (replace existing tool strategy block)

```
Tool orchestration (use judgment — these are patterns, not rules):

Stock price/quote → moneycontrol. If it fails → get_market_data.
Why did X move? → moneycontrol (price) + web_search (context). Two tools max.
News/macro/RBI → search_market_news. If stale → add web_search.
Morning overview → get_morning_brief. Augment with web_search only if asked.
Research/analysis → generate_research_report + search_knowledge_base.
Trade setup → detect_setup, then calculate_risk if entry/SL given.
Historical → get_historical_context. Add search_knowledge_base for depth.

One tool is usually enough. Two is sometimes needed. Three is rare.
Don't call tools that duplicate what you already have.
```

### VAULT_AGENT_ADDON (replace existing tool strategy block)

```
Tool orchestration:

What's in my vault? → manage_vault_documents (action=list or stats)
Find a specific document → search_user_documents
Any financial question → vault_intelligence (pick the right query_type)
Save this file → upload_to_document_vault
Remind me later → create_reminder

Start with one tool. If the answer is incomplete, add another.
Don't call vault_intelligence AND search_user_documents for the same question.
```

## Verification

1. Grep all 15 tool files for `description:` — confirm each is under 50 words
2. Grep system prompt for old tool names — confirm no references to removed tools
3. Verify no tool description contains emojis, markdown bold, or "Input/Output" blocks
4. Test with sample queries:
   - "What's RELIANCE price?" → should use moneycontrol only (not web_search)
   - "What's my net worth?" → should use vault_intelligence only (not search_user_documents)
   - "Latest RBI news?" → should use search_market_news only (not web_search + moneycontrol)
