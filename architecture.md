# MedChain AI Platform Architecture

## Overview
MedChain is an AI-powered multi-agent system designed for pharmaceutical operations across multiple pharmacy stores. It leverages a hierarchical agentic workflow to handle triggers, gather evidence via MCP servers, and make strategic or operational decisions with human oversight.

## System Architecture Diagram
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

## Codebase Modular Structure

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

### 1. Backend (FastAPI Application)
Located in `backend/`, the backend handles the core logic, API endpoints, and agent coordination.

- **`main.py`**: The entry point of the FastAPI application. It initializes the app, handles CORS, and includes all routers.
- **`agents/`**:
    - `workflow.py`: Contains the LangGraph implementation of the multi-agent workflow (Orchestrator, Planner, Critic, SOMA, PULSE, and the Authority Gate).
- **`routers/`**:
    - `auth.py`: Handles user authentication and role-based access control.
    - `dashboard.py`: Provides data for the various dashboards (Store Ops, System Flow, etc.).
    - `agents.py`: API endpoints for triggering scenarios and viewing agent traces.
    - `chat_prompt.py`: Manages the Prompt Lab features (creating, versioning, and testing prompts).
- **`mcp_servers/`**:
    - `servers.py`: Implements the 5 core MCP (Model Context Protocol) servers that provide tools for Inventory, Cold Chain, etc.
    - `client.py`: The MCP client used by the Planner agent to call tools across different servers.
- **`models/`**: Defines the database schema (SQLAlchemy/SQLModel) for users, stores, inventory, logs, and prompt versions.
- **`utils/`**: Configuration management (`config.py`) and miscellaneous utilities.
- **`memory/`**: Implementation of agent state and conversation memory.
- **`rag/`**: Vector store integration (ChromaDB) for retrieval-augmented generation.

### 2. Frontend (Single Page Application)
Located in `frontend/`, it provides the visualization layer for all stakeholders.

- **`index.html`**: A comprehensive single-file application containing:
    - **UI Components**: Dashboards for System Flow, Store Operations, Inter-Store Intelligence, and Prompt Lab.
    - **Logic**: Vanilla JavaScript for handling real-time updates, API calls, and state management.
    - **Styling**: Modern, premium CSS with dark mode support and responsive design.

### 3. Data & Persistence
- **`medchain.db`**: Primary SQLite database for relational data.
- **`custom_scenarios.json`**: Persistence for custom test scenarios created via the UI.
- **`chroma_db/`**: Vector database for AI context and historical decision traces.

## Multi-Agent Workflow Details

### 1. Orchestrator Agent
Acts as the supervisor. It ingests events (triggers), manages the overall state, and logs the execution trace.

### 2. Planner Agent
Breaks down the problem identified by the Orchestrator. It selects the appropriate MCP tools needed to gather evidence.

### 3. Critic Agent
A quality control layer that validates the gathered evidence, detects potential hallucinations, and decides whether the scenario requires **SOMA** (Strategic Reasoning) or **PULSE** (Operational Action).

### 4. SOMA (Strategic Operational Management Agent)
Focused on long-term intelligence, such as demand forecasting, inventory optimization across stores, and supplier ranking.

### 5. PULSE (Proactive Unified Logistics & Safety Engine)
Focused on real-time operational issues like cold chain breaches, immediate stockouts, and staff shortages.

### 6. Authority Gate
The core reliability component. It evaluates the risk and regulatory impact of an agent's recommendation.
- **Automated**: Low-risk actions (e.g., small reorders) are executed immediately.
- **Human-in-the-loop**: High-risk actions (e.g., drug quarantine, large reorders) are stayed for human approval via the Dashboard.

## Stakeholder Roles
The system enforces a strict hierarchy:
1. **System Admin**: Platform monitoring, prompt lab management, MCP config.
2. **Operations Manager (HQ)**: Multi-store analytics, approval of large reorders/transfers.
3. **Compliance Lead**: Drug safety, cold chain breach investigation, quarantine approvals.
4. **Store Manager**: Local store operations, local alert response.
5. **Pharmacist**: Frontline handling, verifying sensor alerts.
