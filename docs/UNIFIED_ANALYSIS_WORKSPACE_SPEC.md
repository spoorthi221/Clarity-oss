# Unified Analysis Workspace — Product Specification

**Version:** 1.0  
**Date:** February 24, 2026  
**Goal:** One daily go-to screen that combines Compare + Analysis and serves retail traders, intraday traders, options traders (NIFTY/BANKNIFTY), and long-term investors in the Indian market.

---

## 1. Strategic Evaluation: Merge Compare into Analysis

### Does merging improve usability, decision-making speed, and clarity?

| Dimension | Before (separate) | After (unified workspace) |
|-----------|-------------------|---------------------------|
| **Usability** | Two entry points; user must choose "data" vs "compare" before context is clear | One entry; scan → compare in flow. Compare is an action inside the workspace, not a separate app |
| **Decision speed** | Extra tap and mental switch between list and compare | Same screen: indices + context → list with relative view → one tap to compare. Fewer steps to "which stock?" |
| **Clarity** | "Analysis" = list only; "Compare" = head-to-head only | "Analysis" = full workspace: market context + data + comparison (relative strength, sector, head-to-head) in one place |

**Conclusion:** Merging improves all three. The workspace becomes the single place for "what’s the market doing and where do I put my money?"

### Comparison as part of analysis (not a separate tool)

- **Relative strength:** Each row (or card) can show performance vs NIFTY (e.g. "+2.1% vs NIFTY +0.5%" → stock outperforming). No need to open Compare for that.
- **Sector comparison:** Section "Sector view" or "vs sector" so users see how a stock compares to its sector average (when sector data exists).
- **Index comparison:** Indices at top (NIFTY 50, SENSEX, BANK NIFTY) set the benchmark; list is implicitly "vs market."
- **Head-to-head:** "Compare two stocks" remains a first-class action (button/chip) that opens the existing Compare flow (same page or sheet). Comparison is *inside* the analysis workspace, not a separate product.

---

## 2. What Indian Traders Check Daily

### Pre-market (before 9:15 IST)

- **SGX Nifty** — Where NIFTY might open (global cue).
- **USD/INR** — FII sentiment.
- **Corporate / macro news** — Earnings, RBI, government.
- **Pre-open session** — NSE pre-open prices (when available).

### Intraday (9:15–15:30)

- **Index levels** — NIFTY, SENSEX, BANK NIFTY (direction and % change).
- **Top gainers / losers** — Momentum and breadth.
- **FII/DII flows** — When available (institutional bias).
- **Stocks in watchlist / portfolio** — Quick P&L and deviation from index.

### Expiry days (weekly Thursday for NIFTY/BANKNIFTY)

- **Days to expiry** — "Expiry today" or "2 DTE" badge.
- **Options chain cues** — PCR, OI change, max OI strikes (support/resistance).
- **India VIX** — Volatility expectation (optional).

### Long-term investors

- **Index trend** — Same indices; less focus on intraday.
- **Sector performance** — Which sectors are leading/lagging.
- **Stock vs index / sector** — Relative strength over 1W/1M.

### Summary: Essential daily inputs

1. **Indices** — NIFTY 50, SENSEX, BANK NIFTY (value + % change).
2. **Market status** — Live / Pre-market / Closed + time.
3. **Today’s context** — Expiry badge, optional 1-line narrative (from brief).
4. **Stock list** — NIFTY 50 (or watchlist) with price, change, and **vs NIFTY** (relative strength).
5. **Quick compare** — Entry to head-to-head compare (2 stocks) without leaving the mental model.
6. **Optional (phase 2):** Sector heat, FII/DII summary, options snapshot (PCR, OI), India VIX.

---

## 3. Essential Components of the Workspace

### Must-have (MVP)

| Component | Purpose | Data source / note |
|-----------|---------|--------------------|
| **Index strip** | At-a-glance market direction | Existing `/market/snapshot` (NIFTY, SENSEX, BANK NIFTY) |
| **Market status + time** | Live / Pre / Closed, last updated | Client time + optional API |
| **Today’s context** | Expiry day, narrative one-liner | Expiry: client (Thu); narrative: optional brief API |
| **NIFTY 50 list** | Core universe with price & change | Existing `/api/market/nifty50` |
| **Relative strength** | Each stock vs NIFTY (e.g. +0.5% vs NIFTY -0.2%) | Compute: stock % change − index % change (index from snapshot) |
| **Compare CTA** | Open head-to-head compare | Link to `/market/compare`; from list: "Compare" or "Add to compare" |
| **Search / filter** | Find stock quickly | Client-side on list |
| **Deep link to stock** | Row click → stock detail | Existing `/market/stock/[symbol]` |

### Should-have (v1.1)

- **Sector view** — Sector labels per stock (if in API); "Sector performance" strip or dropdown (when sector API exists).
- **Top movers** — Top 5 gainers / top 5 losers derived from same list.
- **One-line narrative** — From morning brief: "FII buying, banks strong" etc., in a compact banner.

### Could-have (later)

- **Options snapshot** — PCR, OI change, max pain (NIFTY/BANKNIFTY); needs options API.
- **FII/DII summary** — Net flow for the day or week; needs flow API.
- **India VIX** — Single number; needs VIX feed.

---

## 4. Structure, Layout, and Data Hierarchy

### Information hierarchy (top → bottom)

1. **Identity** — "Analysis" or "Market" title; optional back to dashboard.
2. **Indices** — 3 cards: NIFTY 50, SENSEX, BANK NIFTY (value + %). Primary benchmark = NIFTY 50 for relative strength.
3. **Context bar** — Market status (Live/Pre/Closed), last updated, expiry badge (e.g. "Weekly expiry" on Thu), optional narrative.
4. **Actions** — Search box, Refresh, **Compare stocks** (primary CTA).
5. **Content** — NIFTY 50 table (or cards on mobile): Symbol, Name, Price, Change %, **Vs NIFTY** (relative strength). Row action: Compare (e.g. "Add to compare" or open compare with this + one other).
6. **Optional sections below** — Top gainers / losers (same data); later: sector strip, options snapshot.

### Layout (desktop vs mobile)

- **Desktop:** Single scrollable page. Indices in a row; context bar below; full table with columns: Symbol, Name, Price, Change %, Vs NIFTY, Action (View / Compare).
- **Mobile:** Same order; indices as horizontal scroll or stack; list as cards (price, change, vs NIFTY, tap = stock detail; long-press or icon = compare). Compare CTA sticky or in header.

### Data hierarchy (what loads first)

1. **Indices** — Small payload; above the fold; defines "vs NIFTY" benchmark.
2. **NIFTY 50 list** — Main content; can stream or paginate later.
3. **Narrative / brief** — Optional; below indices so it doesn’t block.

---

## 5. Insights, Signals, and Daily Return Hooks

### What makes traders return daily

- **Consistency** — Same layout every day; muscle memory.
- **Relevance** — Expiry badge on Thu; pre-market hint in the morning.
- **Speed** — Indices + list + vs NIFTY in <3 seconds; no extra navigation.
- **Comparison in context** — "Vs NIFTY" and "Compare" in the same place as the list.
- **One-line narrative** — "Banks leading, FII net buyers" — reinforces that the app is "today-aware."

### Suggested signals / summaries (when data exists)

- **Relative strength** — "Outperforming NIFTY" / "Underperforming NIFTY" badge or color.
- **Expiry context** — "Weekly expiry — NIFTY" on Thu; later: "PCR 1.05" if we have options data.
- **Sector** — "Auto +2.1% today" in sector strip; stock tagged with sector.
- **Top movers** — "Top gainer: XYZ +5.2%; Top loser: ABC -3.1%."

### Indian market specifics (placeholders for phase 2)

- **Options chain data** — OI by strike, OI change; max pain; PCR. Backend: NSE options API or third-party.
- **OI change** — Long buildup / short buildup / short covering / long unwinding (text or icon).
- **PCR** — Put-Call Ratio for NIFTY/BANKNIFTY (single number; interpret: &lt;0.7 bearish, 0.7–1.0 neutral, &gt;1.0 bullish).
- **Sector rotation** — Sector performance (e.g. 1D, 1W); "Leaders" / "Laggards" when we have sector index data.
- **Retail behavior** — No direct metric; we can add "Most active" (volume) or "Top traded" from same list.

---

## 6. UX Structure (Concrete)

### Single route: `/market` (Analysis workspace)

- **Dashboard:** One FAST ACCESS card: **"Analysis"** (or **"Market"**), subtitle **"Data & Compare"** or **"Your daily workspace"**. Removes separate "Compare" card.
- **Workspace (`/market`):**
  - Header: Back (mobile), title "Analysis" or "Market", search, Refresh, **Compare stocks** (→ `/market/compare`).
  - Indices: NIFTY 50, SENSEX, BANK NIFTY (value + %).
  - Context: Status, time, expiry badge, optional narrative.
  - List: NIFTY 50 with Price, Change %, **Vs NIFTY**, link to stock, Compare entry.
  - Optional: Top gainers / losers; later: sector, options snapshot.
- **Compare:** Still at `/market/compare`; linked from workspace header and from list (e.g. "Compare" with pre-fill when 1 stock selected).
- **Stock detail:** Unchanged at `/market/stock/[symbol]` with Compare button.

### Comparison inside the workspace

- **Vs NIFTY column** — Numeric: e.g. "+0.8%" means stock beat NIFTY by 0.8 pp. Color: green if positive, red if negative.
- **Compare stocks button** — Opens `/market/compare`. Optional: "Add to compare" on row → store one symbol and open compare with it pre-filled.
- **No separate "Analysis" vs "Compare"** — Both live in the same workspace; compare is an action, not a separate section.

---

## 7. Implementation Guidance

### Backend

- **Existing:** `GET /market/snapshot` (indices), `GET /api/market/nifty50` (stocks). Use as-is.
- **Relative strength:** Frontend can compute: for each stock, `stock.change_percent - nifty50_change_percent` using index from snapshot and list from nifty50.
- **Optional:** `GET /api/market/workspace` that returns `{ indices, nifty50_change_percent, narrative?, expiry_today?: boolean }` to reduce round-trips and keep one source of truth for "today’s NIFTY %" for vs NIFTY.
- **Phase 2:** Endpoints for sector performance, options snapshot (PCR, OI), FII/DII when available.

### Frontend

- **Page:** Enhance existing `/market` page (or replace with new component) to include:
  - Fetch snapshot + nifty50 in parallel.
  - Render indices strip, context bar (with expiry logic: `new Date().getDay() === 4` for Thu), narrative if any.
  - Table/cards with Vs NIFTY column (computed from snapshot + list).
  - Header CTA "Compare stocks" → `/market/compare`.
  - Optional: row-level "Compare" or "Add to compare" (e.g. open compare with `?stock1=RELIANCE`).
- **Dashboard:** Change FAST ACCESS to single card "Analysis" (or "Market") → `/market`; remove second card "Compare"; keep Portfolio, Ask AI, Learn.

### Trade-offs

| Decision | Trade-off |
|----------|-----------|
| One workspace route `/market` | Compare is one click away from list; users who only compare lose one dashboard icon (acceptable; they can bookmark compare or use from stock page). |
| Vs NIFTY in list | Slight extra computation and column; big clarity gain for "outperforming/underperforming" without opening compare. |
| Expiry badge from client (Thu) | No backend needed; no "expiry type" (weekly/monthly) yet — add when we have calendar. |
| Options/PCR/sector later | Keeps MVP small; placeholders or "Coming soon" maintain expectation. |

---

## 8. Recommendations Summary

1. **Ship the unified Analysis workspace** at `/market`: indices, context bar (status, expiry), NIFTY 50 list with **Vs NIFTY**, Compare CTA in header and from list.
2. **Single FAST ACCESS card** "Analysis" (or "Market") → `/market`; remove separate Compare card.
3. **Keep Compare page** at `/market/compare`; surface it as the primary action inside the workspace (header + row-level).
4. **Add relative strength (Vs NIFTY)** in the list to make comparison implicit in analysis.
5. **Phase 2:** Sector view, top movers strip, one-line narrative from brief, then options snapshot (PCR, OI), FII/DII when APIs exist.

This gives a single daily go-to screen that combines data and comparison, matches how Indian traders think (indices → context → list → compare), and leaves room for options, sector, and flow data without overwhelming the first release.

---

## 9. Implementation Status (Feb 2026)

- **Unified workspace at `/market`:** Implemented. Includes indices strip (NIFTY 50, SENSEX, BANK NIFTY), context bar (market status, last updated, weekly-expiry badge), NIFTY 50 list with **Vs NIFTY** (relative strength), and prominent **Compare stocks** CTA. Row-level link to compare with pre-fill: `/market/compare?stock1=SYMBOL`.
- **Dashboard:** Single FAST ACCESS card "Analysis" with subtitle "Data & Compare" → `/market`. No separate Compare card.
- **Compare page:** Unchanged at `/market/compare`; linked from workspace header and from each row.
- **Backend:** No new API; frontend fetches `/market/snapshot` and `/api/market/nifty50` in parallel and computes Vs NIFTY client-side.
- **Phase 2 (later):** Sector strip, top movers, narrative from brief, options snapshot (PCR, OI), FII/DII.
