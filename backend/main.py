"""
MedChain Backend - Main FastAPI Application
"""
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import os, sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.utils.config import settings
from backend.models.database import init_db
from backend.rag.rag_service import index_regulatory_rules
from backend.routers.auth import router as auth_router
from backend.routers.dashboard import router as dashboard_router
from backend.routers.agents import router as agents_router
from backend.routers.chat_prompt import chat_router, prompt_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    print("🚀 MedChain starting up...")
    
    # Initialize database
    await init_db(settings.database_url)
    
    # Initialize RAG
    try:
        await index_regulatory_rules()
    except Exception as e:
        print(f"⚠️ RAG indexing warning: {e}")
    
    print("✅ MedChain ready!")
    yield
    print("👋 MedChain shutting down...")

app = FastAPI(
    title="MedChain AI Platform",
    description="""
## MedChain - AI-Powered Pharmacy Operations Platform

A multi-agent system for intelligent pharmacy management across 10 stores.

### Key Features
- **SOMA Agent**: Strategic intelligence (demand forecasting, supplier optimization)
- **PULSE Agent**: Real-time operational monitoring (cold chain, stockouts)
- **5 MCP Servers**: Cold Chain, Inventory, Epidemiology, Workforce, Supply Chain
- **Authority Gate**: Human-in-the-loop for critical decisions
- **RAG**: Regulatory knowledge base (ChromaDB)
- **Prompt Lab**: Version-controlled AI prompts

### Roles
- `system_admin` - Full access + prompt lab
- `ops_manager` - All-store dashboards + approvals
- `compliance_lead` - Safety + regulatory
- `store_manager` - Single store operations
- `pharmacist` - Operational alerts

### Demo Login (no password)
Use `/auth/users` to see all users, then `/auth/login` with email.
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(agents_router)
app.include_router(chat_router)
app.include_router(prompt_router)

# Mount frontend directory for static files
# Ensure the path is absolute relative to the project root
frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
app.mount("/static", StaticFiles(directory=frontend_path), name="static")

@app.get("/ui", tags=["UI"])
async def serve_ui():
    """Serve the frontend index.html."""
    index_file = os.path.join(frontend_path, "index.html")
    return FileResponse(index_file)

@app.get("/", tags=["Health"])
async def root():
    return {
        "system": "MedChain AI Platform",
        "version": "1.0.0",
        "status": "operational",
        "agents": ["Orchestrator", "Planner", "Critic", "SOMA", "PULSE", "Authority Gate", "Action Executor"],
        "mcp_servers": ["ColdChain", "Inventory", "Epidemiology", "Workforce", "SupplyChain"],
        "docs": "/docs",
    }

@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "timestamp": __import__("datetime").datetime.utcnow().isoformat()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
