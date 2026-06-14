#!/bin/bash

# Firestore Setup Script
# Seeds data and deploys rules/indexes

echo "🔥 Clarity Firestore Setup"
echo "=========================="
echo ""

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Step 1: Seed Firestore
echo -e "${BLUE}Step 1: Seeding Firestore...${NC}"
cd backend
source venv/bin/activate
python seed_firestore.py

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Seeding failed!${NC}"
    exit 1
fi

cd ..

echo ""
echo -e "${GREEN}✅ Firestore seeded successfully!${NC}"
echo ""

# Step 2: Deploy Security Rules
echo -e "${BLUE}Step 2: Deploying Firestore rules...${NC}"

# Check if firebase CLI is installed
if ! command -v firebase &> /dev/null; then
    echo -e "${RED}❌ Firebase CLI not found!${NC}"
    echo "Install it: npm install -g firebase-tools"
    echo "Then login: firebase login"
    exit 1
fi

firebase deploy --only firestore:rules

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Rules deployment failed!${NC}"
    exit 1
fi

echo ""
echo -e "${GREEN}✅ Security rules deployed!${NC}"
echo ""

# Step 3: Deploy Indexes
echo -e "${BLUE}Step 3: Deploying Firestore indexes...${NC}"
firebase deploy --only firestore:indexes

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Index deployment failed!${NC}"
    exit 1
fi

echo ""
echo -e "${GREEN}✅ Indexes deployed!${NC}"
echo ""

# Summary
echo "=========================================="
echo -e "${GREEN}🎉 Firestore Setup Complete!${NC}"
echo "=========================================="
echo ""
echo "Collections created:"
echo "  ✅ dumb_questions (25 docs)"
echo "  ✅ historical_patterns (20 docs)"
echo "  ✅ user_portfolios (ready)"
echo "  ✅ portfolio_analyses (ready)"
echo "  ✅ pattern_searches (ready)"
echo "  ✅ question_views (ready)"
echo "  ✅ chat_sessions (ready)"
echo "  ✅ chat_messages (ready)"
echo ""
echo "Security rules: ✅ Deployed"
echo "Indexes: ✅ Deployed"
echo ""
echo -e "Check Firestore Console: ${BLUE}https://console.firebase.google.com/project/clarity-c6def/firestore${NC}"
echo ""
