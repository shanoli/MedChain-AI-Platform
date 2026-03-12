# MedChain AI Platform

**AI-Powered Pharmacy Operations** — Multi-agent system for 10 stores across India.

## Architecture
```
Triggers → Orchestrator → Planner → 5 MCP Servers → Critic
                                                        ↓
                                              SOMA (Strategic) | PULSE (Operational)
                                                        ↓
                                               AUTHORITY GATE
                                              ↙             ↘
                                         Auto-Execute    Human Approval
                                                        ↓
                                         Action Executor + Dashboard + Audit
```

## Quick Start
```bash
# 1. Set your Gemini API key in .env
# 2. pip install -r requirements.txt
# 3. bash start.sh
# 4. Open frontend/index.html in browser
```

## Login (no password)
- admin@medchain.com — System Admin
- ops@medchain.com — Operations Manager
- compliance@medchain.com — Compliance Lead
- manager.s101@medchain.com — Store Manager S101
- pharmacist.s101@medchain.com — Pharmacist S101

## Escalation Agent Note
Escalation is handled inside the Authority Gate, not as a separate agent.
This keeps the pipeline clean. Add a dedicated Escalation Agent if you need
SLA timers, multi-hop chains, or external notification systems.
