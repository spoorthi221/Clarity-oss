"""
Share Card Types Registry
=========================
Each card type maps a vault_intelligence query_type to:
- public_fields: what's visible without PIN
- og templates: Open Graph meta tags for WhatsApp/Twitter previews
- template: Jinja2 HTML partial for the card layout

Adding a new card type = add one CardTypeConfig here + one HTML template in templates/cards/.
"""

from models.vault import CardTypeConfig, ShareCardType

CARD_TYPES: dict[ShareCardType, CardTypeConfig] = {
    ShareCardType.TAX_READINESS: CardTypeConfig(
        title="Tax Readiness",
        query_type="tax_readiness",
        service_key="vault_insights",
        service_method="get_tax_readiness",
        public_fields=["score", "docs_uploaded", "docs_expected"],
        og_title_template="Tax Readiness: {score}% | Clarity",
        og_description_template="I've uploaded {docs_uploaded}/{docs_expected} documents for ITR. Check your readiness.",
        template="cards/tax_readiness.html",
    ),
    ShareCardType.NET_WORTH: CardTypeConfig(
        title="Net Worth",
        query_type="net_worth",
        service_key="vault_insights",
        service_method="get_net_worth",
        public_fields=["yoy_growth_percent", "asset_liability_ratio"],
        og_title_template="Net Worth: +{yoy_growth_percent}% this year | Clarity",
        og_description_template="Tracking my financial growth with Clarity.",
        template="cards/net_worth.html",
    ),
    ShareCardType.FINANCIAL_HEALTH: CardTypeConfig(
        title="Financial Health",
        query_type="full_insights",
        service_key="vault_insights",
        service_method="get_full_insights",
        public_fields=["composite_score", "sub_scores"],
        og_title_template="Financial Health: {composite_score}/100 | Clarity",
        og_description_template="How healthy are your finances? Check with Clarity.",
        template="cards/financial_health.html",
    ),
}


def get_card_type(card_type: str) -> CardTypeConfig:
    """Return card type config or raise ValueError."""
    try:
        key = ShareCardType(card_type)
    except ValueError:
        valid = ", ".join(sorted(e.value for e in ShareCardType))
        raise ValueError(f"Unknown card_type '{card_type}'. Must be one of: {valid}")
    return CARD_TYPES[key]
