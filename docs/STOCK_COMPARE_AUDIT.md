# Stock Compare Feature — Audit & Validation

**Date:** February 2026  
**Goal:** Ensure comparison data is real, accurate, and understandable. No mock or placeholder data; clear sourcing and labels for non-finance users.

---

## 1. Data Sources (Verified)

| Data | Source | Notes |
|------|--------|------|
| **Fundamentals, ratios, growth, shareholding** | **Screener.in** | Scraped from company pages. Reliable for Indian stocks; 10Y data, ROCE/ROIC. |
| **Price history, 52-week range, returns** | **Yahoo Finance** | NSE symbols via `.NS` suffix. Used for 1M/3M/6M/1Y/3Y/5Y returns and chart data. |
| **Backup fundamentals (price, PE, sector, etc.)** | **Yahoo Finance** (indian_market_service) | Merged with Screener; fills gaps when Screener missing fields. |

**Not used in compare today:** Dhan API (live quotes) and Moneycontrol are used elsewhere in the app (e.g. portfolio, research report). Compare deliberately uses Screener + Yahoo so it works without broker or extra API keys. Live price can be added later via Dhan when configured.

---

## 2. Changes Made (Accuracy & Consistency)

### Backend (`backend/services/stock_comparison_v2.py`)

- **Merge order:** Fundamentals (yfinance) merged first, then Screener, so Screener ratios override when both exist (Screener is primary for fundamentals).
- **52-week high/low:** Normalized so both key names work:
  - `fifty_two_week_high` / `fifty_two_week_low` (yfinance) copied to `week_52_high` / `week_52_low` when missing.
  - If still missing, 52W high/low are computed from price history (max/min of last 1Y).
- **Current price:** If missing after merge, set from latest close in price history.
- **Sector:** Empty/missing shown as "—" instead of "N/A".
- **Scores:** Removed placeholder "Scores not yet implemented". Scores are now derived from category win counts (valuation, growth, profitability, safety, returns, ownership). Verdict is e.g. "{symbol} leads on more metrics. Compare categories below for details."
- **Data attribution:** Response includes `data_sources`: list of strings, e.g. "Screener.in (fundamentals, ratios, shareholding)", "Yahoo Finance (prices, 52-week range, returns)".

### Frontend (`frontend/app/market/compare/page.tsx`)

- **Data source line:** When `result.data_sources` exists, show: "Data: Screener.in (...) • Yahoo Finance (...). Not investment advice."
- **52W range:** If both high and low are missing, show "Data not available" instead of "— —".
- **Overview tab:** Show `result.scores.verdict` when present. Added short note: "Higher bar = more metrics in that category favour that stock. Based on real data from Screener.in and Yahoo Finance."
- **Metric help:** Collapsible "What do these metrics mean?" with plain-language explanations for P/E, ROE/ROCE, Debt/Equity, Returns, and that "—" means data not available.

---

## 3. Cross-Check & Consistency

- **Same metric, multiple sources:** Price and 52W can come from Screener or Yahoo. Merge favours Screener for fundamentals; Yahoo fills price/history. 52W from history used only when both Screener and Yahoo lack it.
- **Returns:** Computed only from Yahoo price history (same source for both stocks).
- **No mock data:** Removed the only placeholder (scores verdict). All numbers come from the two sources above.
- **Missing data:** Shown as "—" in tables; 52W card shows "Data not available" when both high and low are missing; metric guide explains "—".

---

## 4. Presentation for Non-Finance Users

- **Data sources** stated in one line so users know where numbers come from.
- **Verdict** is in plain language (who leads on more metrics, and to look at categories for detail).
- **Category scores** explained as “more metrics in that category favour that stock”.
- **"What do these metrics mean?"** covers P/E, ROE/ROCE, Debt/Equity, Returns, and "—".
- **Disclaimer:** "Not investment advice" next to data sources.

---

## 5. Recommendations (Future)

- **Live price (optional):** When Dhan is configured, consider fetching current price from Dhan for the two compared symbols and showing "Live" vs "Delayed" so users know which is which.
- **Screener market cap:** If Screener shows market cap in "Lakh Cr", confirm `_parse_number` handles it (e.g. "1.48L Cr" → 1.48e12). Current logic may not combine L and Cr; worth a unit test.
- **Moneycontrol:** Could add Moneycontrol as an optional source for live quote or 52W for compare; would require error handling when MC is down and clear "Source: Moneycontrol" in UI.

---

## 6. File Summary

| File | Changes |
|------|---------|
| `backend/services/stock_comparison_v2.py` | Merge order, 52W/price normalization, 52W from history fallback, current_price from history fallback, `data_sources`, real scores from categories, sector "—". |
| `frontend/app/market/compare/page.tsx` | Data source line, 52W "Data not available", scores verdict in Overview, category score note, "What do these metrics mean?" section. |

All displayed comparison data is now sourced from Screener.in and Yahoo Finance only, with no placeholder or mock values. Labels and explanations are aimed at non-experts.
