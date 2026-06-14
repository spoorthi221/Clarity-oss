# What Traders Will See Now

## Example 1: Time-Sensitive Query (RBI Decision)

### Query:
```
Kai RBI decision hal, I'm holding 26000 CE weekly, 2 DTE. Exit now or hold?
```

### What Happens Internally:
1. System detects keywords: "RBI decision", "today's" context → TIME-SENSITIVE
2. Agent IMMEDIATELY calls `web_search` with "RBI decision latest 2025"
3. Agent also calls `get_market_data` for NIFTY levels
4. Combines web_search result with probability calculation

### What Trader Sees:
```
⚡ RBI holds rates unchanged at 5.25% (unanimous vote).

Your 26000 CE position:
- Current premium: ₹120 (if Kite open now)
- ⏱️ Data: 2025-02-16 14:32 IST (~2 min old) — verify current price with Zerodha
- 2 DTE theta decay: ~₹30/lot/day remaining

Decision framework:
1. If RBI cuts → typically rally (CE would gain). Risk: further hawkishness.
2. If RBI stays cautious → theta kills 70% of premium by expiry

Historical pattern: After unchanged decision on days -2, DTE ceiling has held 55% of time (n=84, Jan 2024-Feb 2025)
```

## Example 2: Historical Win Rate Cited

### OLD (Bad):
```
VWAP setup triggers show 62% win rate based on pattern analysis.
```

### NEW (Good):
```
VWAP setup triggers show 62% win rate (n=147, Sep 2024-Feb 2025, last updated 2025-02-16).
This means: In the last 6 months, this specific setup worked 147 times, succeeding 62% of the time.
```

## Example 3: Market Data Response

### Query:
```
What's NIFTY doing right now?
```

### Response Includes:
```json
{
  "index": "NIFTY50",
  "current": 24580.45,
  "change": +125.30,
  "change_percent": "+0.52%",
  "data_timestamp": "2025-02-16T14:32:15Z",
  "data_freshness": "⚡ LIVE (< 1 min old)",
  "source": "kite_live",
  "market_mood": "Positive bias - cautiously optimistic",
  "note": "Data is real-time from Zerodha Kite API"
}
```

## Example 4: Stale Data Warning (During Market Hours)

### Query:
```
Quick view of market setup
```

### Fallback Scenario (if Kite fails):
```
Current market snapshot:
- NIFTY: ~24,550 (web search data, ~12 min old)
- ⚠️ WARNING: Data is stale. Markets open until 15:30 IST.
- Verify current levels with your broker (Kite, Angel, Finviz) before entering any position.
- Recommended: Use this for context only, not for entry/exit decisions.
```

## Visual Indicators Legend

| Icon | Meaning | Action Required |
|------|---------|-----------------|
| ⚡ | LIVE data < 1 min old | Safe for immediate decisions |
| ⏱️ | ~5 min delayed | Acceptable, but verify before large trades |
| ⚠️ | 15-30 min old or stale | DO NOT trade on this alone |
| 🚨 | > 30 min old | Refresh data immediately |

## Data Period Examples

### For Probabilities:
- ✅ "62% win rate (n=147, Sep 2024-Feb 2025, updated 2025-02-16)"
- ❌ "62% win rate" (no context)
- ❌ "Recent data shows 62% win rate" (too vague)

### For Market Events:
- ✅ "2025-02-16 14:32 IST — NIFTY rallied 0.5% on RBI hold"
- ❌ "NIFTY rallied on RBI news" (no timestamp)
- ❌ "Today NIFTY jumped" (if data is 2 hours old)

## Trader Expectations Met

✅ **Live Prices**: 
- If Kite connected: Real-time ⚡ LIVE indicator
- If fallback to web: ⚠️ Warning about stale data
- Trader can decide: Use for decision or wait

✅ **Historical Context**:
- Every statistic includes time period
- Sample size always shown
- Last updated date included
- Prevents confusion with old data

✅ **Trust Rebuilt**:
- Transparent about data age
- Clear when to use vs. verify
- No hidden stale data
- Shows exact timestamp of every number

## System Prompt Changes (Under the Hood)

The agent now checks:
1. ✅ Is this a time-sensitive query? → Use web_search FIRST
2. ✅ Am I citing historical stats? → Include data_period + last_updated
3. ✅ Did tool return data_timestamp? → Display it in response
4. ✅ Is data > 5 min old during market hours? → Add ⚠️ warning
5. ✅ Did tool return data_freshness? → Show indicator to user

This happens automatically for every response.
