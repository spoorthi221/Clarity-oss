"""
Clarity LLM-as-a-Judge Evaluation Framework
=============================================

3-Tier evaluation system for assessing tool-calling quality:

Tier 1: Deterministic checks (fast, rule-based)
Tier 2: LLM-as-a-Judge (Claude evaluates traces)
Tier 3: Aggregate reporting and failure analysis

Usage:
    from eval.runner import ClarityEvalRunner

    runner = ClarityEvalRunner()
    results = await runner.run_all()
    runner.print_report(results)
"""

from .runner import ClarityEvalRunner
from .judge import LLMJudge
from .deterministic import DeterministicChecker
from .dataset import EVAL_SCENARIOS
from .dataset_indian_100 import INDIAN_EVAL_SCENARIOS