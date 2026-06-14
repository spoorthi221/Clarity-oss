# Implementation Phase Checklist

## Phase 0: Foundation & Setup ✅ IN PROGRESS

### Completed
- [x] Project folder structure created
- [x] Backend (FastAPI) scaffold
- [x] Frontend (Next.js) scaffold  
- [x] Configuration management
- [x] .env template
- [x] README & documentation
- [x] Core endpoint skeleton

### Remaining Phase 0 Tasks
- [ ] Test backend can start
- [ ] Test frontend can start
- [ ] Set up git repository
- [ ] Create .env file with placeholder values
- [ ] Document API contract

---

## Phase 1: Data Ingestion Pipeline (Weeks 1–2) - NEXT

### Backend Tasks
- [ ] Implement NSE/BSE data fetcher
- [ ] Implement PDF document processor
- [ ] Implement semantic chunker
- [ ] Implement embedding generator (768-d)
- [ ] Implement Pinecone upserter
- [ ] Create Airflow/Scheduler DAG
- [ ] Add historical data loader

### Data Tasks
- [ ] Download 10-20 years NSE/BSE data
- [ ] Download RBI policy documents
- [ ] Download past earnings reports
- [ ] Process into chunks
- [ ] Generate embeddings

### Success Criteria
- [ ] 1K-5K vectors in Pinecone
- [ ] Metadata indexed in Firestore
- [ ] Ingestion pipeline runs daily

---

## Phase 2: Query Pipeline (Weeks 3–4)

### Query Classifier
- [ ] Implement regex-based query classifier
- [ ] Support EDUCATIONAL, EVENT_ANALYSIS, TODAY, ADVICE types
- [ ] Route to appropriate handler

### Retrieval System
- [ ] Implement multi-stage retrieval
- [ ] Add time-aware retrieval (recent vs historical)
- [ ] Add confidence thresholds
- [ ] Add escalation scripts

### Templates & LLM
- [ ] Implement Template A (Educational)
- [ ] Implement Template B (Event Analysis)
- [ ] Implement Template C (Today)
- [ ] Wire to Anthropic LLM
- [ ] Implement language filter

### Testing
- [ ] Test with sample queries
- [ ] Validate compliance checklist
- [ ] Add audit logging

---

## Phase 3: Today Pipeline (Weeks 4–5)

- [ ] Market snapshot service (NSE real-time)
- [ ] Event retrieval (24-48h news)
- [ ] Relevance filter
- [ ] Today pipeline orchestrator
- [ ] Sideways day detection

---

## Phase 4: Frontend (Weeks 5–6)

- [ ] Query form component
- [ ] Response display component
- [ ] Sources display
- [ ] Authentication (Firebase)
- [ ] Usage metering
- [ ] PWA configuration
- [ ] Deployment to Vercel

---

## Phase 5: Monitoring (Ongoing)

- [ ] Audit logger
- [ ] Metrics dashboard
- [ ] Alerting
- [ ] Quality checklist automation

---

## Notes

- Review `README.md` for overview
- Check `../docs/` for detailed specifications
- Refer to PDFs for exact requirements
