# Clarity Phase 0 Quick Start

Welcome! Phase 0 setup is complete. Here's how to get everything running.

## Prerequisites

- **Python 3.11+** – Download from [python.org](https://python.org)
- **Node.js 18+** – Download from [nodejs.org](https://nodejs.org)
- **Git** – Download from [git-scm.com](https://git-scm.com)

Verify installation:
```bash
python --version
node --version
npm --version
git --version
```

---

## Step 1: Set Up Environment

### Copy .env template
```bash
cp .env.example .env
```

### Fill in required values in `.env`

For **development**, you can use placeholder values or actual API keys:

```bash
# Required (get from Anthropic)
ANTHROPIC_API_KEY=sk-ant-...

# Required (Firebase Console)
FIREBASE_PROJECT_ID=your-project
FIREBASE_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----"
FIREBASE_CLIENT_EMAIL=firebase-adminsdk@...

# Required (Pinecone Console)
PINECONE_API_KEY=pcsk_...
PINECONE_ENVIRONMENT=gcp-starter
PINECONE_INDEX_NAME=clarity-knowledge-base

# Optional for development
REDIS_HOST=localhost
REDIS_PORT=6379
NEWS_API_KEY=your_news_api_key
```

**Note:** You can leave placeholder values for now; Phase 1 will use them.

---

## Step 2: Start Backend

### Install dependencies
```bash
cd backend
python -m venv venv

# On macOS/Linux
source venv/bin/activate

# On Windows
venv\Scripts\activate

# Install packages
pip install -r requirements.txt
```

### Run server
```bash
uvicorn main:app --reload
```

**Output:**
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete
```

✅ Backend is running at `http://localhost:8000`

### Test backend
Open in browser or use `curl`:
```bash
curl http://localhost:8000/
curl http://localhost:8000/health
curl http://localhost:8000/templates
```

---

## Step 3: Start Frontend

### Open new terminal

### Install dependencies
```bash
cd frontend
npm install
```

### Run dev server
```bash
npm run dev
```

**Output:**
```
  ▲ Next.js 14.0.0
  - Local:        http://localhost:3000
```

✅ Frontend is running at `http://localhost:3000`

### Open in browser
Visit `http://localhost:3000`

---

## Step 4: Test the System

### In the browser (localhost:3000)

1. **Type a test query:** "What is delivery percentage?"
2. **Click "Ask Clarity"**
3. You should see a placeholder response confirming Phase 0 is working

### Expected Response
```
Answer: "Placeholder response. Phase 0 setup complete! 
Next: implement query classifier."
Template: PLACEHOLDER
Confidence: 0.0%
```

---

## File Structure Overview

```
clarity/
├── backend/
│   ├── main.py           # FastAPI app with endpoints
│   ├── config.py         # Settings from .env
│   ├── requirements.txt   # Python packages
│   └── (pipeline/* added in Phase 1)
│
├── frontend/
│   ├── app/
│   │   ├── layout.tsx     # Root layout
│   │   └── page.tsx       # Home page
│   ├── components/
│   │   ├── Header.tsx
│   │   ├── QueryForm.tsx
│   │   └── ResponseDisplay.tsx
│   ├── globals.css        # Tailwind + custom styles
│   ├── package.json
│   └── tsconfig.json
│
├── .env.example           # Environment template
├── .gitignore
├── README.md              # Main documentation
└── IMPLEMENTATION.md      # Phase-by-phase checklist
```

---

## Core Endpoints (Phase 0)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/` | GET | Root with links |
| `/health` | GET | Health check |
| `/query` | POST | Submit query (placeholder) |
| `/templates` | GET | List response templates |
| `/rules` | GET | Clarity rules & guidelines |
| `/market/snapshot` | GET | Market snapshot (Phase 3) |
| `/docs` | GET | Interactive API docs (Swagger) |

### Try the API

```bash
# Health check
curl http://localhost:8000/health

# Get templates
curl http://localhost:8000/templates

# Get rules
curl http://localhost:8000/rules

# Submit a query
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"text": "What is India VIX?"}'
```

---

## Next Steps (Phase 1)

Once Phase 0 is confirmed working:

1. **Data Ingestion** – Build NSE/BSE downloader
2. **PDF Processing** – Extract & chunk documents
3. **Embeddings** – Generate vector representations
4. **Vector Store** – Upload to Pinecone
5. **RAG Setup** – Prepare for retrieval

See `IMPLEMENTATION.md` for detailed checklist.

---

## Troubleshooting

### Backend won't start

```bash
# Check Python version
python --version  # Should be 3.11+

# Check venv is activated
which python  # Should show .../venv/bin/python

# Reinstall requirements
pip install --upgrade -r requirements.txt
```

### Frontend won't start

```bash
# Check Node version
node --version  # Should be 18+

# Clear cache
rm -rf node_modules .next
npm install
npm run dev
```

### Can't connect frontend to backend

Check `.env` or `NEXT_PUBLIC_API_URL`:
```bash
# In frontend/.env.local (optional)
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### CORS errors

Backend CORS is pre-configured for `localhost:3000`. If using different URL, update in `backend/main.py`:
```python
allow_origins=["your-url-here"]
```

---

## Commands Cheat Sheet

**Backend:**
```bash
cd backend
source venv/bin/activate              # Activate venv
pip install -r requirements.txt       # Install deps
uvicorn main:app --reload             # Run server
deactivate                             # Exit venv
```

**Frontend:**
```bash
cd frontend
npm install                           # Install deps
npm run dev                           # Dev server
npm run build                         # Build for production
npm run lint                          # Lint code
```

**Git:**
```bash
git init                              # Initialize repo
git add .                             # Stage changes
git commit -m "message"               # Commit
git push                              # Push to remote
```

---

## Documentation

- **README.md** – Project overview & principles
- **Clarity_System_Prompt_v1.pdf** – System identity & rules
- **Clarity_AI_Response_Templates_v2.pdf** – Response structures
- **clarity_rag_pipeline.pdf** – RAG architecture
- **Product Requirements Document** – Full PRD

---

## What's Next?

Phase 0 is just the foundation. The real work starts in Phase 1:

- **Week 1:** Set up data ingestion
- **Week 2:** Ingest & embed documents
- **Week 3–4:** Build query pipeline
- **Week 4–5:** Add today pipeline
- **Week 5–6:** Polish UI & deploy

Ready? Check `IMPLEMENTATION.md` for Phase 1 details.

---

**Questions?** Review the PDFs in `docs/` or check the code comments.

**Good luck! 🚀**

Clarity – Less noise. More understanding.
