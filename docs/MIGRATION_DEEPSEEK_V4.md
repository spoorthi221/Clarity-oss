# Claude → DeepSeek V4 migration

**Status**: shipped 2026-04-29. Default LLM provider is now **DeepSeek V4** via the
Anthropic-compatible endpoint at `https://api.deepseek.com/anthropic`.

## Why

DeepSeek V4 (released 2026-04-24) supports the Anthropic API natively. Switching
provider becomes a `base_url` change — no rewrite of call sites needed beyond a
thin factory.

Approximate cost gap (per 1M tokens):

| | Input | Output |
|---|---|---|
| Claude Sonnet 4.5 | $3.00 | $15.00 |
| Claude Haiku 4.5 | $1.00 | $5.00 |
| **DeepSeek V4 Pro** | **$1.74** | **$3.48** (promo: $0.435 / $0.87 through May 5) |
| **DeepSeek V4 Flash** | **$0.14** | **$0.28** |

Net: ~5–10× cost reduction across the stack, even without prompt caching.

## What changed

### New: `services/llm_client.py`

Single factory used by every Claude-API caller:

```python
from services.llm_client import get_llm_client, get_sync_llm_client, get_chat_anthropic

client = get_llm_client()                           # AsyncAnthropic, points at active provider
sclient = get_sync_llm_client()                     # Anthropic (sync)
llm = get_chat_anthropic(model=..., temperature=0)  # LangChain ChatAnthropic, same routing
vision = get_anthropic_vision_client()              # Real Anthropic only — None if no key
```

Routing controlled by `LLM_PROVIDER` env var:
- `deepseek` (default) — points the Anthropic SDK at DeepSeek's compat endpoint
- `anthropic` — real Anthropic (fallback / for vision)

### Updated settings (`config.py`, `settings.py`)

New keys:
- `llm_provider` (default `"deepseek"`)
- `deepseek_api_key`
- `deepseek_base_url` (default `https://api.deepseek.com/anthropic`)
- `llm_model` now defaults to `deepseek-v4-pro`
- `llm_model_light` now defaults to `deepseek-v4-flash`
- `anthropic_api_key` is now **optional**

Provider-aware required-key validation: `DEEPSEEK_API_KEY` is required when on
DeepSeek; `ANTHROPIC_API_KEY` only when `LLM_PROVIDER=anthropic`.

### Migrated call sites (~17 files)

All swap raw `AsyncAnthropic(api_key=...)` / `Anthropic(api_key=...)` /
`ChatAnthropic(...)` for the factory:

- Services: `document_classifier_service`, `document_parser_service`,
  `memory_extractor`, `conversation_summarizer`, `moderation`,
  `contextual_prompts_service`, `stock_research_service`
- Agents: `agent/sub_agents/base.py`, `agent/sub_agents/casual_agent.py`,
  `agent/judge_llm.py`, `agent/education_agent.py`, `agent/react_agent.py`,
  `agents/specialist_base.py`
- Tools: `agent/tools/youtube_search.py`, `agent/tools/web_search.py`
- Routes: `routes/chat.py` (text path)
- Eval: `eval/judge.py`, `eval/runner.py`
- Tests: `tests/test_ai_quality.py`

Hardcoded `claude-sonnet-*` / `claude-haiku-*` model strings replaced with
`settings.llm_model` / `settings.llm_model_light`.

## Caveats — what still uses real Anthropic

DeepSeek's Anthropic-compat endpoint **does not** support:
- Vision/image blocks
- PDF document blocks
- `cache_control` annotations
- `anthropic-beta` / `anthropic-version` headers
- Anthropic's built-in `web_search_20250305` tool

Three code paths therefore stay on real Anthropic and only run when
`ANTHROPIC_API_KEY` is set. They degrade gracefully (return `None` /
fall back to other providers) when the key is missing:

1. **Document Vault — vision OCR fallback** (`services/document_parser_service.py`,
   `services/document_classifier_service.py`). Fires only when Docling fails
   on a scanned/photo PDF — already a rare path. Uses Claude Haiku.
2. **Chat image messages** (`routes/chat.py:process_image_with_claude`).
   Returns a clear error message if no Anthropic key set.
3. **Anthropic web search tool** (`agent/tools/web_search.py:_search_anthropic`).
   Caller already falls back to Tavily / Google when this returns `None`.

A future pass can replace all three with **DeepSeek-OCR-2** (purpose-built for
financial document OCR) and a non-Anthropic web search backend, removing the
Anthropic dependency entirely.

## How to roll back

Set env vars and restart:

```
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
LLM_MODEL=claude-sonnet-4-6
LLM_MODEL_LIGHT=claude-haiku-4-5-20251001
```

No code change needed.

## Required env vars (production)

```
LLM_PROVIDER=deepseek                         # default; can omit
DEEPSEEK_API_KEY=sk-...                        # REQUIRED
DEEPSEEK_BASE_URL=https://api.deepseek.com/anthropic   # default; can omit
ANTHROPIC_API_KEY=sk-ant-...                  # optional, enables vision OCR fallback + image chat
```

## What you should test before fully cutting over

1. Document classification — upload Form 16, CAS statement, contract note;
   confirm `documentType` and taxonomy folder are correct.
2. Document extraction — same docs; verify `extractionConfidence` per-field
   stays close to Claude baseline (within 5%).
3. Chat — basic finance Q&A, multi-step agent loops, market data.
4. RAG — historical NSE queries cite real chunks.
5. Vision fallback — upload a photographed (not text-PDF) document; confirm
   parser still completes when `ANTHROPIC_API_KEY` is set; confirm graceful
   skip + clear log when it isn't.

## Cost engineering

DeepSeek's pricing structure has three knobs we can pull:

### 1. Pro vs Flash split (12× cost gap)

V4-Pro is ~12× more expensive than V4-Flash on both input and output. Default
routing uses Flash for most paths and Pro for extraction + specialist research.
Verify Pro doesn't creep into chat by accident.

| Path | Model | Why |
|---|---|---|
| Document classification | Flash | Simple categorization |
| Document extraction | Flash | Verified 100% accuracy vs Pro on 5 doc types (see below) |
| Conversation summarization | Flash | Pure summarization |
| Memory extraction | Flash | Short fact extraction |
| Moderation | Flash | Yes/no verdict |
| Casual chat (sub-agents) | Flash | High volume, simple replies |
| Specialist research | Pro | Deep reasoning over RAG + many tools |
| Stock research reports | Pro | Long-form structured output |

### Extraction bake-off (2026-04-29)

Field-by-field accuracy on 5 Indian document types:

| Document | Pro accuracy | Flash accuracy |
|---|---|---|
| Form 16 | 7/7 (100%) | 7/7 (100%) |
| CAS statement | 3/3 (100%) | 3/3 (100%) |
| Contract note | 6/6 (100%) | 6/6 (100%) |
| Form 26AS | 6/6 (100%) | 6/6 (100%) |
| EPF passbook | 5/5 (100%) | 5/5 (100%) |

- **Pro: $0.00322** for 5 docs, avg latency 8.2s
- **Flash: $0.00026** for 5 docs (12.4× cheaper), avg latency 7.4s (10% faster)

Decision: extraction now defaults to Flash (`document_parser_service.py`).
Override via `LLM_EXTRACTION_MODEL=deepseek-v4-pro` env var if a regression
shows up on noisy OCR'd text. Bake-off script preserved at
`backend/tests/test_extraction_bakeoff.py` for re-running.

### 2. Automatic prefix caching (10× discount on cached input)

DeepSeek caches input prefixes automatically — no `cache_control` annotation
needed (unlike Anthropic). When two requests share a long identical prefix
(typically the system prompt), the second request gets a **10× discount on the
cached portion**.

For this to work, your system prompts must be **byte-identical across calls**:
- ✅ Stable system prompt → cached on the second call onwards
- ❌ Per-user data injected into the prefix (`{user_id}`, current timestamp,
     etc.) → cache miss every time

Audit any system prompts that interpolate user-specific data — push that data
into the user message instead so the system prefix stays cache-friendly.

### 3. max_tokens caps (bounded worst-case)

`max_tokens` is a CAP, not a billed amount. But uncapped values let runaway
generations (or jailbreak attempts) burn 8000+ output tokens on a single call.
We tightened the obvious bleed sites:

- `agent/react_agent.py` legacy fallback: 8192 → 2048
- `services/stock_research_service.py`: 8000 → 4000
- `agent/education_agent.py`: 2000 → 1200
- `services/moderation.py`: 512 → 256
- `services/conversation_summarizer.py`: 500 → 300

### Realistic cost projection

Assuming a realistic Clarity user query mix (chat-heavy, with extraction
amortized across uploads):

| Query type | Share | Avg in/out tokens | Model | Cost/query |
|---|---|---|---|---|
| Casual chat | 60% | 200 / 200 | Flash | $0.000084 |
| Market with tool use | 25% | 400 / 200 | Pro | $0.0014 |
| Document extraction (per upload) | 10% | 1000 / 500 | Pro | $0.0035 |
| Specialist research | 5% | 800 / 1500 | Pro | $0.0066 |

**Weighted average per query: ~$0.0011** (before caching, with extraction on Pro).

After moving extraction Pro → Flash (12× cheaper, verified same accuracy):
**~$0.00065 per query.**

After ~50% prompt-cache-hit rate on system prompts (10× discount on cached
input):
**~$0.00045 per query.**

Daily cost at scale (post-optimization):

| DAU | Queries/user/day | Total queries | Cost/day | Cost/month |
|---|---|---|---|---|
| 100 | 10 | 1,000 | $0.45 | **$14** |
| 1,000 | 5 | 5,000 | $2.25 | **$68** |
| 10,000 | 5 | 50,000 | $22.50 | **$675** |
| 50,000 | 5 | 250,000 | $113 | **$3,400** |

For comparison, the same volumes on Claude Sonnet+Haiku mix would have been
roughly **8-12× higher** ($110, $540, $5,400, $27,000 / month respectively).

To push further:
- Per-user daily token quota (3K tokens/user/day) — caps abuse, doesn't
  reduce average cost but cuts the tail
- Audit system prompts to ensure they're truly stable (cache-friendly)
- Consider DeepSeek's `cache_creation` vs `cache_read` reporting for telemetry

## Resilience layer (added 2026-04-29)

Every LLM call now goes through a wrapper in `services/llm_client.py` that
applies three protections automatically — no per-callsite changes needed:

### Retry + exponential backoff

- Up to **3 attempts** per call
- Backoff: **1s → 2s → 4s** with ±20% jitter
- Retries on: HTTP 429, 500/502/503/504, connection/timeout errors
- Does NOT retry on: 401/403 (auth), 400/422 (validation) — fast fail

### Circuit breaker

Per-provider breaker (one each for `deepseek` and `anthropic`). State machine:

```
closed (normal) → [5 failures in 60s] → open (fail fast for 30s)
                                         → half-open (allow 1 probe)
                                         → success: closed | failure: open
```

When `open`, calls raise `CircuitOpen` immediately without hitting the API.
Stops a degraded API from blocking the event loop and cascading delays into
your chat endpoint.

Inspect state at runtime:
```python
from services.llm_resilience import all_breaker_stats
all_breaker_stats()
# [{"name": "deepseek", "state": "closed", "recent_failures": 0, ...}]
```

### Per-call telemetry

Every call emits a structured JSON line on the `clarity.llm.telemetry` logger:

```json
{
  "event": "llm_call", "ok": true, "model": "deepseek-v4-flash",
  "latency_ms": 2050, "input_tokens": 14, "output_tokens": 50,
  "cache_read_tokens": 0, "stop_reason": "end_turn",
  "attempts": 1, "breaker": "deepseek", "breaker_state": "closed"
}
```

Cloud Run + Sentry parse JSON lines automatically. Use this for:
- Cost telemetry (sum input_tokens × price across the day)
- 429 rate alerting (`ok: false, error: HTTP 429`)
- Latency p95/p99 monitoring
- Attempt-count distribution (high `attempts` → upstream is unhealthy)

### Tests

`backend/tests/test_llm_resilience.py` covers:
- Retry-then-succeed (429, 429, ok → 3 attempts, returns ok)
- Non-retryable (401 → no retry, fast fail)
- Circuit trip (5 sustained failures → breaker opens, next call rejected with 0 upstream calls)
- Half-open recovery (cooldown + success probe → breaker closes)

## Known follow-ups

- [ ] Add per-user daily DeepSeek token quota (cost cap, abuse prevention)
- [ ] Wire DeepSeek-OCR-2 as the vision backend (kills the residual Anthropic dep)
- [ ] Audit system prompts for cache-friendliness (no per-call user data in the prefix)
- [ ] Auto-failover: when DeepSeek breaker is open and ANTHROPIC_API_KEY is set,
      transparently swap providers for the duration of the cooldown
- [ ] Wire telemetry log lines to Sentry / Cloud Monitoring metrics
