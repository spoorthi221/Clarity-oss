#!/bin/bash
# Quick test script - starts backend in background and tests endpoints

cd /Users/spoorthiv/Desktop/Clarity/backend

# Start backend
python main.py > /tmp/clarity_backend.log 2>&1 &
BACKEND_PID=$!

echo "Backend started with PID: $BACKEND_PID"

# Wait for startup
sleep 3

# Test health endpoint
echo "Testing health endpoint..."
curl -s http://localhost:8000/health || echo "Backend not ready yet"

# Test config endpoint
echo ""
echo "Testing config endpoint..."
curl -s http://localhost:8000/config || echo "Config endpoint not available"

# Test root endpoint
echo ""
echo "Testing root endpoint..."
curl -s http://localhost:8000/ | head -20

# Kill backend
kill $BACKEND_PID 2>/dev/null || true
echo ""
echo "Backend test complete"
