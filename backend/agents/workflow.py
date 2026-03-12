"""
MedChain Multi-Agent System
- Orchestrator → Planner → MCP Evidence → Critic → SOMA/PULSE → Authority Gate → Action Executor
- Built on LangChain + LangGraph
- Uses Gemini for all AI reasoning
"""
import os
print(f"🔍 LangSmith Tracing: {os.getenv('LANGCHAIN_TRACING_V2', 'false')}")
print(f"🔍 LangSmith Project: {os.getenv('LANGCHAIN_PROJECT', 'N/A')}")

import asyncio
import json
import uuid
from datetime import datetime
from typing import Any, Optional, TypedDict, Literal
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END
from backend.utils.config import settings
from backend.mcp_servers.client import call_tool, call_tools_batch, get_all_tools_schema
from backend.models.database import get_db, PromptVersion
from sqlalchemy import select, and_

# ─── Agent State ─────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    trace_id: str
    trigger_type: str
    trigger_data: dict
    steps: list  # agent trace steps
    evidence: dict  # collected MCP evidence
    critic_output: dict
    decision: str  # SOMA / PULSE
    confidence: float
    recommendation: dict
    authority_gate: str  # system / human
    action_result: dict
    final_status: str
    error: Optional[str]

# ─── LLM Client ──────────────────────────────────────────────────────────────

def get_llm():
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=0.3,
    )

async def llm_call(system_prompt: str, user_content: str) -> str:
    """Async LLM call via Gemini."""
    llm = get_llm()
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_content),
    ]
    response = await llm.ainvoke(messages)
    return response.content

def safe_json_parse(text: str) -> dict:
    """Extract JSON from LLM response, handling markdown code blocks."""
    try:
        # Try direct parse
        return json.loads(text)
    except json.JSONDecodeError:
        # Try extracting from markdown blocks
        import re
        match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except Exception:
                pass
        # Try finding first { ... }
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                pass
        return {"raw_response": text}

async def get_deployed_prompt(category: str, fallback: str) -> str:
    """Fetch the currently deployed prompt for a category from the database."""
    try:
        async for db in get_db():
            result = await db.execute(
                select(PromptVersion.content).where(
                    and_(PromptVersion.category == category, PromptVersion.is_deployed == True)
                )
            )
            content = result.scalar_one_or_none()
            return content if content else fallback
    except Exception:
        return fallback

# ─── Agent Nodes ─────────────────────────────────────────────────────────────

async def orchestrator_node(state: AgentState) -> AgentState:
    """Orchestrator: intake trigger, classify, route."""
    step_start = datetime.now().isoformat()
    
    prompt_template = await get_deployed_prompt("orchestrator", """You are the MedChain Orchestrator Agent. Classify the incoming trigger and plan the workflow.
    
Respond ONLY with valid JSON:
{
  "event_type": "<inventory|cold_chain|demand|supply|workforce|compliance|chat>",
  "priority": "<low|medium|high|critical>",
  "affected_stores": ["store_ids"],
  "routing": "<SOMA|PULSE>",
  "mcp_tools_needed": ["tool_name_1", "tool_name_2"],
  "reasoning": "brief explanation"
}""")
    
    user_content = f"""Trigger Type: {state['trigger_type']}
Trigger Data: {json.dumps(state['trigger_data'], indent=2)}

Available MCP tools: {json.dumps([t['name'] for t in get_all_tools_schema()])}"""
    
    raw = await llm_call(prompt_template, user_content)
    result = safe_json_parse(raw)
    
    state["steps"].append({
        "agent": "Orchestrator",
        "timestamp": step_start,
        "input": {"trigger_type": state["trigger_type"]},
        "output": result,
        "duration_ms": round((datetime.now() - datetime.fromisoformat(step_start)).total_seconds() * 1000),
    })
    
    # Store orchestrator decision in trigger_data for planner
    state["trigger_data"]["_orchestrator"] = result
    return state

async def planner_node(state: AgentState) -> AgentState:
    """Planner: select exact MCP tools and build evidence collection plan."""
    step_start = datetime.now().isoformat()
    orchestrator_out = state["trigger_data"].get("_orchestrator", {})
    
    prompt_template = await get_deployed_prompt("planner", """You are the MedChain Planner Agent. Build an evidence collection plan.

Given the orchestrator's analysis, decide EXACTLY which MCP tools to call with which parameters.

Respond ONLY with valid JSON:
{
  "plan_summary": "what we're investigating",
  "tool_calls": [
    {"tool": "tool_name", "args": {"param": "value"}},
    ...
  ],
  "evidence_needed": ["description of what each tool provides"]
}""")
    
    user_content = f"""Trigger: {state['trigger_type']}
Data: {json.dumps(state['trigger_data'], indent=2)}
Orchestrator routing: {json.dumps(orchestrator_out)}

Available tools with schemas:
{json.dumps(get_all_tools_schema(), indent=2)}"""
    
    raw = await llm_call(prompt_template, user_content)
    plan = safe_json_parse(raw)
    
    state["steps"].append({
        "agent": "Planner",
        "timestamp": step_start,
        "input": {"orchestrator_output": orchestrator_out},
        "output": plan,
        "duration_ms": round((datetime.now() - datetime.fromisoformat(step_start)).total_seconds() * 1000),
    })
    
    # Execute the planned tool calls
    tool_calls = plan.get("tool_calls", [])
    if tool_calls:
        evidence_results = await call_tools_batch(tool_calls)
        evidence = {r["tool"]: r["result"] for r in evidence_results}
    else:
        # Fallback: call basic tools based on trigger type
        evidence = {}
        trigger = state["trigger_type"]
        store_id = state["trigger_data"].get("store_id", "S101")
        
        if "cold_chain" in trigger or "temperature" in trigger:
            evidence["temperature_logs"] = await call_tool("temperature_logs", store_id=store_id)
            evidence["cold_chain_breach"] = await call_tool("cold_chain_breach", store_id=store_id)
        elif "inventory" in trigger or "stockout" in trigger:
            evidence["store_inventory"] = await call_tool("store_inventory", store_id=store_id)
            evidence["stockout_risk"] = await call_tool("stockout_risk", store_id=store_id)
        elif "demand" in trigger or "disease" in trigger:
            evidence["disease_bulletin"] = await call_tool("disease_bulletin")
            evidence["store_inventory"] = await call_tool("store_inventory", store_id=store_id)
        else:
            evidence["store_inventory"] = await call_tool("store_inventory", store_id=store_id)
    
    state["evidence"] = evidence
    
    state["steps"].append({
        "agent": "MCP Evidence Collector",
        "timestamp": datetime.now().isoformat(),
        "input": {"tool_calls": tool_calls},
        "output": {"tools_called": list(evidence.keys()), "evidence_count": len(evidence)},
        "evidence_preview": {k: str(v)[:200] for k, v in evidence.items()},
    })
    
    return state

async def critic_node(state: AgentState) -> AgentState:
    """Critic: validate evidence, score confidence, decide SOMA vs PULSE."""
    step_start = datetime.now().isoformat()
    
    prompt_template = await get_deployed_prompt("critic", """You are the MedChain Critic Agent. Your role is rigorous quality control.

Evaluate the evidence and decide on routing. Be critical - flag gaps and uncertainty.

Respond ONLY with valid JSON:
{
  "evidence_completeness": 85,
  "confidence_score": 0.82,
  "data_gaps": ["list of missing data"],
  "hallucination_flags": ["any suspicious findings"],
  "decision": "SOMA or PULSE",
  "decision_reasoning": "why SOMA (strategic) or PULSE (real-time operational)",
  "key_findings": ["most important evidence items"],
  "risk_level": "low|medium|high|critical"
}""")
    
    user_content = f"""Trigger: {state['trigger_type']}
Original data: {json.dumps(state['trigger_data'], indent=2)}
Evidence collected: {json.dumps(state['evidence'], indent=2)}

SOMA = for strategic decisions (demand forecasting, cross-store balancing, supplier optimization)
PULSE = for real-time operational threats (cold chain breach, immediate stockout, safety incident)"""
    
    raw = await llm_call(prompt_template, user_content)
    critic_output = safe_json_parse(raw)
    
    state["critic_output"] = critic_output
    state["decision"] = critic_output.get("decision", "PULSE")
    state["confidence"] = float(critic_output.get("confidence_score", 0.7))
    
    state["steps"].append({
        "agent": "Critic",
        "timestamp": step_start,
        "input": {"evidence_keys": list(state["evidence"].keys())},
        "output": critic_output,
        "duration_ms": round((datetime.now() - datetime.fromisoformat(step_start)).total_seconds() * 1000),
    })
    
    return state

def route_decision(state: AgentState) -> Literal["soma", "pulse"]:
    """Router: direct to SOMA or PULSE based on critic decision."""
    decision = str(state.get("decision", "")).upper()
    return "soma" if decision == "SOMA" else "pulse"

async def soma_node(state: AgentState) -> AgentState:
    """SOMA: Strategic Intelligence Agent."""
    step_start = datetime.now().isoformat()
    
    prompt_template = await get_deployed_prompt("soma", """You are SOMA, MedChain's Strategic Intelligence Agent.
You provide evidence-based strategic recommendations. No generic advice - cite specific data.

Respond ONLY with valid JSON:
{
  "analysis_type": "strategic",
  "root_cause": "identified root cause with evidence",
  "demand_forecast": {
    "7_day": "quantity or percentage change",
    "14_day": "quantity or percentage change",
    "30_day": "quantity or percentage change"
  },
  "cross_store_impact": ["stores affected and how"],
  "recommended_actions": [
    {
      "action": "specific action",
      "priority": "high|medium|low",
      "quantity_multiplier": 1.5,
      "rationale": "evidence-based reason",
      "requires_approval": false
    }
  ],
  "escalate": false,
  "escalation_reason": "if escalate is true, explain why human intervention is needed",
  "supplier_recommendation": "specific supplier guidance",
  "confidence": 0.85,
  "evidence_citations": ["specific data points used"]
}""")
    
    user_content = f"""Trigger: {state['trigger_type']}
Evidence: {json.dumps(state['evidence'], indent=2)}
Critic findings: {json.dumps(state['critic_output'], indent=2)}
Store context: {json.dumps(state['trigger_data'], indent=2)}"""
    
    raw = await llm_call(prompt_template, user_content)
    soma_output = safe_json_parse(raw)
    
    state["steps"].append({
        "agent": "SOMA",
        "timestamp": step_start,
        "output": soma_output,
        "duration_ms": round((datetime.now() - datetime.fromisoformat(step_start)).total_seconds() * 1000),
    })
    
    state["recommendation"] = soma_output
    return state

async def pulse_node(state: AgentState) -> AgentState:
    """PULSE: Real-Time Operational Agent."""
    step_start = datetime.now().isoformat()
    
    prompt_template = await get_deployed_prompt("pulse", """You are PULSE, MedChain's Real-Time Operational Agent.
You handle immediate operational threats. Speed and precision are critical.

Respond ONLY with valid JSON:
{
  "analysis_type": "operational",
  "threat_level": "low|medium|high|critical",
  "threat_description": "specific threat with evidence",
  "immediate_actions": [
    {
      "action": "specific immediate action",
      "timeline": "within X minutes/hours",
      "responsible_role": "pharmacist|store_manager|compliance_lead|ops_manager",
      "evidence": "data supporting this action"
    }
  ],
  "notifications_required": ["roles to notify"],
  "containment_steps": ["ordered list of containment actions"],
  "patient_safety_risk": "low|medium|high|critical",
  "regulatory_notification_required": false,
  "escalate": false,
  "escalation_reason": "if escalate is true, explain why human intervention is needed",
  "confidence": 0.88,
  "evidence_citations": ["specific data used"]
}""")
    
    user_content = f"""Alert: {state['trigger_type']}
Evidence: {json.dumps(state['evidence'], indent=2)}
Critic findings: {json.dumps(state['critic_output'], indent=2)}
Context: {json.dumps(state['trigger_data'], indent=2)}"""
    
    raw = await llm_call(prompt_template, user_content)
    pulse_output = safe_json_parse(raw)
    
    state["steps"].append({
        "agent": "PULSE",
        "timestamp": step_start,
        "output": pulse_output,
        "duration_ms": round((datetime.now() - datetime.fromisoformat(step_start)).total_seconds() * 1000),
    })
    
    state["recommendation"] = pulse_output
    return state

async def authority_gate_node(state: AgentState) -> AgentState:
    """Authority Gate: determine if system auto-acts or human approval needed."""
    rec = state.get("recommendation", {})
    trigger_data = state.get("trigger_data", {})
    
    # Extract max multiplier from recommended actions
    actions = rec.get("recommended_actions", rec.get("immediate_actions", []))
    max_multiplier = max((a.get("quantity_multiplier", 1.0) for a in actions if isinstance(a, dict)), default=1.0)
    
    # Check regulatory flags
    regulatory_action = rec.get("regulatory_notification_required", False)
    patient_safety_risk = rec.get("patient_safety_risk", "low")
    threat_level = rec.get("threat_level", "low")
    requires_approval_any = any(a.get("requires_approval", False) for a in actions if isinstance(a, dict))
    
    # Authority gate rules
    manual_escalation = rec.get("escalate", False)
    
    if manual_escalation or max_multiplier >= 3.0 or regulatory_action or patient_safety_risk == "critical" or requires_approval_any:
        gate = "human"
        required_role = "ops_manager"
        if regulatory_action or patient_safety_risk == "critical":
            required_role = "compliance_lead"
        
        if manual_escalation:
            gate_reason = f"Manual escalation requested by agent: {rec.get('escalation_reason', 'Uncertainty/High Risk')}"
        else:
            gate_reason = f"Quantity multiplier {max_multiplier:.1f}x OR regulatory/safety flag requires human approval"
    elif threat_level == "critical":
        gate = "human"
        required_role = "compliance_lead"
        gate_reason = "Critical threat level requires human authorization"
    else:
        gate = "system"
        required_role = None
        gate_reason = f"Within automation limits (multiplier {max_multiplier:.1f}x, no regulatory flags)"
    
    state["authority_gate"] = gate
    
    # LLM Critique for Authority Gate Justification
    gate_critique_prompt = f"""You are the MedChain Authority Gate Critique Agent. 
Your task is to review the proposed recommendation and the safety parameters, then provide a rigorous justification for whether this should be handled automatically by the system or requires a Human Operations Manager's approval.

Safety Parameters:
- Max Quantity Multiplier: {max_multiplier} (Limit: 3.0x)
- Regulatory Flag: {regulatory_action}
- Patient Safety Risk: {patient_safety_risk}
- Threat Level: {threat_level}

Recommendation:
{json.dumps(rec, indent=2)}

Decision reached by rules: {gate.upper()}

Justify this decision with specific evidence from the recommendation and safety parameters.
Respond in JSON format:
{{
  "justification": "Detailed reasoning explaining why this is {gate} level",
  "evidence_points": ["point 1", "point 2"],
  "safety_review": "Assessment of safety risk"
}}"""

    try:
        raw_critique = await llm_call(gate_critique_prompt, "Review the gate decision.")
        critique_result = safe_json_parse(raw_critique)
    except Exception as e:
        critique_result = {"justification": f"Rule-based decision: {gate_reason}", "evidence_points": [], "error": str(e)}

    state["recommendation"]["_authority_gate"] = {
        "decision": gate,
        "required_role": required_role,
        "reason": gate_reason,
        "justification": critique_result.get("justification"),
        "evidence_points": critique_result.get("evidence_points", []),
        "quantity_multiplier": max_multiplier,
        "regulatory_flag": regulatory_action,
    }
    
    state["steps"].append({
        "agent": "Authority Gate Critique",
        "timestamp": datetime.now().isoformat(),
        "output": {
            "decision": gate,
            "required_role": required_role,
            "justification": critique_result.get("justification"),
            "evidence": critique_result.get("evidence_points"),
            "max_quantity_multiplier": max_multiplier,
        },
    })
    
    return state

async def action_executor_node(state: AgentState) -> AgentState:
    """Action Executor: log decisions, create alerts, record actions."""
    rec = state.get("recommendation", {})
    gate = state.get("authority_gate", "human")
    
    actions_taken = []
    
    if gate == "system":
        # Auto-execute within limits
        actions = rec.get("recommended_actions", rec.get("immediate_actions", []))
        for action in actions[:3]:  # Limit auto-actions
            if isinstance(action, dict):
                actions_taken.append({
                    "type": "system_executed",
                    "action": action.get("action", ""),
                    "timestamp": datetime.now().isoformat(),
                    "status": "executed",
                })
    else:
        actions_taken.append({
            "type": "awaiting_human_approval",
            "required_role": rec.get("_authority_gate", {}).get("required_role"),
            "timestamp": datetime.now().isoformat(),
            "status": "pending_approval",
        })
    
    state["action_result"] = {
        "gate_decision": gate,
        "actions_taken": actions_taken,
        "alert_generated": True,
        "notification_sent_to": rec.get("notifications_required", []),
        "trace_id": state["trace_id"],
    }
    
    state["final_status"] = "completed"
    
    state["steps"].append({
        "agent": "Action Executor",
        "timestamp": datetime.now().isoformat(),
        "output": state["action_result"],
    })
    
    return state

# ─── Build LangGraph Workflow ─────────────────────────────────────────────────

def build_agent_graph():
    workflow = StateGraph(AgentState)
    
    workflow.add_node("orchestrator", orchestrator_node)
    workflow.add_node("planner", planner_node)
    workflow.add_node("critic", critic_node)
    workflow.add_node("soma", soma_node)
    workflow.add_node("pulse", pulse_node)
    workflow.add_node("authority_gate", authority_gate_node)
    workflow.add_node("action_executor", action_executor_node)
    
    workflow.set_entry_point("orchestrator")
    workflow.add_edge("orchestrator", "planner")
    workflow.add_edge("planner", "critic")
    workflow.add_conditional_edges("critic", route_decision, {"soma": "soma", "pulse": "pulse"})
    workflow.add_edge("soma", "authority_gate")
    workflow.add_edge("pulse", "authority_gate")
    workflow.add_edge("authority_gate", "action_executor")
    workflow.add_edge("action_executor", END)
    
    return workflow.compile()

# Global graph instance
_agent_graph = None

def get_agent_graph():
    global _agent_graph
    if _agent_graph is None:
        _agent_graph = build_agent_graph()
    return _agent_graph

async def run_agent_workflow(trigger_type: str, trigger_data: dict) -> AgentState:
    """Run the complete multi-agent workflow for a trigger."""
    trace_id = str(uuid.uuid4())[:8]
    
    initial_state: AgentState = {
        "trace_id": trace_id,
        "trigger_type": trigger_type,
        "trigger_data": trigger_data,
        "steps": [],
        "evidence": {},
        "critic_output": {},
        "decision": "",
        "confidence": 0.0,
        "recommendation": {},
        "authority_gate": "",
        "action_result": {},
        "final_status": "running",
        "error": None,
    }
    
    graph = get_agent_graph()
    
    try:
        final_state = await graph.ainvoke(initial_state)
        return final_state
    except Exception as e:
        initial_state["error"] = str(e)
        initial_state["final_status"] = "error"
        return initial_state
