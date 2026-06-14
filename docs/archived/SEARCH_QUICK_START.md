# Global Search - Quick Start Guide

## What's Ready
✅ **Global search is fully functional** - Users can search from the dashboard header

## How to Use (Frontend)
1. Click the search bar in the header
2. Type your query (e.g., "reliance", "tax", "nifty")
3. Press Enter or submit the form
4. Results appear in a modal showing:
   - **News** - Market news matching your query
   - **Documents** - Vault documents matching your query
   - **Market Data** - Stocks/instruments matching your query

## Architecture at a Glance

```
Frontend Search Bar (Layout.tsx)
        ↓
searchGlobal() API call (api.ts)
        ↓
GET /api/search?q=...
        ↓
SearchService aggregates results
        ├─ news_market_service.search_news()
        ├─ document_vault_service.search_documents()
        └─ free_market_service.search_instruments()
        ↓
Categorized JSON response
        ↓
Display in modal
```

## API Endpoint Details

**Route:** `GET /api/search`

**Parameters:**
```
q=<query>              # Required: search term
sources=<list>        # Optional: comma-separated (news,vault,market)
user_id=<uid>         # Optional: for vault search (X-User-Id header also works)
```

**Example Requests:**
```bash
# Search everything
GET /api/search?q=reliance

# Search only news and vault
GET /api/search?q=tax&sources=news,vault&user_id=user123

# Search using header instead of param
curl -H "X-User-Id: user123" http://localhost:8000/api/search?q=nifty
```

**Response Format:**
```json
{
  "query": "reliance",
  "timestamp": "2026-03-10T10:30:00",
  "results": {
    "news": [
      {
        "title": "Reliance Industries posts record profits",
        "snippet": "...",
        "date": "2026-03-10",
        "url": "..."
      }
    ],
    "vault": [
      {
        "id": "doc123",
        "fileName": "Reliance_Annual_Report.pdf",
        "documentType": "Annual Report",
        "summary": "..."
      }
    ],
    "market": [
      {
        "symbol": "RELIANCE",
        "exchange": "NSE",
        "type": "Equity",
        "price": "2450.50"
      }
    ]
  },
  "summary": {
    "total": 8,
    "news_count": 3,
    "vault_count": 2,
    "market_count": 3
  }
}
```

## Key Files

| File | Purpose | Status |
|------|---------|--------|
| `backend/services/search_service.py` | Central search orchestration | ✨ NEW |
| `backend/main.py` | `/api/search` endpoint | 📝 Modified |
| `backend/services/document_vault_service.py` | Vault keyword search | 📝 Implemented |
| `frontend/src/lib/api.ts` | `searchGlobal()` function | 📝 Added |
| `frontend/src/app/components/Layout.tsx` | Search UI + modal | 📝 Enabled |

## What Each Source Searches

### News
- **Method:** Full-text search on news title and snippet
- **Coverage:** Latest market news cached from Tavily
- **Results:** Up to 5 latest matching news items

### Vault Documents
- **Method:** Keyword matching on:
  - File name
  - Document type
  - Summary
  - Tags
  - Collection name
- **Coverage:** User's personal document vault
- **Results:** Up to 20 documents, newest first
- **Requires:** User ID

### Market Data
- **Method:** Instrument symbol/name lookup
- **Coverage:** Stocks, indices, commodities
- **Results:** Up to 5 matching instruments
- **Data:** Via Yahoo Finance API

## Common Tasks

### Test the Search Endpoint
```bash
cd backend
python main.py

# In another terminal
curl "http://localhost:8000/api/search?q=nifty"
```

### Test with Frontend
```bash
cd frontend
npm run dev
# Then use the search bar in the UI
```

### Search Only User's Vault
```bash
curl "http://localhost:8000/api/search?q=tax&sources=vault&user_id=user123"
```

### Debug Search Issues
1. Check backend logs for service errors
2. Verify user_id is correct
3. Test individual services:
   - News: `GET /api/news/search?q=reliance`
   - Vault: Check Firestore connectivity
   - Market: Check API availability

## Next: Phase 2 (Vector Search)

When ready to add semantic/vector search:
1. Query Pinecone embeddings in vault search
2. Add `POST /vault/search` endpoint
3. Implement hybrid results (keyword + semantic)
4. Update SearchService to include vector results

See `SEARCH_IMPLEMENTATION.md` for full roadmap.

## Troubleshooting

**Q: Search bar is disabled?**
A: Clear browser cache or hard refresh (Cmd+Shift+R)

**Q: No vault results showing?**
A: Check that user_id is being passed and vault has documents

**Q: Getting API errors?**
A: Ensure backend is running and all services are initialized

**Q: Results are incomplete?**
A: One source may be failing gracefully - check backend logs
