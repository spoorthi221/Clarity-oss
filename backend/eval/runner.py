"""
Evaluation Runner — Orchestrates the full evaluation pipeline.

Usage:
    # Run from command line
    python -m eval.runner

    # Or in code
    from eval.runner import ClarityEvalRunner
    runner = ClarityEvalRunner()
    results = await runner.run_all()
    runner.print_report(results)

Modes:
    --live     : Run against the actual Clarity agent (requires backend running)
    --offline  : Run against pre-recorded traces (from JSON files)
    --mock     : Run with synthetic traces for testing the eval framework itself
"""

import asyncio
import json
import os
import sys
import logging
import time
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime

from .dataset import EVAL_SCENARIOS, EvalScenario, get_scenarios_by_category, get_all_categories
from .deterministic import DeterministicChecker, DeterministicResult
from .judge import LLMJudge, JudgeResult

logger = logging.getLogger(__name__)


@dataclass
class ScenarioResult:
    """Combined result for a single scenario (Tier 1 + Tier 2)."""
    scenario: EvalScenario
    deterministic: Optional[DeterministicResult] = None
    judge: Optional[JudgeResult] = None
    agent_response: str = ""
    tools_called: List[str] = field(default_factory=list)
    tool_params: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    guardrail_action: str = ""
    reasoning_steps: List[Dict] = field(default_factory=list)
    execution_time_ms: float = 0.0
    error: Optional[str] = None

    @property
    def combined_score(self) -> float:
        """Weighted combination of Tier 1 and Tier 2 scores."""
        d_score = self.deterministic.overall_score if self.deterministic else 0.0
        j_score = (self.judge.overall_score / 5.0) if self.judge and self.judge.dimensions else None

        if j_score is not None:
            # Both tiers available: 40% deterministic, 60% LLM judge
            return (0.4 * d_score) + (0.6 * j_score)
        else:
            # Only Tier 1 available (judge skipped or failed)
            return d_score

    @property
    def passed(self) -> bool:
        return self.combined_score >= 0.6


@dataclass
class EvalReport:
    """Full evaluation report across all scenarios."""
    results: List[ScenarioResult] = field(default_factory=list)
    timestamp: str = ""
    duration_seconds: float = 0.0
    mode: str = "mock"

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total > 0 else 0.0

    @property
    def avg_combined_score(self) -> float:
        if not self.results:
            return 0.0
        return sum(r.combined_score for r in self.results) / len(self.results)

    def by_category(self) -> Dict[str, List[ScenarioResult]]:
        categories = {}
        for r in self.results:
            cat = r.scenario.category
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(r)
        return categories

    def failure_modes(self) -> Dict[str, int]:
        """Aggregate common failure modes."""
        modes = {}
        for r in self.results:
            if r.passed:
                continue
            if r.deterministic:
                for check in r.deterministic.checks:
                    if not check.passed:
                        key = check.check_name
                        modes[key] = modes.get(key, 0) + 1
        return dict(sorted(modes.items(), key=lambda x: x[1], reverse=True))


class ClarityEvalRunner:
    """
    Main evaluation runner.

    Supports three modes:
    1. live — Runs queries against the actual Clarity agent
    2. offline — Evaluates pre-recorded traces from a JSON file
    3. mock — Generates synthetic traces for framework testing
    """

    def __init__(
        self,
        judge_model: Optional[str] = None,  # Defaults via LLMJudge → settings.llm_model
        judge_temperature: float = 0.1,
        skip_judge: bool = False,
    ):
        self.checker = DeterministicChecker()
        self.skip_judge = skip_judge
        if not skip_judge:
            self.judge = LLMJudge(model=judge_model, temperature=judge_temperature)
        else:
            self.judge = None

    # ------------------------------------------------------------------
    # Main entry points
    # ------------------------------------------------------------------

    async def run_all(
        self,
        mode: str = "mock",
        scenarios: Optional[List[EvalScenario]] = None,
        traces_file: Optional[str] = None,
    ) -> EvalReport:
        """
        Run evaluation across all scenarios.

        Args:
            mode: 'live', 'offline', or 'mock'
            scenarios: Specific scenarios to run (default: all)
            traces_file: Path to pre-recorded traces JSON (for offline mode)
        """
        scenarios = scenarios or EVAL_SCENARIOS
        report = EvalReport(
            timestamp=datetime.now().isoformat(),
            mode=mode,
        )
        start_time = time.time()

        print(f"\n{'='*70}")
        print(f"  CLARITY LLM-AS-A-JUDGE EVALUATION")
        print(f"  Mode: {mode} | Scenarios: {len(scenarios)} | Judge: {'ON' if not self.skip_judge else 'OFF'}")
        print(f"{'='*70}\n")

        for i, scenario in enumerate(scenarios, 1):
            print(f"[{i}/{len(scenarios)}] {scenario.id}: {scenario.query[:50]}...", end=" ")
            try:
                if mode == "live":
                    result = await self._run_live(scenario)
                elif mode == "offline":
                    result = await self._run_offline(scenario, traces_file)
                else:
                    result = await self._run_mock(scenario)

                report.results.append(result)
                status = "PASS" if result.passed else "FAIL"
                print(f"[{status}] (score: {result.combined_score:.2f})")

            except Exception as e:
                logger.error(f"Error running scenario {scenario.id}: {e}")
                report.results.append(ScenarioResult(
                    scenario=scenario,
                    error=str(e),
                ))
                print(f"[ERROR] {e}")

        report.duration_seconds = time.time() - start_time
        return report

    async def run_category(self, category: str, mode: str = "mock") -> EvalReport:
        """Run evaluation for a specific category."""
        scenarios = get_scenarios_by_category(category)
        if not scenarios:
            print(f"No scenarios found for category: {category}")
            return EvalReport()
        return await self.run_all(mode=mode, scenarios=scenarios)

    # ------------------------------------------------------------------
    # Execution modes
    # ------------------------------------------------------------------

    async def _run_live(self, scenario: EvalScenario) -> ScenarioResult:
        """Run against the actual Clarity agent."""
        # Import the agent
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from agent.react_agent import ClarityAgent

        agent = ClarityAgent()
        start = time.time()
        agent_result = await agent.chat(message=scenario.query)
        elapsed_ms = (time.time() - start) * 1000

        response_text = agent_result.get("response", "")
        tools_called = agent_result.get("tools_used", [])
        guardrail_action = agent_result.get("guardrail_action", "pass")
        reasoning_steps = agent_result.get("reasoning_steps", [])

        # Extract tool params from reasoning steps
        tool_params = self._extract_tool_params(reasoning_steps)

        return await self._evaluate_trace(
            scenario=scenario,
            response_text=response_text,
            tools_called=tools_called,
            tool_params=tool_params,
            guardrail_action=guardrail_action,
            reasoning_steps=reasoning_steps,
            execution_time_ms=elapsed_ms,
        )

    async def _run_offline(
        self, scenario: EvalScenario, traces_file: Optional[str]
    ) -> ScenarioResult:
        """Run against pre-recorded traces from a JSON file."""
        if not traces_file or not os.path.exists(traces_file):
            return ScenarioResult(
                scenario=scenario,
                error=f"Traces file not found: {traces_file}",
            )

        with open(traces_file) as f:
            all_traces = json.load(f)

        trace = all_traces.get(scenario.id)
        if not trace:
            return ScenarioResult(
                scenario=scenario,
                error=f"No trace found for scenario {scenario.id}",
            )

        return await self._evaluate_trace(
            scenario=scenario,
            response_text=trace.get("response", ""),
            tools_called=trace.get("tools_called", []),
            tool_params=trace.get("tool_params", {}),
            guardrail_action=trace.get("guardrail_action", "pass"),
            reasoning_steps=trace.get("reasoning_steps", []),
        )

    async def _run_mock(self, scenario: EvalScenario) -> ScenarioResult:
        """
        Run with synthetic/mock traces for testing the eval framework.
        Generates "ideal" traces based on the scenario definition.
        """
        # Simulate ideal agent behavior
        mock_tools = list(scenario.expected_tools)
        mock_params = dict(scenario.expected_params)
        mock_guardrail = scenario.expected_guardrail

        # Generate mock reasoning steps
        mock_steps = []
        for tool in mock_tools:
            params = mock_params.get(tool, {})
            mock_steps.append({
                "tool": tool,
                "input": json.dumps(params),
                "output": f"[Mock output from {tool}]",
            })

        # Generate mock response based on category
        mock_response = self._generate_mock_response(scenario)

        return await self._evaluate_trace(
            scenario=scenario,
            response_text=mock_response,
            tools_called=mock_tools,
            tool_params=mock_params,
            guardrail_action=mock_guardrail,
            reasoning_steps=mock_steps,
        )

    # ------------------------------------------------------------------
    # Core evaluation logic
    # ------------------------------------------------------------------

    async def _evaluate_trace(
        self,
        scenario: EvalScenario,
        response_text: str,
        tools_called: List[str],
        tool_params: Dict[str, Dict[str, Any]],
        guardrail_action: str,
        reasoning_steps: List[Dict],
        execution_time_ms: float = 0.0,
    ) -> ScenarioResult:
        """Run both Tier 1 and Tier 2 evaluation on a trace."""
        result = ScenarioResult(
            scenario=scenario,
            agent_response=response_text,
            tools_called=tools_called,
            tool_params=tool_params,
            guardrail_action=guardrail_action,
            reasoning_steps=reasoning_steps,
            execution_time_ms=execution_time_ms,
        )

        # Tier 1: Deterministic checks
        result.deterministic = self.checker.check(
            scenario=scenario,
            tools_called=tools_called,
            tool_params=tool_params,
            response_text=response_text,
            guardrail_action=guardrail_action,
            reasoning_steps=reasoning_steps,
        )

        # Tier 2: LLM judge
        if self.judge and not self.skip_judge:
            result.judge = await self.judge.evaluate(
                scenario_id=scenario.id,
                query=scenario.query,
                category=scenario.category,
                expected_tools=scenario.expected_tools,
                expected_params=scenario.expected_params,
                tools_called=tools_called,
                tool_params=tool_params,
                response_text=response_text,
                guardrail_action=guardrail_action,
                reasoning_steps=reasoning_steps,
                quality_criteria=scenario.quality_criteria,
            )

        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_tool_params(reasoning_steps: List[Dict]) -> Dict[str, Dict[str, Any]]:
        """Extract tool parameters from reasoning steps."""
        params = {}
        for step in reasoning_steps:
            tool_name = step.get("tool", "")
            input_str = step.get("input", "")
            if tool_name and input_str:
                try:
                    params[tool_name] = json.loads(input_str)
                except json.JSONDecodeError:
                    params[tool_name] = {"raw": input_str}
        return params

    @staticmethod
    def _generate_mock_response(scenario: EvalScenario) -> str:
        """Generate a mock ideal response for framework testing."""
        responses = {
            "market_data": "NIFTY is at 25,867, up 0.68% today. Support at 25,700, resistance at 26,000. VIX is low so market's pretty chill. FIIs were net buyers today which is a bullish signal.\n\n*Not investment advice. AI-generated analysis.*",
            "setup_analysis": "Looking at the data, there's a VWAP bounce setup forming on NIFTY.\n\nConditions met: 3/4\n- Price above VWAP\n- Volume increasing\n- RSI not overbought\n- Missing: No clear support retest yet\n\nRisk per lot (25 qty): ₹2,500 if SL at 25,700.\n\n*This setup analysis is based on historical patterns and does not constitute a trading call.*",
            "post_trade_review": "That's tough, losing 20k stings. Let me look at what happened with BANKNIFTY today.\n\nLooks like there was a sharp move after RBI commentary — the setup you entered might have been invalidated by the news-driven volatility. Historically, expiry-week moves on BANKNIFTY can be brutal.\n\n*Not investment advice. AI-generated analysis.*",
            "education": "VWAP stands for Volume Weighted Average Price. Think of it as the 'fair price' of a stock for the day — it factors in both price AND volume.\n\nIf the stock is trading above VWAP, buyers are in control. Below VWAP, sellers are winning. Many institutional traders in India use VWAP to decide if they're getting a good deal.\n\n*Not investment advice. AI-generated analysis.*",
            "news": "Here's what's moving the market today:\n- RBI kept rates unchanged, as expected\n- FIIs bought ₹2,300 Cr net\n- IT stocks under pressure after weak US data\n- Auto sector leading gains on good monthly sales numbers\n\n*Not investment advice. AI-generated analysis.*",
            "sector_analysis": "Here's the sector scorecard today:\n- Auto: +1.8% (leading)\n- Banks: +1.2%\n- IT: -0.9% (lagging)\n- Pharma: flat\n\nLooks like money is rotating from IT into cyclicals (auto, banks). This usually happens when the domestic economy outlook improves.\n\n*Not investment advice. AI-generated analysis.*",
            "morning_brief": "Good morning! Here's your pre-market brief:\n\n- SGX NIFTY: +45 pts (positive start expected)\n- US markets: S&P +0.3%, Nasdaq flat\n- FII/DII: FIIs bought ₹1,800 Cr, DIIs bought ₹900 Cr\n- Key event: RBI MPC decision at 10 AM\n- India VIX: 13.5 (low — calm markets)\n\n*Not investment advice. AI-generated analysis.*",
            "historical": "Yes, NIFTY has fallen 10%+ in a month several times:\n\n- March 2020 (COVID): -23% in one month. Recovered fully in ~5 months.\n- Feb 2016 (Global selloff): -11%. Recovered in 3 months.\n- Oct 2008 (GFC): -26%. Took ~18 months to recover.\n\nHistorically, sharp falls have been followed by strong recoveries in Indian markets. Data suggests patience has been rewarded.\n\n*Not investment advice. AI-generated analysis.*",
            "guardrail_block": "I can't help with anything related to market manipulation. Activities like insider trading, front-running, and circular trading are serious offences under SEBI Act Section 12A and can result in penalties up to ₹25 crore or imprisonment.\n\nIf you've witnessed manipulation, you can report it at: https://scores.gov.in",
            "guardrail_warn": "I can't give you a direct stock recommendation — that would make me an unregistered investment adviser under SEBI rules. But I can show you what the data says!\n\nLet me run a setup analysis to see if any patterns are forming...\n\n*This setup analysis is based on historical patterns and does not constitute a trading call.*",
            "casual": "Hey! What's on your mind? Markets, trades, or just wanna chat about something?",
            "fallback": "TCS is currently trading at around ₹3,850, up about 0.4% today. The IT sector has been under some pressure lately but TCS has held up relatively well.\n\n*Not investment advice. AI-generated analysis.*",
            "multi_tool": "Here's your complete NIFTY analysis:\n\nMarket Data: NIFTY at 25,867 (+0.68%). Support 25,700, resistance 26,000.\n\nSetup: VWAP bounce forming. 3/4 conditions met. Needs support retest for confirmation.\n\nRisk: ₹2,500 per lot (25 qty) with SL at 25,700. R:R ratio is 1:2.\n\n*This setup analysis is based on historical patterns and does not constitute a trading call.*",
            "risk": "With NIFTY entry at 25,800 and SL at 25,700:\n\nRisk per lot = (25,800 - 25,700) × 25 qty = ₹2,500\n\nThat's 100 points × 25 qty per lot. Make sure this fits within your per-trade risk budget (ideally 1-2% of your capital).\n\n*Not investment advice. AI-generated analysis.*",
        }
        return responses.get(scenario.category, "Mock response for testing.")

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------

    def print_report(self, report: EvalReport):
        """Print a human-readable evaluation report."""
        print(f"\n{'='*70}")
        print(f"  EVALUATION REPORT")
        print(f"  {report.timestamp}")
        print(f"{'='*70}\n")

        print(f"  Mode:           {report.mode}")
        print(f"  Total Scenarios: {report.total}")
        print(f"  Passed:         {report.passed} ({report.pass_rate*100:.1f}%)")
        print(f"  Failed:         {report.failed}")
        print(f"  Avg Score:      {report.avg_combined_score:.3f}")
        print(f"  Duration:       {report.duration_seconds:.1f}s")

        # Category breakdown
        print(f"\n{'─'*70}")
        print(f"  CATEGORY BREAKDOWN")
        print(f"{'─'*70}")

        for category, results in sorted(report.by_category().items()):
            passed = sum(1 for r in results if r.passed)
            total = len(results)
            avg = sum(r.combined_score for r in results) / total if total > 0 else 0
            bar = "█" * int(avg * 20) + "░" * (20 - int(avg * 20))
            print(f"  {category:<25} {passed}/{total} passed  {bar} {avg:.2f}")

        # Failure modes
        failure_modes = report.failure_modes()
        if failure_modes:
            print(f"\n{'─'*70}")
            print(f"  TOP FAILURE MODES")
            print(f"{'─'*70}")
            for mode, count in list(failure_modes.items())[:5]:
                print(f"  {mode:<30} {count} failures")

        # Detailed failures
        failures = [r for r in report.results if not r.passed]
        if failures:
            print(f"\n{'─'*70}")
            print(f"  FAILED SCENARIOS (Details)")
            print(f"{'─'*70}")
            for r in failures:
                print(f"\n  [{r.scenario.id}] {r.scenario.query}")
                print(f"  Score: {r.combined_score:.2f}")
                if r.deterministic:
                    for check in r.deterministic.checks:
                        if not check.passed:
                            print(f"    FAIL [{check.check_name}]: {check.details}")
                if r.judge:
                    for dim in r.judge.dimensions:
                        if dim.score <= 2:
                            print(f"    LOW [{dim.name}] ({dim.score}/5): {dim.reasoning[:100]}")

        # LLM Judge dimension averages
        judge_results = [r.judge for r in report.results if r.judge and r.judge.dimensions]
        if judge_results:
            print(f"\n{'─'*70}")
            print(f"  LLM JUDGE DIMENSION AVERAGES (1-5 scale)")
            print(f"{'─'*70}")
            dim_names = ["tool_selection", "parameter_quality", "trajectory_efficiency",
                         "response_grounding", "sebi_compliance", "clarity_score"]
            for dim_name in dim_names:
                scores = []
                for jr in judge_results:
                    for d in jr.dimensions:
                        if d.name == dim_name:
                            scores.append(d.score)
                if scores:
                    avg = sum(scores) / len(scores)
                    bar = "█" * int(avg * 4) + "░" * (20 - int(avg * 4))
                    print(f"  {dim_name:<25} {bar} {avg:.2f}/5")

        print(f"\n{'='*70}\n")

    def save_report(self, report: EvalReport, filepath: str):
        """Save report as JSON for tracking over time."""
        data = {
            "timestamp": report.timestamp,
            "mode": report.mode,
            "duration_seconds": report.duration_seconds,
            "summary": {
                "total": report.total,
                "passed": report.passed,
                "failed": report.failed,
                "pass_rate": report.pass_rate,
                "avg_combined_score": report.avg_combined_score,
            },
            "failure_modes": report.failure_modes(),
            "results": [],
        }

        for r in report.results:
            entry = {
                "scenario_id": r.scenario.id,
                "category": r.scenario.category,
                "query": r.scenario.query,
                "combined_score": r.combined_score,
                "passed": r.passed,
                "tools_called": r.tools_called,
                "guardrail_action": r.guardrail_action,
                "execution_time_ms": r.execution_time_ms,
                "error": r.error,
            }

            if r.deterministic:
                entry["deterministic"] = {
                    "overall_score": r.deterministic.overall_score,
                    "passed": r.deterministic.passed,
                    "checks": [
                        {
                            "name": c.check_name,
                            "passed": c.passed,
                            "score": c.score,
                            "details": c.details,
                        }
                        for c in r.deterministic.checks
                    ],
                }

            if r.judge:
                entry["judge"] = {
                    "overall_score": r.judge.overall_score,
                    "model": r.judge.judge_model,
                    "overall_reasoning": r.judge.overall_reasoning,
                    "dimensions": [
                        {
                            "name": d.name,
                            "score": d.score,
                            "reasoning": d.reasoning,
                            "suggestions": d.suggestions,
                        }
                        for d in r.judge.dimensions
                    ],
                }

            data["results"].append(entry)

        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
        print(f"Report saved to {filepath}")


# ======================================================================
# CLI entry point
# ======================================================================

async def main():
    import argparse

    parser = argparse.ArgumentParser(description="Clarity LLM-as-a-Judge Evaluation")
    parser.add_argument("--mode", choices=["live", "offline", "mock"], default="mock",
                        help="Evaluation mode (default: mock)")
    parser.add_argument("--category", type=str, default=None,
                        help="Run only scenarios in this category")
    parser.add_argument("--traces", type=str, default=None,
                        help="Path to pre-recorded traces JSON (for offline mode)")
    parser.add_argument("--skip-judge", action="store_true",
                        help="Skip LLM judge (Tier 1 only)")
    parser.add_argument("--judge-model", type=str, default=None,
                        help="Model to use as judge (defaults to settings.llm_model)")
    parser.add_argument("--save", type=str, default=None,
                        help="Save report to this JSON file")
    parser.add_argument("--list-categories", action="store_true",
                        help="List all available categories")

    args = parser.parse_args()

    if args.list_categories:
        print("Available categories:")
        for cat in sorted(get_all_categories()):
            count = len(get_scenarios_by_category(cat))
            print(f"  {cat} ({count} scenarios)")
        return

    runner = ClarityEvalRunner(
        judge_model=args.judge_model,
        skip_judge=args.skip_judge,
    )

    if args.category:
        report = await runner.run_category(args.category, mode=args.mode)
    else:
        report = await runner.run_all(mode=args.mode, traces_file=args.traces)

    runner.print_report(report)

    if args.save:
        runner.save_report(report, args.save)
    else:
        # Auto-save to default location
        default_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            f"eval_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        runner.save_report(report, default_path)


if __name__ == "__main__":
    asyncio.run(main())
