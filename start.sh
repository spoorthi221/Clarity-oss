#!/bin/bash

###############################################################################
# Clarity - Start Backend & Frontend
# Usage: ./start.sh
# Starts FastAPI backend and Next.js frontend in parallel
###############################################################################

set -e

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Paths
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

# Store PID of background processes
BACKEND_PID=""
FRONTEND_PID=""

###############################################################################
# Helper Functions
###############################################################################

print_header() {
    echo -e "\n${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║${NC}          ${GREEN}Clarity - Start Backend & Frontend${NC}            ${BLUE}║${NC}"
    echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}\n"
}

print_step() {
    echo -e "${BLUE}→${NC} $1"
}

print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_info() {
    echo -e "${YELLOW}ℹ${NC} $1"
}

# Cleanup function to kill both processes
cleanup() {
    echo -e "\n${YELLOW}Stopping services...${NC}"

    # Kill log tails first
    kill $TAIL_BACKEND_PID $TAIL_FRONTEND_PID 2>/dev/null || true

    if [ -n "$BACKEND_PID" ]; then
        print_step "Stopping backend (PID: $BACKEND_PID)"
        kill $BACKEND_PID 2>/dev/null || true
    fi

    if [ -n "$FRONTEND_PID" ]; then
        print_step "Stopping frontend (PID: $FRONTEND_PID)"
        kill $FRONTEND_PID 2>/dev/null || true
    fi

    echo -e "${GREEN}✓${NC} Services stopped"
    exit 0
}

# Trap Ctrl+C and cleanup
trap cleanup SIGINT SIGTERM

###############################################################################
# Validation
###############################################################################

print_header

print_step "Validating project structure..."

if [ ! -d "$BACKEND_DIR" ]; then
    print_error "Backend directory not found: $BACKEND_DIR"
    exit 1
fi

if [ ! -d "$FRONTEND_DIR" ]; then
    print_error "Frontend directory not found: $FRONTEND_DIR"
    exit 1
fi

print_success "Project structure valid"

###############################################################################
# Check .env file
###############################################################################

if [ ! -f "$BACKEND_DIR/.env" ]; then
    print_info ".env file not found in backend/"
    print_step "Creating .env from .env.example..."
    
    if [ ! -f "$SCRIPT_DIR/.env.example" ]; then
        print_error ".env.example not found"
        exit 1
    fi
    
    cp "$SCRIPT_DIR/.env.example" "$BACKEND_DIR/.env"
    print_success ".env created (with placeholder values)"
    print_info "Edit backend/.env if you have real API keys"
fi

###############################################################################
# Setup Backend
###############################################################################

print_step "Setting up backend..."

if [ ! -d "$BACKEND_DIR/venv" ]; then
    print_step "Creating Python virtual environment..."
    cd "$BACKEND_DIR"
    python3 -m venv venv
    print_success "Virtual environment created"
fi

# Activate venv and install/upgrade requirements
print_step "Installing/upgrading backend dependencies..."
cd "$BACKEND_DIR"
source venv/bin/activate

# Check if key runtime dependencies are installed
# (fastapi + markdown catches partial/stale environments)
if ! python -c "import fastapi, markdown" 2>/dev/null; then
    print_step "Installing dependencies (this may take a minute)..."
    pip install --quiet -r requirements.txt
    print_success "Backend dependencies installed"
else
    print_success "Backend dependencies already installed"
fi

deactivate

###############################################################################
# Setup Frontend
###############################################################################

print_step "Setting up frontend..."

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
    print_step "Installing frontend dependencies (this may take a minute)..."
    cd "$FRONTEND_DIR"
    npm install --silent
    print_success "Frontend dependencies installed"
else
    print_success "Frontend dependencies already installed"
fi

###############################################################################
# Start Backend
###############################################################################

print_step "Starting backend..."
cd "$BACKEND_DIR"

# Activate venv and start server in background
source venv/bin/activate

# Load environment variables from .env
if [ -f ".env" ]; then
    print_step "Loading environment variables from .env..."
    set -a  # automatically export all variables
    source .env
    set +a
    print_success "Environment variables loaded"
fi

# Exclude venv/ so changes in site-packages don't trigger restarts
# PYTHONUNBUFFERED=1 ensures logs appear in real-time (no buffering)
# LOG_LEVEL controls verbosity: set LOG_LEVEL=DEBUG in .env for full tool/agent traces
CLARITY_LOG_LEVEL="${LOG_LEVEL:-INFO}"
print_info "Backend log level: $CLARITY_LOG_LEVEL"
PYTHONUNBUFFERED=1 LOG_LEVEL="$CLARITY_LOG_LEVEL" \
    uvicorn main:app --reload --port 8000 \
    --reload-exclude 'venv' --reload-exclude '.git' \
    --log-level "$(echo $CLARITY_LOG_LEVEL | tr '[:upper:]' '[:lower:]')" \
    > /tmp/clarity-backend.log 2>&1 &
BACKEND_PID=$!

# Give backend a moment to start
sleep 2

# Check if backend started successfully
if ! kill -0 $BACKEND_PID 2>/dev/null; then
    print_error "Backend failed to start"
    print_error "Check /tmp/clarity-backend.log for details"
    cat /tmp/clarity-backend.log
    exit 1
fi

print_success "Backend started (PID: $BACKEND_PID)"
print_info "API: http://localhost:8000"
print_info "Docs: http://localhost:8000/docs"

###############################################################################
# Start Frontend
###############################################################################

print_step "Starting frontend..."
cd "$FRONTEND_DIR"

npm run dev -- --port 3000 > /tmp/clarity-frontend.log 2>&1 &
FRONTEND_PID=$!

# Give frontend a moment to start
sleep 3

# Check if frontend started successfully
if ! kill -0 $FRONTEND_PID 2>/dev/null; then
    print_error "Frontend failed to start"
    print_error "Check /tmp/clarity-frontend.log for details"
    cat /tmp/clarity-frontend.log
    
    # Kill backend if frontend fails
    if [ -n "$BACKEND_PID" ]; then
        kill $BACKEND_PID 2>/dev/null || true
    fi
    exit 1
fi

print_success "Frontend started (PID: $FRONTEND_PID)"
print_info "UI: http://localhost:3000"

###############################################################################
# Ready!
###############################################################################

echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║${NC}  ✓ Both services are now running!                       ${GREEN}║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}📍 OPEN THESE IN YOUR BROWSER:${NC}"
echo -e "   • Frontend:  ${YELLOW}http://localhost:3000${NC}"
echo -e "   • Backend:   ${YELLOW}http://localhost:8000${NC}"
echo -e "   • API Docs:  ${YELLOW}http://localhost:8000/docs${NC}"
echo ""
echo -e "${BLUE}📋 LOGS:${NC}"
echo -e "   • Backend:  ${YELLOW}/tmp/clarity-backend.log${NC}"
echo -e "   • Frontend: ${YELLOW}/tmp/clarity-frontend.log${NC}"
echo ""
echo -e "${BLUE}🔍 DEBUG:${NC}"
echo -e "   • Vault health: ${YELLOW}curl -H 'X-User-Id: YOUR_UID' http://localhost:8000/vault/health${NC}"
echo -e "   • Full traces:  ${YELLOW}Set LOG_LEVEL=DEBUG in backend/.env${NC}"
echo ""
echo -e "${BLUE}🛑 TO STOP:${NC}"
echo -e "   Press ${YELLOW}Ctrl+C${NC} to stop both services"
echo ""
echo -e "${BLUE}💡 TIPS:${NC}"
echo -e "   • Backend will auto-reload on code changes"
echo -e "   • Frontend will hot-reload on code changes"
echo -e "   • Backend logs stream below in real-time (all tool calls, agent routing, user_id flow)"
echo ""

###############################################################################
# Keep Script Running
###############################################################################

# Tail both logs so they appear in this terminal, color-coded
print_info "Tailing logs (Ctrl+C to stop)..."
echo ""

# Backend logs in green prefix, frontend in blue
tail -f /tmp/clarity-backend.log | sed "s/^/$(printf '\033[0;32m')[API]$(printf '\033[0m') /" &
TAIL_BACKEND_PID=$!

tail -f /tmp/clarity-frontend.log | sed "s/^/$(printf '\033[0;34m')[WEB]$(printf '\033[0m') /" &
TAIL_FRONTEND_PID=$!

# Wait for background processes
wait $BACKEND_PID $FRONTEND_PID 2>/dev/null || true

# Cleanup tails on exit
kill $TAIL_BACKEND_PID $TAIL_FRONTEND_PID 2>/dev/null || true
