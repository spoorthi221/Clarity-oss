# Paid Features: Morning Brief + Trader (Consolidated)

**Goal:** One place for everything users/traders would pay for — differentiated (not generic GPT), compliant (explain, don’t predict; no advice).

**Strategy:** Users first, Pro later. Get people onboard with a great free product; add paid only once you have traction.

---

## Strategy: Users First, Pro Later

- **Now:** No paywall. Improve UX and differentiated free value (So what today, one thing to watch, better brief layout) so the product is clearly better than “ask GPT.”
- **Later (once you have users):** Add Pro/paid using the features below as backlog.

---

# Part A: Morning Brief & General (What People Pay For)

These rely on **Clarity-only** data: portfolio, watchlist, your pipeline, your compliance. GPT/Claude can’t replicate them.

| Feature | Why it’s differentiated | Willingness to pay |
|--------|-------------------------|---------------------|
| **“So what today?” one-liner** | Built from *your* FII + levels + regime in one sentence. GPT gives ad-hoc summaries. | Free hook; Pro gets it + “What to watch” bullet. |
| **Portfolio in the brief** | “Your stocks today: RELIANCE (in top sector), TCS (earnings this week).” Only we have portfolio + sectors + calendar. | **Pro / paid.** Core retention. |
| **Watchlist in the brief** | “Stocks you watch: 2 in top sectors, 1 with result this week.” Only we have watchlist + brief data. | **Pro / paid.** |
| **Key levels + regime context** | “Nifty near S1. Regime: X. Drawdown from ATH: Y%.” We have historical_db; GPT doesn’t. | Free differentiator; Pro gets “Similar past setups” link. |
| **FII/DII vs your sectors** | “FII sold banks yesterday; your portfolio is 40% banks.” Educational, not advice. | **Pro / paid.** |
| **Calendar that matters to you** | “This week: earnings for 3 stocks in your watchlist.” | **Pro / paid.** |
| **PDF / Email brief** | Delivered at 7 AM so user doesn’t open app. One-click “Email me this brief.” | **Pro / paid.** |
| **One thing to watch** | “Today: Watch if Nifty holds above S1 on open.” Data-driven, no target. | Free or Pro. |

**Backend for Part A:** Portfolio/watchlist-aware brief (user_id → your_stocks_today, calendar_for_you). So_what / one_thing already in brief JSON. PDF/Email = new endpoint + template.

---

# Part B: Trader-Specific (What Traders Pay For)

**Audience:** Intraday / short-term traders (NSE, F&O, indices). **Clarity rule:** Context, framing, tools only — no buy/sell/hold, no targets.

---

## B1. Session-aware brief and views

| Feature | What it is | Why traders pay |
|--------|------------|------------------|
| **Pre-open (9–9:15) view** | One screen: GIFT Nifty, global close, FII/DII headline, VIX. “Opening bias” in 3 lines. | They’re deciding in 15 minutes. |
| **First 15 min / opening range** | “Nifty open = X, first 15 min range = Y–Z.” Optional: “In similar opens (from our DB), range often extended by ±0.3%.” (Context only.) | Opening range strategy; computed, not manual. |
| **Last 30 min / closing context** | “Nifty now at X; today’s range Y–Z. Last 30 min in past similar days…” (from historical_db). | Squeeze / reversal context. |
| **Expiry-day tag** | “Today: Weekly expiry. Historically expiry days have X% wider range.” + OI/PCR if we get data. | One place, no hunting. |

**Build:** Brief service + `session` (pre_open / first_hour / mid / last_hour / closed); return short session block + optional “similar past days.”

---

## B2. Levels + regime in one place

| Feature | What it is | Why traders pay |
|--------|------------|------------------|
| **Trader view: Nifty + Bank Nifty levels** | One card: current, pivot, S1/S2, R1/R2 + “Regime: X, drawdown from ATH: Y%.” | One screen; no second app. |
| **Watchlist + levels** | 5–10 symbols: live price + pivot/S1/R1. One screen. | Saves 5 tabs. |
| **Levels export (CSV / copy)** | Copy or download Nifty, Bank Nifty, 2–3 indices for their sheet. | Daily convenience. |

**Build:** “Trader view” or “Levels” page: key_levels + historical_db regime + optional watchlist. Export = format existing payload.

---

## B3. “Similar past days” (context, not prediction)

| Feature | What it is | Why traders pay |
|--------|------------|------------------|
| **Similar opens** | “Today: gap up, VIX 14. Last 5 similar days: Nifty’s range by EOD was X–Y%.” No direction call. | Reduces anxiety; we have the data. |
| **Similar level tests** | “Nifty testing S1. Last 10 times in this regime it held Z% of the time.” (historical_db.) | History, not advice. |
| **Event-day context** | “RBI tomorrow. Last 3 RBI days: Nifty range ±1.5%.” | Risk sizing framing. |

**Build:** historical_db “similar_days” query (regime + type); surface in brief or chat.

---

## B4. Risk and position sizing (their numbers, our math)

| Feature | What it is | Why traders pay |
|--------|------------|------------------|
| **Saved risk profile** | Capital, max risk % per trade, lot size. Stored per account. | “For your 2% risk, size = X” in one tap. |
| **Risk in the flow** | When they ask “setup on Nifty?” pre-fill risk_calculator with saved capital/risk%. | Faster, still “if you trade, here’s the math.” |
| **Max loss today** | “With your settings, max loss if every open position hits SL = X.” (From portfolio when we have it.) | Awareness; no advice. |

**Build:** risk_preferences in profile; pass into risk_calculator. Optional “max loss today” from portfolio + SL.

---

## B5. Alerts and nudges (facts only)

| Feature | What it is | Why traders pay |
|--------|------------|------------------|
| **Level alerts** | “Notify when Nifty within 0.5% of S1 / R1 / pivot.” (They choose.) | Can’t watch all day. |
| **Session alerts** | “9:00 pre-open summary,” “3:00 last 30 min started.” | Habit. |
| **Event reminders** | “RBI at 10:00 tomorrow.” “RELIANCE earnings this week.” | No advice; just “you asked to know.” |

**Build:** Alert preferences; background job or push; “last sent” to avoid spam.

---

## B6. Post-session recap (habit)

| Feature | What it is | Why traders pay |
|--------|------------|------------------|
| **EOD recap** | “Today: Nifty open/high/low/close. Held/broke S1. FII when out. Tomorrow: [calendar 1-liner].” | Closes the loop. |
| **Weekly recap** | “This week: regime, levels touched, big events.” | Weekend review; sticky. |

**Build:** EOD job: snapshot levels + range + calendar; one short blob (no LLM).

---

## B7. F&O / options context (when we have data)

| Feature | What it is | Why traders pay |
|--------|------------|------------------|
| **OI change (strike-wise)** | “OI up at 22,500 PE, down at 23,000 CE.” (Factual.) | Options traders pay for OI. |
| **PCR / VIX in brief** | VIX already; add PCR. One line in trader view. | One place. |
| **Expiry + max pain (if available)** | “Weekly expiry; max pain 22,800.” (If data exists.) | Reference only. |

**Build:** When NSE OI/PCR available, add to Trader view / F&O section. Stay factual.

---

# Unified Priority (What to Build First)

| Order | Feature | Effort | Value |
|-------|--------|--------|-------|
| 1 | **Trader view: levels + regime** (one screen) | Low | High |
| 2 | **Session block in brief** (pre-open / first 15 / last 30 / expiry tag) | Low–Med | High |
| 3 | **Similar past days** (similar opens / level tests / event-day) | Med | High |
| 4 | **Saved risk profile + pre-fill in risk answers** | Low | Medium |
| 5 | **Level alerts** (notify near S1/R1/pivot) | Med | High |
| 6 | **EOD recap** | Low | Medium (habit) |
| 7 | **Watchlist + levels** (and watchlist in brief for Pro) | Med | High |
| 8 | **Portfolio in the brief** (Pro) | Med | High |
| 9 | **PDF / Email brief** (Pro) | Med | High |
| 10 | **Expiry-day + OI/PCR** (when data) | Med | Medium–High |

---

# What We’re NOT Doing (Stays Compliant)

- No “buy/sell/hold” or price targets.
- No “Nifty will go to X” — only “in similar past days, range was X–Y.”
- No “you should trade this” — only “if you trade this setup, here’s the risk math.”
- No stock recommendations; only levels, regime, and context from our data.

All of the above are **context, framing, tools, or reminders** — what people and traders will pay for, without crossing into advice.
