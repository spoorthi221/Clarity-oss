"""Tests for the Approach D router."""
import pytest
from agent.router import route


# --- Vault tests ---
def test_form_16_routes_to_vault():
    assert route("upload my form 16", has_vault_session=True) == "vault"

def test_itr_routes_to_vault():
    assert route("am I ready to file ITR?", has_vault_session=True) == "vault"

def test_net_worth_routes_to_vault():
    assert route("what's my net worth?", has_vault_session=True) == "vault"

def test_vault_without_session_falls_to_market():
    # Without vault session, vault signals route to market
    assert route("form 16 upload", has_vault_session=False) == "market"

def test_80c_routes_to_vault():
    assert route("how much 80c have I used?", has_vault_session=True) == "vault"


# --- Market tests ---
def test_nifty_routes_to_market():
    assert route("what's nifty at?", has_vault_session=False) == "market"

def test_stock_price_routes_to_market():
    assert route("HDFC Bank share price", has_vault_session=False) == "market"

def test_market_closed_routes_to_market():
    assert route("why was market closed today?", has_vault_session=False) == "market"

def test_hindi_routes_to_market():
    assert route("kya market green hai aaj?", has_vault_session=False) == "market"

def test_hinglish_routes_to_market():
    assert route("nifty upar jayega kya?", has_vault_session=False) == "market"

def test_cross_domain_defaults_to_market():
    # Ambiguous cross-domain → market (market agent can answer most things)
    assert route("compare my salary growth with nifty", has_vault_session=True) == "market"


# --- Edge cases ---
def test_empty_string_routes_to_market():
    assert route("", has_vault_session=False) == "market"

def test_whitespace_routes_to_market():
    assert route("   ", has_vault_session=False) == "market"

def test_casual_without_greeting_token_routes_to_market():
    assert route("ssup bro", has_vault_session=False) == "market"


# --- Regression: substring collision guard ---
def test_expense_does_not_trigger_market_override():
    # "expense" contains "nse" as substring — must NOT route to market
    assert route("categorize my expenses", has_vault_session=True) == "vault"

def test_my_expenses_routes_to_vault():
    assert route("where is my money going with my expenses?", has_vault_session=True) == "vault"

# --- PAN specificity ---
def test_my_pan_card_routes_to_vault():
    assert route("I need to find my pan card", has_vault_session=True) == "vault"

def test_cooking_pan_does_not_route_to_vault():
    # "my pan" as cooking context should NOT route to vault
    assert route("I need my pan for cooking", has_vault_session=True) == "market"

# --- Regression: insurance word-boundary safety ---
def test_insurance_expiry_routes_to_vault():
    assert route("my insurance expiry is next month", has_vault_session=True) == "vault"

def test_insurance_expired_routes_to_vault():
    assert route("my insurance expired last week", has_vault_session=True) == "vault"


# --- Feature flag integration tests ---
import os

def test_feature_flag_default_is_v1():
    """v1 is the default - we don't break anything."""
    from config import AGENT_ARCHITECTURE
    assert AGENT_ARCHITECTURE == "v1"

def test_route_function_imports_cleanly():
    """Router must be importable without side effects."""
    from agent.router import route
    assert callable(route)
