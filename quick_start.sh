#!/bin/bash
# Clarity Quick Start - Diagnostic & Setup
# Run this script to diagnose and start the system

set -e

cd "$(dirname "$0")"

echo "╔════════════════════════════════════════════════════════════════╗"
echo "║        CLARITY SYSTEM - QUICK START & DIAGNOSTIC              ║"
echo "╚════════════════════════════════════════════════════════════════╝"

echo ""
echo "[1/4] Running System Diagnostic..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

if python test_system_debug.py; then
    echo ""
    echo "✓ Diagnostic Complete!"
else
    echo ""
    echo "✗ Diagnostic failed. Check .env configuration."
    exit 1
fi

echo ""
echo "[2/4] Check: Is Pinecone Index Populated?"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

python -c "
from pipeline.pinecone_upserter import PineconeUpserter
upserter = PineconeUpserter()
if upserter.index:
    # Try to get stats
    stats = upserter.index.describe_index_stats()
    total = stats.total_vector_count
    print(f'✓ Pinecone Index Status: {total} vectors')
    if total == 0:
        print('⚠️  WARNING: Index is empty!')
        print('   Run: python generate_embeddings_and_upload.py')
else:
    print('✗ Pinecone not connected')
" || echo "⚠️  Could not check Pinecone"

echo ""
echo "[3/4] Starting Backend Server..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

cd backend

# Check if port 8000 is already in use
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null ; then
    echo "⚠️  Port 8000 already in use (backend running?)"
    echo "   Kill existing process: lsof -ti :8000 | xargs kill"
else
    echo "Starting uvicorn..."
    python main.py &
    BACKEND_PID=$!
    
    sleep 2
    
    echo ""
    echo "[4/4] Testing Backend..."
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    if curl -s http://localhost:8000/health > /dev/null; then
        echo "✓ Backend is running on http://localhost:8000"
        echo ""
        echo "╔════════════════════════════════════════════════════════════════╗"
        echo "║                   ✓ SYSTEM READY FOR TESTING                  ║"
        echo "╚════════════════════════════════════════════════════════════════╝"
        echo ""
        echo "Test Commands:"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "1. Health check:"
        echo "   curl http://localhost:8000/health"
        echo ""
        echo "2. Chat (test):"
        echo "   curl -X POST http://localhost:8000/chat \\"
        echo "     -H 'Content-Type: application/json' \\"
        echo "     -d '{\"message\": \"What is a P/E ratio?\"}'"
        echo ""
        echo "3. List tools:"
        echo "   curl http://localhost:8000/chat/tools"
        echo ""
        echo "4. View logs:"
        echo "   tail -f backend.log"
        echo ""
        wait $BACKEND_PID
    else
        echo "✗ Backend failed to start"
        kill $BACKEND_PID 2>/dev/null || true
        exit 1
    fi
fi
