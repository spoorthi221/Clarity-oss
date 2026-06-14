#!/usr/bin/env python3
"""
Quick-start script for running Clarity evaluations.

Usage:
    # Test the framework itself (no API key needed for Tier 1)
    python eval/run_eval.py --tier1-only

    # Full evaluation with LLM judge (needs ANTHROPIC_API_KEY)
    python eval/run_eval.py

    # Run against live agent (needs backend running)
    python eval/run_eval.py --live

    # Run specific category
    python eval/run_eval.py --category education

    # Use 100 Indian market scenarios (LLM judge test cases)
    python eval/run_eval.py --indian
    python eval/run_eval.py --indian --list

    # Save results
    python eval/run_eval.py --save results.json
"""

import asyncio
import sys
import os

# Add parent dir to path so imports work
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load .env so ANTHROPIC_API_KEY is available for LLM judge
try:
    from dotenv import load_dotenv
    _backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    load_dotenv(os.path.join(_backend_dir, ".env"))
except ImportError:
    pass

from eval.runner import ClarityEvalRunner
from eval.dataset import EVAL_SCENARIOS, get_all_categories, get_scenarios_by_category
from eval.dataset_indian_100 import (
    INDIAN_EVAL_SCENARIOS,
    get_indian_scenarios_by_category,
    get_indian_categories,
)


async def run():
    import argparse

    parser = argparse.ArgumentParser(description="Run Clarity LLM-as-a-Judge Evaluation")
    parser.add_argument("--live", action="store_true",
                        help="Run against live Clarity agent (requires backend)")
    parser.add_argument("--tier1-only", action="store_true",
                        help="Run only deterministic checks (no API key needed)")
    parser.add_argument("--category", type=str, default=None,
                        help="Run only specific category")
    parser.add_argument("--save", type=str, default=None,
                        help="Save report to JSON file")
    parser.add_argument("--scenario", type=str, default=None,
                        help="Run a single scenario by ID")
    parser.add_argument("--list", action="store_true",
                        help="List all scenarios")
    parser.add_argument("--indian", action="store_true",
                        help="Use 100 Indian market scenarios (default: original set)")

    args = parser.parse_args()

    # Choose scenario set
    if args.indian:
        scenario_set = INDIAN_EVAL_SCENARIOS
        get_categories = get_indian_categories
        get_by_category = get_indian_scenarios_by_category
        set_name = "Indian (100)"
    else:
        scenario_set = EVAL_SCENARIOS
        get_categories = get_all_categories
        get_by_category = get_scenarios_by_category
        set_name = "Default"

    if args.list:
        print(f"\nAll evaluation scenarios ({set_name}):\n")
        for s in scenario_set:
            print(f"  [{s.id}] ({s.category}) {s.query}")
        print(f"\nTotal: {len(scenario_set)} scenarios across {len(get_categories())} categories")
        print(f"\nCategories: {', '.join(sorted(get_categories()))}")
        return

    mode = "live" if args.live else "mock"

    runner = ClarityEvalRunner(skip_judge=args.tier1_only)

    # Filter scenarios
    scenarios = scenario_set
    if args.category:
        scenarios = get_by_category(args.category)
        if not scenarios:
            print(f"No scenarios for category '{args.category}'")
            print(f"Available: {', '.join(sorted(get_categories()))}")
            return
    elif args.scenario:
        scenarios = [s for s in scenario_set if s.id == args.scenario]
        if not scenarios:
            print(f"Scenario '{args.scenario}' not found")
            return

    report = await runner.run_all(mode=mode, scenarios=scenarios)
    runner.print_report(report)

    if args.save:
        runner.save_report(report, args.save)


if __name__ == "__main__":
    asyncio.run(run())
