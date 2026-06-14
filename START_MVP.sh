#!/bin/bash

# Clarity MVP Phase 1 - Quick Start Script
# This script starts both backend and frontend

echo "🚀 Starting Clarity MVP Phase 1..."
echo ""

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if we're in the right directory
if [ ! -d "backend" ] || [ ! -d "frontend" ]; then
    echo -e "${RED}Error: Please run this script from the Clarity root directory${NC}"
    exit 1
fi

echo -e "${BLUE}Step 1:${NC} Checking Python environment..."
if [ ! -d "backend/venv" ]; then
    echo -e "${RED}Virtual environment not found. Creating one...${NC}"
    cd backend
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    cd ..
else
    echo -e "${GREEN}✓${NC} Virtual environment found"
fi

echo ""
echo -e "${BLUE}Step 2:${NC} Checking Node.js dependencies..."
if [ ! -d "frontend/node_modules" ]; then
    echo -e "${RED}Node modules not found. Installing...${NC}"
    cd frontend
    npm install
    cd ..
else
    echo -e "${GREEN}✓${NC} Node modules found"
fi

echo ""
echo -e "${GREEN}====================================${NC}"
echo -e "${GREEN}Starting Clarity MVP Features:${NC}"
echo -e "${GREEN}====================================${NC}"
echo -e "1. ${BLUE}Dumb Questions${NC} - 25+ seeded questions"
echo -e "2. ${BLUE}Pattern Detector${NC} - 20 historical patterns"
echo -e "3. ${BLUE}Portfolio Translator${NC} - Personal impact analysis"
echo ""
echo -e "${GREEN}Backend:${NC} http://localhost:8000"
echo -e "${GREEN}Frontend:${NC} http://localhost:3000"
echo -e "${GREEN}API Docs:${NC} http://localhost:8000/docs"
echo ""
echo -e "Press ${RED}Ctrl+C${NC} to stop both servers"
echo ""

# Start backend in background
echo -e "${BLUE}Starting backend...${NC}"
cd backend
source venv/bin/activate
uvicorn main:app --reload &
BACKEND_PID=$!
cd ..

# Wait a bit for backend to start
sleep 3

# Start frontend
echo -e "${BLUE}Starting frontend...${NC}"
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

# Wait for both processes
wait $BACKEND_PID $FRONTEND_PID
