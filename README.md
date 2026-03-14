# MedChain AI Platform

**AI-Powered Pharmacy Operations** — Multi-agent system for 10 stores across India.

## 🏗️ Architecture
MedChain is an AI-powered multi-agent system designed for pharmaceutical operations across multiple pharmacy stores. It leverages a hierarchical agentic workflow to handle triggers, gather evidence via MCP servers, and make strategic or operational decisions with human oversight.

```mermaid
graph TD
    Trigger[Triggers: Temp Anomaly, Inventory, Sales, etc.] --> Orchestrator[Orchestrator Agent]
    Orchestrator --> Planner[Planner Agent]
    Planner --> MCP[MCP Servers Evidence Collection]
    
    subgraph "MCP Servers"
        S1[Cold Chain MCP]
        S2[Inventory MCP]
        S3[Epidemiology MCP]
        S4[Workforce MCP]
        S5[Supply Chain MCP]
    end
    
    Planner -.-> S1
    Planner -.-> S2
    Planner -.-> S3
    Planner -.-> S4
    Planner -.-> S5
    
    MCP --> Critic[Critic Agent]
    Critic --> Decision{Decision Node}
    
    Decision -- "Strategic" --> SOMA[SOMA Node]
    Decision -- "Operational" --> PULSE[PULSE Node]
    
    SOMA --> Rec[Recommendation Engine]
    PULSE --> Rec
    
    Rec --> AG[AUTHORITY GATE]
    
    AG -- "Auto-Execute" --> Executor[Action Executor]
    AG -- "Requires Review" --> Approval[Human Approval Needed]
    
    Approval --> Dashboard[Dashboard UI]
    Dashboard --> Executor
    
    Executor --> Audit[Audit Logs & Persistence]
```

## 📂 Codebase Modular Structure

### Structure Visualization
```text
medchain/
├── backend/
│   ├── agents/
│   │   └── workflow.py           # Multi-agent LangGraph workflow
│   ├── mcp_servers/
│   │   ├── client.py               # MCP client for tool execution
│   │   └── servers.py              # Implementation of 5 MCP servers
│   ├── memory/
│   │   └── memory_service.py       # Agent state & history persistence
│   ├── models/
│   │   └── database.py             # SQLAlchemy models & DB init
│   ├── rag/
│   │   └── rag_service.py          # ChromaDB & RAG integration
│   ├── routers/
│   │   ├── agents.py               # Scenario triggering & traces
│   │   ├── auth.py                 # RBAC & login endpoints
│   │   ├── chat_prompt.py          # Prompt Lab management
│   │   └── dashboard.py            # Dashboard data aggregation
│   ├── utils/
│   │   ├── auth.py                 # JWT & password utilities
│   │   └── config.py               # Pydantic settings & env vars
│   └── main.py                     # FastAPI entry point
├── frontend/
│   └── index.html                  # Unified SPA (Vue/Vanilla JS)
├── architecture.md                 # System architecture documentation
├── plan.md                         # Product requirements & roadmap
├── README.md                       # Quick start & project overview
└── start.sh                        # Automated startup script
```

## 🎭 Stakeholder Roles
The system enforces a strict hierarchy:
1. **System Admin**: Platform monitoring, prompt lab management, MCP config.
2. **Operations Manager (HQ)**: Multi-store analytics, approval of large reorders/transfers.
3. **Compliance Lead**: Drug safety, cold chain breach investigation, quarantine approvals.
4. **Store Manager**: Local store operations, local alert response.
5. **Pharmacist**: Frontline handling, verifying sensor alerts.

## 🚀 Quick Start
```bash
# 1. Set your Gemini API key in .env
# 2. pip install -r requirements.txt
# 3. bash start.sh
# 4. Open frontend/index.html in browser
```

## 🔑 Login (no password)
- `admin@medchain.com` — System Admin
- `ops@medchain.com` — Operations Manager
- `compliance@medchain.com` — Compliance Lead
- `manager.s101@medchain.com` — Store Manager S101
- `pharmacist.s101@medchain.com` — Pharmacist S101

## 📝 Escalation Agent Note
Escalation is handled inside the Authority Gate, not as a separate agent. This keeps the pipeline clean. Add a dedicated Escalation Agent if you need SLA timers, multi-hop chains, or external notification systems.
