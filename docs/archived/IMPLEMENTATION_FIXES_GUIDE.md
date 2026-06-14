# Clarity System - Implementation Guide & Fixes

**Last Updated:** February 9, 2026  
**Status:** 🟡 PARTIALLY WORKING - Critical fixes applied

---

## What I Fixed

### 1. ✅ Enhanced Agent Error Handling & Debugging
**File:** `backend/agent/react_agent.py`

**Changes:**
- Added comprehensive logging throughout the chat method
- Better error tracing with full stack traces
- Tool call extraction now properly matches tool outputs with their calls
- Tool ID tracking for better reasoning step assembly
- Message count reporting for debugging

**Benefits:**
- You can now see exactly where the agent fails
- Tool execution is traced step-by-step
- Errors are no longer silent failures

### 2. ✅ Improved RAG Tool Error Handling
**File:** `backend/agent/tools/rag.py`

**Changes:**
- Better initialization logging to show why Pinecone fails
- Checks for valid index before attempting queries
- Detailed error messages for troubleshooting
- Reinitialization attempt with logging

**Benefits:**
- You'll see exactly why RAG isn't working
- Easier to diagnose Pinecone connection issues

### 3. ✅ Created Diagnostic Test Script
**File:** `test_system_debug.py` (NEW)

This script tests:
- Environment variables configuration
- LLM (Anthropic) connectivity
- Pinecone & embedder setup
- RAG tool functionality
- Zerodha/Kite service
- Market data tools
- Agent initialization
- Backend endpoints

**Run it:**
```bash
python test_system_debug.py
```

---

## What Still Needs to Be Fixed

### 🔴 CRITICAL ISSUE 1: Tool Invocation Loop
**Status:** Partially addressed - needs verification

The LangGraph ReAct agent should invoke tools automatically. If not working:

**Debug steps:**
1. Run `test_system_debug.py` to see if agent initializes
2. Test agent directly:
   ```python
   import asyncio
   from agent.react_agent import ClarityAgent
   
   async def test():
       agent = ClarityAgent()
       result = await agent.chat("What is NIFTY?")
       print("Tools used:", result["tools_used"])
       print("Reasoning steps:", len(result["reasoning_steps"]))
       print("Response:", result["response"][:100])
   
   asyncio.run(test())
   ```

3. If tools_used is empty → agent not calling tools
4. Solution: May need to adjust prompt or tool definitions

---

### 🔴 CRITICAL ISSUE 2: RAG (Pinecone) Not Working
**Status:** Needs manual setup

**Checklist:**
- [ ] PINECONE_API_KEY set in .env (already done ✓)
- [ ] PINECONE_INDEX_NAME correct (set to "clarity-knowledge-base")
- [ ] Index created in Pinecone console
- [ ] Documents embedded and uploaded

**If Pinecone is empty:**

```bash
# Generate embeddings from your data files and upload
cd /Users/spoorthiv/Desktop/Clarity
python generate_embeddings_and_upload.py
```

**Verify Pinecone setup:**
```bash
python -c "
from pipeline.pinecone_upserter import PineconeUpserter
upserter = PineconeUpserter()
print(f'Index: {upserter.index_name}')
print(f'Dimension: {upserter.dimension}')
# Try a simple query
embedding = [0.1] * 768  # Dummy 768-dim vector
matches = upserter.query_index(embedding, top_k=5)
print(f'Query returned: {len(matches)} matches')
"
```

---

### 🔴 CRITICAL ISSUE 3: Zerodha/Kite Authentication
**Status:** API keys set, but no user authentication token

**The problem:**
Zerodha requires a 3-step OAuth flow:
1. User visits `/kite-auth/login` 
2. Redirected to Zerodha login page
3. After login, Zerodha redirects back with authorization code
4. We exchange code for access token
5. Store token and use for API calls

**Current status:** Only step 1-2 implemented. Missing 3-5.

**To implement full authentication:**

Edit `backend/routes/kite_auth.py` and add token exchange:

```python
# Add this endpoint to handle OAuth callback
@router.get("/callback")
async def kite_callback(request_token: str, status: str):
    """
    Handle OAuth callback from Zerodha
    
    When user logs in at Zerodha, they're redirected here with request_token
    """
    if status != "success":
        raise HTTPException(status_code=400, detail="User denied access")
    
    try:
        from kiteconnect import KiteConnect
        from config import settings
        
        kite = KiteConnect(api_key=settings.kite_api_key)
        
        # Exchange request token for access token
        tokens = kite.generate_session(
            request_token,
            api_secret=settings.kite_api_secret
        )
        
        access_token = tokens['access_token']
        user_id = tokens['user_id']
        
        # Store access token for this user (in Firestore)
        # ... implementation needed ...
        
        # Also set it in the market service
        from services.kite_market_service import kite_market_service
        kite_market_service.set_access_token(access_token)
        
        return {
            "status": "authenticated",
            "user_id": user_id,
            "redirect": "http://localhost:3000/portfolio"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

**For now (testing only):**
You can manually get an access token and set it:

```python
from services.kite_market_service import kite_market_service

# After doing manual OAuth flow on Zerodha
access_token = "your_access_token_here"
kite_market_service.set_access_token(access_token)
```

---

### 🟠 IMPORTANT ISSUE 4: Async/Await Mismatches
**Status:** Not yet addressed

Many tools have sync `_run` but async `_arun`. This causes performance issues.

**To fix (template):**

```python
import asyncio

class MyTool(BaseTool):
    async def _arun(self, query: str) -> str:
        # Use thread pool for blocking I/O
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._run, query)
```

Apply this pattern to:
- `backend/agent/tools/rag.py`
- `backend/agent/tools/market_data.py`
- `backend/agent/tools/web_search.py`
- Others as needed

---

### 🟡 NICE-TO-HAVE: Tool Health Checks
**Status:** Not implemented

Add an endpoint to verify all tools are working:

```python
@app.get("/tools/health")
async def tools_health():
    """Check health of all tools"""
    results = {}
    for tool in CLARITY_TOOLS:
        try:
            # Each tool should have a health check
            results[tool.name] = {"status": "ok"}
        except Exception as e:
            results[tool.name] = {"status": "error", "reason": str(e)}
    return results
```

---

## Recommended Next Steps

### Phase 1: Verification (30 mins)
1. Run `test_system_debug.py`
2. Identify which components are failing
3. Note missing setup items

### Phase 2: Data Setup (1-2 hours)
1. **If Pinecone empty:** Run `generate_embeddings_and_upload.py`
2. **If Kite not auth:** Complete OAuth flow for a test user

### Phase 3: Testing (30 mins)
1. Start backend: `cd backend && python main.py`
2. Test health: `curl http://localhost:8000/health`
3. Test chat:
   ```bash
   curl -X POST http://localhost:8000/chat \
     -H "Content-Type: application/json" \
     -d '{"message": "What is P/E ratio?"}'
   ```

### Phase 4: Monitoring (ongoing)
1. Check logs for errors: `backend.log`
2. Monitor tool execution
3. Track RAG query quality

---

## Testing Commands

### Quick Health Check
```bash
curl http://localhost:8000/health
```

### Test Chat
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Why did NIFTY rally today?",
    "session_id": "test_session_1"
  }'
```

### Test Tools List
```bash
curl http://localhost:8000/chat/tools | jq '.'
```

### Test RAG Directly
```bash
curl -X POST http://localhost:8000/retrieve \
  -H "Content-Type: application/json" \
  -d '{
    "query": "NSE market data historical",
    "top_k": 5
  }'
```

### Test with Python Debug
```python
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "backend"))

async def test():
    from agent.react_agent import ClarityAgent
    
    agent = ClarityAgent()
    
    questions = [
        "What is a P/E ratio?",
        "Why did NIFTY rally today?",
        "Explain volatility",
    ]
    
    for q in questions:
        print(f"\n{'='*60}")
        print(f"Q: {q}")
        print(f"{'='*60}")
        result = await agent.chat(q)
        print(f"Response: {result['response'][:200]}...")
        print(f"Tools used: {result.get('tools_used', [])}")
        print(f"Reasoning steps: {len(result.get('reasoning_steps', []))}")
        
        if result.get('error'):
            print(f"Error: {result['error']}")

asyncio.run(test())
```

---

## Environment Setup Reminder

Your `.env` has these already configured:
- ✓ ANTHROPIC_API_KEY
- ✓ PINECONE_API_KEY
- ✓ KITE_API_KEY
- ✓ KITE_API_SECRET
- ✓ Firebase credentials

**Double-check** that these aren't missing or incorrect in `.env`:
```bash
# View current .env
cat .env | grep "^[A-Z]"

# Verify specific keys
echo "Pinecone key length: $(echo $PINECONE_API_KEY | wc -c)"
echo "Anthropic key length: $(echo $ANTHROPIC_API_KEY | wc -c)"
```

---

## Troubleshooting Quick Reference

| Issue | Solution |
|-------|----------|
| Agent doesn't use tools | Run diagnostic, check logs for tool initialization errors |
| RAG returns no results | Run `generate_embeddings_and_upload.py` to populate Pinecone |
| Kite returns fallback data | Complete OAuth at `/kite-auth/login` first |
| Backend won't start | Check Python version (3.9+), install requirements |
| Tools timeout | Increase timeout, implement async properly |
| Out of memory | Too many embeddings at once - process in batches |

---

## Files Changed

1. ✅ `backend/agent/react_agent.py` - Enhanced debugging
2. ✅ `backend/agent/tools/rag.py` - Better error handling
3. ✅ `test_system_debug.py` - New diagnostic tool (created)
4. 📄 `SYSTEM_ISSUES_DIAGNOSTIC.md` - Detailed issue breakdown (created)

---

## What to Run Now

```bash
# 1. Test the system
python test_system_debug.py

# 2. If all green, start backend
cd backend
python main.py

# 3. In another terminal, test endpoints
curl http://localhost:8000/health

# 4. If issues, check logs
tail -f backend.log
```

