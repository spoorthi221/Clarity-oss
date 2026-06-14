"""
Judge LLM - Evaluates if Clarity is using tools correctly
Compares tool outputs vs LLM responses to detect hallucinations and issues
"""

import json
import logging
import os
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from langchain_anthropic import ChatAnthropic  # noqa: F401
from langchain_core.messages import SystemMessage, HumanMessage
from services.llm_client import get_chat_anthropic

logger = logging.getLogger(__name__)


class JudgeLLM:
    """
    Evaluates Clarity's tool usage and response quality.
    
    Flow:
    1. Receives: user query, tool outputs, LLM response
    2. Analyzes: Does response cite tool data? Are numbers accurate? Any hallucinations?
    3. Returns: Issues found, severity, and specific fixes
    """
    
    def __init__(self):
        if not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
            logger.warning("No LLM API key set — Judge LLM unavailable")
            self.llm = None
            return
        from config import settings as _s
        self.llm = get_chat_anthropic(
            model=_s.llm_model_light,  # deepseek-v4-flash by default
            temperature=0,  # Deterministic for judging
            max_tokens=2000,
        )
    
    def evaluate(
        self,
        user_query: str,
        tool_outputs: Dict[str, Any],
        llm_response: str,
        tools_called: List[str] = None,
    ) -> Dict[str, Any]:
        """
        Evaluate if LLM properly used tools.
        
        Args:
            user_query: Original user question
            tool_outputs: {tool_name: output_data}
            llm_response: Response from Clarity LLM
            tools_called: Which tools were actually called
        
        Returns:
            {
                "overall_score": 0-100,  # How well tools were used
                "data_usage": "good" | "partial" | "poor",  # Did LLM cite tool data?
                "issues": [  # What went wrong
                    {
                        "type": "hallucination" | "missing_data" | "incorrect_format" | "generic_response",
                        "severity": "critical" | "high" | "medium" | "low",
                        "description": str,
                        "example": str,
                        "fix": str,
                    }
                ],
                "tool_analysis": {  # For each tool called
                    "tool_name": {
                        "called": bool,
                        "data_returned": bool,
                        "used_in_response": bool,
                        "accuracy_score": 0-100,
                    }
                },
                "recommendations": [str],  # Specific next steps
                "timestamp": str,
            }
        """
        if not self.llm:
            return {"error": "Judge LLM not initialized", "status": "unavailable"}
        
        result = {
            "user_query": user_query,
            "timestamp": datetime.now().isoformat(),
            "overall_score": 0,
            "data_usage": "unknown",
            "issues": [],
            "tool_analysis": {},
            "recommendations": [],
            "detailed_feedback": "",
        }
        
        try:
            # Step 1: Extract tool data for comparison
            extracted_data = self._extract_tool_data(tool_outputs)
            
            # Step 2: Analyze LLM response
            response_analysis = self._analyze_response(llm_response)
            
            # Step 3: Compare tool data vs response
            issues = self._compare_data_with_response(
                user_query,
                extracted_data,
                llm_response,
                response_analysis,
                tools_called or []
            )
            
            # Step 4: Use Judge LLM to evaluate quality
            detailed_feedback = self._judge_with_llm(
                user_query,
                tool_outputs,
                llm_response,
                tools_called or []
            )
            
            # Step 5: Calculate scores
            result["issues"] = issues
            result["overall_score"] = self._calculate_overall_score(issues)
            result["data_usage"] = self._classify_data_usage(issues)
            result["tool_analysis"] = self._analyze_tool_usage(
                tool_outputs,
                llm_response,
                tools_called or []
            )
            result["recommendations"] = self._generate_recommendations(issues)
            result["detailed_feedback"] = detailed_feedback
            
            return result
            
        except Exception as e:
            logger.error(f"Judge LLM error: {e}")
            result["error"] = str(e)
            result["status"] = "failed"
            return result
    
    def _extract_tool_data(self, tool_outputs: Dict[str, Any]) -> Dict[str, Any]:
        """Extract structured data from tool outputs"""
        extracted = {}
        
        for tool_name, output in tool_outputs.items():
            try:
                if isinstance(output, str):
                    # Try to parse as JSON
                    data = json.loads(output)
                else:
                    data = output
                
                # Extract key metrics
                if tool_name == "get_market_data":
                    extracted[tool_name] = {
                        "type": "market_data",
                        "has_price": "current" in data or "price" in data,
                        "has_change": "change" in data or "change_percent" in data,
                        "keys": list(data.keys()),
                        "raw": data,
                    }
                elif tool_name == "web_search":
                    extracted[tool_name] = {
                        "type": "news",
                        "result_count": len(data.get("results", [])),
                        "has_sources": len(data.get("results", [])) > 0,
                        "keys": list(data.keys()),
                        "raw": data,
                    }
                else:
                    extracted[tool_name] = {
                        "type": tool_name,
                        "keys": list(data.keys()) if isinstance(data, dict) else [],
                        "raw": data,
                    }
            except Exception as e:
                logger.debug(f"Failed to extract tool output for '{tool_name}': {e}")
                extracted[tool_name] = {"type": "unknown", "raw": str(output)[:200]}
        
        return extracted
    
    def _analyze_response(self, response: str) -> Dict[str, Any]:
        """Analyze LLM response for patterns"""
        analysis = {
            "length": len(response),
            "has_numbers": any(char.isdigit() for char in response),
            "has_percentages": "%" in response,
            "has_prices": "₹" in response or "Rs" in response,
            "has_sources": "source" in response.lower() or "data" in response.lower(),
            "has_generic_phrases": any(phrase in response.lower() for phrase in [
                "appears to be",
                "seems like",
                "around",
                "approximately",
                "likely",
                "probably",
                "may be",
                "trading with",
                "sentiment",
                "bias"
            ]),
            "is_generic": self._is_generic_response(response),
        }
        return analysis
    
    def _is_generic_response(self, response: str) -> bool:
        """Check if response is generic market commentary"""
        generic_indicators = [
            ("positive sentiment", "bullish momentum", "rally", "correction"),
            ("market is trading", "showing signs", "appears"),
            ("sectors", "sectors", "sector performance"),
        ]
        
        response_lower = response.lower()
        for group in generic_indicators:
            if sum(phrase in response_lower for phrase in group) >= 2:
                return True
        
        return False
    
    def _compare_data_with_response(
        self,
        query: str,
        extracted_data: Dict,
        response: str,
        response_analysis: Dict,
        tools_called: List[str]
    ) -> List[Dict[str, Any]]:
        """Compare what tools returned vs what LLM said"""
        issues = []
        
        # Check if market data was available but not cited
        if "get_market_data" in extracted_data:
            market_data = extracted_data["get_market_data"]["raw"]
            
            if market_data.get("current") or market_data.get("price"):
                # Tool returned price data
                if not any(keyword in response.lower() for keyword in ["₹", "price", "level", "nifty", "sensex"]):
                    issues.append({
                        "type": "missing_data",
                        "severity": "critical",
                        "description": "Market data available but not cited in response",
                        "example": f"Tool returned: {market_data.get('current', 'N/A')} but response doesn't mention it",
                        "fix": "LLM should cite actual price data instead of generic market commentary",
                    })
        
        # Check for generic responses when specific data was available
        if response_analysis["is_generic"] and tools_called:
            issues.append({
                "type": "generic_response",
                "severity": "high",
                "description": "Response is generic despite tools returning specific data",
                "example": "Response: 'Market showing positive sentiment' instead of 'NIFTY: 25,424 +0.3%'",
                "fix": "Lower LLM temperature or force it to cite exact tool outputs",
            })
        
        # Check for hallucinated numbers
        if response_analysis["has_numbers"]:
            # Extract numbers from response
            import re
            response_numbers = re.findall(r'[\d,]+\.?\d*', response)
            
            # Check if these numbers appear in tool outputs
            tool_number_str = json.dumps(extracted_data)
            for num in response_numbers[:5]:  # Check first 5 numbers
                if num not in tool_number_str and not any(char in num for char in [",", "."]):
                    # Potential hallucination
                    issues.append({
                        "type": "hallucination",
                        "severity": "high",
                        "description": f"Potentially hallucinated number: {num}",
                        "example": f"Response contains '{num}' but tool output doesn't",
                        "fix": "Enable verification layer to check all numbers against tool outputs",
                    })
                    break  # Only report first hallucination
        
        # Check if tools were called but not used
        if tools_called and "get_market_data" in tools_called:
            if not response_analysis["has_prices"] and not response_analysis["has_percentages"]:
                issues.append({
                    "type": "tool_not_used",
                    "severity": "high",
                    "description": "Tool was called but its output wasn't used",
                    "example": "Tool 'get_market_data' was called but response has no prices/changes",
                    "fix": "Check that tool output is being passed to LLM",
                })
        
        return issues
    
    def _judge_with_llm(
        self,
        query: str,
        tool_outputs: Dict[str, Any],
        response: str,
        tools_called: List[str]
    ) -> str:
        """Use Claude to make a detailed judgment"""
        try:
            prompt = f"""You are a quality judge for an Indian market AI assistant called "Clarity".

Evaluate this interaction:

USER QUERY: {query}

TOOLS CALLED: {', '.join(tools_called) if tools_called else 'None'}

TOOL OUTPUTS:
{json.dumps(tool_outputs, indent=2)[:2000]}

CLARITY'S RESPONSE:
{response[:1000]}

Analyze and judge:
1. Did Clarity cite actual tool data or use generic prose?
2. Are there hallucinated numbers/facts?
3. Is the response accurate and useful?
4. What specific improvements are needed?

Provide a brief assessment (2-3 sentences max)."""

            messages = [
                SystemMessage(content="You are a strict quality judge for financial AI responses. Be critical and specific."),
                HumanMessage(content=prompt)
            ]
            
            result = self.llm.invoke(messages)
            return result.content if result else "Unable to judge"
            
        except Exception as e:
            logger.error(f"Judge LLM evaluation failed: {e}")
            return f"Judge evaluation failed: {e}"
    
    def _calculate_overall_score(self, issues: List[Dict[str, Any]]) -> int:
        """Calculate 0-100 score based on issues"""
        if not issues:
            return 100
        
        severity_weight = {
            "critical": 30,
            "high": 15,
            "medium": 5,
            "low": 2,
        }
        
        total_weight = sum(severity_weight.get(issue["severity"], 0) for issue in issues)
        score = max(0, 100 - total_weight)
        return score
    
    def _classify_data_usage(self, issues: List[Dict[str, Any]]) -> str:
        """Classify overall data usage quality"""
        has_critical = any(issue["severity"] == "critical" for issue in issues)
        has_high = any(issue["severity"] == "high" for issue in issues)
        
        if has_critical:
            return "poor"
        elif has_high:
            return "partial"
        else:
            return "good"
    
    def _analyze_tool_usage(
        self,
        tool_outputs: Dict[str, Any],
        response: str,
        tools_called: List[str]
    ) -> Dict[str, Dict]:
        """Analyze usage of each tool"""
        analysis = {}
        
        for tool_name in tools_called:
            tool_output = tool_outputs.get(tool_name, {})
            
            # Check if tool returned data
            has_data = bool(tool_output)
            
            # Check if response mentions tool domain
            tool_keywords = {
                "get_market_data": ["nifty", "sensex", "price", "level", "₹"],
                "web_search": ["news", "said", "reported", "announced", "source"],
            }
            
            keywords = tool_keywords.get(tool_name, [])
            used_in_response = any(kw in response.lower() for kw in keywords)
            
            analysis[tool_name] = {
                "called": True,
                "data_returned": has_data,
                "used_in_response": used_in_response,
                "accuracy_score": 100 if used_in_response and has_data else 50 if has_data else 0,
            }
        
        return analysis
    
    def _generate_recommendations(self, issues: List[Dict[str, Any]]) -> List[str]:
        """Generate specific recommendations"""
        recommendations = []
        
        critical_issues = [i for i in issues if i["severity"] == "critical"]
        high_issues = [i for i in issues if i["severity"] == "high"]
        
        if critical_issues:
            recommendations.append("🔴 CRITICAL: Tool data not being used. Check tool output is reaching LLM.")
            recommendations.append("   → Verify: Does tool return data? Is LLM reading it? Check logs for 'TOOL COMPLETED'")
        
        if high_issues:
            recommendations.append("🟠 HIGH: Response is generic despite tool data available.")
            recommendations.append("   → Try: Lower LLM temperature from 0.3 to 0.1 for more deterministic tool citing")
            recommendations.append("   → Or: Force tool data in system prompt with 'ALWAYS cite exact numbers from tools'")
        
        if not critical_issues and not high_issues:
            recommendations.append("✅ GOOD: Tool usage looks solid!")
            recommendations.append("   → Next: Add frontend badges to show users which tools were called")
        
        return recommendations


def judge_clarity_response(query: str, tool_outputs: Dict, response: str, tools_called: List[str] = None):
    """Helper function to quickly judge a response"""
    judge = JudgeLLM()
    result = judge.evaluate(
        user_query=query,
        tool_outputs=tool_outputs,
        llm_response=response,
        tools_called=tools_called or []
    )
    return result


if __name__ == "__main__":
    # Example usage
    judge = JudgeLLM()
    
    result = judge.evaluate(
        user_query="What's NIFTY at?",
        tool_outputs={
            "get_market_data": json.dumps({
                "current": 25424,
                "change": 64,
                "change_percent": 0.25,
                "source": "kite_live"
            })
        },
        llm_response="The Indian stock market is showing positive sentiment today with selective buying.",
        tools_called=["get_market_data"]
    )
    
    print("\n" + "="*70)
    print("JUDGE LLM EVALUATION")
    print("="*70)
    print(f"Score: {result['overall_score']}/100")
    print(f"Data Usage: {result['data_usage']}")
    print(f"\nIssues Found: {len(result['issues'])}")
    for issue in result['issues']:
        print(f"  [{issue['severity'].upper()}] {issue['type']}")
        print(f"    {issue['description']}")
        print(f"    Fix: {issue['fix']}")
    print(f"\nRecommendations:")
    for rec in result['recommendations']:
        print(f"  {rec}")
    print(f"\nDetailed Feedback:")
    print(f"  {result['detailed_feedback']}")
