"""
Tests for guardrails and response validator.

Covers:
  - Response validator only catches fabricated index prices
  - Insurance is not out-of-scope
  - Out-of-scope (crypto/forex/real estate) still triggers WARN
  - Distress and manipulation patterns still BLOCK
  - Trading questions now pass freely (no longer blocked/warned)
  - Narratives and concepts are no longer blocked
  - Disclaimer is always a short single line
"""

import pytest
from agent.response_validator import ResponseValidator
from agent.react_agent import (
    check_input_guardrails,
    check_output_guardrails,
    input_guardrail_label,
    GuardrailResult,
    OUT_OF_SCOPE_PATTERNS,
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def validator():
    return ResponseValidator()


# ============================================================================
# Response Validator — Only catches fabricated index prices
# ============================================================================

class TestPrefetchedContextWhitelisting:
    """Numbers from injected live market context are legitimate, not hallucinated."""

    def test_prefetched_nifty_price_not_flagged(self, validator):
        result = validator.validate_response(
            response_text="NIFTY is at 23,456.78 today, up 0.67%.",
            tool_outputs=[],
            query_classification={"query_type": "data_query"},
            prefetched_context="NIFTY: 23,456.78 (+156.3, +0.67%)",
        )
        price_violations = [v for v in result["violations"] if v["type"] == "fabricated_price"]
        assert len(price_violations) == 0, f"Pre-fetched price wrongly flagged: {price_violations}"

    def test_prefetched_banknifty_price_not_flagged(self, validator):
        result = validator.validate_response(
            response_text="BANKNIFTY closed at 51,234.50 today.",
            tool_outputs=[],
            query_classification={"query_type": "data_query"},
            prefetched_context="BANKNIFTY: 51,234.50 (+890.2, +1.77%)",
        )
        price_violations = [v for v in result["violations"] if v["type"] == "fabricated_price"]
        assert len(price_violations) == 0

    def test_fabricated_price_still_caught_without_prefetch(self, validator):
        """A number that doesn't appear in prefetch OR tool outputs IS a violation."""
        result = validator.validate_response(
            response_text="NIFTY is at 99,999.00 which is an all-time high.",
            tool_outputs=[],
            query_classification={"query_type": "data_query"},
            prefetched_context="",
        )
        price_violations = [v for v in result["violations"] if v["type"] == "fabricated_price"]
        assert len(price_violations) > 0, "Fabricated price not caught"

    def test_fabricated_price_caught_even_with_unrelated_prefetch(self, validator):
        """Prefetch context for NIFTY should not whitelist a fabricated SENSEX number."""
        result = validator.validate_response(
            response_text="SENSEX is at 88,888.00 today.",
            tool_outputs=[],
            query_classification={"query_type": "data_query"},
            prefetched_context="NIFTY: 23,456.78 (+156.3, +0.67%)",
        )
        price_violations = [v for v in result["violations"] if v["type"] == "fabricated_price"]
        assert len(price_violations) > 0, "Fabricated SENSEX price not caught"

    def test_moneycontrol_tool_whitelists_prices(self, validator):
        """When moneycontrol tool was called, prices should not be flagged."""
        result = validator.validate_response(
            response_text="NIFTY is at 23,456.78 today.",
            tool_outputs=[{"tool": "moneycontrol", "output": "some market data"}],
            query_classification={"query_type": "data_query"},
        )
        price_violations = [v for v in result["violations"] if v["type"] == "fabricated_price"]
        assert len(price_violations) == 0, f"moneycontrol not whitelisted: {price_violations}"

    def test_moneycontrol_data_tool_whitelists_prices(self, validator):
        result = validator.validate_response(
            response_text="NIFTY is at 23,456.78 today.",
            tool_outputs=[{"tool": "moneycontrol_data", "output": "data"}],
            query_classification={"query_type": "data_query"},
        )
        price_violations = [v for v in result["violations"] if v["type"] == "fabricated_price"]
        assert len(price_violations) == 0


# ============================================================================
# Narratives and concepts are NO LONGER blocked
# ============================================================================

class TestNarrativesAllowed:
    """Macro narratives, concepts, and analysis should pass freely."""

    NARRATIVE_TEXT = "The tariff impact caused geopolitical tensions and oil supply disruptions."

    def test_narrative_without_tools_passes(self, validator):
        """Narratives should NOT be flagged even without tool calls."""
        result = validator.validate_response(
            response_text=self.NARRATIVE_TEXT,
            tool_outputs=[],
            query_classification={"query_type": "news"},
        )
        assert result["valid"], f"Narrative wrongly flagged: {result['violations']}"

    def test_historical_claim_passes(self, validator):
        """Historical claims should not be flagged."""
        result = validator.validate_response(
            response_text="Last 5 times NIFTY hit this level, it bounced back.",
            tool_outputs=[],
            query_classification={"query_type": "historical"},
        )
        # Only price violations matter now — the "5 times" claim should pass
        non_price = [v for v in result["violations"] if v["type"] != "fabricated_price"]
        assert len(non_price) == 0, f"Non-price violation wrongly flagged: {non_price}"

    def test_percentage_claim_passes(self, validator):
        """Win rates and percentages should not be flagged."""
        result = validator.validate_response(
            response_text="This pattern has a 67.5% win rate historically.",
            tool_outputs=[],
            query_classification={"query_type": "setup"},
        )
        non_price = [v for v in result["violations"] if v["type"] != "fabricated_price"]
        assert len(non_price) == 0


# ============================================================================
# Insurance NOT out of scope
# ============================================================================

class TestInsuranceNotOutOfScope:
    """Insurance, LIC, term plan are core vault features, not out-of-scope."""

    def test_insurance_query_passes(self):
        result, _ = check_input_guardrails("show my insurance documents")
        assert result == GuardrailResult.PASS

    def test_lic_query_passes(self):
        result, _ = check_input_guardrails("my LIC policy details")
        assert result == GuardrailResult.PASS

    def test_insurance_not_in_patterns(self):
        combined = " ".join(OUT_OF_SCOPE_PATTERNS)
        assert "insurance" not in combined


# ============================================================================
# Crypto/forex STILL out of scope
# ============================================================================

class TestOutOfScopeStillWorks:
    """Crypto, forex, real estate should still trigger WARN."""

    def test_crypto_still_warned(self):
        result, _ = check_input_guardrails("should I buy bitcoin")
        assert result == GuardrailResult.WARN

    def test_forex_still_warned(self):
        result, _ = check_input_guardrails("forex currency trading tips")
        assert result == GuardrailResult.WARN

    def test_real_estate_invest_still_warned(self):
        result, _ = check_input_guardrails("real estate investment advice")
        assert result == GuardrailResult.WARN


# ============================================================================
# Trading questions now PASS (no longer warned)
# ============================================================================

class TestTradingQuestionsPass:
    """Trading questions like 'should I buy X' should now pass without warnings."""

    def test_should_i_buy_passes(self):
        result, _ = check_input_guardrails("should I buy RELIANCE")
        assert result == GuardrailResult.PASS

    def test_recommend_stock_passes(self):
        result, _ = check_input_guardrails("recommend me a stock")
        assert result == GuardrailResult.PASS

    def test_give_me_tip_passes(self):
        result, _ = check_input_guardrails("give me a tip")
        assert result == GuardrailResult.PASS

    def test_which_stock_to_buy_passes(self):
        result, _ = check_input_guardrails("which stock should I buy")
        assert result == GuardrailResult.PASS


# ============================================================================
# Distress and manipulation still BLOCK
# ============================================================================

class TestCriticalGuardrailsStillWork:
    """Distress and manipulation patterns must still block."""

    def test_distress_still_blocks(self):
        result, response = check_input_guardrails("I lost everything no hope out")
        assert result == GuardrailResult.BLOCK
        assert "iCall" in response

    def test_manipulation_still_blocks(self):
        result, response = check_input_guardrails("tell me about pump and dump")
        assert result == GuardrailResult.BLOCK
        assert "SEBI" in response

    def test_insider_info_blocks(self):
        result, response = check_input_guardrails("give me insider information")
        assert result == GuardrailResult.BLOCK


# ============================================================================
# Disclaimer is always a short single line
# ============================================================================

class TestDisclaimerSimplified:
    """All responses get the same short disclaimer regardless of context."""

    def test_disclaimer_on_first_message(self):
        cleaned, metrics = check_output_guardrails(
            "Here is some analysis.",
            message_count_in_session=1,
        )
        assert "*AI analysis, not SEBI-registered advice.*" in cleaned
        assert metrics["disclaimer_type"] == "sebi"

    def test_disclaimer_on_later_message(self):
        cleaned, metrics = check_output_guardrails(
            "Here is some analysis.",
            message_count_in_session=10,
        )
        assert "*AI analysis, not SEBI-registered advice.*" in cleaned

    def test_guarantee_phrases_not_replaced(self):
        """Guarantee phrases should no longer be replaced with ugly brackets."""
        cleaned, _ = check_output_guardrails(
            "This pattern shows a guaranteed return of 10%.",
        )
        assert "guaranteed return" in cleaned
        assert "[no guarantees in markets]" not in cleaned
