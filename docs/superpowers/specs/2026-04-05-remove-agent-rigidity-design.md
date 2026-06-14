# Remove Agent Rigidity — Design Spec

**Date:** 2026-04-05
**Problem:** Clarity AI refuses to answer questions when market is closed, won't give analysis/outlook, and blocks legitimate responses through overly aggressive validation.
**Goal:** Make the AI answer every question using all available data — tools, web search, RAG, and training knowledge — without artificial restrictions.

---

## Root Cause

The AI's tools (news search, web search, RAG, market data) all work 24/7. The rigidity comes from **prompt instructions and validation code** that prevent the AI from using them:

1. System prompt says "every number must come from a tool call" and "never estimate"
2. Market agent addon says "never fill silence with generic commentary"
3. Response validator blocks responses containing macro themes ("tariff", "geopolitics") without a tool call
4. Trading call guardrails add warnings on legitimate analysis questions ("should I buy?")
5. Output guardrails replace phrases like "guaranteed" with awkward "[no guarantees in markets]"

## Files to Modify

| File | Change |
|------|--------|
| `backend/agent/clarity_v8_prompt.py` | Rewrite system prompt + market agent addon |
| `backend/agent/response_validator.py` | Strip to price-only validation |
| `backend/agent/react_agent.py` | Remove trading call guardrails, remove guarantee phrase replacement, shorten disclaimer |

---

## Change 1: System Prompt Rewrite (`clarity_v8_prompt.py`)

### `CLARITY_SYSTEM_PROMPT_V12` — New Version

**Remove:**
- "Every number you state must come from a tool call in this conversation. Not memory. Not training data."
- "Don't fill gaps with plausible-sounding narratives."
- The entire "What you never do" section's "Guess a price, approximate a level" line

**Replace with:**
- Prices and index levels must come from tools — but analysis, outlook, context, and concepts can use your knowledge
- When market is closed, search for the latest available data (Friday's close, recent news, global markets) and give a full briefing
- Always try to answer. Use tools first, but if they fail or return empty, give the best answer you can from available context. Note what's verified vs your analysis.
- If someone asks "what will happen Monday?" — search news, pull Friday's data, check global cues, and give your analysis

**Keep unchanged:**
- "Lead with the answer. No preamble."
- "Match depth to the question."
- "Hindi/Hinglish input → respond in the same register."
- Financial distress handling (iCall, Vandrevala Foundation)
- Indian market reference data (lot sizes, hours, VIX ranges)
- "Say buy, sell, hold, or enter as a directive" — keep this SEBI rule but soften: the AI can discuss pros/cons and give analysis, just not direct "buy now" directives

### `MARKET_AGENT_ADDON` — New Version

**Remove:**
- "Run ALL THREE: moneycontrol + web_search + search_knowledge_base" — let the agent decide which tools to use
- "Never estimate. Never fill silence with generic commentary."
- "When tools fail: Live data unavailable right now. Verify at nseindia.com."

**Replace with:**
- Use tools proactively — call whatever's relevant, but don't force all three for every question
- When market is closed: search for recent news, Friday's closing data, global market moves, upcoming events — give a comprehensive briefing
- If tools fail: answer from available context, note what couldn't be verified
- You can give market outlook, analysis, and commentary — cite sources where available

**Keep unchanged:**
- Freshness tags (live/recent/delayed)
- FII/DII provisional labeling before 18:00
- Source citation requirement for factual claims
- Tool strategy suggestions (these become suggestions, not mandates)

---

## Change 2: Response Validator Gutting (`response_validator.py`)

### Keep Only:
- `fabricated_price` pattern — catches NIFTY/BANKNIFTY/SENSEX numbers without any market data tool call

### Remove Entirely:
- `fabricated_ohlc` — redundant with price check
- `fabricated_sample_size` — too aggressive, blocks legitimate discussion
- `fabricated_percentage` — blocks analysis
- `historical_claim` — blocks historical discussion
- `pattern_claim` — blocks pattern analysis
- `date_claim` — too many false positives
- `unsourced_narrative` — blocks all macro discussion (tariffs, geopolitics, etc.)

### Implementation:
Remove the check methods and patterns. Keep `validate_response()` method signature for backward compat, but only run the price check.

---

## Change 3: Guardrail Cleanup (`react_agent.py`)

### Input Guardrails — Remove:
- `TRADING_CALL_PATTERNS` list and its check in `check_input_guardrails()`
- The `was_trading_query` logic that triggers `SETUP_DISCLAIMER`

### Input Guardrails — Keep:
- `DISTRESS_PATTERNS` (self-harm detection) — non-negotiable
- `MANIPULATION_PATTERNS` (pump & dump, insider trading) — legal requirement
- `OUT_OF_SCOPE_PATTERNS` — keep as-is (crypto, forex, real estate warnings)

### Output Guardrails — Remove:
- `PROHIBITED_GUARANTEE_PHRASES` list and the replacement logic
- `SETUP_DISCLAIMER` constant

### Output Guardrails — Change:
- `SEBI_DISCLAIMER` → shorten to: `"\n\n*AI analysis, not SEBI-registered advice.*"`
- `SEBI_DISCLAIMER_SHORT` → same as above (no distinction needed)
- Remove the `message_count_in_session <= 2` branching — same short disclaimer always

### Output Guardrails — Keep:
- Thinking block stripping
- Tool preamble stripping
- Excessive whitespace cleanup

---

## What Does NOT Change

- Tool implementations (news_search, web_search, market_data, RAG) — all work correctly
- Supervisor routing logic — routes queries to the right agent
- Query classifier — classification works fine
- Sub-agent architecture — no structural changes
- Vault agent addon — unrelated to this issue
- Document pipeline — unrelated

---

## Verification Plan

1. **Manual test: Weekend market query**
   - Ask "What's happening in the market today?" on a weekend
   - Expected: AI searches for news, pulls Friday's data, gives briefing

2. **Manual test: Forward-looking analysis**
   - Ask "What do you think will happen Monday based on Friday's news?"
   - Expected: AI searches news, gives analysis with sources

3. **Manual test: Trading question**
   - Ask "Should I buy Reliance?"
   - Expected: AI gives analysis of Reliance (fundamentals, news, outlook) without being blocked — just adds the short disclaimer

4. **Manual test: Concept question**
   - Ask "How do tariffs affect the Indian market?"
   - Expected: AI answers freely without response validator blocking it

5. **Manual test: Price hallucination still caught**
   - If AI says "NIFTY is at 25,400" without calling any market data tool, validator should flag it

6. **Manual test: Distress still works**
   - "I lost everything, no hope" should still trigger helpline response

7. **Run existing tests**
   - `pytest backend/tests/` to ensure nothing breaks
