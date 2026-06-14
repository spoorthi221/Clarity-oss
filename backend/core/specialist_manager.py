"""
Specialist Manager
Routes queries to the appropriate specialist agent
"""

import logging
from typing import Dict, Optional, List
from enum import Enum

logger = logging.getLogger(__name__)


class SpecialistType(Enum):
    """Types of specialists available"""
    INDIAN_MARKET = "indian_market"
    HISTORICAL = "historical"
    FUNDAMENTAL = "fundamental"
    MACRO_POLICY = "macro_policy"


class SpecialistManager:
    """
    Manages specialist agents and routes queries to them

    Responsibilities:
    - Initialize specialists (lazy loading)
    - Route queries to appropriate specialist
    - Handle specialist errors
    - Cache specialist instances
    """

    def __init__(self):
        self._specialists = {}
        self._initialized = False
        logger.info("SpecialistManager created (lazy loading)")

    def _initialize_specialists(self):
        """Lazy load specialists on first use"""
        if self._initialized:
            return

        try:
            from agents import (
                IndianMarketSpecialist,
                HistoricalPatternSpecialist,
                FundamentalAnalystSpecialist,
                MacroPolicySpecialist,
            )

            # Initialize all specialists
            self._specialists[SpecialistType.INDIAN_MARKET] = IndianMarketSpecialist()
            self._specialists[SpecialistType.HISTORICAL] = HistoricalPatternSpecialist()
            self._specialists[SpecialistType.FUNDAMENTAL] = FundamentalAnalystSpecialist()
            self._specialists[SpecialistType.MACRO_POLICY] = MacroPolicySpecialist()

            self._initialized = True
            logger.info(f"✅ Initialized {len(self._specialists)} specialists")

        except Exception as e:
            logger.error(f"Error initializing specialists: {e}")
            raise

    def select_specialist(self, query_type: str) -> Optional[SpecialistType]:
        """
        Select the appropriate specialist for a query type

        Args:
            query_type: Query type from fast classifier

        Returns:
            SpecialistType or None if no specialist needed
        """
        # Map query types to specialists
        specialist_map = {
            "market_data": SpecialistType.INDIAN_MARKET,
            "company_analysis": SpecialistType.FUNDAMENTAL,
            "historical": SpecialistType.HISTORICAL,
            "macro_policy": SpecialistType.MACRO_POLICY,
            "news": SpecialistType.INDIAN_MARKET,
            "complex": SpecialistType.INDIAN_MARKET,  # Default to market specialist
        }

        return specialist_map.get(query_type)

    async def answer(
        self,
        query: str,
        specialist_type: SpecialistType,
    ) -> Dict:
        """
        Route query to specialist and get answer

        Args:
            query: User query
            specialist_type: Which specialist to use

        Returns:
            Response dict from specialist
        """
        # Lazy init
        if not self._initialized:
            self._initialize_specialists()

        # Get specialist
        specialist = self._specialists.get(specialist_type)
        if not specialist:
            raise ValueError(f"Specialist {specialist_type} not found")

        logger.info(f"Routing to {specialist.name}: {query[:50]}...")

        # Get answer from specialist
        try:
            response = await specialist.answer(query)
            return response
        except Exception as e:
            logger.error(f"Error from {specialist_type}: {e}")
            return {
                "text": f"Error generating response: {str(e)}",
                "specialist": specialist_type.value,
                "error": True,
            }

    def get_specialist_info(self) -> List[Dict]:
        """Get info about available specialists"""
        if not self._initialized:
            self._initialize_specialists()

        info = []
        for spec_type, specialist in self._specialists.items():
            info.append({
                "type": spec_type.value,
                "name": specialist.name,
                "description": specialist.description,
                "namespaces": specialist.pinecone_namespaces,
            })
        return info


# Singleton instance
_specialist_manager = None


def get_specialist_manager() -> SpecialistManager:
    """Get singleton specialist manager"""
    global _specialist_manager
    if _specialist_manager is None:
        _specialist_manager = SpecialistManager()
    return _specialist_manager


if __name__ == "__main__":
    # Test specialist manager
    import asyncio
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO)

    async def test():
        manager = get_specialist_manager()

        # Get info
        info = manager.get_specialist_info()
        print("\n📊 Available Specialists:")
        for spec in info:
            print(f"  - {spec['name']}: {spec['description']}")

        # Test query
        query = "What are the latest corporate announcements?"
        specialist_type = SpecialistType.INDIAN_MARKET

        print(f"\n❓ Query: {query}")
        print(f"🤖 Routing to: {specialist_type.value}")

        response = await manager.answer(query, specialist_type)

        print(f"\n✅ Response:")
        print(f"   {response['text'][:200]}...")
        print(f"\n📈 Metadata:")
        print(f"   - Specialist: {response['specialist']}")
        print(f"   - Context chunks: {response['context_chunks_used']}")
        print(f"   - Tokens: {response.get('tokens_used', 'N/A')}")

    asyncio.run(test())
