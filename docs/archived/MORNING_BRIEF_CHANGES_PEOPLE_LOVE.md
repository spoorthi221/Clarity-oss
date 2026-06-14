# Morning Brief: Changes That Make People Love It

**Based on:** (1) What traders and retail investors say they want in morning briefs (2024), (2) What works for top India briefs (Zerodha Daily Brief, The MarketScan), (3) Newsletter/digest UX research (scannable, 3-min read, habit-forming).

---

## What Research Says People Love

### From traders & market briefs (2024)
- **Overnight context with interpretation** — not just numbers; “what it means” in one line.
- **2–3 key drivers for the day** — clear themes, not a wall of text.
- **Earnings & events** — missed earnings dates cause real losses; people want “what’s coming” clearly listed.
- **Risk framing** — geopolitical/macro called out; impact (bullish/bearish/neutral) helps.
- **Concise, quick read** — **~3 minutes**; delivered **before market open**; feels actionable without extra research.

### From India-focused briefs (Zerodha, MarketScan)
- **Clarity and simplicity** — complex stories explained without jargon (fits Clarity’s “10-year-old test”).
- **Fact-based, low bias** — verified updates, not hype; people trust it.
- **Time efficiency** — curated so they don’t scroll for 20 minutes; **~7 min read** max.
- **Accessibility** — works on mobile; some love WhatsApp/email delivery (you can add later).
- **India-first** — domestic indices, FII/DII, sectors, rupee, not US-centric.

### From newsletter/digest UX
- **Scannable in 26 seconds** — headline + first block must give value; most people skim.
- **1/5/10 strategy** — 1 min (headline + one takeaway), 5 min (bullets + key sections), 10 min (full read). Design for all three.
- **Smart brevity** — bullets, bold key phrases, short paragraphs (2–3 lines), “speed bumps” every 80–120 words.
- **Most important first** — inverted pyramid; busy readers get value from the top alone.
- **Consistent delivery** — same time, same structure = habit. “My 7 AM brief” beats “whenever I remember to open the app.”

---

## Changes to Make in Clarity’s Morning Brief

Apply the research above to your current brief. Ordered by impact and feasibility.

---

### 1. **Lead with one “So what today?” line** (already in backend — surface it)

- **Why people love it:** Research says they want “2–3 key drivers” and “interpretation, not just numbers.” One line answers “Why should I care this morning?”
- **Change:** Show `so_what_today` at the very top, above Quick Take. Bigger font, one sentence. Example: *“Nifty below pivot with FII selling; watch if S1 holds at open.”*
- **Backend:** You already have `so_what_today` and `one_thing_to_watch` in the brief response. Frontend: add a hero strip that displays them first.

---

### 2. **One “thing to watch” line**

- **Why people love it:** Single, concrete focus reduces overwhelm. “Today: Watch if Nifty holds S1” is actionable without being advice.
- **Change:** Show `one_thing_to_watch` right under “So what today?” — e.g. in a small highlighted box or different color. One line only.

---

### 3. **Design for 1 / 5 / 10 minute reads**

- **1 min:** So what today + one thing to watch + market status. Visible without scrolling.
- **5 min:** Quick Take (3–4 bullets) + Key levels + FII/DII. Collapsible or clearly separated “Deep dive” for the rest.
- **10 min:** Full brief with all sections.
- **Change:** Put “So what” + “One thing to watch” + market status in the first card. Label or order so “1-min read” is the top block; optional “Expand full brief” or section order (Key levels → FII/DII → Global → Sector → Sentiment → Calendar).

---

### 4. **Make global cues scannable (chips or grid)**

- **Why people love it:** Overnight context matters; a long paragraph gets skipped. Chips (S&P +0.5%, Gold -0.2%, USD/INR 83.2) are scannable in seconds.
- **Change:** If backend sends structured `markets` (name, value, change_pct), render as a row of small chips or a 2x3 grid. If only text, parse “🟢/🔴 Name: value (+X%)” and show as chips. No wall of text.

---

### 5. **Skeleton loading instead of one spinner**

- **Why people love it:** Feels faster; structure is visible immediately; reduces “is it broken?” anxiety.
- **Change:** While loading, show 6 section cards with grey placeholder bars (title + 2–3 lines). When data arrives, fill in. No single “Generating your morning brief…” only.

---

### 6. **Section order by importance**

- **Why people love it:** Traders care most about levels and flows first; calendar last. Putting “what matters for the open” first respects their mental model.
- **Change:** Order: **Key levels → FII/DII → Global cues → Sector rotation → Sentiment → Calendar.** Optionally make Calendar collapsible by default (“Upcoming events ▼”).

---

### 7. **Quick Take = 3–4 bullets max, short sentences**

- **Why people love it:** Research says bullets and “speed bumps” every 80–120 words; 67% skim. Long Quick Take gets skipped.
- **Change:** Backend: ensure Quick Take is 3–4 crisp bullets (or frontend: take first 3–4 from `pickTopPoints` and don’t show a fifth). Max one line per bullet where possible.

---

### 8. **Time-of-day label and emphasis**

- **Why people love it:** Pre-market they want “opening bias”; after open they want “where we are now.” Same brief, different frame.
- **Change:** If time &lt; 9:15: show a small label “Pre-market” and optionally bring Global + GIFT Nifty higher. If time ≥ 9:15: “Market open” and emphasize Key levels + Sector rotation. Same data, different ordering or one contextual line.

---

### 9. **Friendly empty and error states**

- **Why people love it:** “No data available” feels broken. “FII/DII data will show after NSE release — check back after 4 PM” feels informed.
- **Change:** Per section: one short, human line (e.g. “Data will appear after NSE release”) and optional “Refresh” or “Source: NSE”. Full-page error: “Brief couldn’t load. [Try again]. If this keeps happening, check your connection.”

---

### 10. **Earnings and “today’s events” visible at a glance**

- **Why people love it:** 2024 research: missed earnings dates cause losses; people want “what’s coming” clear. India users want RBI, results, IPOs.
- **Change:** Calendar section: first line = “Today / This week:” with 2–3 concrete items (e.g. “RBI policy Thu; XYZ earnings Fri”). Not a generic “Check MoneyControl.” If you have structured events, show as a tiny list or chips.

---

### 11. **Read time or “X min read”**

- **Why people love it:** Sets expectation; “2 min read” reduces anxiety and increases likelihood they start.
- **Change:** Estimate from section count or word count (e.g. “~3 min read”) and show near the title or under “Generated at”.

---

### 12. **Consistent “when” (delivery or refresh)**

- **Why people love it:** Habit forms when “I get my brief at 7 AM” or “I open the app and it’s there.” Consistency beats randomness.
- **Change:** If you add email/WhatsApp later: send at same time daily (e.g. 7:00). For in-app: show “Last updated 7:02 AM” and optionally “Brief refreshes every 4 hours” so they know what to expect.

---

## Priority order (what to do first)

| Priority | Change | Effort | Impact |
|----------|--------|--------|--------|
| 1 | Lead with “So what today?” + “One thing to watch” (use existing backend fields) | Low | High |
| 2 | Global cues as chips/grid | Low–Med | High |
| 3 | Skeleton loading | Low | Medium |
| 4 | Section order (Key levels first, Calendar last) | Low | Medium |
| 5 | Quick Take = 3–4 bullets only | Low | Medium |
| 6 | 1/5/10 structure (top block = 1-min read) | Low | High |
| 7 | Time-of-day label + emphasis | Low | Medium |
| 8 | Friendly empty/error states | Low | Medium |
| 9 | Calendar: “Today / This week” concrete list | Med (needs data) | High |
| 10 | “~3 min read” badge | Low | Low–Med |
| 11 | Consistent delivery (when you add email/push) | Later | High for habit |

---

## Should you have a separate agent for the morning brief?

**Short answer: No.** Keep the brief as a **service** (data + rule-based summaries). Optionally add **one small LLM call** only for the narrative layer later if you want smoother prose.

### How it works today

- **Production brief** (`/api/brief/`): **ComprehensiveBriefService** — fetches 6 sections (market APIs, web search for FII/sentiment/calendar), then **rule-based** `quick_take`, `so_what_today`, `one_thing_to_watch`. **No agent, no LLM** in the main path.
- **Legacy** (`/api/v1/morning-brief`): One Claude call that writes 2–3 sentences from market data. Not used by the current frontend.
- **Chat**: When the user asks “morning brief” in chat, the ReAct agent uses a **tool** that returns text from `morning_brief_service.get_brief_summary_text()`. The agent just passes that through; it doesn’t “generate” the brief.

So the brief is already **service-driven**, not agent-driven.

### Why not a dedicated “morning brief agent”

| Reason | Explanation |
|--------|-------------|
| **Cost** | An agent = LLM call(s) on every refresh. With cache you’d still pay per cache miss. Service = no LLM for assembly. |
| **Speed** | Service is fast and cache-friendly. Agent adds latency (and variability). |
| **Consistency** | Rule-based so_what / quick_take is deterministic and auditable. An agent can drift or phrase things wrong. |
| **Compliance** | You’re explain-don’t-predict, no advice. Rule-based outputs are easier to control and audit than free-form LLM text. |
| **Maintenance** | One more agent = prompts to tune, failure modes to handle, and another moving part. |

So: **no separate agent that “runs” the morning brief.** Keep a single source of truth: the service that fetches data and builds the structured brief.

### Optional: one LLM call for narrative only (later)

If later you want **smoother, more natural “So what today?” / “One thing to watch” / Quick Take** without giving the LLM control over data:

- After the service has the 6 sections, make **one** LLM call with a strict prompt: input = structured sections (JSON or short summary); output = **only** `so_what_today` (1 sentence), `one_thing_to_watch` (1 sentence), `quick_take` (3 bullets). Rules: no advice, no prediction, India-first, no new facts.
- Keep **all data** (levels, FII, sectors, etc.) from the service. The LLM only rewrites the narrative layer. You can feature-flag this (“enhanced narrative”) and A/B test vs rule-based.

That way you get better prose without a “separate agent” and without the LLM touching raw data or structure.

### Summary

- **No separate morning brief agent.** Keep the brief as a **service** (data + rule-based summaries).
- Chat can keep using the **tool** that returns the service’s brief text when the user asks for it.
- **Optional later:** one small LLM call for narrative only (so_what, one_thing, quick_take) with strict prompt and no control over data.

---

## When the user wants more clarification (follow-up questions)

**Question:** User read the brief and asks “Why did FII sell?” or “What does S1 mean for Nifty?” — do we need a **separate agent** for that, or is the current setup fine?

**Answer: One agent is fine.** No need for a separate “brief clarification” agent.

- The **same Ask/Chat agent** can handle both “Give me the morning brief” and “Explain that / why did FII sell?”.
- It already has **get_morning_brief** as a tool. When the user asks something about today’s market or the brief (e.g. “why did FII sell?”, “what do those levels mean?”, “explain the sector rotation”), the agent should call **get_morning_brief** (so it has today’s data in context) and then answer using that + education/market tools as needed.
- One entry point is better UX: user goes from brief → “Ask Clarity” → same chat; they don’t need to know “this is the brief agent” vs “this is the general agent.”
- A separate clarification agent would mean two agents, two prompts, and routing logic (e.g. “from brief page use agent A”) for little benefit.

**What to check:** In your agent prompt or tool descriptions, make it explicit that when the question is about **today’s market**, **today’s brief**, **FII/DII today**, **key levels today**, or **sectors today**, the agent should use **get_morning_brief** first so the answer is grounded in today’s brief. Then the same agent can explain in simple language (education) without a second agent.

---

## Summary

People love morning briefs that are **quick to scan**, **interpretive** (so what? one thing to watch?), **ordered by importance**, and **consistent**. Your backend already has `so_what_today` and `one_thing_to_watch`; surfacing them at the top plus chips for global cues, skeleton load, and section order will make the brief feel focused and trustworthy. Add read-time, time-of-day framing, and clearer calendar/events as you go. Save delivery (email/WhatsApp) for when you have users and want to lock in a daily habit.
