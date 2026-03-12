#!/bin/bash
# MedChain AI Platform - Startup Script

echo "╔═══════════════════════════════════════════╗"
echo "║         MedChain AI Platform              ║"
echo "║   Multi-Agent Pharmacy Operations         ║"
echo "╚═══════════════════════════════════════════╝"

# Check .env
if [ ! -f .env ]; then
    echo "❌ .env file not found. Copy .env.example and add your GEMINI_API_KEY"
    exit 1
fi

# Check GEMINI key is set
if grep -q "your_gemini_api_key_here" .env; then
    echo "⚠️  Warning: GEMINI_API_KEY not set in .env. AI features will fail."
    echo "   Edit .env and set GEMINI_API_KEY=your_actual_key"
fi

echo ""
echo "📦 Starting FastAPI backend on http://localhost:8000"
echo "📖 Swagger docs: http://localhost:8000/docs"
echo "🌐 Frontend: open frontend/index.html in browser"
echo ""
echo "Press Ctrl+C to stop"
echo ""

cd "$(dirname "$0")"

# Open frontend at backend URL automatically
# Added a small sleep to let the server start
(sleep 2 && (
    if command -v xdg-open > /dev/null; then
        xdg-open "http://localhost:9080/ui"
    elif command -v open > /dev/null; then
        open "http://localhost:9080/ui"
    fi
)) &

python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 9080 --reload
