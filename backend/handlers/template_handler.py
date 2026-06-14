"""
Template Handler
Pre-computed responses for common educational questions
No LLM needed - instant, zero-cost responses
"""

import logging
from typing import Optional, Dict
from core.types import QueryRoute, Response

logger = logging.getLogger(__name__)


class TemplateHandler:
    """
    Handles simple educational queries with pre-defined templates

    Benefits:
    - Instant response (<50ms vs 5s)
    - Zero API cost
    - Consistent, high-quality answers
    - Covers ~20% of common queries
    """

    def __init__(self):
        self.templates = self._load_templates()
        logger.info(f"✅ Template handler loaded with {len(self.templates)} templates")

    def _load_templates(self) -> Dict[str, str]:
        """Load all pre-defined templates"""
        return {
            # Market Indices
            "what is nifty": """# Nifty 50

The **Nifty 50** is India's benchmark stock market index representing the top 50 companies listed on the National Stock Exchange (NSE).

## Key Facts:
- **Full Name**: S&P CNX Nifty
- **Base Value**: 1,000 (Base Year: 1995)
- **Components**: 50 large-cap stocks across 13 sectors
- **Calculation**: Free-float market capitalization weighted

## Importance:
- Primary indicator of Indian equity market performance
- Used as a benchmark by fund managers
- Basis for index funds and ETFs
- Futures and options actively traded

## Composition:
The index covers ~65% of NSE's total market cap and includes companies like:
- Reliance Industries
- HDFC Bank
- Infosys
- TCS
- ICICI Bank

**Note:** This is educational content. Not investment advice.""",

            "what is sensex": """# Sensex (BSE Sensitive Index)

The **Sensex** is India's oldest stock market index, representing the top 30 companies listed on the Bombay Stock Exchange (BSE).

## Key Facts:
- **Full Name**: S&P BSE Sensex
- **Base Value**: 100 (Base Year: 1978-79)
- **Components**: 30 large-cap stocks
- **Calculation**: Free-float market capitalization weighted

## Historical Significance:
- Launched in 1986 (data backdated to 1979)
- First equity index in India
- Tracks performance since India's economic liberalization (1991)

## Difference from Nifty:
- **Sensex**: 30 stocks (BSE)
- **Nifty**: 50 stocks (NSE)
- Both track large-cap performance but Nifty is more diversified

**Note:** This is educational content. Not investment advice.""",

            "what is bank nifty": """# Bank Nifty

The **Bank Nifty** (Nifty Bank Index) tracks the performance of the most liquid and large banking stocks listed on NSE.

## Key Facts:
- **Components**: 12 banking stocks
- **Base Value**: 1,000 (Base Year: 2000)
- **Sector**: Banking & Financial Services
- **Calculation**: Free-float market cap weighted

## Components Include:
- HDFC Bank
- ICICI Bank
- State Bank of India (SBI)
- Kotak Mahindra Bank
- Axis Bank
- IndusInd Bank

## Why It Matters:
- Banking sector = ~40% of Nifty 50's weight
- Economic health indicator (credit growth, NPA levels)
- Highly liquid derivatives market
- Sensitive to RBI policy changes

## Volatility:
Bank Nifty is typically more volatile than Nifty 50 due to sector concentration.

**Note:** This is educational content. Not investment advice.""",

            "what is pe ratio": """# P/E Ratio (Price-to-Earnings Ratio)

The **P/E Ratio** measures how much investors are willing to pay for ₹1 of a company's earnings.

## Formula:
```
P/E Ratio = Market Price per Share ÷ Earnings per Share (EPS)
```

## Example:
- Stock Price: ₹1,000
- Annual EPS: ₹50
- P/E Ratio: 1,000 ÷ 50 = **20x**

This means investors pay ₹20 for every ₹1 of earnings.

## Interpretation:

**High P/E (>25)**:
- Growth expectations
- Premium valuation
- Could be overvalued

**Low P/E (<15)**:
- Value opportunity
- Lower growth expectations
- Could be undervalued

**Moderate P/E (15-25)**:
- Fair valuation
- Steady growth

## Important Caveats:
- Compare P/E within same industry
- Historical P/E (trailing) vs Forward P/E (estimated)
- Cyclical companies can have misleading P/E during downturns
- Negative earnings = undefined P/E

**Note:** This is educational content. Not investment advice.""",

            "what is fii": """# FII (Foreign Institutional Investors)

**FIIs** are large institutional investors from outside India who invest in Indian securities markets.

## Who Are FIIs?
- Mutual funds
- Pension funds
- Hedge funds
- Sovereign wealth funds
- Insurance companies

Based outside India but registered with SEBI to invest in India.

## FII vs DII:

| | FII | DII |
|---|-----|-----|
| **Full Form** | Foreign Institutional Investor | Domestic Institutional Investor |
| **Origin** | Outside India | Within India |
| **Examples** | BlackRock, Vanguard | LIC, SBI MF, HDFC MF |
| **Impact** | High volatility (can exit quickly) | Stabilizing force |

## Why FII Flow Matters:
1. **Market Sentiment**: Heavy FII buying = bullish, selling = bearish
2. **Rupee Impact**: FII inflows strengthen rupee, outflows weaken it
3. **Liquidity**: FIIs bring significant capital
4. **Volatility**: Quick exits can cause sharp corrections

## Daily Tracking:
NSE publishes FII/DII data daily:
- FII net buy/sell
- DII net buy/sell
- Derivatives positions

**Note:** This is educational content. Not investment advice.""",

            "what is dii": """# DII (Domestic Institutional Investors)

**DIIs** are large Indian institutions that invest in domestic securities markets.

## Who Are DIIs?
- **Mutual Funds**: SBI MF, HDFC MF, ICICI Prudential
- **Insurance Companies**: LIC, HDFC Life, SBI Life
- **Banks & FIs**: SBI, HDFC Bank proprietary desks
- **Pension Funds**: EPFO, NPS

## DII vs FII:

| | DII | FII |
|---|-----|-----|
| **Origin** | India | Foreign |
| **Stability** | Long-term holders | Can be volatile |
| **Role** | Market stabilizers | Liquidity providers |
| **Examples** | LIC, SBI MF | BlackRock, Vanguard |

## Role in Market Stability:
- **Counter-Cyclical**: Often buy when FIIs sell
- **Long-Term**: Lower portfolio churn
- **Domestic Focus**: Understand Indian companies better
- **Support**: Provide floor during corrections

## Why DII Data Matters:
When FII sells but DII buys → Market stays stable
When both sell → Sharp corrections
When both buy → Strong rallies

**Note:** This is educational content. Not investment advice.""",

            "what is dividend": """# Dividend

A **dividend** is a portion of a company's profits distributed to shareholders.

## Key Concepts:

### Dividend Yield:
```
Dividend Yield = (Annual Dividend per Share ÷ Stock Price) × 100
```

**Example:**
- Stock Price: ₹1,000
- Annual Dividend: ₹40
- Yield: (40 ÷ 1,000) × 100 = **4%**

### Important Dates:

1. **Declaration Date**: Board announces dividend
2. **Ex-Dividend Date**: Cutoff to receive dividend (buy before this!)
3. **Record Date**: Shareholder list finalized
4. **Payment Date**: Dividend credited

### Taxation (India):
- **Dividend Tax**: Tax-free in shareholder's hands (post-2020)
- **TDS**: 10% TDS if dividend > ₹5,000/year
- **Company pays Dividend Distribution Tax** (DDT) abolished in 2020

### Why Companies Pay Dividends:
- ✅ Share profits with owners
- ✅ Signal financial strength
- ✅ Attract income-focused investors

### Why Companies DON'T Pay Dividends:
- ❌ Reinvest in growth (startups, high-growth companies)
- ❌ Conserve cash during downturns
- ❌ Pay down debt

**Note:** This is educational content. Not investment advice.""",

            "what is ipo": """# IPO (Initial Public Offering)

An **IPO** is when a private company first sells shares to the public and lists on a stock exchange.

## The IPO Process:

### 1. **Pre-IPO**:
- Company hires investment bankers
- Files DRHP (Draft Red Herring Prospectus) with SEBI
- SEBI reviews and approves
- Roadshows to attract investors

### 2. **Price Discovery**:
- **Fixed Price**: Company sets price
- **Book Building**: Investors bid, price discovered (most common)

### 3. **Subscription**:
- Retail investors (₹10k - ₹2 lakh)
- HNI (High Net-worth Individuals)
- QIB (Qualified Institutional Buyers)

### 4. **Allotment**:
- Oversubscribed → Lottery system
- Undersubscribed → Everyone gets shares

### 5. **Listing**:
- Shares listed on NSE/BSE
- Trading begins

## Grey Market Premium (GMP):
Unofficial pre-listing trading indicator (not SEBI-regulated)

## IPO Categories (India):
- **Mainboard**: Mature companies (NSE/BSE)
- **SME**: Small companies (NSE Emerge, BSE SME)

## Lock-in Periods:
- Promoters: 3 years (after listing)
- Pre-IPO investors: 1 year

**Note:** This is educational content. Not investment advice.""",

            "what is bonus share": """# Bonus Shares

**Bonus shares** are free additional shares given to existing shareholders by converting company reserves into equity.

## How It Works:

**Example:**
- You own: 100 shares of Company X
- Bonus ratio: 1:2 (1 bonus for every 2 shares held)
- You receive: 50 bonus shares (free!)
- Total shares: 150

## Important Points:

### 1. **No Cash Outflow**:
You don't pay anything - shares are free

### 2. **Dilution Effect**:
- More shares → Price adjusts proportionally
- Your % ownership unchanged
- Total value unchanged (short term)

### Example:
- Before: 100 shares × ₹1,000 = ₹1,00,000
- After: 150 shares × ₹666.67 = ₹1,00,000

### 3. **Why Companies Issue Bonus?**
- ✅ Reward loyal shareholders
- ✅ Improve liquidity (lower price per share)
- ✅ Signal strong reserves
- ✅ Tax efficient (no dividend tax)

### 4. **Taxation**:
- Bonus shares are tax-free when received
- Tax only when you sell (capital gains)
- Cost of acquisition = ₹0 for bonus shares

### 5. **Ex-Bonus Date**:
Buy shares **before** ex-bonus date to receive bonus shares

## Bonus vs Stock Split:

| | Bonus | Stock Split |
|---|-------|-------------|
| **New shares** | Yes | Yes |
| **Face value** | Same | Reduced |
| **Source** | Reserves → Equity | Same equity, split |

**Note:** This is educational content. Not investment advice.""",

            "what is stock split": """# Stock Split

A **stock split** increases the number of shares by dividing each existing share into multiple shares, reducing the price proportionally.

## How It Works:

**Example (1:2 Split):**
- Before: 100 shares @ ₹2,000 = ₹2,00,000
- After: 200 shares @ ₹1,000 = ₹2,00,000

**Your wealth unchanged** - just more shares at lower price

## Common Split Ratios:
- **2-for-1** (1:2): Most common
- **3-for-1** (1:3): Aggressive
- **5-for-4** (4:5): Conservative

## Why Companies Split Stock:

### 1. **Affordability**:
₹10,000/share → ₹2,000/share (after 1:5 split)
More retail investors can buy

### 2. **Liquidity**:
More shares trading → better liquidity

### 3. **Psychological**:
₹100 "feels" cheaper than ₹500 (even if % gain same)

### 4. **Options Trading**:
Lower stock price → more accessible options

## Stock Split vs Bonus Shares:

| | Stock Split | Bonus |
|---|-------------|-------|
| **Face value** | Reduced | Unchanged |
| **Source** | Same equity, divided | Reserves → Equity |
| **Effect** | Same total value | Same total value |
| **Reserves** | Unchanged | Reduced |

## Recent Examples (India):
- MRF: ₹100,000+ (never split, highest price stock)
- Page Industries: Split 1:10 in 2020
- Many tech stocks split in US markets

## Reverse Split:
Opposite - reduce shares, increase price (rare, often bearish signal)

**Note:** This is educational content. Not investment advice.""",

        }

    async def can_handle(self, query_route: QueryRoute) -> bool:
        """Check if this handler can handle the query"""
        query_lower = query_route.query_type.value.lower() if hasattr(query_route, 'query_type') else ""

        # Only handle simple educational queries
        if query_route.complexity.value != "simple":
            return False

        return query_lower in self.templates

    async def handle(self, query: str, query_route: QueryRoute, prefetch_data) -> Response:
        """Handle query with template"""
        query_lower = query.lower().strip()

        # Find matching template
        template = None
        for key, content in self.templates.items():
            if key in query_lower:
                template = content
                break

        if template:
            logger.info(f"✅ Serving template response for: {query[:50]}...")

            return Response(
                text=template,
                sources=[{"text": "Pre-computed educational template", "metadata": {}}],
                confidence=1.0,  # Perfect confidence for templates
                path="template",
                query_type=query_route.query_type.value,
            )

        # Fallback (should not happen if can_handle works correctly)
        return Response(
            text="Template not found",
            sources=[],
            confidence=0.0,
            path="template_error",
            query_type=query_route.query_type.value,
        )


# Singleton instance
_template_handler = None


def get_template_handler() -> TemplateHandler:
    """Get singleton template handler"""
    global _template_handler
    if _template_handler is None:
        _template_handler = TemplateHandler()
    return _template_handler
