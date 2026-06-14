# Morning Brief: UX Improvements

**Goal:** Fix morning brief UX so the product is clearly better than “ask GPT” and worth returning to.

**Paid features (brief + trader):** See **[PAID_FEATURES.md](PAID_FEATURES.md)** for a single consolidated list of what people and traders would pay for.

---

## UX Improvements (Current Pain Points)

### 1.1 Loading experience
- **Problem:** Single spinner + “Generating your morning brief…” — user has no sense of progress.
- **Fix:** **Skeleton load** — show 6 section cards with placeholder blocks (title + 2–3 grey bars). Sections fill in as data arrives, or all at once if backend returns in one shot. Feels faster and more structured.

### 1.2 Quick Take and “So what?”
- **Problem:** Quick Take is often a wall of text or a generic fallback; there’s no single **“So what for today?”** line.
- **Fix:**
  - **One clear “So what today?” line** at the top (e.g. “Nifty near S1 with FII selling — watch for support hold.”). Backend should derive this from FII + key levels + regime (no prediction, just framing). GPT can’t do this consistently from *your* structured data.
  - Quick Take below as 3–4 bullets max; keep sentences short.

### 1.3 Global cues
- **Problem:** Global cues are one long text blob (e.g. “US Futures: … | GIFT Nifty: …”). Hard to scan.
- **Fix:** When backend sends **structured cues** (e.g. S&P, Dow, Gold, Crude, USD/INR with value + change), render as **small chips or a compact grid** (name, value, %). If only text, parse “🟢/🔴 Name: value (+X%)” and show as chips. Much easier to scan.

### 1.4 Section hierarchy
- **Problem:** All sections look the same; “Key levels” and “FII/DII” are as prominent as “Calendar.” For a trader, levels + flows matter most.
- **Fix:** **Order sections by importance** (e.g. Key levels → FII/DII → Global cues → Sector rotation → Sentiment → Calendar). Optionally **collapse** Calendar by default with “Show calendar” toggle.

### 1.5 Empty / error states
- **Problem:** “No data available” and generic error copy.
- **Fix:** Per section: short, friendly copy (“FII/DII data will appear after NSE release”) and a “Refresh” or “Check NSE” link. Full-page error: “Brief couldn’t load. [Refresh]. If this keeps happening, check your connection.”

### 1.6 Time-of-day relevance
- **Problem:** Same layout at 7 AM and 2 PM.
- **Fix:** **Pre-market (before 9:15):** Emphasize “Opening bias” (global + GIFT Nifty + overnight). **After open:** Emphasize “Key levels” and “Sector rotation.” Optional: small label “Pre-market brief” vs “Intraday update.”

### 1.7 “How to use” sidebar
- **Problem:** Static bullets; not contextual.
- **Fix:** **Contextual tip** based on section (e.g. when Key levels visible: “Use S1/R1 for risk planning, not as targets”). Or one rotating tip per day. Reduces clutter, increases usefulness.

---

## Implementation priority (UX only — now)

1. Skeleton loading for all sections.
2. Backend: `so_what_today` and `one_thing_to_watch` in brief response; frontend shows at top.
3. Global cues as chips (from structured data or parsed text).
4. Section order: Key levels, FII/DII, Global, Sector, Sentiment, Calendar.
5. Friendlier empty/error states.
6. Regime + levels context in Key levels section (historical_db).
