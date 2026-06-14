#!/usr/bin/env python3
"""
Clarity Judge Runner - Tests Clarity with the Judge LLM
Runs queries through the full agent and judges the output
"""

import asyncio
import json
import os
import sys
from pathlib import Path

# Load .env before any backend imports
_env_file = Path(__file__).parent / ".env"
if _env_file.exists():
    with open(_env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))

# Add backend to path
backend_path = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_path.parent))
sys.path.insert(0, str(backend_path))

from backend.agent.react_agent import agent_manager
from backend.agent.judge_llm import JudgeLLM


def print_section(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print('='*70)


def print_score(score):
    """Print score with color indicator"""
    if score >= 80:
        return f"✅ {score}/100 (GOOD)"
    elif score >= 60:
        return f"⚠️  {score}/100 (NEEDS WORK)"
    else:
        return f"❌ {score}/100 (POOR)"


async def test_query_with_judge(query: str, expected_tools: list = None):
    """Run a query and judge the output"""
    print_section(f"Testing: {query}")
    
    agent = agent_manager.get_agent()
    judge = JudgeLLM()
    
    # Step 1: Collect tool outputs and response
    tool_outputs_collected = {}
    tools_actually_called = []
    response_text = ""
    
    print("🔄 Running query through Clarity...")
    async for chunk in agent.chat_stream(message=query):
        event_type = chunk.get("type", "unknown")
        
        if event_type == "tool_start":
            tool_name = chunk.get("tool", "unknown")
            tools_actually_called.append(tool_name)
            print(f"   ➜ Tool started: {tool_name}")
        
        elif event_type == "token":
            response_text += chunk.get("content", "")
        
        elif event_type == "tool_end":
            tool_name = chunk.get("tool", "unknown")
            output = chunk.get("output", "")
            if tool_name and output:
                tool_outputs_collected[tool_name] = output
                print(f"   ✓ Tool completed: {tool_name}")
        
        elif event_type == "done":
            break
    
    print(f"\n✅ Response: {response_text[:150]}...")
    
    # Step 2: Judge the output
    print("\n🧑‍⚖️  Judge LLM analyzing...")
    judgment = judge.evaluate(
        user_query=query,
        tool_outputs=tool_outputs_collected,
        llm_response=response_text,
        tools_called=tools_actually_called
    )
    
    # Step 3: Display results
    print_section("JUDGE VERDICT")
    
    # Handle Judge unavailable (no API key or error)
    if judgment.get("error") or "overall_score" not in judgment:
        print(f"\n⚠️  Judge unavailable: {judgment.get('error', 'ANTHROPIC_API_KEY not set')}")
        print(f"   Response length: {len(response_text)} chars")
        print(f"\n🔧 Tools Called: {len(tools_actually_called)}")
        for tool in tools_actually_called:
            print(f"   ➜ {tool}")
        judgment["overall_score"] = 0
        judgment["data_usage"] = "unknown"
        judgment["issues"] = judgment.get("issues", [])
        judgment["recommendations"] = judgment.get("recommendations", [
            "Set ANTHROPIC_API_KEY in .env to enable Judge LLM evaluation"
        ])
    else:
        print(f"\n📊 Overall Score: {print_score(judgment['overall_score'])}")
        print(f"📈 Data Usage: {judgment['data_usage'].upper()}")
        
        print(f"\n🔧 Tools Called: {len(tools_actually_called)}")
        for tool in tools_actually_called:
            status = tool_outputs_collected.get(tool)
            if status:
                print(f"   ✅ {tool}")
            else:
                print(f"   ❌ {tool} (no output captured)")
    
    if judgment.get("issues"):
        print(f"\n⚠️  Issues Found: {len(judgment['issues'])}")
        for issue in judgment['issues']:
            severity_icon = {
                "critical": "🔴",
                "high": "🟠",
                "medium": "🟡",
                "low": "🔵",
            }.get(issue['severity'], "❓")
            
            print(f"\n{severity_icon} [{issue['severity'].upper()}] {issue['type']}")
            print(f"   Description: {issue['description']}")
            print(f"   Fix: {issue['fix']}")
    else:
        print(f"\n✅ No issues found!")
    
    if judgment.get("recommendations"):
        print(f"\n💡 Recommendations:")
        for rec in judgment['recommendations']:
            print(f"   {rec}")
    
    if judgment.get("detailed_feedback"):
        print(f"\n📝 Detailed Feedback:")
        print(f"   {judgment['detailed_feedback']}")
    
    return judgment


async def run_judge_tests():
    """Run multiple test queries"""
    test_cases = [
        {
            "query": "What is NIFTY at?",
            "expected_tools": ["get_market_data"],
            "description": "Market data query"
        },
        {
            "query": "Latest RBI news?",
            "expected_tools": ["web_search"],
            "description": "News query"
        },
        {
            "query": "What is VWAP?",
            "expected_tools": ["explain_concept"],
            "description": "Educational query"
        },
        {
            "query": "Should I buy NIFTY call?",
            "expected_tools": ["detect_setup", "calculate_probability"],
            "description": "Trading setup query"
        },
    ]
    
    results_summary = []
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n\n{'#'*70}")
        print(f"TEST {i}/{len(test_cases)}: {test_case['description']}")
        print(f"{'#'*70}")
        
        try:
            judgment = await test_query_with_judge(
                query=test_case['query'],
                expected_tools=test_case.get('expected_tools', [])
            )
            
            results_summary.append({
                "test": i,
                "query": test_case['query'],
                "score": judgment['overall_score'],
                "data_usage": judgment['data_usage'],
                "issues": len(judgment['issues']),
            })
        except Exception as e:
            print(f"\n❌ Test failed: {e}")
            import traceback
            traceback.print_exc()
            results_summary.append({
                "test": i,
                "query": test_case['query'],
                "score": 0,
                "error": str(e),
            })
    
    # Summary
    print_section("SUMMARY OF ALL TESTS")
    
    print(f"\n{'Test':<5} {'Score':<12} {'Data Usage':<15} {'Issues':<10} {'Query':<30}")
    print("-" * 70)
    
    for result in results_summary:
        score_str = print_score(result.get('score', 0))
        query_short = result['query'][:28] + "..." if len(result['query']) > 28 else result['query']
        issues = result.get('issues', 0)
        
        print(f"{result['test']:<5} {score_str:<30} {result.get('data_usage', 'N/A'):<15} {issues:<10} {query_short:<30}")
    
    # Overall assessment
    avg_score = sum(r.get('score', 0) for r in results_summary) / len(results_summary)
    total_issues = sum(r.get('issues', 0) for r in results_summary)
    
    print_section("OVERALL ASSESSMENT")
    
    print(f"\n📊 Average Score: {print_score(avg_score)}")
    print(f"🔧 Total Issues Across All Tests: {total_issues}")
    
    if avg_score >= 80:
        print("\n✅ CLARITY IS WORKING WELL!")
        print("   - Tools are being called appropriately")
        print("   - Responses cite tool data")
        print("   - Next step: Add frontend UI to show tools used")
    elif avg_score >= 60:
        print("\n⚠️  CLARITY HAS ISSUES")
        print("   - Some tools not being called")
        print("   - Or responses are generic despite tool data")
        print("   - See specific recommendations above")
    else:
        print("\n❌ CLARITY HAS MAJOR ISSUES")
        print("   - Tools not working or not being used")
        print("   - Responses appear hallucinated or generic")
        print("   - Follow the recommendations above immediately")


async def main():
    print(f"\n{'*'*70}")
    print("🧑‍⚖️  CLARITY JUDGE - Testing Tool Usage".center(70))
    print(f"{'*'*70}")
    print("\nThis will run multiple queries through Clarity and judge")
    print("whether each response properly uses tools or hallucination/generic.\n")
    
    try:
        await run_judge_tests()
    except KeyboardInterrupt:
        print("\n\n⛔ Test interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
