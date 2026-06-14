# Clarity – India-First Market Intelligence AI

A Progressive Web App that explains Indian market movements using data, Indian historical context, and calm AI reasoning. Clarity prioritizes understanding over prediction.

## 🎯 Mission

Replace noise with understanding in Indian markets.

**North Star:** If a 10-year-old can understand the explanation, and a regulator can't object to it, we've done our job.

---

## 📁 Project Structure

```
clarity/
├── frontend/          # Next.js PWA
├── backend/           # FastAPI Python
├── pipeline/          # Data ingestion & RAG
├── config/            # Shared configurations
├── docs/              # Documentation & PDFs
└── .env.example       # Environment template
```

---

## 🚀 Quick Start (Phase 0)

### Prerequisites
- Python 3.11+
- Node.js 18+
- npm or yarn
- Git

### 1. Clone & Setup

```bash
cd clarity
cp .env.example .env
# Edit .env with your API keys
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

pip install -r requirements.txt

# Run the server
uvicorn main:app --reload
```

Backend will be available at `http://localhost:8000`

### 3. Frontend Setup

```bash
cd frontend
npm install

# Run dev server
npm run dev
```

Frontend will be available at `http://localhost:3000`

---

## 📚 Core Concepts

### Three Response Templates

- **Template A (Educational):** For "What is..." questions
  - Simple Definition → How It Works in India → Why It Matters → Sources

- **Template B (Event Analysis):** For "Why did..." questions  
  - What Happened → Why It Happened → Indian History → Different This Time → Scenarios → What We Still Don't Know

- **Template C (Today Mini):** For real-time market questions
  - What Happened Today → Likely Reasons → History → So What → Don't Know

### Core Rules (Non-Negotiable)

1. **India-First Reasoning** – Always use Indian market examples and history
2. **Evidence Before Language** – Only explain what you have data for
3. **Explainability Over Prediction** – Explain what happened, not what will happen
4. **Simple Language** – Explain like to a 10-year-old
5. **Compliance by Design** – No investment advice, no price targets
6. **Acknowledge Uncertainty** – Always admit what we don't know

---

## 🔄 Development Phases

| Phase | Timeline | Focus |
|-------|----------|-------|
| **0** | Days 1–3 | Project setup, infrastructure |
| **1** | Weeks 1–2 | Data ingestion & RAG |
| **2** | Weeks 3–4 | Query pipeline & templates |
| **3** | Weeks 4–5 | Today-aware query pipeline |
| **4** | Weeks 5–6 | Frontend & UI |
| **5** | Ongoing | Monitoring & compliance |

See `IMPLEMENTATION.md` for detailed phase-by-phase breakdown.

---

## 📖 Key Documentation

- `Clarity_System_Prompt_v1.pdf` – System prompt & identity
- `Clarity_AI_Response_Templates_v2.pdf` – Response structures
- `clarity_rag_pipeline.pdf` – RAG architecture & retrieval
- `clarity_sample_responses.pdf` – Examples of correct responses
- `Product Requirements Document_...pdf` – Full PRD

---

## 🛠 Tech Stack

**Backend:**
- FastAPI (Python web framework)
- Pinecone (vector database)
- Firebase Firestore (metadata storage)
- Redis (caching)
- Anthropic Claude (LLM)

**Frontend:**
- Next.js 14+ (React framework)
- TypeScript
- TailwindCSS (styling)
- PWA (offline-capable)

**Data:**
- NSE/BSE APIs (market data)
- RBI statements (policy data)
- News APIs (recent events)

---

## 📝 Banned Language (Never Use)

- ❌ Buy, Sell, Hold
- ❌ Price Target, Stop Loss
- ❌ Will (certain), Guaranteed, Definitely
- ❌ Breakout, Breakdown, Reversal
- ❌ Should (as advice), I recommend
- ❌ Massive, Devastating, Catastrophic

## ✅ Preferred Language

- ✅ Historically...
- ✅ In past Indian market cycles...
- ✅ Data suggests...
- ✅ One possible scenario is...
- ✅ It remains unclear whether...
- ✅ Based on available information...
- ✅ What we do not know yet...

---

## 🧪 Testing & Quality

Every response must pass our **QA Checklist:**

1. ✅ **15-Year-Old Test** – Would a teen understand without looking up terms?
2. ✅ **Regulator Test** – No financial advice, predictions, or urgency?
3. ✅ **India-First Test** – All examples from Indian markets?
4. ✅ **Uncertainty Test** – Explicit "what we still don't know"?
5. ✅ **No-Advice Test** – No buy/sell/hold language?
6. ✅ **So What Bridge Test** – Each section explains why it matters?
7. ✅ **Source Test** – All claims have sources?
8. ✅ **Calm Test** – Tone reduces anxiety, not amplifies?

---

## 📊 Success Metrics

Clarity succeeds if:
- Users report: "Now I understand why that happened"
- "I don't know yet" is perceived as a feature, not a bug
- Users feel more informed, not pressured
- Regulators view it as educational, not advisory

---

## 🤝 Contributing

See `CONTRIBUTING.md` (coming soon) for guidelines on:
- Code style & formatting
- Adding new data sources
- Writing new response templates
- Testing & validation

---

## 📞 Support

For questions or issues:
1. Check the `docs/` folder
2. Review relevant PDF in docs
3. Open an issue on GitHub

---

## 📄 License

TBD – See LICENSE file when available

---

**Clarity – Less noise. More understanding.**
