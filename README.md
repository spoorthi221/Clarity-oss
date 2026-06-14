# Clarity

**AI investment research for Indian markets — built as a multi-agent system.**

Clarity turns natural-language questions ("Is this a good entry?", "Why did I lose on this?") into grounded, data-backed answers. Instead of one prompt doing everything, a supervisor routes each query to a specialist agent, which calls real market tools, then a validator and an LLM judge check the answer before it reaches the user.

Backend: FastAPI + Claude. Web: React + Vite. Mobile: Expo / React Native. Retrieval: Pinecone. State: Firebase/Firestore.

---

## The gap it fills

| What traders want | What exists today | What Clarity does |
|---|---|---|
| "What should I do at this NIFTY level?" | TradingView charts you read yourself | Natural-language setup analysis with probabilities |
| Pre-market prep | Scattered across 5 apps | Single morning brief: FII/DII, global cues, sector rotation, key levels |
| "Is this a good entry?" | Sensibull options (₹500/mo), nothing for equity | Free setup detection with historical win rates |
| Post-trade review | Nothing | "You entered at X. The setup had 62% win rate but was invalidated when Y happened." |
| Learn while trading | Zerodha Varsity (static), YouTube (noisy) | Contextual education — concepts explained *when* they're relevant |
| Risk in ₹ | Most tools show only % | "If NIFTY falls to 21,800, you lose ₹4,500 on this position." |

---

## Architecture

```mermaid
flowchart TD
    U[User query] --> QC[Query classifier]
    QC --> R[Router]
    R --> SUP[Supervisor]
    SUP --> SA{Specialist agents}
    SA --> M[Market]
    SA --> RE[Research]
    SA --> N[News]
    SA --> T[Trading]
    SA --> V[Vault / portfolio]
    SA --> E[Education]
    SA --> L[Lakshmi intelligence]
    M & RE & N & T & V & E & L --> TL[Tool layer]
    TL --> MD[Market data]
    TL --> FN[Fundamentals]
    TL --> DR[Document retrieval - Pinecone RAG]
    TL --> CD[Cross-document intelligence]
    TL --> HS[Historical prices]
    SA --> RV[Response validator]
    RV --> J[LLM judge]
    J --> A[Answer to user]
```

**Why multi-agent.** A single mega-prompt can't reliably be both a market analyst and a teacher and a risk calculator. Clarity splits the work: each specialist agent owns one domain and one tool set. A `tool_enforcer` keeps agents from hallucinating data they didn't fetch, and a `judge_llm` scores the final answer before it ships.

Key modules (under `backend/agent/`):

| Module | Role |
|---|---|
| `supervisor.py` / `router.py` | Pick the right specialist for the query |
| `query_classifier.py` | Intent detection |
| `sub_agents/` | Market, research, news, trading, vault, education, lakshmi, … |
| `tools/` | Market data, fundamentals, historical, RAG retrieval, cross-document intelligence |
| `response_validator.py` | Guardrails — no unsupported claims |
| `judge_llm.py` | Scores answer quality before delivery |

> **Architecture deep-dive:** [`CLAUDE.md`](CLAUDE.md) documents the full system — the 4-phase document vault pipeline, agent routing table, RAG namespaces, extraction schemas, and India-specific document handling (Form 16, Form 26AS, CAMS, ESOP, SGB, …).

---

## Stack

| Layer | Tech |
|---|---|
| Backend | FastAPI, Anthropic Claude (`langchain-anthropic`), Sentry |
| Vector DB | Pinecone |
| Data / auth | Firebase, Firestore |
| Cache | Redis |
| Web | React 18, Vite, TypeScript |
| Mobile | Expo 54, React Native 0.81 |
| Infra | Docker, Google Cloud Build |

---

## Quickstart

```bash
# 1. Backend env
cp .env.example .env          # fill in ANTHROPIC_API_KEY, FIREBASE_*, PINECONE_*, etc.

# 2. Install + run backend and web together
./start.sh
```

- Backend → http://localhost:8000 (docs at `/docs`)
- Web → http://localhost:3000

Mobile app lives in `clarity-mobile/` (`npx expo start`). See `clarity-mobile/.env.example` for its config.

### Configuration

Every secret is read from environment variables — nothing is committed. Copy `.env.example` to `.env` and fill in:

- `ANTHROPIC_API_KEY` — Claude
- `PINECONE_API_KEY` — vector retrieval
- `FIREBASE_PROJECT_ID` / `FIREBASE_PRIVATE_KEY` / `FIREBASE_CLIENT_EMAIL` — service account
- `JWT_SECRET_KEY` — generate with `python -c "import secrets; print(secrets.token_urlsafe(64))"`

See `.env.example` for the full list.

---

## Repository layout

```
backend/        FastAPI app, agents, tools, RAG pipeline
frontend/       React + Vite web app
clarity-mobile/ Expo / React Native app
landing/        Marketing landing page
pipeline/       Data ingestion + embedding generation
data/           Market data, embeddings, source documents
docs/           Design docs and guides
```

---

## Tests

```bash
./run_tests.sh        # backend unit + integration
./run_e2e_tests.sh    # end-to-end
python run_judge_tests.py   # agent-answer quality evals
```

CI runs on every push (`.github/workflows/ci.yml`).

---

## License

MIT — see [LICENSE](LICENSE).

> Clarity provides educational analysis, not financial advice. Markets carry risk; do your own research.
