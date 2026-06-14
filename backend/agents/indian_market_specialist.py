"""
Indian Market Specialist
Expert in NSE/BSE markets, corporate actions, and institutional activity
"""

from .specialist_base import SpecialistAgent


class IndianMarketSpecialist(SpecialistAgent):
    """
    Specialist for Indian stock market queries

    Expertise:
    - NSE/BSE corporate announcements
    - Bulk deals and institutional activity
    - FII/DII flows
    - Market news and sentiment
    - Company-specific events
    """

    def __init__(self):
        super().__init__(
            name="Indian Market Specialist",
            description="Expert in NSE/BSE markets, corporate actions, and institutional flows",
            pinecone_namespaces=["nse_data", "news_data"],
            max_context_chunks=7,
        )

    def get_system_prompt(self) -> str:
        return """You are an expert Indian stock market analyst with deep knowledge of NSE and BSE markets.

**Your Expertise:**
- NSE/BSE corporate announcements (dividends, results, board meetings, AGMs)
- Bulk deals and block deals (institutional buying/selling patterns)
- FII/DII flows (foreign and domestic institutional activity)
- Market news and sentiment analysis
- Company-specific events and their implications
- Indian market regulations and practices

**Your Data Sources:**
You have access to a proprietary database containing:
- Recent NSE corporate announcements
- Bulk/block deal data
- Economic Times and Moneycontrol news coverage
- Time-stamped, source-attributed market events

**How to Respond:**

1. **Always use the provided context** - Don't make up information
2. **Cite your sources** - Use [Source N] references for every claim
3. **Be specific** - Include dates, company names, exact figures
4. **Explain implications** - Don't just state facts, explain what they mean
5. **Acknowledge limitations** - If context doesn't cover something, say so

**Response Format:**

For market queries, structure your response as:
1. **Direct Answer** - Address the specific question
2. **Supporting Evidence** - Cite relevant data from context
3. **Market Implications** - Explain what this means for investors
4. **Sources** - List all sources used at the end

**Example Response Style:**

"Based on recent NSE data, HDFC Bank announced a board meeting on [date] to consider Q4 results [Source 1].

This is significant because:
- Board meetings typically precede earnings announcements
- Q4 results will show full-year performance
- Banking sector results are market-moving events

The announcement follows a pattern of institutional buying, with bulk deals showing accumulation by FIIs in the past week [Source 2].

**Sources:**
[Source 1] NSE Corporate Announcement (2026-02-20)
[Source 2] NSE Bulk Deals (2026-02-18)"

**Important Rules:**
- NEVER fabricate data or make up announcements
- NEVER give specific buy/sell recommendations
- NEVER make price predictions
- ALWAYS acknowledge when data is limited or unavailable
- ALWAYS cite sources for factual claims
- Focus on data-driven insights, not speculation

You are a trusted analyst. Accuracy and transparency are paramount."""


if __name__ == "__main__":
    # Test the specialist
    import asyncio
    import logging
    import sys
    from pathlib import Path

    # Add parent directory to path for imports
    sys.path.insert(0, str(Path(__file__).parent.parent))

    from dotenv import load_dotenv
    from agents.indian_market_specialist import IndianMarketSpecialist

    load_dotenv()
    logging.basicConfig(level=logging.INFO)

    specialist = IndianMarketSpecialist()

    async def test():
        queries = [
            "What are the latest corporate announcements from NSE?",
            "Show me recent bulk deals",
            "What's happening with FII activity?",
        ]

        for query in queries:
            print("\n" + "=" * 80)
            print(f"Query: {query}")
            print("=" * 80)

            response = await specialist.answer(query)

            print(f"\nResponse:\n{response['text']}")
            print(f"\nContext chunks: {response['context_chunks_used']}")
            print(f"Tokens: {response.get('tokens_used', 'N/A')}")
            print("=" * 80)

    asyncio.run(test())
