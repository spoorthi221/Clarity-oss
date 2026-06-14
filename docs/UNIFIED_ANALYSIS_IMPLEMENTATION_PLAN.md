# Unified Analysis Workspace — Implementation Plan

**Goal:** One daily go-to screen (Analysis) that merges Compare + Market data, with comparison built into the flow (Vs NIFTY, head-to-head from same place).

---

## Phase 1: MVP (Done)

| # | Task | Status | Notes |
|---|------|--------|-------|
| 1 | Product spec | ✅ | `docs/UNIFIED_ANALYSIS_WORKSPACE_SPEC.md` |
| 2 | Single route `/market` = Analysis workspace | ✅ | Indices + context + list + Compare CTA |
| 3 | Fetch snapshot + nifty50 in parallel | ✅ | 60s refresh |
| 4 | Index strip (NIFTY 50, SENSEX, BANK NIFTY) | ✅ | Value + % change |
| 5 | Context bar: market status (Live/Pre/Closed) | ✅ | IST-based |
| 6 | Context bar: weekly expiry badge (Thu) | ✅ | Client-side |
| 7 | NIFTY 50 list with Vs NIFTY column | ✅ | Relative strength = stock % − index % |
| 8 | Compare CTA in header → `/market/compare` | ✅ | Prominent button |
| 9 | Row-level Compare → `/market/compare?stock1=X` | ✅ | Pre-fill first stock |
| 10 | Dashboard: single Analysis card "Data & Compare" | ✅ | No separate Compare card |
| 11 | Search and Refresh on workspace | ✅ | Existing behavior |

---

## Phase 2: Engagement (Done)

| # | Task | Status | Notes |
|---|------|--------|-------|
| 12 | Top Movers strip (top 5 gainers / top 5 losers) | ✅ | From same list; above main table; click → stock |
| 13 | One-line narrative from brief (`quick_take`) | ✅ | Optional fetch `/api/brief/`; compact banner + link to full brief |
| 14 | Use Next.js router for list navigation | ✅ | `router.push` for row click and top movers |

---

## Phase 3: Later (Backlog)

| # | Task | Notes |
|---|------|-------|
| 15 | Sector tags or sector strip | When sector data in API |
| 16 | Options snapshot (PCR, OI) | When NSE/options API available |
| 17 | FII/DII summary | When flow API available |
| 18 | India VIX | When VIX feed available |

---

## File Map

| File | Role |
|------|------|
| `docs/UNIFIED_ANALYSIS_WORKSPACE_SPEC.md` | Full product spec + Indian context |
| `docs/UNIFIED_ANALYSIS_IMPLEMENTATION_PLAN.md` | This plan + checklist |
| `docs/COMPARE_VS_ANALYSIS_RESEARCH.md` | Original merge research |
| `frontend/app/market/page.tsx` | Unified Analysis workspace UI |
| `frontend/app/market/compare/page.tsx` | Head-to-head compare (unchanged) |
| `frontend/app/dashboard/page.tsx` | FAST ACCESS: Analysis → "Data & Compare" |

---

## Data & APIs

- **Indices:** `GET /market/snapshot` → `{ indices: [{ name, value, change, change_percent }] }`
- **Stocks:** `GET /api/market/nifty50` → `{ stocks: [{ symbol, current_price, change_percent, ... }] }`
- **Brief (optional):** `GET /api/brief/` → `{ quick_take, market_status, generated_at, ... }`
- **Vs NIFTY:** Computed client-side: `stock.change_percent - indices[NIFTY 50].change_percent`

No new backend endpoints for Phase 1–2.
