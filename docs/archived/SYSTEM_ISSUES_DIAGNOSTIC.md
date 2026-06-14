# Clarity System Issues Diagnostic Report
**Generated:** February 9, 2026  
**Status:** 🔴 CRITICAL ISSUES IDENTIFIED

---

## Executive Summary

Your Clarity system has **5 CRITICAL ISSUES** preventing proper operation:

1. ❌ **Tool Calls Not Being Invoked** - The agent calls the prompt but doesn't actually execute tools
2. ❌ **RAG Not Working** - Knowledge base search fails silently
3. ❌ **Zerodha API Not Authenticated** - Market data tools return fallback data
4. ❌ **Async/Await Mismatches** - Tools use sync code in async contexts
5. ❌ **Tool Registration Incomplete** - Some tools may not be properly initialized

---

## Issue 1: Tool Calls Not Being Invoked 🔴

### Problem
When the agent processes a query, it **thinks** about using tools but **doesn't actually call them**. 

### Root Cause
In `backend/agent/react_agent.py` (line 435):
```python
result = await self.agent_executor.ainvoke({"messages": messages})
```

The agent executor from LangGraph returns results but the **tool outputs are not being captured and fed back into the reasoning loop**.

### Evidence
- E2E tests show 29/30 failures
- Agent response says "I'm not configured" or placeholder responses
- No tool execution traces in logs

### Fix Required
The ReAct pattern requires a **feedback loop**: Tool output → Tool observation → Next thought

**Current flow (BROKEN):**
```
User Query → Thought → Action → Execute Tool → Missing Observation step!
```

**Required flow (FIXED):**
```
User Query → Thought → Action → Execute Tool → Observation → Thought (loop until Final Answer)
```

**Solution:** Implement proper tool result handling in the agent loop.

---

## Issue 2: RAG (Knowledge Base) Not Working 🔴

### Problem
The RAG tools (`search_knowledge_base`, `get_contextual_knowledge`) fail to retrieve any documents.

### Root Causes

#### A) Pinecone Not Configured
In `backend/agent/tools/rag.py` (line 80-82):
```python
if not PINECONE_AVAILABLE:
    logger.warning("RAG tool: Pinecone not available")
    return
```

**Check:** 
- Is `PINECONE_API_KEY` set in your `.env`?
- Is `pinecone_index_name` correct?
- Is the Pinecone index created and populated?

#### B) Embedder Not Initialized
The RAG tool depends on an `Embedder` class that must:
1. Initialize embedding model (likely HuggingFace or Cohere)
2. Convert text to vectors (768-dimensional)
3. Return compatible format for Pinecone

**Check:**
- Is `pipeline/embedder.py` properly configured?
- Are embedding API keys set?
- Is the embedding dimension (768) matching Pinecone index?

#### C) No Data in Pinecone
Even if Pinecone is connected, if no documents have been embedded and uploaded:
- The index is empty
- Queries return 0 results
- Agent falls back to "no results" response

**Check:**
- Has `generate_embeddings_and_upload.py` been run?
- Are there files in `data/` folder?
- Can you query Pinecone directly outside the app?

### Fix Required
1. **Set up environment variables:**
   ```bash
   PINECONE_API_KEY=your_api_key
   PINECONE_INDEX_NAME=clarity-knowledge-base
   ```

2. **Verify/populate Pinecone:**
   ```bash
   cd /Users/spoorthiv/Desktop/Clarity
   python generate_embeddings_and_upload.py
   ```

3. **Verify embedder is working:**
   - Check `pipeline/embedder.py` configuration
   - Run a simple test to embed a sentence

---

## Issue 3: Zerodha/Kite API Not Authenticated 🔴

### Problem
Market data tools (`search_market_data`, `get_index_status`) return placeholder/fallback data instead of real market data.

### Root Causes

#### A) Missing API Credentials
In `backend/services/kite_market_service.py` (line 55-56):
```python
self._api_key = os.getenv("KITE_API_KEY", "")
self._api_secret = os.getenv("KITE_API_SECRET", "")
```

**Check:**
- Are `KITE_API_KEY` and `KITE_API_SECRET` in `.env`?
- Are they valid credentials from Zerodha dashboard?

#### B) No User Authentication Token
Kite Connect requires **3 steps**:
1. App redirects user to login page
2. User logs in and grants access
3. Kite returns an access token
4. Use token to make API calls

**Current status:** Only Step 1 is implemented in `routes/kite_auth.py`
- ✅ Login redirect exists
- ❌ Access token exchange missing
- ❌ Token storage not implemented
- ❌ Automatic re-authentication not set up

#### C) Fallback Data Being Used
In `backend/agent/tools/market_data.py` (line 59):
```python
"source": "kite_live" if KITE_SERVICE_AVAILABLE and kite_market_service.is_authenticated() else "fallback"
```

If not authenticated, tools return fake data:
```python
results["warning"] = quote.get("warning")
results["suggestion"] = quote.get("suggestion")
```

### Fix Required

**Step 1: Get Kite credentials**
1. Go to https://kite.zerodha.com/connect/console
2. Create an app (if not exists)
3. Get API Key and API Secret
4. Add to `.env`:
   ```
   KITE_API_KEY=your_key_here
   KITE_API_SECRET=your_secret_here
   ```

**Step 2: Implement token exchange**
Modify `routes/kite_auth.py` to:
1. Accept authorization code from redirect
2. Exchange code for access token
3. Store token securely (Firebase or database)
4. Use token in market data calls

**Step 3: Implement token management**
- Store tokens per user
- Auto-refresh expired tokens
- Handle token revocation

---

## Issue 4: Async/Await Mismatches 🔴

### Problem
Tools are defined as **synchronous** (`_run` method) but called from **async** context (`agent_executor.ainvoke`).

### Evidence
In `backend/agent/tools/rag.py` (line 94):
```python
def _run(self, query: str, top_k: int = 5) -> str:  # ← Sync
    # ...
    return json.dumps(response, indent=2)

async def _arun(self, query: str, top_k: int = 5) -> str:  # ← Async wrapper
    return self._run(query, top_k)  # ← Still calls sync version!
```

Same pattern in `market_data.py`, `news.py`, etc.

### Why It's a Problem
1. **Blocking calls:** Sync code blocks the async event loop
2. **No concurrency:** Can't run multiple tools in parallel
3. **Performance degradation:** Each tool call blocks all others
4. **Timeout issues:** Long-running tools cause request timeouts

### Fix Required
Convert all tool implementations to truly async:

```python
# BEFORE (BROKEN)
async def _arun(self, query: str, top_k: int = 5) -> str:
    return self._run(query, top_k)  # Still sync!

# AFTER (FIXED)
async def _arun(self, query: str, top_k: int = 5) -> str:
    # Move blocking code to thread pool
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, self._run, query, top_k)
```

---

## Issue 5: Tool Registration & Initialization 🔴

### Problem
Some tools may not be properly initialized when the agent starts.

### Evidence
In `backend/agent/tools/__init__.py` (line 26):
```python
CLARITY_TOOLS = [
    RAGTool(),  # ← Created at import time
    ContextualKnowledgeTool(),  # ← Created at import time
    # ...
]
```

### Why It's a Problem
1. **Import-time initialization:** Errors during import crash entire app
2. **No error recovery:** If a tool fails to initialize, it's just skipped
3. **No validation:** Tools added to list but may not work
4. **Resource leaks:** Connections not properly managed

### Fix Required
1. Implement lazy tool initialization (initialize on first use)
2. Add tool validation endpoint to verify all tools work
3. Add better error handling for tool initialization failures
4. Implement tool health checks

---

## Diagnostic Checklist

### Environment Variables
- [ ] `ANTHROPIC_API_KEY` is set and valid
- [ ] `PINECONE_API_KEY` is set
- [ ] `PINECONE_INDEX_NAME` is correct
- [ ] `KITE_API_KEY` and `KITE_API_SECRET` are set
- [ ] `FIREBASE_PROJECT_ID`, `FIREBASE_PRIVATE_KEY`, `FIREBASE_CLIENT_EMAIL` are set

### Pinecone Setup
- [ ] Pinecone account created
- [ ] Index created with dimension=768
- [ ] `generate_embeddings_and_upload.py` has been run
- [ ] Documents are in `data/` folder
- [ ] Can query Pinecone directly (test from Python)

### Zerodha/Kite Setup
- [ ] Zerodha account exists
- [ ] Kite app created in console
- [ ] API Key & Secret saved
- [ ] User has logged in at least once via `/kite-auth/login`
- [ ] Access token is stored

### Backend Status
- [ ] Backend runs: `python backend/main.py`
- [ ] Health check passes: `curl http://localhost:8000/health`
- [ ] Chat endpoint accessible: `curl -X POST http://localhost:8000/chat`
- [ ] Tool list shows all tools: `curl http://localhost:8000/chat/tools`

---

## Next Steps (Priority Order)

### 🔴 CRITICAL (Must fix first)
1. **Fix tool invocation loop** - Agent thinking but not acting
2. **Enable RAG** - Set up Pinecone and embeddings
3. **Fix Zerodha auth** - Get real market data flowing

### 🟠 IMPORTANT (Fix after critical)
4. **Implement async tools** - Improve performance
5. **Add tool health checks** - Verify system works

### 🟡 NICE TO HAVE (Improvements)
6. **Add monitoring** - Track tool usage and errors
7. **Cache results** - Reduce API calls
8. **Add fallbacks** - Graceful degradation when services down

---

## Testing Command

```bash
# Test if backend is running
curl http://localhost:8000/health

# Test chat endpoint
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Why did NIFTY rally today?"}'

# Test specific tool
curl -X POST http://localhost:8000/retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "NSE stock market data", "top_k": 5}'

# Check available tools
curl http://localhost:8000/chat/tools
```

---

## Files to Review/Fix

1. `backend/agent/react_agent.py` - Tool invocation loop
2. `backend/agent/tools/rag.py` - RAG initialization and async
3. `backend/services/kite_market_service.py` - Kite authentication
4. `backend/routes/kite_auth.py` - OAuth flow implementation
5. `backend/.env` - Missing environment variables
6. `pipeline/embedder.py` - Embedder configuration
7. `pipeline/pinecone_upserter.py` - Pinecone connection

---

## Questions to Answer Before Fixing

1. Do you have Pinecone API credentials?
2. Do you have Zerodha/Kite API credentials?
3. Has `generate_embeddings_and_upload.py` been run?
4. What's your deployment environment (local, cloud)?
5. Do you want to use Zerodha real-time data or can you use mock data for now?

