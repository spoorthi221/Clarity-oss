# Clarity: Why Tools Aren't Being Used in Responses

**Problem Statement**: Users report that Clarity responds with generic market discussion instead of using tools (web_search, get_market_data, etc.) to fetch real data.

**Status**: The tool architecture IS correct. The issue is likely one of these:
1. **Tools are being called but output is not visible** - frontend doesn't show tool data
2. **Real data is being collected but LLM is generalizing it** - output guardrails stripping specifics
3. **One or more APIs is failing** - tools fall back to generic content
4. **Kite market service not authenticated** - falling back to web search which may timeout

---

## Action Items (Do This Now)

### IMMEDIATE (5 minutes)

Run this diagnostic to identify the exact problem:

```bash
cd /Users/spoorthiv/Desktop/Clarity
python3 test_tools_individually.py 2>&1 | tee diagnostic_results.txt
```

This will tell you:
- ✅ or ❌ for each tool (web_search, market_data, education, agent)
- What data each tool is returning
- Whether the agent is calling tools
- Whether responses include real data or generics

**Save the output and share it** - it will pinpoint the exact issue.

---

### SHORT TERM (30 minutes)

Once you know which tools are failing, try these fixes:

#### Fix #1: Verify API Keys
```bash
python3 -c "
import os
print('TAVILY_API_KEY:', 'SET' if os.getenv('TAVILY_API_KEY') else 'MISSING ❌')
print('ANTHROPIC_API_KEY:', 'SET' if os.getenv('ANTHROPIC_API_KEY') else 'MISSING ❌')
print('KITE_API_KEY:', 'SET' if os.getenv('KITE_API_KEY') else 'MISSING ❌')
"
```

If any are missing, update `.env` file.

#### Fix #2: Test Web Search Directly
```bash
python3 << 'EOF'
from backend.agent.tools.web_search import WebSearchTool
tool = WebSearchTool()
result = tool._run("India market NIFTY today news", search_type="news")
print(result)
EOF
```

If this returns no results or error, Tavily API is the issue.

#### Fix #3: Check Kite Integration
```bash
python3 << 'EOF'
from backend.services.kite_market_service import kite_market_service
try:
    data = kite_market_service.get_index_status("NIFTY50")
    print("✅ Kite working:", data)
except Exception as e:
    print("❌ Kite error:", e)
EOF
```

If this fails, market data tool will fall back to web search.

---

### MEDIUM TERM (1-2 hours)

Based on diagnostic results, apply targeted fixes:

**If web_search is failing:**
- Check TAVILY_API_KEY is valid (dev keys have rate limits)
- Test with free alternative: DuckDuckGo (already supported)
- Add logging to see what search engine is being used

**If market_data is failing:**
- Ensure Kite credentials are correct
- Tool automatically falls back to web_search, which should work

**If tools are calling but output not visible:**
- Add tool tracking UI to frontend (shows which tools were called)
- Check output guardrails aren't stripping data

**If agent not calling tools:**
- Check LLM temperature (should be 0.3, make it lower if needed)
- Force tool usage via prompt enhancement
- Verify tools are properly registered

---

## Understanding the Data Flow

```
User Query
    ↓
[Input Guardrails] - Check for safety
    ↓
LangGraph Agent
    ├─ Reads system prompt (tells it to use tools)
    ├─ Calls appropriate tool(s) in parallel
    │  ├─ get_market_data → Returns NIFTY level, change %
    │  ├─ web_search → Returns news snippets
    │  └─ explain_concept → Returns definition
    ├─ Synthesizes tool outputs
    └─ Returns response
    ↓
[Output Guardrails] - Remove AI disclosure, harmful content
    ↓
Stream to Frontend
    ├─ Token chunks (response text)
    ├─ Tool calls log (which tools were used)
    └─ Done event (final response)
    ↓
Frontend renders:
    ├─ Response text
    └─ Tools used badges ← USER DOESN'T SEE THIS YET
```

**The gap**: Frontend doesn't show tool badges, so users think tools weren't called.

---

## Root Cause Hypotheses (In Order of Likelihood)

### Hypothesis 1: Tools ARE being called, but output not visible [MOST LIKELY]
**Evidence**: 
- You see responses
- They're just generic instead of specific

**Fix**:
```javascript
// Add to frontend/app/ask/page.tsx around line 550
{toolsUsed && toolsUsed.length > 0 && (
  <div className="mb-3 px-3 py-2 bg-emerald-500/10 rounded border border-emerald-500/30">
    <p className="text-xs text-emerald-300">
      📊 Data Sources: {toolsUsed.join(", ")}
    </p>
  </div>
)}
```

### Hypothesis 2: Tavily API is rate-limited or failing
**Evidence**:
- "Web search returns no results" in diagnostic
- Tests show errors with TAVILY_API_KEY

**Fix**:
- Use DuckDuckGo fallback (free, no rate limits)
- Or get production Tavily key (dev keys are limited)

### Hypothesis 3: LLM is ignoring tool outputs and responding from training data
**Evidence**:
- Tools return data but response is still generic
- Diagnostic shows tools called successfully

**Fix**:
- Lower LLM temperature (0.1 instead of 0.3)
- Add "MUST cite tool output" to system prompt
- Force specific response format

### Hypothesis 4: Kite authentication issue
**Evidence**:
- Market data tool shows error/timeout
- Always falls back to web search

**Fix**:
- Verify KITE_API_KEY and KITE_API_SECRET are correct
- Check if Kite service is available
- Tool already has fallback to web_search

---

## What Should Happen (Expected Behavior)

When you ask "What's NIFTY at?":

**Response should be**:
```
NIFTY 50: 25,424  +0.3%  (2:30 PM IST)

Slight positive bias today with selective buying in IT and 
banking stocks. FIIs added ₹200 Cr while DIIs sold ₹150 Cr.

Source: Zerodha Kite live data + FII-DII tracking
```

**NOT**:
```
The Indian stock market is trading with positive sentiment today.
NIFTY 50 is showing resilience with good participation from select
sectors. Market sentiment appears bullish ahead of RBI policy
announcements.

(no data, no sources, generic prose)
```

---

## Files I've Created for You

1. **`TOOL_INTEGRATION_GUIDE.md`** - Comprehensive debugging guide
2. **`test_tools_individually.py`** - Diagnostic script (run this first!)
3. **`test_tool_execution.py`** - Simple tool test runner

---

## Next Steps

1. **TODAY**: Run `python3 test_tools_individually.py` and share results
2. **THIS WEEK**: Based on results, apply targeted fixes
3. **ONGOING**: Monitor tool calls in backend logs

---

## Key Files to Monitor

When debugging, watch these:

```
Backend:
- backend/agent/tools/web_search.py
- backend/agent/tools/market_data.py
- backend/agent/react_agent.py (lines 982-1000 for tool tracking)
- backend/routes/chat.py (line 830 streaming endpoint)

Frontend:
- frontend/app/ask/page.tsx (tool display)
- Look for "toolsUsed" in message state

Config:
- .env (API keys)
- backend/config.py (settings)
```

---

## Questions to Answer

After running diagnostics, you'll be able to answer:

- [ ] Are web searches working? (Yes/No)
- [ ] Is market data available? (Yes/No)
- [ ] Is the agent calling tools? (Yes/No)
- [ ] Are responses including tool data? (Yes/No)
- [ ] Does frontend show which tools were called? (Yes/No)

Once you answer these, the fix becomes very specific.

---

## Support

If you get stuck:
1. Check the diagnostic output
2. Read the relevant section in `TOOL_INTEGRATION_GUIDE.md`
3. Run the specific test for that tool
4. Share the error message

**Remember**: The architecture is correct. This is a data flow issue, not a design issue. Once we identify where the flow breaks, the fix is straightforward.
