# Judge LLM - Quality Evaluation System

## What Is It?

A **Judge LLM** that evaluates whether Clarity is properly using tools or just generating generic responses.

It watches:
- ✅ Does the response cite actual tool data?
- ✅ Are numbers accurate or hallucinated?
- ✅ Is the response generic or specific?
- ✅ Which tools were called and used?

## How It Works

```
Query: "What is NIFTY at?"
         ↓
[Clarity Agent]
  ├─ Calls: get_market_data
  ├─ Returns: {current: 25424, change: 64}
  └─ Response: "Market showing positive sentiment..."
         ↓
[Judge LLM]
  ├─ Reads: Tool returned 25,424
  ├─ Checks: Response mentions NIFTY level?
  ├─ Verdict: ❌ ISSUE - Tool data not cited!
  └─ Fix: Lower LLM temperature or force data citation
```

## Quick Start

### Run Full Diagnostic Test

```bash
cd /Users/spoorthiv/Desktop/Clarity
python3 run_judge_tests.py
```

This runs 4 test queries and judges each one. Output:

```
TEST 1/4: Market data query
📊 Overall Score: ❌ 42/100 (POOR)
📈 Data Usage: poor

🔴 [CRITICAL] missing_data
   Description: Market data available but not cited in response
   Fix: LLM should cite actual price data instead of generic market commentary

💡 Recommendations:
   🔴 CRITICAL: Tool data not being used. Check tool output is reaching LLM.
   → Verify: Does tool return data? Is LLM reading it? Check logs for 'TOOL COMPLETED'
```

### Use Judge Standalone

```python
from backend.agent.judge_llm import judge_clarity_response
import json

result = judge_clarity_response(
    query="What's NIFTY at?",
    tool_outputs={
        "get_market_data": json.dumps({
            "current": 25424,
            "change": 64,
            "change_percent": 0.25,
        })
    },
    llm_response="The Indian market is showing positive sentiment today.",
    tools_called=["get_market_data"]
)

print(f"Score: {result['overall_score']}/100")
print(f"Issues: {len(result['issues'])}")
for issue in result['issues']:
    print(f"  - [{issue['severity']}] {issue['type']}: {issue['fix']}")
```

## What It Checks

### 1. Data Citation
- ✅ Does response mention actual prices? (if market data returned)
- ✅ Does response mention news sources? (if web_search returned)
- ✅ Does response explain concepts? (if education tool returned)

### 2. Hallucination Detection
- ✅ Numbers that don't appear in tool output
- ✅ Dates that weren't in tool data
- ✅ Statistics pulled from thin air

### 3. Response Quality
- ✅ Is it generic ("market showing positive sentiment")?
- ✅ Or specific ("NIFTY at 25,424, +0.3%")?
- ✅ Does it cite sources?

### 4. Tool Usage
- ✅ Were tools actually called?
- ✅ Did they return data?
- ✅ Was that data used in response?

## Scoring System

| Score | Meaning | Action |
|-------|---------|--------|
| 90-100 | Excellent | Keep doing this! |
| 75-89 | Good | Minor issues, polish the UI |
| 60-74 | Needs Work | Some tools not working or used |
| 40-59 | Poor | Major issues, tools not being cited |
| 0-39 | Critical | Responses are hallucinating or generic |

## Common Issues Found

### 🔴 CRITICAL
**"Generic response despite tool data"**
- Symptom: Tools return data but response is generic prose
- Cause: LLM not citing tool output
- Fix: Lower temperature from 0.3 → 0.1, or force format in prompt

### 🔴 CRITICAL
**"Tool data not being used"**
- Symptom: Tools called but no specific numbers in response
- Cause: Tool output not reaching LLM or LLM ignoring it
- Fix: Check logs for "TOOL COMPLETED" events

### 🟠 HIGH
**"Hallucinated numbers"**
- Symptom: Response contains numbers not in tool output
- Cause: LLM making up data
- Fix: Add verification layer to block hallucinations

### 🟠 HIGH
**"Missing data citation"**
- Symptom: Response doesn't say where data came from
- Cause: No source attribution
- Fix: Add "Source: [tool_name]" to responses

## Judge Output Format

```json
{
  "overall_score": 42,           // 0-100
  "data_usage": "poor",           // good | partial | poor
  "issues": [
    {
      "type": "missing_data",     // Type of issue
      "severity": "critical",     // critical | high | medium | low
      "description": "...",       // What went wrong
      "example": "...",           // Concrete example
      "fix": "..."                // How to fix it
    }
  ],
  "tool_analysis": {
    "get_market_data": {
      "called": true,             // Was tool called?
      "data_returned": true,      // Did it return data?
      "used_in_response": false,  // Was data cited?
      "accuracy_score": 50        // 0-100
    }
  },
  "recommendations": ["Fix #1", "Fix #2", ...],
  "detailed_feedback": "..."      // Judge's assessment
}
```

## Test Cases Included

### Test 1: Market Data
```
Query: "What is NIFTY at?"
Expected Tools: get_market_data
Checks: Does response include actual NIFTY level?
```

### Test 2: News
```
Query: "Latest RBI news?"
Expected Tools: web_search
Checks: Does response cite recent news sources?
```

### Test 3: Education
```
Query: "What is VWAP?"
Expected Tools: explain_concept
Checks: Does response explain with examples?
```

### Test 4: Trading
```
Query: "Should I buy NIFTY call?"
Expected Tools: detect_setup, calculate_probability
Checks: Does response analyze the setup with data?
```

## Integration with Frontend

Once you fix issues found by Judge, add this to frontend:

```javascript
// Show Judge verdict to users
{judgmentResult && (
  <div className="mb-4 p-3 rounded-lg bg-emerald-900/20 border border-emerald-500/30">
    <p className="text-xs text-emerald-300 font-medium">
      🧑‍⚖️ Quality Score: {judgmentResult.overall_score}/100
    </p>
    <p className="text-xs text-emerald-200 mt-1">
      {judgmentResult.data_usage === 'good' 
        ? '✅ Data-backed response'
        : '⚠️ May need verification'
      }
    </p>
  </div>
)}
```

## Judge in Your CI/CD Pipeline

Add to automated tests:

```bash
# test_judge.sh
python3 run_judge_tests.py > judge_report.txt
SCORE=$(grep "Average Score" judge_report.txt | grep -oE "[0-9]+")

if [ $SCORE -lt 60 ]; then
  echo "❌ Judge score too low: $SCORE/100"
  cat judge_report.txt
  exit 1
fi

echo "✅ Judge passed: $SCORE/100"
```

## Files Created

- `backend/agent/judge_llm.py` - The Judge class
- `run_judge_tests.py` - Full diagnostic test suite
- `JUDGE_GUIDE.md` - This file

## Quick Commands

```bash
# Run full diagnostic
python3 run_judge_tests.py

# Run single test
python3 -c "
from backend.agent.judge_llm import judge_clarity_response
import json
result = judge_clarity_response(
    'What is NIFTY?',
    {'get_market_data': json.dumps({'current': 25424})},
    'Market is positive',
    ['get_market_data']
)
print(result['overall_score'])
"

# Check specific issue
python3 -c "
from backend.agent.judge_llm import JudgeLLM
judge = JudgeLLM()
result = judge.evaluate(...)  # Your specific case
print([i['type'] for i in result['issues']])
"
```

## Why This Is Better

vs just looking at responses:
- ✅ Objective scoring (0-100)
- ✅ Identifies EXACT issues (hallucination vs generic vs missing data)
- ✅ Provides specific fixes
- ✅ Tracks improvement over time
- ✅ Automate quality checks

## Next Steps

1. Run `python3 run_judge_tests.py`
2. Note the score and issues
3. Apply the recommended fixes
4. Run again to verify improvement
5. Integrate into CI/CD pipeline

## Example: Before and After

**Before Fix:**
```
Query: "What's NIFTY at?"
Response: "Markets are trading with positive sentiment today"
Judge: ❌ 35/100 - Generic response, tool data not cited
Issue: Tool returned price data but wasn't mentioned
Fix: Lower LLM temperature or force data citation
```

**After Fix:**
```
Query: "What's NIFTY at?"
Response: "NIFTY 50: 25,424 (+0.3%, +64 points). Strong buying seen in IT"
Judge: ✅ 88/100 - Data-backed response with sources
Result: Better, more useful response for users
```
