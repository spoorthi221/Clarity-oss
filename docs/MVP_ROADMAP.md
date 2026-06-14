# Clarity MVP Roadmap (Strategy → Code)

Map from [CLARITY_USER_ACQUISITION_STRATEGY.md](./CLARITY_USER_ACQUISITION_STRATEGY.md) to what exists and what to build.

---

## Recommended MVP (Launch in 2 weeks)

| Strategy | Feature | Status | Where in codebase |
|----------|---------|--------|-------------------|
| **1. Pattern Detector** | "Has this happened before?" — historical pattern match for today’s move | ✅ Done | `backend/agent/tools/pattern_detector.py` (`get_historical_pattern_match`), homepage "Try pattern search →" |
| **2. Portfolio Translator** | "How does this affect MY stocks?" — user’s holdings + news/event → impact | ✅ Done | `backend/agent/tools/portfolio.py` (`get_portfolio_impact`), `frontend/app/settings/portfolio/page.tsx`, homepage "Setup portfolio →" |
| **3. Dumb Questions** | Landing + 100 questions, shareable answers | ✅ Done | `backend/routes/dumb_questions.py` (seeded Q&A), `frontend/app/dumb-questions/page.tsx` (share: Twitter/WhatsApp/native), homepage link |

---

## Already in place (align with strategy)

| Current feature | Strategy link |
|-----------------|----------------|
| Ask Clarity (text + images/docs) | Trojan Horse (instant breakdown); multimodal |
| Web search (Tavily, etc.) | Trojan Horse (current news/facts) |
| Conversation templates (Market Today, Sector, etc.) | Trojan Horse + Dumb Questions |
| Compliance / no-advice | Anti-FinTwit, SEBI Simulator |
| Onboarding (interests, experience, tone) | Personalization for Portfolio/Family Translator later |
| PWA, Chat, Watchlist, Learn, Community | Distribution and retention |

---

## Build order (suggested)

### Phase 1 — MVP (Weeks 1–2) — ✅ DONE
1. **Dumb Questions** — ✅ Implemented
   - New route: `/learn/dumb-questions` or `/ask/dumb-questions`.
   - Seed 50–100 questions (e.g. "What is upper circuit?", "Why does delivery % matter?", "NSE vs BSE?").
   - Each answer: from existing agent or static curated; add "Share" (Twitter/WhatsApp) and "Ask something else →".

2. **Pattern Detector** — ✅ Implemented
   - Backend: `get_historical_pattern_match` in `backend/agent/tools/pattern_detector.py`.
   - Use existing historical/context tools + simple similarity (e.g. "FII selling + NIFTY down ~2%" → return 2–3 past episodes with outcomes).
   - Frontend: dedicated "Pattern match" in chat or a "Today’s move → History" block in response UI.

3. **Portfolio Translator** — ✅ Implemented
   - User adds holdings in `/settings/portfolio` (localStorage).
   - Backend: `get_portfolio_impact` in `backend/agent/tools/portfolio.py`.
   - Homepage: "Setup portfolio →".

### Phase 2 — After 100 users
- WhatsApp: daily digest + "Ask me" link (WhatsApp Business API).
- Anti-FinTwit landing section (copy + SEBI simulator demo).
- Regret Minimizer: "Explain my past decision" flow + one free, then paywall.

### Phase 3 — Growth
- Sentiment timeline (data + simple timeline UI).
- Family Translator (Uncle / Pro / Quant modes in agent prompt + UI toggle).
- SEO: auto-blog from queries ("Why did [X] fall today", "What is [term]").

---

## Quick wins (no new backend)

- **Dumb Questions page:** Static list of questions + links to chat with that question pre-filled (or pre-written answers if you add a small CMS/JSON).
- **Landing copy:** Add "Tired of FinTwit?" and "Ask your dumb questions here" sections to homepage.
- **Share card:** After an answer, "Share this answer" → open Twitter/WhatsApp with pre-filled text + link to Clarity.

---

## Files to add/change (MVP)

| Item | Action |
|------|--------|
| `docs/CLARITY_USER_ACQUISITION_STRATEGY.md` | ✅ Done (strategy doc) |
| `docs/MVP_ROADMAP.md` | ✅ Done (this file) |
| `frontend/app/dumb-questions/page.tsx` | ✅ Done (Dumb Questions page, share cards) |
| `frontend/app/settings/portfolio/page.tsx` | ✅ Done (holdings input) |
| `backend/agent/tools/pattern_detector.py` | ✅ Done (pattern detector tool) |
| `backend/agent/tools/portfolio.py` | ✅ Done (portfolio translator tool) |
| `backend/routes/dumb_questions.py` | ✅ Done (seeded Q&A API) |
| Homepage / landing | ✅ Done (links to Dumb Questions, Portfolio, Pattern search) |

---

*Strategy source: Claude. Roadmap aligned with `CLARITY_USER_ACQUISITION_STRATEGY.md`.*
