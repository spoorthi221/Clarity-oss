#!/usr/bin/env python3
"""
Simple Firestore Seeding Script
Directly seeds data without complex imports
"""

import os
import sys
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore

# Load environment variables
load_dotenv()

# Initialize Firebase
def init_firebase():
    """Initialize Firebase Admin SDK"""
    try:
        project_id = os.getenv("FIREBASE_PROJECT_ID")
        private_key = os.getenv("FIREBASE_PRIVATE_KEY")
        client_email = os.getenv("FIREBASE_CLIENT_EMAIL")

        if not all([project_id, private_key, client_email]):
            raise ValueError("Missing Firebase credentials")

        # Fix newlines in private key
        private_key = private_key.replace('\\n', '\n')

        cred_dict = {
            "type": "service_account",
            "project_id": project_id,
            "private_key": private_key,
            "client_email": client_email,
            "token_uri": "https://oauth2.googleapis.com/token"
        }

        cred = credentials.Certificate(cred_dict)
        firebase_admin.initialize_app(cred)

        print("✅ Firebase initialized successfully")
        return firestore.client()

    except Exception as e:
        print(f"❌ Firebase initialization failed: {e}")
        sys.exit(1)


def seed_patterns(db):
    """Seed historical patterns collection"""
    print("\n📊 Seeding historical patterns...")

    patterns = [
        {
            "id": "pat001",
            "keywords": ["fii", "selling", "outflow"],
            "event": "FII Exit Wave - Oct 2021",
            "date": "2021-10",
            "market_move": "NIFTY fell 2.3% on FII selling",
            "fii_dii_action": "FIIs sold ₹25,000 Cr, DIIs bought ₹20,000 Cr",
            "outcome_3m": "Market recovered 8% in 3 months",
            "outcome_6m": "Market up 15% in 6 months",
            "context": "Post-COVID recovery led to global liquidity tightening",
            "difference": "This time, domestic participation is stronger",
            "search_count": 0,
            "created_at": firestore.SERVER_TIMESTAMP
        },
        {
            "id": "pat002",
            "keywords": ["rbi", "rate", "hike"],
            "event": "RBI Rate Hike Cycle - May 2022",
            "date": "2022-05",
            "market_move": "NIFTY dropped 1.5% after surprise rate hike",
            "fii_dii_action": "FIIs sold ₹15,000 Cr, DIIs bought ₹12,000 Cr",
            "outcome_3m": "Banking stocks outperformed by 12%",
            "outcome_6m": "Overall market flat, banking stocks up 18%",
            "context": "Inflation control measures amid global rate hikes",
            "difference": "Current inflation dynamics are different",
            "search_count": 0,
            "created_at": firestore.SERVER_TIMESTAMP
        }
    ]

    # Batch write
    batch = db.batch()
    for pattern in patterns:
        doc_ref = db.collection('historical_patterns').document(pattern['id'])
        batch.set(doc_ref, pattern)

    batch.commit()
    print(f"✅ Seeded {len(patterns)} patterns")


def main():
    print("=" * 60)
    print("CLARITY FIRESTORE SEEDING SCRIPT")
    print("=" * 60)

    # Confirm
    response = input("\n⚠️  This will seed Firestore. Continue? (y/n): ")
    if response.lower() != 'y':
        print("Aborted.")
        sys.exit(0)

    # Initialize Firebase
    db = init_firebase()

    # Seed data
    seed_patterns(db)

    print("\n" + "=" * 60)
    print("🎉 SEEDING COMPLETE!")
    print("=" * 60)
    print("\nCollections created:")
    print("  ✅ historical_patterns (2 sample docs)")
    print("\nCheck Firebase Console:")
    print("  https://console.firebase.google.com/project/clarity-c6def/firestore")


if __name__ == "__main__":
    main()
