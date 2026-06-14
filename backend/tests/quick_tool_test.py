"""
Quick smoke test for Clarity AI Agent tools
Tests individual tools directly without full agent orchestration
"""

import json
import sys
sys.path.insert(0, '/Users/spoorthiv/Desktop/Clarity/backend')

def test_tools():
    """Quick test of key tools"""
    
    print("=" * 60)
    print("🧪 CLARITY AI - QUICK TOOL TESTS")
    print("=" * 60)
    
    # Suppress verbose logs
    import logging
    logging.getLogger().setLevel(logging.WARNING)
    
    from agent.tools import CLARITY_TOOLS
    
    print(f"\n📦 Total Tools: {len(CLARITY_TOOLS)}\n")
    
    tests_passed = 0
    tests_total = 0
    
    # Test 1: RAG Search
    print("-" * 60)
    print("TEST 1: RAG Search (search_knowledge_base)")
    print("-" * 60)
    tests_total += 1
    try:
        from agent.tools.rag import RAGTool
        result = RAGTool._run("NIFTY banking sector")
        data = json.loads(result)
        status = data.get('status', 'unknown')
        print(f"Status: {status}")
        if status == 'success':
            print(f"✅ Found {data.get('results_count', 0)} results")
            tests_passed += 1
        elif status == 'no_results':
            print(f"⚠️ No results found (Pinecone may be empty)")
            tests_passed += 1  # Still counts as working
        else:
            print(f"❌ {data.get('message', 'Unknown error')}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 2: Educational Content
    print("\n" + "-" * 60)
    print("TEST 2: Educational Content (explain_concept)")
    print("-" * 60)
    tests_total += 1
    try:
        from agent.tools.education import ExplainConceptTool
        tool = ExplainConceptTool()
        result = tool._run("P/E ratio")
        data = json.loads(result)
        if 'explanation' in data:
            print(f"✅ Got explanation: {data['explanation'][:100]}...")
            tests_passed += 1
        else:
            print(f"⚠️ {result[:200]}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 3: Historical Context
    print("\n" + "-" * 60)
    print("TEST 3: Historical Context (get_historical_context)")
    print("-" * 60)
    tests_total += 1
    try:
        from agent.tools.historical import GetHistoricalContextTool
        tool = GetHistoricalContextTool()
        result = tool._run("rbi_policy")
        data = json.loads(result)
        if 'historical_context' in data:
            ctx = data['historical_context']
            print(f"✅ Topic: {ctx.get('title', 'N/A')}")
            print(f"   Key Insight: {ctx.get('key_insight', 'N/A')[:80]}...")
            tests_passed += 1
        else:
            print(f"⚠️ {result[:200]}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 4: Sector Performance
    print("\n" + "-" * 60)
    print("TEST 4: Sector Performance (get_sector_performance)")
    print("-" * 60)
    tests_total += 1
    try:
        from agent.tools.sector import GetSectorPerformanceTool
        tool = GetSectorPerformanceTool()
        result = tool._run("IT")
        data = json.loads(result)
        if data.get('sector'):
            print(f"✅ Sector: {data['sector']}")
            print(f"   Change: {data.get('change_percent', 'N/A')}%")
            tests_passed += 1
        else:
            print(f"⚠️ {result[:200]}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 5: Compliance Check
    print("\n" + "-" * 60)
    print("TEST 5: Compliance Check (check_compliance)")
    print("-" * 60)
    tests_total += 1
    try:
        from agent.tools.compliance import CheckComplianceTool
        tool = CheckComplianceTool()
        # Test with compliant text
        result = tool._run("Historically, IT sector has shown strong growth in India.")
        data = json.loads(result)
        if 'compliant' in data:
            print(f"✅ Compliant: {data['compliant']}")
            if data.get('issues'):
                print(f"   Issues: {data['issues']}")
            tests_passed += 1
        else:
            print(f"⚠️ {result[:200]}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 6: Agent Refusal
    print("\n" + "-" * 60)
    print("TEST 6: Advice Query Refusal (Agent)")
    print("-" * 60)
    tests_total += 1
    try:
        from agent.react_agent import ClarityAgent
        agent = ClarityAgent()
        
        import asyncio
        async def test_refusal():
            result = await agent.chat("Should I buy Reliance stock?")
            return result
        
        result = asyncio.run(test_refusal())
        if result.get('is_refusal'):
            print(f"✅ Correctly refused advice query")
            print(f"   Response: {result['response'][:100]}...")
            tests_passed += 1
        else:
            print(f"⚠️ Should have refused but didn't")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Summary
    print("\n" + "=" * 60)
    print(f"📊 RESULTS: {tests_passed}/{tests_total} tests passed")
    print("=" * 60)
    
    return tests_passed == tests_total

if __name__ == "__main__":
    success = test_tools()
    exit(0 if success else 1)
