#!/usr/bin/env python3
"""
Seed Firestore with Initial Data
Run this once to populate Firestore with:
- Historical patterns
"""

import sys
import logging
import os
from dotenv import load_dotenv

# Load environment variables FIRST
load_dotenv()

from firebase_admin_setup import initialize_firebase
from services.firestore_service import firestore_service
from agent.tools.pattern_detector import HISTORICAL_PATTERNS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def seed_all():
    """Seed all collections"""
    try:
        # Initialize Firebase
        logger.info("🔥 Initializing Firebase...")
        initialize_firebase()

        # Seed historical patterns
        logger.info("\n📊 Seeding historical patterns...")
        success = firestore_service.seed_historical_patterns(HISTORICAL_PATTERNS)
        if success:
            logger.info(f"✅ Successfully seeded {len(HISTORICAL_PATTERNS)} patterns")
        else:
            logger.error("❌ Failed to seed patterns")

        logger.info("\n🎉 Seeding complete!")
        logger.info("\nFirestore Collections Created:")
        logger.info("  - historical_patterns (20 documents)")
        logger.info("  - pattern_searches (empty, will fill on usage)")
        logger.info("  - user_portfolios (empty, will fill on usage)")
        logger.info("  - portfolio_analyses (empty, will fill on usage)")
        logger.info("  - chat_sessions (empty, will fill on usage)")
        logger.info("  - chat_messages (empty, will fill on usage)")

    except Exception as e:
        logger.error(f"❌ Seeding failed: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("CLARITY FIRESTORE SEEDING SCRIPT")
    logger.info("=" * 60)

    # Confirm before seeding
    response = input("\n⚠️  This will seed Firestore with initial data. Continue? (y/n): ")
    if response.lower() != 'y':
        logger.info("Aborted.")
        sys.exit(0)

    seed_all()
