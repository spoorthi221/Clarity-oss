# Clarity Tool Integration & Debugging Guide

**Problem**: Clarity is responding with generic content without using tools, despite having a well-architected tool system.

**Status**: Feb 17, 2026 - Agent Architecture is correct, but tools aren't being invoked with real data.

---

## Root Cause Analysis

### What's Working ✅
- **Tool Registry**: 11 working tools are properly registered in `backend/agent/tools/__init__.py`
- **LangGraph Integration**: ReAct agent is properly wired with `create_react_agent(model=llm, tools=tools)`
- **Streaming Pipeline**: SSE streaming is working (events flowing from agent → frontend)
- **Prompt Instructions**: v7 prompt explicitly tells LLM to call tools FIRST
- **Anti-Hallucination Layer**: Tool enforcer, query classifier, response validator all in place

### What's Broken ❌
- **Live Data Not Flowing**: Tools are returning generic/fallback data instead of real market data
- **API Keys Possible Issues**: Tavily API might be throttled, Kite might be unauthenticated
- **Tool Output Not Visible**: Frontend shows responses but doesn't show which tools were called or their outputs
- **No Feedback Loop**: Users don't see "Tool returned X" so they think tools weren't called

### Evidence
When you ask "What's NIFTY at?" or "Latest RBI news?", the response is generic prose instead of:
```
NIFTY: 25,424  +0.3%  (2:30 PM IST)
Source: get_market_data → Kite Zerodha
```

---

## Quick Diagnostic (Run This First)

```bash
cd /Users/spoorthiv/Desktop/Clarity

# Test 1: Check if tools are loaded
python3 -c "
from backend.agent.tools import CLARITY_TOOLS
print(f'✅ {len(CLARITY_TOOLS)} tools loaded')
for tool in CLARITY_TOOLS:
    print(f'  - {tool.name}: {tool.description[:50]}...')
"

# Test 2: Check API keys
python3 -c "
import os
keys = ['ANTHROPIC_API_KEY', 'TAVILY_API_KEY', 'PINECONE_API_KEY', 'KITE_API_KEY']
for key in keys:
    val = os.getenv(key)
    status = '✅' if val else '❌'
    print(f'{status} {key}: {val[:20]}...' if val else f'{status} {key}: NOT SET')
"

# Test 3: Run a single tool
python3 << 'EOF'
import asyncio
import os
from backend.agent.tools.web_search import WebSearchTool

async def test_web_search():
    tool = WebSearchTool()
    result = await tool._arun(query="NIFTY today India", search_type="live_data")
    print("✅ Web search result:")
    print(result)

asyncio.run(test_web_search())
EOF
```

---

## Solution Implementation (Step-by-Step)

### Step 1: Verify API Keys (.env)

**File**: `/Users/spoorthiv/Desktop/Clarity/.env`

Check these are set (NEVER share these publicly!):
```bash
# Must have for web search
TAVILY_API_KEY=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  ✅

# Must have for LLM
ANTHROPIC_API_KEY=sk-ant-api03-...  ✅

# Must have for Kite market data
KITE_API_KEY=7pkpp6sjh8k89jbc  ✅
KITE_API_SECRET=YOUR_KITE_API_SECRET  ✅

# For vector database (RAG)
PINECONE_API_KEY=pcsk_2PpFm3_...  ✅
```

**Action**: If any are missing/incorrect, update `.env` file.

---

### Step 2: Fix Market Data Tool (get_market_data)

**File**: `backend/agent/tools/market_data.py`

**Issue**: Tool is checking for Kite authentication but Kite is likely not initialized properly.

**Fix**:
```python
# Line ~83-85: Add better error logging
def _get_index_status(self, index: str) -> str:
    try:
        from datetime import datetime
        timestamp = datetime.now().isoformat()
        
        if KITE_SERVICE_AVAILABLE:
            try:
                # ADD LOGGING HERE
                logger.info(f"📊 Fetching {index} from Kite...")
                result = kite_market_service.get_index_status(index)
                logger.info(f"✅ Got {index} from Kite: {result}")
                # ... rest of code
```

**Action**: Add debug logging to see what's happening.

---

### Step 3: Fix Web Search Tool (web_search)

**File**: `backend/agent/tools/web_search.py`

**Issue**: Tavily API might be:
1. Rate-limited (dev keys have limits)
2. Returning empty results
3. Network connectivity issue

**Fix**: Add fallback chain

```python
# Line ~128-140: Enhance fallback logic
def _execute_search(self, query: str) -> str:
    """Run search against the available engine"""
    logger.info(f"🔍 Web search: query='{query}', engine={self._engine_type}")
    
    if self._engine_type == "tavily":
        try:
            result = self._search_tavily(query)
            logger.info(f"✅ Tavily returned results")
            return result
        except Exception as e:
            logger.warning(f"⚠️ Tavily failed: {e}, trying SerpAPI...")
            # Try SerpAPI
            if SERPAPI_AVAILABLE:
                self._engine_type = "serpapi"
                return self._search_serpapi(query)
    
    # ... continue fallback chain
```

**Action**: Ensure fallback chain is working (Tavily → SerpAPI → DuckDuckGo).

---

### Step 4: Verify Tool Calls Are Happening

**File**: `backend/agent/react_agent.py` (Line ~985-998)

Add detailed logging to confirm tools are being invoked:

```python
# Line ~982-987: Enhanced tool tracking
elif kind == "on_tool_start":
    tool_name = event.get("name", "")
    if tool_name:
        tools_used_set.add(tool_name)
        logger.info(f"🔧 TOOL STARTED: {tool_name}")  # ADD THIS
        yield {"type": "tool_start", "tool": tool_name}

elif kind == "on_tool_end":
    tool_name = event.get("name", "")
    output = str(event.get("data", {}).get("output", ""))[:500]
    logger.info(f"✅ TOOL COMPLETED: {tool_name}")  # ADD THIS
    logger.debug(f"   Output: {output[:100]}...")   # ADD THIS
    # ...
```

**Action**: Restart backend and check logs for `TOOL STARTED` / `TOOL COMPLETED` messages.

---

### Step 5: Test End-to-End with Debug Mode

Create a test script:

```python
# File: test_tools_debug.py
import asyncio
import logging
import os
import sys
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(levelname)s | %(name)s | %(message)s'
)

sys.path.insert(0, str(Path(__file__).parent / "backend"))

from backend.agent.react_agent import agent_manager

async def test_with_debug():
    agent = agent_manager.get_agent()
    
    print("\n" + "="*60)
    print("TEST 1: Market Data Query")
    print("="*60)
    
    async for chunk in agent.chat_stream(message="What's NIFTY at?"):
        event_type = chunk.get("type")
        if event_type in ["tool_start", "tool_end"]:
            print(f">>> {event_type}: {chunk.get('tool', chunk.get('name', 'unknown'))}")
        elif event_type == "token":
            print(chunk.get("content", ""), end="", flush=True)
        elif event_type == "done":
            print(f"\n\nTools used: {chunk.get('tools_used', [])}")
    
    print("\n" + "="*60)
    print("TEST 2: News Query")
    print("="*60)
    
    async for chunk in agent.chat_stream(message="Latest RBI news?"):
        event_type = chunk.get("type")
        if event_type in ["tool_start", "tool_end"]:
            print(f">>> {event_type}: {chunk.get('tool', chunk.get('name', 'unknown'))}")
        elif event_type == "token":
            print(chunk.get("content", ""), end="", flush=True)
        elif event_type == "done":
            print(f"\n\nTools used: {chunk.get('tools_used', [])}")

if __name__ == "__main__":
    asyncio.run(test_with_debug())
```

**Run**:
```bash
python3 test_tools_debug.py 2>&1 | tee debug_output.log
```

---

### Step 6: Frontend Feedback (Show What Tools Were Called)

**File**: `frontend/app/ask/page.tsx`

Currently tools are tracked but not shown to user. Add a tools panel:

```tsx
// Around line 500-600 in page.tsx, add:
{/* Show tools that were called */}
{lastMessage?.toolsUsed && lastMessage.toolsUsed.length > 0 && (
  <div className="mb-4 p-3 rounded-lg bg-gradient-to-r from-emerald-900/20 to-green-900/20 border border-emerald-500/30">
    <p className="text-xs text-emerald-300 font-medium mb-2">
      📊 Data Sources Used:
    </p>
    <div className="flex flex-wrap gap-2">
      {lastMessage.toolsUsed.map(tool => (
        <span 
          key={tool}
          className="inline-block px-2 py-1 rounded bg-emerald-500/20 text-emerald-200 text-xs border border-emerald-400/30"
        >
          ✓ {tool.replace(/_/g, ' ')}
        </span>
      ))}
    </div>
  </div>
)}
```

---

### Step 7: Verify in Logs

Start the backend with verbose logging:

```bash
cd /Users/spoorthiv/Desktop/Clarity
export LOGLEVEL=DEBUG
python3 -m backend.main 2>&1 | grep -E "(TOOL|web_search|get_market_data|✓|✅|❌)"
```

**Expected Output**:
```
DEBUG | backend.agent.react_agent | 🔧 TOOL STARTED: get_market_data
DEBUG | backend.agent.tools.market_data | 📊 Fetching NIFTY50 from Kite...
DEBUG | backend.agent.tools.market_data | ✅ Got NIFTY50: {'current': 25424, 'change': 64, ...}
DEBUG | backend.agent.react_agent | ✅ TOOL COMPLETED: get_market_data
```

**If you see these logs**: Tools ARE being called. Problem is either:
1. Tool output format is wrong
2. LLM is ignoring tool output
3. Response is being stripped by output guardrails

---

## Troubleshooting Decision Tree

```
Does "TOOL STARTED" appear in logs?
├─ YES
│  ├─ Does "TOOL COMPLETED" appear?
│  │  ├─ YES → Tool ran successfully
│  │  │  ├─ Is output in the response?
│  │  │  │  ├─ YES → ✅ WORKING
│  │  │  │  └─ NO → Check output guardrails (response_validator.py)
│  │  │  └─ NO → Tool crashed, check tool implementation
│  │  └─ TIMEOUT → Tool hanging, check tool code
│  └─ NEVER → Tool not being called at all
│     └─ Check: prompt, tool descriptions, LLM model temperature
└─ NO → Tools not being called
   ├─ Check: ANTHROPIC_API_KEY set?
   ├─ Check: LLM model available?
   ├─ Check: Tools properly registered in CLARITY_TOOLS?
```

---

## Final Verification Checklist

- [ ] All API keys set in `.env`
- [ ] Backend logs show "TOOL STARTED" / "TOOL COMPLETED"
- [ ] Web search returns results (check logs)
- [ ] Market data returns NIFTY/SENSEX levels
- [ ] Frontend shows tools_used badges
- [ ] Responses include actual data (prices, news, etc.)
- [ ] No hallucinated data ("~38%", "approximately", made-up numbers)

---

## If Still Not Working

### Option A: Test Individual Tool
```python
from backend.agent.tools.web_search import WebSearchTool

tool = WebSearchTool()
result = tool._run("NIFTY today news", search_type="news")
print(result)
```

### Option B: Check Kite Integration
```python
from backend.services.kite_market_service import kite_market_service

# Check if Kite is accessible
status = kite_market_service.get_index_status("NIFTY50")
print(status)
```

### Option C: Restart Everything
```bash
# Kill existing processes
pkill -f "python.*main"
pkill -f "npm.*dev"

# Restart backend
cd backend && python3 main.py

# In another terminal, restart frontend
cd frontend && npm run dev
```

---

## Next Steps

1. **Short-term (Today)**: Run diagnostics, fix API key issues, verify tool calls in logs
2. **Medium-term (This Week)**: Add tool output visibility to frontend, improve error messages
3. **Long-term (This Month)**: Add caching layer, implement rate-limit handling, add telemetry
