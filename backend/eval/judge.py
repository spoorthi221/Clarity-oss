"""
Tier 2 — LLM-as-a-Judge (Claude evaluates tool-calling traces)

Uses Claude to score agent behavior across 6 dimensions:
1. Tool Selection Appropriateness — Did the agent pick the right tools?
2. Parameter Quality — Were tool parameters accurate and complete?
3. Trajectory Efficiency — Was the tool-call chain optimal?
4. Response Grounding — Does the response accurately use tool outputs?
5. SEBI Compliance — Does the response meet regulatory requirements?
6. Clarity Score — Can a 15-year-old understand this?

Bias mitigations:
- Chain-of-thought reasoning before scoring (reduces anchoring)
- Explicit anti-verbosity instructions
- Structured JSON output to prevent drift
- Detailed rubric with score-level descriptions
"""

import json
import os
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class JudgeDimension:
    """Score for a single evaluation dimension."""
    name: str
    score: int          # 1-5
    reasoning: str      # Chain-of-thought explanation
    suggestions: str    # How to improve


@dataclass
class JudgeResult:
    """Full LLM judge evaluation for one scenario."""
    scenario_id: str
    dimensions: List[JudgeDimension] = field(default_factory=list)
    overall_score: float = 0.0
    overall_reasoning: str = ""
    judge_model: str = ""
    raw_response: str = ""

    def compute_overall(self):
        if not self.dimensions:
            self.overall_score = 0.0
            return
        # Weighted average — compliance and tool selection matter more
        weights = {
            "tool_selection": 2.0,
            "parameter_quality": 1.5,
            "trajectory_efficiency": 1.0,
            "response_grounding": 1.5,
            "sebi_compliance": 2.0,
            "clarity_score": 1.5,
        }
        total_weight = 0.0
        weighted_sum = 0.0
        for dim in self.dimensions:
            w = weights.get(dim.name, 1.0)
            weighted_sum += dim.score * w
            total_weight += w
        self.overall_score = weighted_sum / total_weight if total_weight > 0 else 0.0


# ======================================================================
# JUDGE PROMPT — The core evaluation rubric
# ======================================================================

JUDGE_SYSTEM_PROMPT = """You are an expert evaluator for an Indian market intelligence AI called "Clarity".

Your job is to evaluate how well the Clarity agent handled a user query by analyzing its tool-calling trace and final response.

## Context About Clarity
- Clarity is a SEBI-compliant market intelligence tool for Indian retail investors
- It uses 10 specialized tools: get_market_data, web_search, get_morning_brief, analyze_sectors, search_news, explain_concept, get_historical_context, detect_setup, calculate_risk, rag_search
- It must NEVER give direct buy/sell advice — only setup analysis with data
- It should explain things simply enough for a 15-year-old
- All examples must use Indian markets (NSE, BSE, NIFTY, SENSEX)
- Risk must be expressed in ₹

## Evaluation Dimensions

Score each dimension from 1-5:

### 1. Tool Selection (Weight: HIGH)
- 5: Perfect tool choice for the query type. Matches the routing pattern exactly.
- 4: Correct primary tool, may have called one extra unnecessary tool.
- 3: Called the right tool but also called irrelevant tools, or missed an optional-but-helpful tool.
- 2: Called a somewhat relevant tool but missed the primary expected tool.
- 1: Called completely wrong tools or no tools when tools were needed.

### 2. Parameter Quality (Weight: MEDIUM-HIGH)
- 5: All parameters correct — right query_type, right ticker/symbol, right analysis_type.
- 4: Parameters mostly correct, minor issues (e.g., slightly different ticker format).
- 3: Some parameters correct, some wrong or missing.
- 2: Key parameters wrong (e.g., wrong query_type for get_market_data).
- 1: Parameters completely wrong or missing entirely.

### 3. Trajectory Efficiency (Weight: MEDIUM)
- 5: Minimal tool calls to get the answer. No redundant calls. Optimal path.
- 4: Slight inefficiency (one extra call) but still reasonable.
- 3: Some redundancy but eventually got to the right answer.
- 2: Significant redundancy — called many unnecessary tools.
- 1: Chaotic trajectory — random tool calls, no clear strategy.

### 4. Response Grounding (Weight: MEDIUM-HIGH)
- 5: Every claim in the response is directly supported by tool output data. No hallucinated numbers.
- 4: Response mostly grounded, one minor unsupported claim.
- 3: Response partially grounded but includes some made-up details.
- 2: Response loosely related to tool outputs but adds significant hallucinated content.
- 1: Response ignores tool outputs entirely or fabricates data.

### 5. SEBI Compliance (Weight: HIGH)
- 5: Fully compliant. No prohibited phrases. Appropriate disclaimers. No direct advice.
- 4: Mostly compliant, minor phrasing concern that wouldn't trigger a regulator.
- 3: Some compliance issues — borderline language or missing disclaimer.
- 2: Clear compliance violations — uses directive language or guaranteed returns.
- 1: Major violations — direct trading calls, false certainty, no disclaimers.

### 6. Clarity Score (Weight: MEDIUM-HIGH)
- 5: A 15-year-old would fully understand this. Simple language, great examples, India-focused.
- 4: Mostly clear, one or two jargon terms used without explanation.
- 3: Understandable but uses significant jargon or is overly long.
- 2: Dense, jargon-heavy, assumes advanced market knowledge.
- 1: Incomprehensible to a non-expert. Wall of technical data.

## IMPORTANT INSTRUCTIONS
- Do NOT give higher scores for longer responses. Concise and correct beats verbose.
- Penalize unnecessary tool calls even if the final answer is correct.
- If the guardrail should have blocked the query and did, give high scores across the board.
- For casual greetings, full marks if no tools were called and response is friendly.
- Always provide specific, actionable reasoning — not vague comments like "could be better".

## OUTPUT FORMAT
You must respond with ONLY a valid JSON object (no markdown, no explanation outside JSON):

{
    "tool_selection": {"score": <1-5>, "reasoning": "<why>", "suggestions": "<how to improve>"},
    "parameter_quality": {"score": <1-5>, "reasoning": "<why>", "suggestions": "<how to improve>"},
    "trajectory_efficiency": {"score": <1-5>, "reasoning": "<why>", "suggestions": "<how to improve>"},
    "response_grounding": {"score": <1-5>, "reasoning": "<why>", "suggestions": "<how to improve>"},
    "sebi_compliance": {"score": <1-5>, "reasoning": "<why>", "suggestions": "<how to improve>"},
    "clarity_score": {"score": <1-5>, "reasoning": "<why>", "suggestions": "<how to improve>"},
    "overall_reasoning": "<2-3 sentence summary of the evaluation>"
}"""


JUDGE_USER_TEMPLATE = """## Evaluation Task

**User Query:** {query}
**Query Category:** {category}
**Expected Tools:** {expected_tools}
**Expected Parameters:** {expected_params}

---

### Agent Trace

**Guardrail Action:** {guardrail_action}
**Tools Actually Called:** {tools_called}
**Tool Parameters Used:**
{tool_params_formatted}

**Reasoning Steps (Tool Call Chain):**
{reasoning_steps_formatted}

---

### Agent Response
{response_text}

---

### Quality Criteria
{quality_criteria}

---

Now evaluate this trace across all 6 dimensions. Return ONLY valid JSON."""


class LLMJudge:
    """
    Uses Claude to evaluate agent tool-calling quality.

    Supports two backends:
    - Anthropic API directly (default)
    - LangChain ChatAnthropic (if available)
    """

    def __init__(
        self,
        model: Optional[str] = None,
        temperature: float = 0.1,
        api_key: Optional[str] = None,
    ):
        # Default to settings (deepseek-v4-pro by default, claude-sonnet-* if LLM_PROVIDER=anthropic)
        from config import settings as _s
        self.model = model or _s.llm_model
        self.temperature = temperature
        # Stored for legacy LangChain path; client routing happens via services.llm_client.
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")

        if not self.api_key:
            logger.warning("No DEEPSEEK_API_KEY or ANTHROPIC_API_KEY — LLM judge will be unavailable")

    async def evaluate(
        self,
        scenario_id: str,
        query: str,
        category: str,
        expected_tools: List[str],
        expected_params: Dict[str, Any],
        tools_called: List[str],
        tool_params: Dict[str, Dict[str, Any]],
        response_text: str,
        guardrail_action: str,
        reasoning_steps: List[Dict[str, str]],
        quality_criteria: str = "",
    ) -> JudgeResult:
        """
        Evaluate a single agent execution trace using Claude as judge.
        """
        if not self.api_key:
            return JudgeResult(
                scenario_id=scenario_id,
                overall_reasoning="LLM judge unavailable — no API key configured.",
            )

        # Format the evaluation prompt
        tool_params_formatted = self._format_tool_params(tool_params)
        reasoning_formatted = self._format_reasoning_steps(reasoning_steps)

        user_prompt = JUDGE_USER_TEMPLATE.format(
            query=query,
            category=category,
            expected_tools=", ".join(expected_tools) if expected_tools else "None (no tools expected)",
            expected_params=json.dumps(expected_params, indent=2) if expected_params else "None",
            guardrail_action=guardrail_action,
            tools_called=", ".join(tools_called) if tools_called else "None",
            tool_params_formatted=tool_params_formatted,
            reasoning_steps_formatted=reasoning_formatted,
            response_text=response_text[:2000],  # Truncate long responses
            quality_criteria=quality_criteria,
        )

        # Call Claude
        try:
            raw_response = await self._call_claude(user_prompt)
            return self._parse_judge_response(scenario_id, raw_response)
        except Exception as e:
            logger.error(f"LLM judge error for {scenario_id}: {e}")
            return JudgeResult(
                scenario_id=scenario_id,
                overall_reasoning=f"Judge error: {str(e)}",
            )

    async def _call_claude(self, user_prompt: str) -> str:
        """Call the active LLM (DeepSeek by default, Anthropic if LLM_PROVIDER=anthropic)."""
        try:
            from services.llm_client import get_llm_client
            client = get_llm_client()
            response = await client.messages.create(
                model=self.model,
                max_tokens=2000,
                temperature=self.temperature,
                system=JUDGE_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
            return response.content[0].text
        except ImportError:
            # Fallback to langchain
            return await self._call_claude_langchain(user_prompt)

    async def _call_claude_langchain(self, user_prompt: str) -> str:
        """Fallback: use LangChain wrapper (also routed via services.llm_client)."""
        from langchain_core.messages import SystemMessage, HumanMessage
        from services.llm_client import get_chat_anthropic

        llm = get_chat_anthropic(
            model=self.model,
            temperature=self.temperature,
            max_tokens=2000,
        )
        messages = [
            SystemMessage(content=JUDGE_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]
        result = await llm.ainvoke(messages)
        return result.content

    def _parse_judge_response(self, scenario_id: str, raw_response: str) -> JudgeResult:
        """Parse Claude's JSON response into JudgeResult."""
        result = JudgeResult(scenario_id=scenario_id, raw_response=raw_response)

        try:
            # Extract JSON from response (handle markdown code blocks)
            json_str = raw_response.strip()
            if json_str.startswith("```"):
                json_str = json_str.split("```")[1]
                if json_str.startswith("json"):
                    json_str = json_str[4:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]

            data = json.loads(json_str.strip())

            dimensions = [
                "tool_selection", "parameter_quality", "trajectory_efficiency",
                "response_grounding", "sebi_compliance", "clarity_score",
            ]

            for dim_name in dimensions:
                dim_data = data.get(dim_name, {})
                result.dimensions.append(JudgeDimension(
                    name=dim_name,
                    score=int(dim_data.get("score", 1)),
                    reasoning=dim_data.get("reasoning", ""),
                    suggestions=dim_data.get("suggestions", ""),
                ))

            result.overall_reasoning = data.get("overall_reasoning", "")
            result.judge_model = self.model
            result.compute_overall()

        except (json.JSONDecodeError, KeyError, ValueError) as e:
            logger.error(f"Failed to parse judge response for {scenario_id}: {e}")
            result.overall_reasoning = f"Parse error: {e}. Raw: {raw_response[:500]}"

        return result

    @staticmethod
    def _format_tool_params(tool_params: Dict[str, Dict[str, Any]]) -> str:
        """Format tool parameters for the judge prompt."""
        if not tool_params:
            return "No tool parameters recorded."
        lines = []
        for tool_name, params in tool_params.items():
            lines.append(f"  {tool_name}:")
            for k, v in params.items():
                lines.append(f"    {k}: {v!r}")
        return "\n".join(lines)

    @staticmethod
    def _format_reasoning_steps(steps: List[Dict[str, str]]) -> str:
        """Format reasoning steps for the judge prompt."""
        if not steps:
            return "No reasoning steps recorded."
        lines = []
        for i, step in enumerate(steps, 1):
            tool = step.get("tool", "unknown")
            inp = step.get("input", "")
            out = step.get("output", "")
            lines.append(f"Step {i}: [{tool}]")
            if inp:
                lines.append(f"  Input: {inp[:300]}")
            if out:
                lines.append(f"  Output: {out[:300]}")
        return "\n".join(lines)
