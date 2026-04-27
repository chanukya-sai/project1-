#!/bin/bash
# ════════════════════════════════════════════════════════════
#  Crop Disease Detection System - Startup Script
# ════════════════════════════════════════════════════════════

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color
BOLD='\033[1m'

echo ""
echo -e "${GREEN}${BOLD}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}${BOLD}║   🌱 Crop Disease Detection System               ║${NC}"
echo -e "${GREEN}${BOLD}║      పంట వ్యాధి నిర్ధారణ వ్యవస్థ               ║${NC}"
echo -e "${GREEN}${BOLD}╚══════════════════════════════════════════════════╝${NC}"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python3 is required. Please install it.${NC}"
    exit 1
fi

# Check Flask
echo -e "${YELLOW}📦 Checking dependencies...${NC}"
python3 -c "import flask" 2>/dev/null || {
    echo -e "${YELLOW}Installing Flask...${NC}"
    pip install flask --break-system-packages 2>/dev/null || pip install flask
}

echo -e "${GREEN}✅ Dependencies ready${NC}"
echo ""

# Get script dir
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

# Create DB directory
mkdir -p "$SCRIPT_DIR/database"
mkdir -p "$BACKEND_DIR/uploads"

echo -e "${BLUE}${BOLD}🚀 Starting Backend API Server...${NC}"
echo -e "${BLUE}   URL: http://localhost:5000${NC}"
echo ""

# Start backend
cd "$BACKEND_DIR"
python3 app.py &
BACKEND_PID=$!

sleep 2

# Check if backend started
if kill -0 $BACKEND_PID 2>/dev/null; then
    echo -e "${GREEN}✅ Backend running (PID: $BACKEND_PID)${NC}"
else
    echo -e "${RED}❌ Backend failed to start${NC}"
    exit 1
fi

echo ""
echo -e "${BLUE}${BOLD}🌐 Starting Frontend Server...${NC}"
echo -e "${BLUE}   URL: http://localhost:8080${NC}"
echo ""

# Start frontend with Python HTTP server
cd "$FRONTEND_DIR"
python3 -m http.server 8080 &
FRONTEND_PID=$!

sleep 1

echo -e "${GREEN}✅ Frontend running (PID: $FRONTEND_PID)${NC}"
echo ""
echo -e "${GREEN}${BOLD}══════════════════════════════════════════${NC}"
echo -e "${GREEN}${BOLD}  🎉 Application is running!              ${NC}"
echo -e "${GREEN}${BOLD}══════════════════════════════════════════${NC}"
echo ""
echo -e "  ${BOLD}Open in browser:${NC} http://localhost:8080"
echo -e "  ${BOLD}API Health:${NC}      http://localhost:5000/api/health"
echo -e "  ${BOLD}Diseases List:${NC}   http://localhost:5000/api/diseases"
echo ""
echo -e "${YELLOW}  Press Ctrl+C to stop all services${NC}"
echo ""

# Trap to kill both on exit
trap "echo ''; echo -e '${YELLOW}Stopping services...${NC}'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo -e '${GREEN}✅ Stopped.${NC}'; exit 0" SIGINT SIGTERM

wait
