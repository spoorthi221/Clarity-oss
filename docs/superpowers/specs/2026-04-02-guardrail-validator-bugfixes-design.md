# Guardrail & Validator Bug Fixes

**Date:** 2026-04-02
**Scope:** 4 targeted bug fixes in `react_agent.py` and `response_validator.py`
**Risk:** Low — no architectural changes, no new dependencies

---

## Bug 1: Response validator falsely flags pre-fetched market context

**File:** `backend/agent/response_validator.py`

**Root cause:** `_check_fabricated_prices` and `_check_fabricated_ohlc` only check
`tool_outputs` from the current conversation turn. Pre-fetched live market context
is injected as a SystemMessage before the agent runs — its numbers never appear
in `tool_outputs`, so every price from pre-fetched context triggers a
`fabricated_price` violation. This causes the retry loop, producing the awkward
"You're right — I used pre-fetched live data without verifying it" response.

**Fix:**

1. Add `moneycontrol` and `moneycontrol_data` to the market tool name whitelist
   in `_check_fabricated_prices` (line 162-165) and `_check_fabricated_ohlc`
   (line 352-357). Currently only `get_market_data` and `market_data` are
   whitelisted.

2. Add an optional `prefetched_context: str = ""` parameter to
   `validate_response()`. When a price value appears in the pre-fetched context
   string, skip the violation — the number came from a legitimate live data
   injection, not hallucination.

3. In `react_agent.py`, pass the live market context string to
   `validate_response()` in both the `chat()` method (line 660) and the
   `chat_stream()` method (line 1109).

---

## Bug 2: `insurance` in OUT_OF_SCOPE guardrail blocks core vault feature

**File:** `backend/agent/react_agent.py`, line 202

**Root cause:** `OUT_OF_SCOPE_PATTERNS` includes `r"\b(insurance|lic|term\s+plan)\b"`.
Insurance is a core vault feature — insurance documents, coverage analysis, expiry
alerts, `insurance_check` / `insurance_review` / `insurance_coverage` are all
classifier phrases for `CLARITY_AI_QUERY`. Any query containing "insurance" gets
a WARN, which then cascades into Bug 3 (wrong disclaimer).

**Fix:** Remove line 202 entirely. All three terms are legitimate:
- `insurance` — vault documents, coverage analysis, expiry alerts
- `lic` — LIC policy documents in vault, education queries about LIC plans
- `term plan` — term insurance education, vault document queries

---

## Bug 3: `was_trading_query` conflates all WARN types

**File:** `backend/agent/react_agent.py`, lines 571 and 834

**Root cause:** `was_trading_query = guardrail_result == GuardrailResult.WARN`
sets the flag for ALL warn types — trading calls, out-of-scope topics, everything.
This causes the setup disclaimer ("Setup analysis based on historical patterns,
not a trading call") to appear on insurance queries, property questions, etc.

**Fix:** Use `input_guardrail_label()` (already exists at line 365) to distinguish
warn types. Only set `was_trading_query = True` when the label is `"trading_call"`.

```python
# Before (broken):
was_trading_query = guardrail_result == GuardrailResult.WARN

# After (correct):
was_trading_query = (
    guardrail_result == GuardrailResult.WARN
    and input_guardrail_label(guardrail_result, message) == "trading_call"
)
```

Apply the same fix in the streaming path at line 834.

---

## Bug 4: `unsourced_narrative` pattern too aggressive

**File:** `backend/agent/response_validator.py`, lines 377-417

**Root cause:** `_check_unsourced_narratives` only whitelists
`["web_search", "search_market_news", "moneycontrol"]` as valid news sources.
But the knowledge base RAG tool, historical context tool, and morning brief tool
are all legitimate sources for macro narrative context. Queries routed through
the research agent or news agent with pre-fetched data still trigger violations
because those tool names aren't in the whitelist.

**Fix:** Expand the news tool whitelist to include:
- `search_knowledge_base` — RAG over NSE/BSE announcements and news (2020-2024)
- `get_historical_context` — historical patterns include macro narratives
- `get_morning_brief` — morning briefs contain macro context
- `generate_research_report` — research reports cite macro drivers
- `detect_setup` — setup analysis references market drivers

---

## Files Changed

| File | Changes |
|------|---------|
| `backend/agent/react_agent.py` | Remove insurance from OUT_OF_SCOPE (line 202), fix `was_trading_query` (lines 571, 834), pass prefetched context to validator (lines 660, 1109) |
| `backend/agent/response_validator.py` | Add `prefetched_context` param, whitelist moneycontrol in price checks, expand narrative tool whitelist |

## Testing

- Query "show my insurance documents" — should route to vault, no WARN, no setup disclaimer
- Query "what's NIFTY at?" with pre-fetched context showing a price — should not trigger retry
- Query "should I buy RELIANCE?" — should still get trading_call WARN + setup disclaimer
- Query with "tariff" after research agent calls `get_historical_context` — should not flag as unsourced
