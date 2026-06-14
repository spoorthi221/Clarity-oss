# Clarity Tools - Quick Reference Card

## The Problem
Clarity responds with generic market commentary instead of using tools to fetch real data.

## The Solution
Tools ARE wired correctly. One of these is broken:
1. API key not set/working
2. Tool not returning data
3. Tool output not visible in UI
4. LLM generalizing instead of citing

## Test It (1 minute)

```bash
cd /Users/spoorthiv/Desktop/Clarity
python3 test_tools_individually.py
```

## Fix It (depends on diagnostic)

| Symptom | Cause | Fix |
|---------|-------|-----|
| web_search returns no results | Tavily API failing | Update TAVILY_API_KEY in .env |
| market_data returns no prices | Kite not working | Verify KITE_API_KEY in .env |
| Agent doesn't call tools | LLM issue | Lower temperature or update prompt |
| Tools called but not shown | UI issue | Add tool badges to frontend |
| Response is generic | LLM ignoring data | Force format in system prompt |

## Check Logs (in real-time)

```bash
# Terminal 1: Start backend with debug logging
cd backend
LOGLEVEL=DEBUG python3 main.py 2>&1 | grep -i "tool\|error\|search"

# Terminal 2: Send a query via frontend and watch logs
```

## Verify Each Tool

```bash
# Test 1: Web Search
python3 -c "
from backend.agent.tools.web_search import WebSearchTool
tool = WebSearchTool()
result = tool._run('NIFTY today', search_type='live_data')
print(result)
"

# Test 2: Market Data  
python3 -c "
from backend.agent.tools.market_data import MarketDataTool
tool = MarketDataTool()
result = tool._run('index', 'NIFTY50')
print(result)
"

# Test 3: Full Agent
python3 -c "
import asyncio
from backend.agent.react_agent import agent_manager
async def test():
    agent = agent_manager.get_agent()
    async for chunk in agent.chat_stream('What is NIFTY?'):
        if 'tool' in chunk:
            print(f'Tool: {chunk}')
asyncio.run(test())
"
```

## Expected Outputs

| Tool | Should Return | Example |
|------|----------------|---------|
| get_market_data | Prices, levels, % change | `{current: 25424, change: 64}` |
| web_search | News snippets, links | `{results: [{title: "...", url: "..."}]}` |
| explain_concept | Definition, formula, examples | `{title: "VWAP", explanation: "..."}` |

## Files That Help

- `ACTION_PLAN.md` ← Start here
- `TOOL_INTEGRATION_GUIDE.md` ← Detailed debugging
- `README_TOOLS.md` ← Overview (this file)
- `test_tools_individually.py` ← Run this
- `test_tool_execution.py` ← Alternative test

## API Keys Needed

```bash
# Check these are set in .env
ANTHROPIC_API_KEY        # LLM (Claude)
TAVILY_API_KEY           # Web search
KITE_API_KEY             # Market data
KITE_API_SECRET          # Market data
PINECONE_API_KEY         # Knowledge base
```

## Frontend Changes Needed

Add to `frontend/app/ask/page.tsx` (around line 500):

```tsx
{/* Show tools used */}
{lastMessage?.toolsUsed && lastMessage.toolsUsed.length > 0 && (
  <div className="mb-3 p-2 bg-emerald-500/10 rounded text-xs text-emerald-200">
    📊 Sources: {lastMessage.toolsUsed.join(", ")}
  </div>
)}
```

## Debug Checklist

- [ ] Run diagnostic test
- [ ] Check API keys in .env
- [ ] Test web_search directly
- [ ] Test market_data directly
- [ ] Check backend logs for "TOOL STARTED"
- [ ] Verify LLM response includes data (not generic)
- [ ] Add tool badges to frontend

## Common Issues & Fixes

| Issue | Solution |
|-------|----------|
| "No search results" | Tavily key invalid or rate-limited |
| "Kite unavailable" | Market data falls back to web |
| "Generic response" | LLM ignoring tool data, needs lower temp |
| "Can't see tools used" | Frontend doesn't display them yet |
| "Timeout errors" | Check network, API endpoints |

## Quick Wins (30 min total)

1. **Fix #1**: Add tool badges to frontend UI (5 min)
2. **Fix #2**: Verify all API keys are set (5 min)
3. **Fix #3**: Add debug logging to agent (10 min)
4. **Fix #4**: Test each tool individually (10 min)

## Next Steps

1. Run `python3 test_tools_individually.py`
2. Look for ❌ marks
3. Apply corresponding fix from table above
4. Restart backend
5. Test in frontend
6. Check logs for "TOOL COMPLETED"

## Success Criteria

✅ When asking "What is NIFTY?", response includes:
- Actual current price (e.g., "NIFTY: 25,424")
- Specific % change (e.g., "+0.25%")
- Timestamp (e.g., "2:30 PM IST")
- Source attribution (e.g., "Source: Zerodha Kite")
- Tool badges in UI (e.g., "✓ get_market_data")

❌ NOT just generic prose about market sentiment

---

**Start with the diagnostic. It will tell you exactly what's broken.**
