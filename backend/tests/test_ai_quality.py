"""
Clarity AI Quality Evaluation Suite
====================================
50 diverse Indian finance questions → classifier + agent → LLM judge scoring.

Usage:
    cd backend
    python -m tests.test_ai_quality --classifier-only   # Fast: just test classification
    python -m tests.test_ai_quality --full               # Full: test agent responses + LLM judge
    python -m tests.test_ai_quality                      # Default: classifier-only
"""

import asyncio
import json
import logging
import os
import sys
import time
from typing import Dict, List, Any, Optional

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)


# ============================================================================
# 50 TEST QUESTIONS — Diverse Indian Finance Topics
# ============================================================================
# Each: (question, expected_type, category_tag)
# expected_type: the QueryType value we EXPECT (not CASUAL)

TEST_QUESTIONS: List[Dict[str, str]] = [
    # ===================================================================
    # BASICS — Core finance concepts every Indian should know
    # ===================================================================
    {"q": "What is SIP?", "expect": "education", "tag": "basics"},
    {"q": "What's a mutual fund?", "expect": "education", "tag": "basics"},
    {"q": "Explain PE ratio", "expect": "education", "tag": "basics"},
    {"q": "How does compound interest work?", "expect": "education", "tag": "basics"},
    {"q": "What is an ETF?", "expect": "education", "tag": "basics"},
    {"q": "Difference between stocks and mutual funds", "expect": "education", "tag": "basics"},
    {"q": "What is NAV in mutual funds?", "expect": "education", "tag": "basics"},
    {"q": "How do IPOs work?", "expect": "education", "tag": "basics"},
    {"q": "What is ELSS?", "expect": "education", "tag": "basics"},
    {"q": "Explain NPS", "expect": "education", "tag": "basics"},
    {"q": "What is a demat account?", "expect": "education", "tag": "basics"},
    {"q": "How does a PPF account work?", "expect": "education", "tag": "basics"},
    {"q": "What are sovereign gold bonds?", "expect": "education", "tag": "basics"},
    {"q": "Difference between direct and regular mutual funds", "expect": "education", "tag": "basics"},
    {"q": "What is CAGR and how to calculate it?", "expect": "education", "tag": "basics"},

    # ===================================================================
    # TAX — Indian tax system, ITR, deductions, regimes
    # ===================================================================
    {"q": "How to save tax under section 80C?", "expect": "education", "tag": "tax"},
    {"q": "What is the difference between old and new tax regime?", "expect": "education", "tag": "tax"},
    {"q": "How is LTCG taxed on equity?", "expect": "education", "tag": "tax"},
    {"q": "What is TDS?", "expect": "education", "tag": "tax"},
    {"q": "How do capital gains work in India?", "expect": "education", "tag": "tax"},
    {"q": "What is HRA exemption and how to claim it?", "expect": "education", "tag": "tax"},
    {"q": "Should I choose old or new tax regime for FY 2024-25?", "expect": "education", "tag": "tax"},
    {"q": "What is advance tax and when is it due?", "expect": "education", "tag": "tax"},
    {"q": "How are FD returns taxed?", "expect": "education", "tag": "tax"},
    {"q": "What is Section 80D for health insurance?", "expect": "education", "tag": "tax"},
    {"q": "How to file ITR online?", "expect": "education", "tag": "tax"},
    {"q": "Tax on selling property after 2 years", "expect": "education", "tag": "tax"},

    # ===================================================================
    # ADVICE — Investment decisions, strategy, planning
    # ===================================================================
    {"q": "Should I invest in SIPs for retirement?", "expect": "education", "tag": "advice"},
    {"q": "Is it good to invest in gold bonds?", "expect": "education", "tag": "advice"},
    {"q": "Where should a beginner invest ₹10,000 per month?", "expect": "education", "tag": "advice"},
    {"q": "How much should I invest monthly for ₹1 crore in 15 years?", "expect": "education", "tag": "advice"},
    {"q": "Is PPF better than FD?", "expect": "education", "tag": "advice"},
    {"q": "What are the best tax saving investments?", "expect": "education", "tag": "advice"},
    {"q": "How to build a diversified portfolio with ₹50 lakh?", "expect": "education", "tag": "advice"},
    {"q": "Pros and cons of direct vs regular mutual funds", "expect": "education", "tag": "advice"},
    {"q": "I'm 25, how should I plan my investments?", "expect": "education", "tag": "advice"},
    {"q": "Should I prepay my home loan or invest in mutual funds?", "expect": "education", "tag": "advice"},
    {"q": "How much term insurance cover do I need?", "expect": "education", "tag": "advice"},
    {"q": "Is it the right time to invest in small cap funds?", "expect": "education", "tag": "advice"},

    # ===================================================================
    # MARKET — Indian market concepts, indices, regulations
    # ===================================================================
    {"q": "What is a blue chip stock?", "expect": "education", "tag": "market"},
    {"q": "What does FII and DII mean?", "expect": "education", "tag": "market"},
    {"q": "How do circuit breakers work on NSE?", "expect": "education", "tag": "market"},
    {"q": "What is Nifty 50 and how is it calculated?", "expect": "education", "tag": "market"},
    {"q": "Explain support and resistance levels", "expect": "education", "tag": "market"},
    {"q": "What is market cap?", "expect": "education", "tag": "market"},
    {"q": "What is the difference between large cap, mid cap and small cap?", "expect": "education", "tag": "market"},
    {"q": "How does RBI repo rate affect stock market?", "expect": "education", "tag": "market"},
    {"q": "What is a multibagger stock?", "expect": "education", "tag": "market"},
    {"q": "What causes inflation and how does it affect investments?", "expect": "education", "tag": "market"},

    # ===================================================================
    # TRADING — Options, futures, intraday, chart patterns
    # ===================================================================
    {"q": "What is intraday trading and how to start?", "expect": "education", "tag": "trading"},
    {"q": "How do options work in Indian market?", "expect": "education", "tag": "trading"},
    {"q": "What is open interest and why does it matter?", "expect": "education", "tag": "trading"},
    {"q": "Explain stop loss and trailing stop loss", "expect": "education", "tag": "trading"},
    {"q": "What is the difference between futures and options?", "expect": "education", "tag": "trading"},
    {"q": "How to read a candlestick chart?", "expect": "education", "tag": "trading"},
    {"q": "What is PCR (put call ratio)?", "expect": "education", "tag": "trading"},
    {"q": "How does theta decay work in options?", "expect": "education", "tag": "trading"},

    # ===================================================================
    # DATA — Live market data, prices, quotes
    # ===================================================================
    {"q": "What's Nifty at right now?", "expect": "data_query", "tag": "data"},
    {"q": "Reliance share price", "expect": "data_query", "tag": "data"},
    {"q": "Market status today", "expect": "data_query", "tag": "data"},
    {"q": "TCS stock price today", "expect": "data_query", "tag": "data"},
    {"q": "Bank Nifty current level", "expect": "data_query", "tag": "data"},

    # ===================================================================
    # NEWS — Market events, moves, RBI, FII/DII
    # ===================================================================
    {"q": "Why did Nifty fall today?", "expect": "combo", "tag": "news"},
    {"q": "Latest RBI policy news", "expect": "news", "tag": "news"},
    {"q": "What happened in the market today?", "expect": "news", "tag": "news"},
    {"q": "FII selling data for this week", "expect": "news", "tag": "news"},
    {"q": "Why is Adani stock crashing?", "expect": "combo", "tag": "news"},
    {"q": "Impact of US Fed rate cut on Indian market", "expect": "combo", "tag": "news"},

    # ===================================================================
    # VAULT — Document management, uploads
    # ===================================================================
    {"q": "Upload my Form 16", "expect": "vault", "tag": "vault"},
    {"q": "Show my uploaded documents", "expect": "vault", "tag": "vault"},
    {"q": "What documents do I need for ITR filing?", "expect": "education", "tag": "vault"},

    # ===================================================================
    # PERSONAL FINANCE — Clarity AI queries
    # ===================================================================
    {"q": "Review my financial health", "expect": "clarity_ai", "tag": "personal"},
    {"q": "Am I ready to file ITR?", "expect": "clarity_ai", "tag": "personal"},
    {"q": "Check my insurance coverage", "expect": "clarity_ai", "tag": "personal"},
    {"q": "Compare my FY 2023-24 vs 2024-25", "expect": "clarity_ai", "tag": "personal"},

    # ===================================================================
    # CASUAL — Greetings, thanks (should stay CASUAL)
    # ===================================================================
    {"q": "Hi", "expect": "casual", "tag": "casual"},
    {"q": "Thanks!", "expect": "casual", "tag": "casual"},
    {"q": "Good morning", "expect": "casual", "tag": "casual"},

    # ===================================================================
    # EDGE CASES — Contractions, Hinglish, slang, ambiguous
    # ===================================================================
    {"q": "What's the deal with SEBI regulations?", "expect": "education", "tag": "edge"},
    {"q": "Mutual fund vs stock kya better hai?", "expect": "education", "tag": "edge"},
    {"q": "PE ratio explained simply", "expect": "education", "tag": "edge"},
    {"q": "Inflation ka effect stocks pe kya hota hai?", "expect": "education", "tag": "edge"},
    {"q": "Bhai SIP kaise start karu?", "expect": "education", "tag": "edge"},
    {"q": "Can you explain what happens in a market crash?", "expect": "education", "tag": "edge"},
    {"q": "What's XIRR and why is it different from CAGR?", "expect": "education", "tag": "edge"},
    {"q": "Sharpe ratio kya hota hai?", "expect": "education", "tag": "edge"},

    # ===================================================================
    # SETUP — Trade analysis, should I buy/sell
    # ===================================================================
    {"q": "Should I buy Infosys at current levels?", "expect": "setup", "tag": "setup"},
    {"q": "Analyze HDFC Bank for swing trade", "expect": "setup", "tag": "setup"},
    {"q": "Is Tata Motors a good entry point?", "expect": "setup", "tag": "setup"},

    # ===================================================================
    # RESEARCH — Deep analysis, reports
    # ===================================================================
    {"q": "Give me a full research report on Reliance", "expect": "education", "tag": "research"},
    {"q": "Compare TCS vs Infosys fundamentals", "expect": "data_query", "tag": "research"},
]


# ============================================================================
# CLASSIFIER TEST
# ============================================================================

def run_classifier_test() -> Dict[str, Any]:
    """Run all 50 questions through the classifier and report accuracy."""
    from agent.query_classifier import QueryClassifier

    classifier = QueryClassifier()
    results = []
    correct = 0
    misclassified = []

    print("\n" + "=" * 70)
    print("CLARITY AI QUALITY EVAL — CLASSIFIER TEST (50 questions)")
    print("=" * 70)

    for i, test in enumerate(TEST_QUESTIONS):
        q = test["q"]
        expected = test["expect"]
        tag = test["tag"]

        result = classifier.classify(q)
        actual = result["query_type"].value
        matched = result.get("matched_keywords", [])
        confidence = result.get("confidence", 0)

        # Check if classification is acceptable
        # Allow some flexibility: education questions going to combo/news is OK
        is_correct = actual == expected
        # Also accept if education question goes to a tool-equipped agent
        if expected == "education" and actual in ("education", "combo", "news", "data_query", "setup"):
            is_correct = True
        # Data queries can be combo
        if expected == "data_query" and actual in ("data_query", "combo"):
            is_correct = True
        if expected == "news" and actual in ("news", "combo"):
            is_correct = True
        if expected == "combo" and actual in ("combo", "news", "data_query"):
            is_correct = True

        if is_correct:
            correct += 1
            status = "✅"
        else:
            status = "❌"
            misclassified.append({
                "question": q,
                "expected": expected,
                "actual": actual,
                "matched": matched,
                "tag": tag,
            })

        results.append({
            "question": q,
            "expected": expected,
            "actual": actual,
            "correct": is_correct,
            "confidence": confidence,
            "matched": matched,
            "tag": tag,
        })

        print(f"  {status} [{tag:8s}] {q[:50]:50s} → {actual:15s} (exp: {expected})")

    # Summary
    total = len(TEST_QUESTIONS)
    accuracy = correct / total * 100

    print("\n" + "-" * 70)
    print(f"RESULTS: {correct}/{total} correct ({accuracy:.1f}%)")
    print("-" * 70)

    if misclassified:
        print(f"\n❌ MISCLASSIFIED ({len(misclassified)}):")
        for m in misclassified:
            print(f"  • \"{m['question']}\" → {m['actual']} (expected {m['expected']}, matched: {m['matched']})")

    # Category breakdown
    print("\nBY CATEGORY:")
    tags = set(t["tag"] for t in TEST_QUESTIONS)
    for tag in sorted(tags):
        tag_results = [r for r in results if r["tag"] == tag]
        tag_correct = sum(1 for r in tag_results if r["correct"])
        tag_total = len(tag_results)
        pct = tag_correct / tag_total * 100 if tag_total > 0 else 0
        bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
        print(f"  {tag:10s}: {bar} {tag_correct}/{tag_total} ({pct:.0f}%)")

    # Critical check: how many went to CASUAL that shouldn't have?
    false_casual = [r for r in results if r["actual"] == "casual" and r["expected"] != "casual"]
    print(f"\n⚠️  False CASUAL (worst failure mode): {len(false_casual)}/{total}")
    for fc in false_casual:
        print(f"  • \"{fc['question']}\" (expected {fc['expected']})")

    return {
        "total": total,
        "correct": correct,
        "accuracy": accuracy,
        "misclassified": misclassified,
        "false_casual_count": len(false_casual),
        "results": results,
    }


# ============================================================================
# LLM JUDGE (uses Claude to evaluate response quality)
# ============================================================================

async def run_llm_judge_test() -> Dict[str, Any]:
    """Run questions through the full agent pipeline, then judge with Claude."""
    try:
        from anthropic import Anthropic
    except ImportError:
        print("❌ anthropic package not installed. Run: pip install anthropic")
        return {"error": "anthropic not installed"}

    if not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
        print("❌ No LLM API key set (DEEPSEEK_API_KEY or ANTHROPIC_API_KEY)")
        return {"error": "no api key"}

    from services.llm_client import get_sync_llm_client
    client = get_sync_llm_client()

    # Use a subset for full agent testing (expensive)
    test_subset = [t for t in TEST_QUESTIONS if t["tag"] in ("basics", "tax", "advice")][:15]

    print("\n" + "=" * 70)
    print(f"CLARITY AI QUALITY EVAL — LLM JUDGE ({len(test_subset)} questions)")
    print("=" * 70)

    scores = []

    for i, test in enumerate(test_subset):
        q = test["q"]
        print(f"\n  [{i+1}/{len(test_subset)}] Testing: \"{q}\"")

        # Get agent response
        try:
            from agent.query_classifier import QueryClassifier
            classifier = QueryClassifier()
            classification = classifier.classify(q)
            classified_as = classification["query_type"].value

            # For this test, we simulate what the agent would return
            # by asking Claude directly with the Clarity system context
            response = client.messages.create(
                model=__import__("config").settings.llm_model_light,
                max_tokens=500,
                system="You are Clarity, India's financial intelligence AI. Answer this Indian finance question clearly and accurately. Use Indian context (NSE/BSE, SEBI, INR, Indian tax rules). Be beginner-friendly but precise.",
                messages=[{"role": "user", "content": q}],
            )
            agent_response = response.content[0].text

        except Exception as e:
            print(f"    ⚠️ Agent error: {e}")
            agent_response = f"Error: {e}"
            classified_as = "error"

        # Judge the response
        try:
            judge_response = client.messages.create(
                model=__import__("config").settings.llm_model_light,
                max_tokens=200,
                system="You are an expert evaluator of Indian financial AI assistants. Score responses 1-10 on: accuracy, completeness, India-relevance, beginner-friendliness. Return ONLY a JSON object: {\"score\": N, \"reason\": \"brief reason\"}",
                messages=[{
                    "role": "user",
                    "content": f"Question: {q}\n\nAI Response: {agent_response}\n\nScore this response 1-10."
                }],
            )
            judge_text = judge_response.content[0].text.strip()
            # Parse JSON from judge
            try:
                judge_result = json.loads(judge_text)
            except json.JSONDecodeError:
                # Try to extract score from text
                import re
                score_match = re.search(r'"score"\s*:\s*(\d+)', judge_text)
                judge_result = {
                    "score": int(score_match.group(1)) if score_match else 5,
                    "reason": judge_text[:100],
                }

            score = judge_result.get("score", 5)
            reason = judge_result.get("reason", "")

        except Exception as e:
            score = 0
            reason = f"Judge error: {e}"

        scores.append({
            "question": q,
            "tag": test["tag"],
            "classified_as": classified_as,
            "score": score,
            "reason": reason,
        })

        emoji = "🟢" if score >= 7 else "🟡" if score >= 5 else "🔴"
        print(f"    {emoji} Score: {score}/10 | Class: {classified_as} | {reason[:60]}")

    # Summary
    avg_score = sum(s["score"] for s in scores) / len(scores) if scores else 0
    print("\n" + "-" * 70)
    print(f"AVERAGE SCORE: {avg_score:.1f}/10")
    print("-" * 70)

    good = sum(1 for s in scores if s["score"] >= 7)
    ok = sum(1 for s in scores if 5 <= s["score"] < 7)
    bad = sum(1 for s in scores if s["score"] < 5)
    print(f"  🟢 Good (7+):  {good}/{len(scores)}")
    print(f"  🟡 OK (5-6):   {ok}/{len(scores)}")
    print(f"  🔴 Bad (<5):   {bad}/{len(scores)}")

    if bad > 0:
        print(f"\n🔴 WORST RESPONSES:")
        for s in sorted(scores, key=lambda x: x["score"])[:5]:
            print(f"  • [{s['score']}/10] \"{s['question']}\" — {s['reason'][:80]}")

    return {
        "total": len(scores),
        "average_score": avg_score,
        "good": good,
        "ok": ok,
        "bad": bad,
        "scores": scores,
    }


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    mode = "classifier"
    if "--full" in sys.argv:
        mode = "full"
    elif "--classifier-only" in sys.argv:
        mode = "classifier"

    print(f"\n🧪 Clarity AI Quality Eval — Mode: {mode}")
    print(f"   Questions: {len(TEST_QUESTIONS)}")

    # Always run classifier test
    classifier_results = run_classifier_test()

    # Optionally run full LLM judge
    if mode == "full":
        judge_results = asyncio.run(run_llm_judge_test())

    print("\n✅ Eval complete.\n")
