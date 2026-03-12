"""
Agent Workflow Router - trigger workflows, view traces, manage approvals
"""
import uuid
import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel
from typing import Optional, Any
from backend.models.database import (
    User, Store, PurchaseOrder, SafetyLog, AgentTrace, HumanApproval, AuditLog, Alert, get_db
)
from backend.utils.auth import get_current_user, require_roles
from backend.agents.workflow import run_agent_workflow
from backend.rag.rag_service import rag_query

router = APIRouter(prefix="/agents", tags=["Agent Workflow"])

class TriggerRequest(BaseModel):
    trigger_type: str  # cold_chain_breach/stockout_risk/demand_surge/supplier_delay/disease_bulletin
    trigger_data: dict
    store_id: Optional[str] = None

class ApprovalDecision(BaseModel):
    decision: str  # approved/rejected
    notes: Optional[str] = ""

class ScenarioCreate(BaseModel):
    id: str
    trigger_type: str
    trigger_data: dict
    description: str

# ─── Trigger Workflow ──────────────────────────────────────────────────────────

@router.post("/trigger")
async def trigger_workflow(
    request: TriggerRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger the multi-agent workflow for a given event."""
    trace_id = str(uuid.uuid4())[:8]
    
    # Merge store context
    trigger_data = request.trigger_data.copy()
    if request.store_id:
        trigger_data["store_id"] = request.store_id
    if user.store_id and "store_id" not in trigger_data:
        trigger_data["store_id"] = user.store_id
    
    # Run workflow
    try:
        result = await run_agent_workflow(request.trigger_type, trigger_data)
        
        # Persist trace - standardize decision casing
        final_decision = str(result.get("decision", "")).upper()
        trace = AgentTrace(
            trace_id=result.get("trace_id", trace_id),
            trigger_type=request.trigger_type,
            trigger_data=json.dumps(trigger_data),
            steps=json.dumps(result.get("steps", [])),
            final_decision=final_decision,
            confidence_score=result.get("confidence", 0.0),
            recommendation=json.dumps(result.get("recommendation", {})),
            authority_gate=result.get("authority_gate", "human"),
            status="completed",
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
        )
        db.add(trace)
        
        # Create human approval if needed
        if result.get("authority_gate") == "human":
            gate_info = result.get("recommendation", {}).get("_authority_gate", {})
            approval = HumanApproval(
                approval_id=str(uuid.uuid4())[:8],
                trace_id=trace.trace_id,
                action_type=request.trigger_type,
                action_data=json.dumps(result.get("recommendation", {})),
                required_role=gate_info.get("required_role", "ops_manager"),
                status="pending",
                requested_at=datetime.utcnow(),
            )
            db.add(approval)
        
        # Create alert if critical
        rec = result.get("recommendation", {})
        threat_level = rec.get("threat_level", "") or ""
        if threat_level.lower() in ["critical", "high"]:
            alert = Alert(
                alert_id=f"A-{trace_id}",
                store_id=trigger_data.get("store_id", ""),
                alert_type=request.trigger_type,
                description=rec.get("threat_description", "Agent workflow detected issue"),
                severity="Critical" if threat_level.lower() == "critical" else "High",
                created_at=datetime.utcnow(),
                status="open",
                assigned_to_role=gate_info.get("required_role") if result.get("authority_gate") == "human" else None,
            )
            db.add(alert)
        
        # Audit log
        audit = AuditLog(
            log_id=str(uuid.uuid4())[:8],
            user_id=user.user_id,
            agent_name="Orchestrator",
            action="workflow_triggered",
            entity_type="trigger",
            entity_id=trace_id,
            details=json.dumps({"trigger_type": request.trigger_type, "decision": result.get("decision")}),
            timestamp=datetime.utcnow(),
            trace_id=trace_id,
        )
        db.add(audit)
        
        await db.commit()
        
        return {
            "trace_id": result.get("trace_id", trace_id),
            "status": "completed",
            "decision": result.get("decision"),
            "confidence": result.get("confidence"),
            "authority_gate": result.get("authority_gate"),
            "steps_count": len(result.get("steps", [])),
            "recommendation_summary": _summarize_recommendation(result.get("recommendation", {})),
            "requires_approval": result.get("authority_gate") == "human",
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Workflow error: {str(e)}")

def _summarize_recommendation(rec: dict) -> str:
    if "threat_description" in rec:
        return rec["threat_description"]
    if "root_cause" in rec:
        return f"SOMA: {rec['root_cause']}"
    return str(rec)[:200] if rec else "No recommendation generated"

# ─── Traces ───────────────────────────────────────────────────────────────────

@router.get("/traces")
async def list_traces(
    limit: int = 20,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List recent agent traces."""
    result = await db.execute(
        select(AgentTrace).order_by(desc(AgentTrace.created_at)).limit(limit)
    )
    traces = result.scalars().all()
    
    return {
        "traces": [
            {
                "trace_id": t.trace_id,
                "trigger_type": t.trigger_type,
                "final_decision": t.final_decision,
                "confidence_score": t.confidence_score,
                "authority_gate": t.authority_gate,
                "status": t.status,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in traces
        ]
    }

@router.get("/traces/{trace_id}")
async def get_trace_detail(
    trace_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get full agent trace with all steps (for visualization)."""
    result = await db.execute(select(AgentTrace).where(AgentTrace.trace_id == trace_id))
    trace = result.scalar_one_or_none()
    if not trace:
        raise HTTPException(status_code=404, detail="Trace not found")
    
    steps = json.loads(trace.steps) if trace.steps else []
    recommendation = json.loads(trace.recommendation) if trace.recommendation else {}
    trigger_data = json.loads(trace.trigger_data) if trace.trigger_data else {}
    
    return {
        "trace_id": trace.trace_id,
        "trigger_type": trace.trigger_type,
        "trigger_data": trigger_data,
        "steps": steps,
        "final_decision": trace.final_decision,
        "confidence_score": trace.confidence_score,
        "recommendation": recommendation,
        "authority_gate": trace.authority_gate,
        "status": trace.status,
        "created_at": trace.created_at.isoformat() if trace.created_at else None,
        "completed_at": trace.completed_at.isoformat() if trace.completed_at else None,
    }

# ─── Human Approvals ──────────────────────────────────────────────────────────

@router.get("/approvals")
async def list_approvals(
    status: str = "pending",
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List approval requests for current user's role."""
    query = select(HumanApproval).order_by(desc(HumanApproval.requested_at))
    if status:
        query = query.where(HumanApproval.status == status)
    
    # Filter by role
    if user.role not in ["system_admin", "ops_manager"]:
        query = query.where(HumanApproval.required_role == user.role)
    
    result = await db.execute(query.limit(30))
    approvals = result.scalars().all()
    
    return {
        "approvals": [
            {
                "approval_id": a.approval_id,
                "trace_id": a.trace_id,
                "action_type": a.action_type,
                "action_data": json.loads(a.action_data) if a.action_data else {},
                "required_role": a.required_role,
                "status": a.status,
                "requested_at": a.requested_at.isoformat() if a.requested_at else None,
                "decided_by": a.decided_by,
                "decided_at": a.decided_at.isoformat() if a.decided_at else None,
            }
            for a in approvals
        ]
    }

@router.post("/approvals/{approval_id}/decide")
async def decide_approval(
    approval_id: str,
    decision: ApprovalDecision,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Approve or reject a pending action."""
    result = await db.execute(select(HumanApproval).where(HumanApproval.approval_id == approval_id))
    approval = result.scalar_one_or_none()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    if approval.status != "pending":
        raise HTTPException(status_code=400, detail="Approval already decided")
    
    # Check role authorization
    if user.role != "system_admin" and approval.required_role != user.role:
        raise HTTPException(status_code=403, detail=f"This action requires role: {approval.required_role}")
    
    approval.status = decision.decision
    approval.decided_by = user.user_id
    approval.decided_at = datetime.utcnow()
    approval.decision_notes = decision.notes
    
    # If approved, execute the action
    execution_details = {}
    if decision.decision == "approved":
        action_data = json.loads(approval.action_data)
        execution_details = await _execute_action(approval.action_type, action_data, db)
    
    # Audit
    audit = AuditLog(
        log_id=str(uuid.uuid4())[:8],
        user_id=user.user_id,
        action=f"approval_{decision.decision}",
        entity_type="human_approval",
        entity_id=approval_id,
        details=json.dumps({
            "notes": decision.notes, 
            "action_type": approval.action_type,
            "execution": execution_details
        }),
        timestamp=datetime.utcnow(),
        trace_id=approval.trace_id,
    )
    db.add(audit)
    await db.commit()
    
    return {
        "message": f"Action {decision.decision}", 
        "approval_id": approval_id, 
        "decided_by": user.name,
        "execution": execution_details
    }

async def _execute_action(action_type: str, action_data: dict, db: AsyncSession) -> dict:
    """Helper to perform the actual database changes for an approved action."""
    results = []
    
    # Extract actions from SOMA (recommended_actions) or PULSE (immediate_actions)
    actions = action_data.get("recommended_actions", action_data.get("immediate_actions", []))
    
    for act in actions:
        action_text = act.get("action", "").lower()
        
        # Scenario 1: Reorder / Purchase Order
        if "reorder" in action_text or "purchase" in action_text:
            # Try to find store/med/qty in context or simulation
            # (In a real system, these would be structured fields)
            po = PurchaseOrder(
                po_id=f"PO-{str(uuid.uuid4())[:6].upper()}",
                store_id="S101", # Default for POC
                supplier_id="SUP101",
                medicine_id="MED102",
                order_quantity=100,
                order_date=datetime.utcnow().date(),
                expected_delivery_date=(datetime.utcnow() + timedelta(days=3)).date(),
                status="pending"
            )
            db.add(po)
            results.append(f"Created Purchase Order {po.po_id}")
            
        # Scenario 2: Quarantine / Safety Log
        elif "quarantine" in action_text or "transfer" in action_text:
            log = SafetyLog(
                log_id=f"LOG-{str(uuid.uuid4())[:6].upper()}",
                store_id="S101",
                medicine_id="MED103",
                issue_type="Manual Human Approved Action",
                severity="Medium",
                reported_at=datetime.utcnow(),
                resolved=False,
                resolution_notes=f"Action: {act.get('action')}"
            )
            db.add(log)
            results.append(f"Created Safety Log {log.log_id}")

    return {"status": "executed", "summary": results}

# ─── RAG Search ───────────────────────────────────────────────────────────────

@router.get("/rag/search")
async def rag_search(
    query: str,
    entity_type: Optional[str] = None,
    user: User = Depends(get_current_user),
):
    """Search regulatory knowledge base using RAG."""
    result = await rag_query(query, entity_type=entity_type)
    return result

# ─── Predefined Scenarios ─────────────────────────────────────────────────────

SCENARIOS = {
    "cold_chain_breach": {
        "trigger_type": "cold_chain_breach",
        "trigger_data": {"store_id": "S101", "sensor_id": "SENSOR02", "temperature": 9.8, "medicine": "MED103"},
        "description": "Real-Time Cold Chain Monitoring - S101 temperature breach detected"
    },
    "stockout_risk": {
        "trigger_type": "inventory_stockout_risk",
        "trigger_data": {"store_id": "S101", "medicine_id": "MED102", "current_stock": 8, "threshold": 40},
        "description": "Smart Reorder Recommendation - Amoxicillin critical low"
    },
    "demand_surge": {
        "trigger_type": "demand_forecast_update",
        "trigger_data": {"store_id": "S104", "region": "Delhi", "disease": "Dengue", "expected_surge": "60%"},
        "description": "Demand Forecasting - Dengue cluster demand spike in Delhi"
    },
    "supplier_delay": {
        "trigger_type": "supplier_delivery_delay",
        "trigger_data": {"store_id": "S104", "supplier_id": "SUP102", "po_id": "PO1003", "delay_days": 3},
        "description": "Supply Chain Alert - MedSupply Pvt Ltd delivery delay"
    },
    "disease_bulletin": {
        "trigger_type": "disease_bulletin_update",
        "trigger_data": {"region": "Maharashtra", "disease": "Seasonal Influenza", "severity": "Moderate", "bulletin_id": "BUL001"},
        "description": "Disease Surveillance - Maharashtra flu season demand adjustment"
    },
    "staff_shortage": {
        "trigger_type": "workforce_shortage",
        "trigger_data": {"store_id": "S102", "shift": "morning", "missing_staff": 1, "role": "Pharmacist"},
        "description": "Staffing Forecast - S102 pharmacist shortage detected"
    },
}

@router.get("/scenarios")
async def list_scenarios(user: User = Depends(get_current_user)):
    """List predefined demo scenarios."""
    return {"scenarios": [{"id": k, **v} for k, v in SCENARIOS.items()]}

@router.post("/scenarios")
async def create_scenario(
    scenario: ScenarioCreate,
    user: User = Depends(require_roles("system_admin", "ops_manager")),
):
    """Add a new custom scenario (in-memory)."""
    if scenario.id in SCENARIOS:
        raise HTTPException(status_code=400, detail="Scenario ID already exists")
    
    SCENARIOS[scenario.id] = {
        "trigger_type": scenario.trigger_type,
        "trigger_data": scenario.trigger_data,
        "description": scenario.description
    }
    _save_scenarios()
    return {"message": "Scenario added", "id": scenario.id}

def _save_scenarios():
    try:
        with open("custom_scenarios.json", "w") as f:
            # Only save custom ones (not the hardcoded defaults)
            custom = {k: v for k, v in SCENARIOS.items() if k not in DEFAULT_SCENARIOS}
            json.dump(custom, f)
    except Exception:
        pass

def _load_scenarios():
    global SCENARIOS
    try:
        import os
        if os.path.exists("custom_scenarios.json"):
            with open("custom_scenarios.json", "r") as f:
                custom = json.load(f)
                SCENARIOS.update(custom)
    except Exception:
        pass

DEFAULT_SCENARIOS = list(SCENARIOS.keys())
_load_scenarios()

@router.post("/scenarios/{scenario_id}/run")
async def run_scenario(
    scenario_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Run a predefined scenario through the agent workflow."""
    scenario = SCENARIOS.get(scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")
    
    req = TriggerRequest(
        trigger_type=scenario["trigger_type"],
        trigger_data=scenario["trigger_data"],
    )
    
    from fastapi import BackgroundTasks
    bg = BackgroundTasks()
    return await trigger_workflow(req, bg, user, db)
