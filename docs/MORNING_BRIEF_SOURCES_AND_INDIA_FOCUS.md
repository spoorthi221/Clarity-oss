# Morning Brief: Data Sources & India Focus

This document evaluates whether current data sources (Moneycontrol, News API, Dhan API) provide sufficient coverage for a **detailed, timely, and highly relevant** morning brief for **Indian investors and traders**, and recommends additional sources where needed.

---

## 1. Current Data Sources — Evaluation

### 1.1 Moneycontrol

| Use in brief | Coverage | Assessment |
|--------------|----------|------------|
| **GIFT Nifty** | Scraped from MC page (real-time indication) | ✅ **Sufficient.** Primary opening signal for NSE. |
| **FII/DII** | Scraped from MC FII/DII activity page (₹ Cr) | ✅ **Sufficient.** Provisional numbers; NSE publishes with delay. |
| **RSS feeds** | Market reports, stocks, MF, economy, business, commodities, IPO, results, technicals, market outlook | ✅ **Good.** Broad Indian market coverage; used for India Today, overnight, calendar. |

**Verdict:** Moneycontrol is a **strong primary source** for Indian markets. Keep as-is; ensure FII/DII and GIFT Nifty scrapers are robust and fail gracefully.

---

### 1.2 News API

| Status | Notes |
|--------|--------|
| **Not used in morning brief** | `news_api_key` exists in config/settings but is **not** called anywhere in the brief pipeline. |

**Recommendation:**  
- **Optional enrichment:** If you add News API integration, use it for **India-focused** queries only, e.g. `"India stock market"`, `"NSE today"`, `"RBI policy"`, to pull 3–5 headlines at brief generation time.  
- **Priority:** Low. RSS (Moneycontrol, ET, Mint) already provides India headlines; News API would add redundancy unless you need a second source or different timeliness.

---

### 1.3 Dhan API

| Use in brief | Coverage | Assessment |
|--------------|----------|------------|
| **Live quotes** | NSE/BSE via `kite_market_service` (Dhan first, Yahoo fallback) | ✅ **Good.** Used for key levels (NIFTY/BANKNIFTY) and sector performance when configured. |
| **Index levels** | Nifty 50, Bank Nifty | ✅ **Sufficient.** |

**Verdict:** Dhan is a **market data** source (prices, indices, sectors), not a **news** source. It does **not** provide headlines or narrative. For the brief’s **narrative** and **timeliness**, you rely on RSS + Moneycontrol, not Dhan.

---

## 2. Gaps for “Detailed, Timely, India-Relevant” Brief

| Gap | Current state | Impact |
|-----|----------------|--------|
| **US-heavy narrative** | Overnight keywords were US-centric (Wall Street, Dow, Nasdaq, Fed). Global cues sometimes led with US futures via web search. | Brief felt US-focused; India was context rather than hero. |
| **No dedicated India headline block** | India headlines were mixed into generic overnight RSS keyword match. | Hard to surface “what’s moving India today” at a glance. |
| **Inconsistent updates** | 4h Redis cache + 15 min in-memory; global cues sometimes from web search (variable quality). | Inconsistency in data and tone. |
| **Key drivers order** | Key drivers listed US first, then crude/USD/INR. | Narrative didn’t lead with India. |

---

## 3. Changes Implemented (Code)

1. **India Today section**  
   - New RSS-driven section with **India-only** keywords (Nifty, Sensex, NSE, BSE, RBI, SEBI, FII, DII, GIFT Nifty, India VIX, rupee, Indian earnings, etc.).  
   - Surfaces 4–6 India-focused headlines.  
   - Placed **first** in Context on the morning brief UI and in the agent’s brief summary text.

2. **Overnight developments**  
   - **India keywords added** to the overnight RSS keyword list so Indian market headlines appear alongside global overnight news.

3. **Global cues**  
   - **Primary path:** Use `morning_brief_service.get_global_cues()` (Moneycontrol GIFT Nifty + yfinance) only.  
   - **Fallback:** Web search only when structured data is empty.  
   - Reduces US-heavy web snippets and keeps cues consistent and India-led (GIFT Nifty first).

4. **Key drivers order**  
   - **India-first:** GIFT Nifty → FII/DII → US (S&P/Nasdaq) → Crude → USD/INR → Sectors.

5. **Morning brief prompt**  
   - Explicit instruction: **Audience = Indian investors/traders; lead with India (Nifty, GIFT Nifty, FII/DII, India VIX, RBI), then US/global as context.**

---

## 4. Recommended Additional Data Sources (Optional)

If you want **more** depth or timeliness beyond current RSS + Moneycontrol + Dhan:

| Source | What it adds | Integration idea |
|--------|----------------|------------------|
| **NSE India (nseindia.com)** | Official indices, corporate announcements, bulk/block deals | You already have `NSEExtendedService`. Use it in the brief for: index summary, or a “Corporate actions / Bulk deals” line when relevant. |
| **BSE (bseindia.com)** | Official BSE data | RSS or API if available; otherwise low priority if NSE-centric. |
| **RBI** | Policy calendar, key rates | RBI calendar URL in economic calendar; optional RSS if RBI provides one. |
| **PTI / IANS** | Indian wire headlines | Often republished by ET/MC; optional RSS for breaking India headlines. |
| **News API** | Extra headlines by query | Optional: call with `q="India stock market"` or `"NSE"` at brief generation; merge with India Today RSS. |

**Priority:**  
- **High:** None strictly required; current sources are sufficient for an India-focused brief.  
- **Nice-to-have:** NSE corporate announcements/bulk deals via `NSEExtendedService`; News API as optional second headline source.

---

## 5. Consistency & Timeliness

- **Cache:** Brief cached 4h in Redis; market data (e.g. global cues) 15 min in morning_brief_service.  
- **Recommendation:** Keep 4h for full brief; consider a **scheduled refresh** (e.g. 8:00 AM IST) so the first load of the day is fresh.  
- **Consistency:** Using **only** morning_brief_service for global cues (no web search when structured data exists) makes the brief more consistent and India-led.

---

## 6. Summary

| Question | Answer |
|----------|--------|
| Are Moneycontrol, News API, and Dhan sufficient? | **Moneycontrol + Dhan:** Yes for data (GIFT Nifty, FII/DII, levels, sectors). **News API:** Not used; optional for extra India headlines. |
| Additional reliable sources? | **Optional:** NSE (via NSEExtendedService), RBI calendar, News API for India queries. Not mandatory for a good India-focused brief. |
| Is the brief now India-focused? | **Yes.** India Today section, India-first key drivers, GIFT Nifty first in global cues, India-first prompt, and overnight keywords include India terms. |

The morning brief is now **tailored for Indian investors and traders**, with **India-first narrative**, **structured data preferred over web search** for consistency, and **optional** expansion paths via NSE and News API if you want more depth later.
