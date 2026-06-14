# Research: Combining Compare & Analysis for Indian Market Traders

**Date:** February 24, 2026  
**Scope:** Product & UX evaluation for merging "Compare" (Head-to-Head) and "Analysis" (Data & Flow) into a single feature, from the viewpoint of Indian market traders and investors.

---

## 1. Current State in Clarity

| FAST ACCESS Card | Destination | What it does |
|------------------|-------------|--------------|
| **Analysis** (Data & Flow) | `/market` | NIFTY 50 list, live prices, search, refresh; link to Compare in header |
| **Compare** (Head-to-Head) | `/market/compare` | Two-stock comparison: 65+ metrics, 8 tabs (Overview, Valuation, Growth, Profitability, Safety, Returns, Ownership, AI Insights) |

Additional context:
- **Stock detail** (`/market/stock/[symbol]`) offers single-stock deep-dive (chart, fundamentals, insiders, news) and a prominent **Compare** CTA that pre-fills the current symbol.
- **Navigation** lists "Market Intelligence" → `/market` (same as Analysis). Compare is **not** in the main nav; it’s only in FAST ACCESS and from Market/Stock pages.

So today: "Analysis" is really **market data / index view**; "Compare" is **dedicated head-to-head**. The label "Analysis" is somewhat overloaded (sounds like deep analysis, but links to the list).

---

## 2. How Indian Traders Think and Decide

### Evidence from behavior and platforms

- **SEBI (2024):** A large share of intraday traders trade frequently without a clear strategy or systematic analysis; loss rates are high. Reducing friction to **structured analysis and comparison** can support better decisions.
- **Decision sequence:** Typical flow is **scan → shortlist → compare or deep-dive**. "Compare" and "see market data" are steps in the same job: *decide what to trade or invest in*.
- **Indian platforms:**
  - **Moneycontrol:** Peer comparison is reached **from the stock page** (e.g. peer-comparison section), not as a separate top-level product. Comparison is part of the stock research flow.
  - **Screener.in:** Single-page comparison tables (many metrics, sortable). Comparison is the main way to analyze multiple names.
  - **Zerodha Kite:** Dense single-screen data and charting; no prominent "Compare" product. Focus is on one symbol at a time with high information density.
  - **Groww:** Simpler, watchlist + chart + basic screeners; comparison is not a primary surface.

So in India, comparison is either **inside** the research/stock flow (Moneycontrol) or **the** analysis paradigm (Screener). Few apps expose "Compare" and "Analysis" as two equal top-level pillars.

---

## 3. Answers to Your Questions

### Does separating Compare and Analysis create unnecessary friction or cognitive load?

**Yes, to a degree.**

- **Two FAST ACCESS cards** for closely related tasks ("Data & Flow" vs "Head-to-Head") force a choice every time: "Do I want analysis or compare?" In practice, users often need both in one session (scan list → pick two → compare).
- **"Analysis" is ambiguous:** It suggests deep analysis but lands on the NIFTY list. Users looking for "compare two stocks" may not think "Analysis"; users looking for "market data" might not think "Compare." So the split doesn’t cleanly match mental models.
- **Compare is buried in nav:** Compare isn’t under "Navigation"; it only appears in FAST ACCESS and from Market/Stock. That can make it feel like a separate tool rather than part of one research flow.

Friction is moderate rather than severe, but the current split doesn’t reduce cognitive load; it asks users to classify their intent twice (which card + what to do next).

### Would merging them improve clarity, speed, and decision-making?

**Yes, if the merged experience is designed as one "Research / Market" hub.**

- **Clarity:** One entry point: "Market" or "Research" (or "Analysis" if you keep the name). Inside, two clear modes: **Browse / Data** (list, indices) and **Compare** (head-to-head). Intent is chosen in context (e.g. "Compare these two" from list or stock page) instead of at the dashboard.
- **Speed:** One tap to the hub; from there, compare is one more tap or a pre-filled flow from stock page. Fewer dashboard decisions.
- **Decision-making:** Aligning with real flow (scan → shortlist → compare) in one place can encourage using comparison as part of analysis instead of trading without it.

### What would traders actually expect when they click such a feature?

- **Retail / long-term investors:** "I want to see the market and compare a few stocks (e.g. in the same sector)." Expect: list/screener-like view and an obvious way to compare 2–3 names.
- **Intraday / active traders:** "I want quick data and maybe compare two names (e.g. RELIANCE vs TATASTEEL)." Expect: fast access to prices and a clear compare path.
- **Options traders:** "I want to see underlying and maybe compare underlyings or strikes." Expect: same hub, with comparison available when relevant.

So they expect **one place** that offers both "see market / data" and "compare stocks," with comparison discoverable and easy from list or stock page.

### How should the interface and outputs be structured for maximum usefulness?

Recommended structure:

1. **Single hub:** One FAST ACCESS card (e.g. **"Market"** or **"Research"**) → `/market`.
2. **Hub layout:**
   - **Primary:** Current NIFTY 50 (or broader market) list and search — "Data & Flow."
   - **Persistent entry to Compare:** Header CTA (e.g. "Compare stocks") that goes to `/market/compare`, optionally with "Compare" chip or quick-select from list (e.g. "Add to compare" so users can build a comparison from the list).
3. **From stock detail:** Keep prominent "Compare" button that pre-fills current symbol (existing behavior).
4. **Compare page:** Keep current 8-tab, 65+ metrics, AI insights. No need to merge the compare *screen* with the list; the merge is at **entry point** (one card, one hub).
5. **Optional:** On `/market`, allow "Compare" with pre-filled stock if one is in context (e.g. from deep link or last viewed).

Outputs: Keep existing comparison outputs (tables, radar, AI summary). Consider adding a **one-line "vs" summary** on the list (e.g. "RELIANCE vs TCS" summary pill when both are in a compare state) for power users.

### What insights, metrics, or visualizations would provide real value?

Already strong in Compare V2: valuation, growth, profitability, safety, returns, ownership, AI. To add value for Indian traders:

- **Sector/peer context:** "Compared to sector average" or "Peer set: X, Y, Z" (Screener/Moneycontrol style).
- **Price chart comparison:** Single chart with both stocks (same scale or normalized) — many traders think in charts first.
- **FII/DII and bulk deals:** Already in ownership; highlight on overview for flow-focused users.
- **Quick verdict:** "Better for value" / "Better for growth" / "Lower risk" one-liners on overview (you already have AI; surfacing a short verdict helps speed).

### What do existing successful platforms do (Indian and global)?

| Platform | Comparison vs analysis |
|----------|-------------------------|
| **Moneycontrol** | Peer comparison from stock page; comparison is part of stock research, not a separate product. |
| **Screener.in** | Comparison is central; multi-stock tables on one page. |
| **Zerodha Kite** | No dedicated compare; single-symbol focus, dense data. |
| **Groww** | Watchlist + charts; no prominent compare. |
| **Bloomberg** | Integrated; comparison is one function inside a single terminal. |
| **TradingView** | Chart-focused; multi-symbol on same chart is comparison. |
| **Koyfin** | Screening and comparison in one research workflow. |

**Takeaway:** Successful products either make comparison **part of** the main research flow (Moneycontrol, Koyfin) or make it **the** analysis mode (Screener). Having two separate top-level cards for "Analysis" and "Compare" is uncommon and can fragment the mental model.

---

## 4. Recommendation

### Merge into a single "Market" (or "Research") hub — one FAST ACCESS card, one destination

**Reasoning:**

1. **Single job:** "Decide what to trade/invest in" is one job. Data (list, flow) and comparison are sub-tasks. One hub matches that.
2. **Lower cognitive load:** One choice on the dashboard ("Market" or "Research"); mode (browse vs compare) chosen inside the hub.
3. **Matches Indian patterns:** Peer comparison from stock (Moneycontrol) or comparison-centric analysis (Screener) both fit a single "research" surface with compare inside it.
4. **Discovery:** Compare stays visible as a clear action from the market list and from stock detail, without competing with "Analysis" on the dashboard.

**Trade-offs:**

| Pros | Cons |
|------|------|
| Fewer dashboard options; clearer mental model | One card does more; need clear in-hub navigation |
| Aligns with scan → compare flow | Users who *only* compare might prefer a direct Compare card (minority) |
| Aligns with Moneycontrol/Screener patterns | Requires a small copy/UX change (rename/remove card, keep Compare in hub) |

**Suggested UX structure:**

1. **Dashboard FAST ACCESS**
   - **Remove** the separate "Compare" card.
   - **Keep one card** that links to `/market`:
     - **Option A – "Market"**  
       Title: **Market**  
       Desc: **Data & Compare** (or "Live data & stock comparison").
     - **Option B – "Research"**  
       Title: **Research**  
       Desc: **Stocks & Compare** (if you want to emphasize research over "market").
   - Keep **Portfolio**, **Ask AI**, **Learn** as they are.

2. **Market hub (`/market`)**
   - Keep: NIFTY 50 list, search, refresh.
   - Make **Compare** obvious:
     - Header: "Compare stocks" (or "Head-to-head") → `/market/compare`.
     - Optional: "Add to compare" on list rows (or a compare bar when 1–2 stocks are selected) that leads to compare with pre-fill.

3. **Stock detail (`/market/stock/[symbol]`)**
   - Keep the prominent **Compare** button (pre-fill current symbol). No change.

4. **Compare page (`/market/compare`)**
   - No structural change. Keep 8 tabs, 65+ metrics, AI. Optionally add:
     - Sector/peer context.
     - Overlay chart (both stocks on one chart).
     - Short "Better for value / growth / safety" verdicts on overview.

5. **Navigation**
   - Keep "Market Intelligence" → `/market`.
   - Optionally add "Compare stocks" as a sub-item or keep it as in-hub CTA only.

---

## 5. Summary

- **Separating** "Analysis" and "Compare" as two equal FAST ACCESS cards adds some friction and cognitive load and doesn’t match how Indian platforms (Moneycontrol, Screener) or global ones (Bloomberg, Koyfin) structure research.
- **Merging** into a single Market/Research hub with clear "Data & Flow" and "Compare" inside it improves clarity, supports the real scan → compare flow, and fits Indian trader expectations.
- **Concrete change:** One FAST ACCESS card → `/market` (e.g. "Market" / "Data & Compare"). Compare remains a first-class action from the market list and from stock detail; the Compare page itself stays as-is, with optional enhancements (peer context, overlay chart, verdicts).

This gives you a single entry point for "I want to look at the market and/or compare stocks" while keeping comparison fast and visible where users already look: market list and stock page.
