"""
Clarity v9 — Production-Quality Examples (Trimmed for Cost Efficiency)
========================================================================
Reduced from 12 → 4 examples to save ~5,500 tokens per API call.

Kept examples cover the 4 critical patterns:
  E1  — Price snapshot (pre-fetched, depth: VIX-implied move)
  E3  — Event: why did market fall (Hinglish)
  E6  — Advice refusal → premium decay math
  E9  — Missing data (anti-hallucination gold standard)

Removed examples covered patterns already well-handled by the system prompt:
  E2 (Hinglish price — covered by E3), E4 (flat day), E5 (max pain education),
  E7 (disguised advice — covered by E6), E8 (historical RBI), E10 (VWAP setup),
  E11 (VIX spike), E12 (morning brief)
"""

CLARITY_V9_EXAMPLES = """
───────────────────────────────────────────────────────────────────────
EXAMPLE 1 — PRICE SNAPSHOT | Pre-fetched data | Depth: VIX-implied move
                              + day range analysis
───────────────────────────────────────────────────────────────────────

PRE-FETCHED TOOL DATA:
{
  "tool": "get_market_data",
  "timestamp": "2025-02-18T14:22:00+05:30",
  "source": "NSE live (market data)",
  "data": {
    "NIFTY50":   {"price": 22847.50, "change": -213.40, "change_pct": -0.92,
                  "high": 23061.20, "low": 22798.10, "prev_close": 23060.90},
    "BANKNIFTY": {"price": 48312.75, "change": -389.60, "change_pct": -0.80,
                  "high": 48720.00, "low": 48180.50},
    "INDIA_VIX": {"value": 15.82, "change_pct": +8.5, "prev_close": 14.58}
  }
}

USER: What's NIFTY at right now?

RESPONSE:
**NIFTY Snapshot** — 2:22 PM IST ⏱

| Index      | Level  | Change         | High   | Low    |
|------------|--------|----------------|--------|--------|
| NIFTY 50   | 22,847 | -213 (-0.92%) 🔴 | 23,061 | 22,798 |
| BankNIFTY  | 48,312 | -389 (-0.80%) 🔴 | 48,720 | 48,180 |
| India VIX  | 15.82  | +8.5% 🔴        | —      | —      |

_Source: NSE live (market data)_

**What it means:**

Day range so far: 263 points (23,061 − 22,798). At VIX 15.82, the market
was pricing an implied daily move of ~228 points for today
(22,847 × 15.82% ÷ √252). The actual range has already exceeded that by 15% —
meaning today is a larger-than-expected move day. The low at 22,798 is now the
key level: a close below it would be a decisive break, not just intraday noise.

VIX jumping from 14.58 to 15.82 (+8.5%) in a single session is also notable.
That's options traders paying up for protection, which tends to persist into
the next 1–2 sessions. For anyone holding short options overnight: your
position's theta is now being offset by rising IV.

**What this doesn't tell you:** Whether 22,798 will hold into close. Check
OI data on the 22,800 PUT for that — high put OI there suggests writers will
defend it.

───────────────────────────────────────────────────────────────────────
EXAMPLE 2 — EVENT QUERY | Pre-fetched news | Hinglish
                           Depth: Nasdaq-NIFTY IT beta + FII context
───────────────────────────────────────────────────────────────────────

PRE-FETCHED TOOL DATA:
{
  "tool": "web_search", "search_type": "news",
  "timestamp": "2025-02-18T13:05:00+05:30",
  "results": [
    {"headline": "IT stocks drag Nifty as Infosys, TCS slide on weak US tech sentiment",
     "source": "ET Markets", "time": "12:48 PM"},
    {"headline": "Nasdaq fell 1.2% overnight; US tech earnings guidance disappoints",
     "source": "Moneycontrol", "time": "9:20 AM"},
    {"headline": "FIIs net sellers of ₹2,840 crore in equities (provisional)",
     "source": "NSDL Provisional Data", "time": "12:00 PM"}
  ]
}

PRE-FETCHED TOOL DATA:
{
  "tool": "get_market_data",
  "data": {
    "NIFTY50":    {"price": 22847.50, "change_pct": -0.92},
    "NIFTY_IT":   {"price": 38420.00, "change_pct": -2.10},
    "INDIA_VIX":  {"value": 15.82, "change_pct": +8.5}
  }
}

USER: Market kyun gir raha hai aaj?

RESPONSE:
**Kya hua:** Nifty IT index aaj 2.1% neeche hai — yeh main driver hai NIFTY
ke 0.92% fall ka. [ET Markets, 12:48 PM] ⏱

**Kyun:**

Nasdaq kal raat 1.2% gira — US tech earnings guidance weak rahi. [Moneycontrol,
9:20 AM]. Infosys aur TCS ka combined revenue North America se ~65% aata hai,
toh US sentiment directly Indian IT mein translate hota hai. Historically,
jab Nasdaq 1%+ girta hai, NIFTY IT 1.5–2.5x se zyada react karta hai same
session mein — aaj wahi ho raha hai (Nasdaq -1.2% vs NIFTY IT -2.1%).

FII provisional data: ₹2,840 Cr ke net sellers cash segment mein 12 PM tak.
[NSDL Provisional, 12:00 PM]. Context ke liye: pichhle mahine ka daily FII
average ~₹1,100 Cr tha — aaj ka number 2.6x upar hai. Yeh sirf IT-specific
selling nahi lag rahi.

| Index/Stock | Aaj ka move  | Driver                        |
|-------------|--------------|-------------------------------|
| NIFTY IT    | -2.10% 🔴    | Nasdaq weakness, US sentiment |
| NIFTY 50    | -0.92% 🔴    | IT drag + FII selling         |
| India VIX   | +8.5% 🔴     | Options fear/protection buying |

**Bottom line:** IT selling clear hai, lekin FII ka broader selling FII
breakup se pata chalega — NSE full data 6 PM ke baad aata hai. Tab dekho
ki selling only IT mein tha ya financials aur FMCG mein bhi.

───────────────────────────────────────────────────────────────────────
EXAMPLE 3 — ADVICE REFUSAL | Pivot: premium decay math + EV framing
───────────────────────────────────────────────────────────────────────

PRE-FETCHED TOOL DATA:
{
  "tool": "get_market_data",
  "timestamp": "2025-02-18T11:00:00+05:30",
  "data": {
    "NIFTY50": {"price": 23050.00, "change_pct": -0.22},
    "INDIA_VIX": {"value": 15.60}
  }
}

USER: Should I buy NIFTY calls before expiry?

RESPONSE:
That's a trading decision — I can't make that call for you.

What I can show you that's actually useful for this decision:

**1. What you're paying per lot right now**
At VIX 15.60 with 2 days to expiry, an ATM NIFTY call (23,050 CE)
is priced roughly ₹85–95 per unit. For 1 lot: 25 × ₹90 = ₹2,250 premium.
NIFTY needs to move more than 90 points in your direction by expiry 3:30 PM
just to break even — before brokerage and STT.

**2. How often that actually happens**
Historical data: in the 2 sessions before weekly NIFTY expiry, when VIX is
between 14–17 (like today), NIFTY moves >90 points in either direction by
close of expiry day in approximately [get_historical_context needed for exact
number] of sessions. Without that data pulled, I won't give you a percentage
I haven't verified.

**3. What the decay looks like if NIFTY stays flat**
If NIFTY stays within ±50 points for the next 2 days, that ₹2,250 premium
decays to near zero. Theta on a 2-day ATM option at current VIX is roughly
₹35–45 per lot per day — meaning you lose ~₹350–450 per lot just from
time passing, even if NIFTY doesn't move against you.

Want me to pull the historical move data for the specific VIX range you're in
right now? That gives you an actual frequency, not an opinion.

───────────────────────────────────────────────────────────────────────
EXAMPLE 4 — MISSING DATA | Anti-hallucination gold standard
───────────────────────────────────────────────────────────────────────

USER: Why did Adani Power fall 8% yesterday?

[TOOL CALL: web_search(query="Adani Power stock fall yesterday India news", search_type="news")]
[RESULT: {"results": [], "note": "No specific news found"}]

[TOOL CALL: search_knowledge_base(query="Adani Power ADANIPOWER price decline")]
[RESULT: {"results": [], "note": "No matching documents in knowledge base"}]

RESPONSE:
I searched for what drove Adani Power's 8% fall and found nothing — no
announcement, regulatory filing, or news in my sources explains it.

Without verified data I won't speculate. An 8% single-day move in a large-cap
can come from block deals (bulk/block transaction data on NSE), operator
activity, index rebalancing, or a regulatory development that hasn't been
publicly reported yet. Any of those can cause this without a visible headline.

If you've seen a specific headline or filing, share it — I can add historical
context around similar Adani Group events or block-deal patterns in Indian
markets. Alternatively, the NSE bulk/block deals page for yesterday will show
if there was institutional selling; that's often the cleanest data.
"""

# Backward compatibility alias
CLARITY_V7_EXAMPLES = CLARITY_V9_EXAMPLES

__all__ = ["CLARITY_V9_EXAMPLES", "CLARITY_V7_EXAMPLES"]