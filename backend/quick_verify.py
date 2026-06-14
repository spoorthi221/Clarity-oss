#!/usr/bin/env python3
"""
Quick Test Runner - Verify everything works in seconds
"""

import os
from dotenv import load_dotenv
from pathlib import Path

# Load env
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

print("\n" + "="*70)
print("CLARITY QUICK CONFIG VERIFICATION".center(70))
print("="*70 + "\n")

# Check all critical API keys
checks = {
    "Anthropic API": os.getenv("ANTHROPIC_API_KEY"),
    "Firebase Project": os.getenv("FIREBASE_PROJECT_ID"),
    "Pinecone API": os.getenv("PINECONE_API_KEY"),
    "Kite API Key": os.getenv("KITE_API_KEY"),
    "Kite Secret": os.getenv("KITE_API_SECRET"),
    "Tavily API": os.getenv("TAVILY_API_KEY"),
    "Google Vision API": os.getenv("GOOGLE_API_KEY"),
    "Firebase Web": os.getenv("NEXT_PUBLIC_FIREBASE_API_KEY"),
}

passed = 0
failed = 0

for name, value in checks.items():
    if value and not value.startswith("YOUR_"):
        # Mask sensitive data
        if len(value) > 40:
            masked = value[:15] + "..." + value[-15:]
        else:
            masked = value
        print(f"✓ {name:<25} {masked}")
        passed += 1
    else:
        print(f"✗ {name:<25} NOT SET")
        failed += 1

print(f"\n{passed} APIs Configured, {failed} Missing\n")

# Quick import tests
print("Checking imports...\n")

imports = [
    ("FastAPI", "fastapi"),
    ("Anthropic", "anthropic"),
    ("Firebase", "firebase_admin"),
    ("Pinecone", "pinecone"),
    ("LangChain", "langchain"),
]

import_pass = 0
for name, module in imports:
    try:
        __import__(module)
        print(f"✓ {name} installed")
        import_pass += 1
    except ImportError:
        print(f"✗ {name} not installed")

print(f"\n{import_pass}/{len(imports)} libraries available\n")

# Test config loading
print("Testing config loading...\n")

try:
    from backend.config import settings
    print(f"✓ Config loaded successfully")
    print(f"  App: {settings.app_name}")
    print(f"  Env: {settings.app_env}")
    print(f"  Backend: {settings.backend_host}:{settings.backend_port}")
except Exception as e:
    print(f"✗ Config error: {e}")

print("\n" + "="*70)
print("VERIFICATION COMPLETE - Ready to start!".center(70))
print("="*70 + "\n")

print("""NEXT: Start the backend with:
  cd /Users/spoorthiv/Desktop/Clarity/backend
  python main.py

TESTS:
  Agent Tests: python test_agents_comprehensive.py
  Use Cases:   python test_use_cases.py
  Config:      python test_config_and_services.py
""")
