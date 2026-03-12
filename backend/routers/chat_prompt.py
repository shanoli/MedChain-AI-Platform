"""
Chat Router - Store-to-store, Store-to-HQ, Store-to-AI
Prompt Lab Router - version control, test, deploy prompts
"""
import uuid
import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, and_
from pydantic import BaseModel
from typing import Optional
from backend.models.database import (
    ChatMessage, PromptVersion, User, Store, get_db
)
from backend.utils.auth import get_current_user, require_roles
from backend.agents.workflow import llm_call, safe_json_parse
from backend.rag.rag_service import rag_query
from backend.memory.memory_service import get_chat_session, save_chat_session
from backend.mcp_servers.client import call_tool

# ─── Chat Router ─────────────────────────────────────────────────────────────

chat_router = APIRouter(prefix="/chat", tags=["Chat Interface"])

class ChatRequest(BaseModel):
    session_id: str
    message: str
    target_store_id: Optional[str] = None  # None = HQ/AI
    message_type: str = "store_to_ai"  # store_to_ai / store_to_store / store_to_hq

class ChatResponse(BaseModel):
    msg_id: str
    response: str
    sources: list = []
    agent_used: str = "AI"
    confidence_score: float = 0.0
    agent_reasoning: str = ""
    timestamp: str

@chat_router.post("/send", response_model=ChatResponse)
async def send_message(
    request: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Send a chat message. AI handles store_to_ai queries with full context."""
    msg_id = str(uuid.uuid4())[:8]
    
    # Get chat history for context
    history = await get_chat_session(db, request.session_id)
    
    ai_response = ""
    sources = []
    agent_used = "AI"
    confidence_score = 0.75
    agent_reasoning = ""
    
    if request.message_type == "store_to_ai":
        # Get relevant context from RAG
        rag_result = await rag_query(request.message)
        rag_context = rag_result.get("context", "")
        
        # Fetch inventory for all stores in parallel for full cross-store awareness
        all_store_ids = ["S101", "S102", "S103", "S104", "S105"]
        inventory_tasks = [call_tool("store_inventory", store_id=sid) for sid in all_store_ids]
        stockout_tasks = [call_tool("stockout_risk", store_id=sid) for sid in all_store_ids]
        
        import asyncio
        all_inventories = await asyncio.gather(*inventory_tasks)
        all_stockouts = await asyncio.gather(*stockout_tasks)
        
        # Build a concise multi-store summary
        multi_store_summary = {}
        for i, sid in enumerate(all_store_ids):
            inv = all_inventories[i]
            if not inv.get("error"):
                multi_store_summary[sid] = {
                    "items": inv.get("items", []),
                    "alerts": inv.get("alerts", {}),
                    "stockouts": all_stockouts[i].get("risk_items", []) if not all_stockouts[i].get("error") else []
                }
        
        # Build conversation history
        history_text = "\n".join([
            f"{h['role'].upper()}: {h['content']}" 
            for h in history[-6:]  # Last 6 messages
        ])
        
        system_prompt = f"""You are MedChain AI, an intelligent pharmacy operations assistant.
You have access to real-time store data and regulatory knowledge.

User role: {user.role}
User store: {user.store_id or 'HQ'}

FULL MULTI-STORE INVENTORY DATA (all stores):
{json.dumps(multi_store_summary, indent=2)}

Regulatory knowledge:
{rag_context}

Previous conversation:
{history_text}

Respond proactively. As a System Admin, the user expects direct answers based on available data.
For 'surplus' queries:
- Look for items with status 'overstock'.
- Look for items where quantity is much higher than the threshold.
- If a match is likely (e.g., 'Insulin' vs 'Insulin Glargine'), provide the answer for the likely match instead of asking for clarification.
- Only ask for clarification if no reasonable match can be found across all 5 stores.

Cite exact store IDs and quantities. Use bullet points and professional layout.
Use bolding stars (**text**) for important terms and quantities; the UI will render them as bold.
Ensure the tone is authoritative and precise.
"""
        
        ai_response = await llm_call(system_prompt, request.message)
        sources = [r["document"][:80] + "..." for r in rag_result.get("results", [])[:2]]
        
        # Intelligent agent routing: SOMA handles strategic/cross-store, PULSE handles immediate operational
        msg_lower = request.message.lower()
        is_operational = any(k in msg_lower for k in [
            "cold chain", "temperature", "breach", "fridge", "immediate", "now", 
            "urgent", "critical", "stockout", "out of stock", "emergency"
        ])
        agent_used = "PULSE" if is_operational else "SOMA"
        
        # Confidence score: based on RAG relevance hits + MCP data availability
        rag_hits = len(rag_result.get("results", []))
        mcp_ok = sum(1 for inv in all_inventories if not inv.get("error"))
        confidence_score = round(min(0.4 + (rag_hits * 0.1) + (mcp_ok * 0.05), 0.97), 2)
        agent_reasoning = f"{rag_hits} regulatory docs matched · {mcp_ok}/5 stores data fetched"
        
    elif request.message_type == "store_to_store":
        # Relay to target store (AI-mediated for POC)
        target_store = request.target_store_id or "Unknown"
        
        # Check if target store has surplus
        target_inv = await call_tool("store_inventory", store_id=target_store)
        
        system_prompt = """You are facilitating store-to-store communication for MedChain.
Check relevant data and provide a professional, direct response.
Start your response with 'Relay Response: '.
Use bullet points and professional layout for high readability.
Use bolding stars (**text**) for important terms and quantities; the UI will render them as bold."""
        
        ai_response = await llm_call(
            system_prompt,
            f"Store {user.store_id} to Store {target_store}: {request.message}\n\nTarget store inventory: {json.dumps(target_inv)}"
        )
        agent_used = f"Relay to {target_store}"
        confidence_score = 0.78
        agent_reasoning = "Store-to-store relay via PULSE"
        
    elif request.message_type == "store_to_hq":
        system_prompt = """You are the MedChain HQ operations assistant.
Respond to store queries with HQ-level context. Be professional and proactive.
Format your response for high readability using bullet points and clear sections.
Provide direct guidance and use bolding stars (**text**) for important terms.
The UI will render bold stars correctly."""
        ai_response = await llm_call(system_prompt, f"From {user.store_id}: {request.message}")
        agent_used = "HQ Operations"
        confidence_score = 0.82
        agent_reasoning = "HQ context synthesis"
    
    # Save message and response
    msg = ChatMessage(
        msg_id=msg_id,
        session_id=request.session_id,
        sender_user_id=user.user_id,
        sender_role=user.role,
        source_store_id=user.store_id,
        target_store_id=request.target_store_id,
        message_type=request.message_type,
        content=request.message,
        ai_response=ai_response,
        timestamp=datetime.utcnow(),
    )
    db.add(msg)
    
    # Update memory
    history.append({"role": "user", "content": request.message})
    history.append({"role": "assistant", "content": ai_response})
    await save_chat_session(db, request.session_id, user.user_id, history[-20:])  # Keep last 20
    await db.commit()
    
    return ChatResponse(
        msg_id=msg_id,
        response=ai_response,
        sources=sources,
        agent_used=agent_used,
        confidence_score=confidence_score,
        agent_reasoning=agent_reasoning,
        timestamp=datetime.utcnow().isoformat(),
    )

@chat_router.get("/history/{session_id}")
async def get_chat_history(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get chat history for a session."""
    result = await db.execute(
        select(ChatMessage).where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.timestamp).limit(50)
    )
    messages = result.scalars().all()
    
    return {
        "session_id": session_id,
        "messages": [
            {
                "msg_id": m.msg_id,
                "role": "user",
                "content": m.content,
                "timestamp": m.timestamp.isoformat(),
                "message_type": m.message_type,
            }
            for m in messages
        ] + [
            {
                "msg_id": f"{m.msg_id}-ai",
                "role": "assistant",
                "content": m.ai_response,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in messages if m.ai_response
        ]
    }

@chat_router.get("/stores-list")
async def get_stores_for_chat(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Get list of stores for store-to-store chat."""
    result = await db.execute(select(Store))
    stores = result.scalars().all()
    return [{"store_id": s.store_id, "store_name": s.store_name, "city": s.city} for s in stores if s.store_id != user.store_id]


# ─── Prompt Lab Router ────────────────────────────────────────────────────────

prompt_router = APIRouter(prefix="/prompts", tags=["Prompt Lab"])

class CreatePromptRequest(BaseModel):
    prompt_name: str
    category: str  # orchestrator/planner/critic/soma/pulse
    content: str
    description: Optional[str] = ""

class TestPromptRequest(BaseModel):
    prompt_id: str
    test_input: dict

@prompt_router.get("/")
async def list_prompts(
    category: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all prompt versions."""
    query = select(PromptVersion).order_by(desc(PromptVersion.created_at))
    if category:
        query = query.where(PromptVersion.category == category)
    
    result = await db.execute(query)
    prompts = result.scalars().all()
    
    return {
        "prompts": [
            {
                "prompt_id": p.prompt_id,
                "prompt_name": p.prompt_name,
                "category": p.category,
                "version": p.version,
                "description": p.description,
                "is_active": p.is_active,
                "is_deployed": p.is_deployed,
                "created_by": p.created_by,
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "deployed_at": p.deployed_at.isoformat() if p.deployed_at else None,
                "content_preview": p.content[:150] + "..." if p.content and len(p.content) > 150 else p.content,
            }
            for p in prompts
        ]
    }

@prompt_router.get("/{prompt_id}")
async def get_prompt(
    prompt_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(PromptVersion).where(PromptVersion.prompt_id == prompt_id))
    p = result.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")
    return {
        "prompt_id": p.prompt_id, "prompt_name": p.prompt_name, "category": p.category,
        "version": p.version, "content": p.content, "description": p.description,
        "is_active": p.is_active, "is_deployed": p.is_deployed,
        "test_result": json.loads(p.test_result) if p.test_result else None,
        "created_by": p.created_by,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }

@prompt_router.post("/")
async def create_prompt(
    request: CreatePromptRequest,
    user: User = Depends(require_roles("system_admin", "ops_manager")),
    db: AsyncSession = Depends(get_db),
):
    """Create a new prompt version."""
    # Get latest version for this category
    result = await db.execute(
        select(PromptVersion).where(PromptVersion.category == request.category)
        .order_by(desc(PromptVersion.version))
    )
    existing = result.scalars().all()
    next_version = max((p.version for p in existing), default=0) + 1
    
    prompt = PromptVersion(
        prompt_id=str(uuid.uuid4())[:8],
        prompt_name=request.prompt_name,
        category=request.category,
        version=next_version,
        content=request.content,
        description=request.description,
        is_active=False,
        is_deployed=False,
        created_by=user.user_id,
        created_at=datetime.utcnow(),
    )
    db.add(prompt)
    await db.commit()
    
    return {"message": "Prompt created", "prompt_id": prompt.prompt_id, "version": next_version}

@prompt_router.post("/test")
async def test_prompt(
    request: TestPromptRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Test a prompt with sample input."""
    result = await db.execute(select(PromptVersion).where(PromptVersion.prompt_id == request.prompt_id))
    prompt = result.scalar_one_or_none()
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    # Format prompt with test input
    try:
        formatted = prompt.content.format(**request.test_input)
    except KeyError as e:
        formatted = prompt.content  # Use as-is if formatting fails
    
    # Run through LLM
    try:
        ai_response = await llm_call(
            "You are testing a pharmacy management prompt. Respond with the expected output format.",
            f"Test the following prompt:\n\n{formatted}\n\nTest Input: {json.dumps(request.test_input)}"
        )
        test_result = {
            "status": "success",
            "prompt_used": formatted[:300] + "...",
            "ai_response": ai_response,
            "tested_at": datetime.utcnow().isoformat(),
            "tested_by": user.user_id,
        }
    except Exception as e:
        test_result = {"status": "error", "error": str(e)}
    
    # Save test result
    prompt.test_result = json.dumps(test_result)
    await db.commit()
    
    return test_result

@prompt_router.post("/{prompt_id}/deploy")
async def deploy_prompt(
    prompt_id: str,
    user: User = Depends(require_roles("system_admin")),
    db: AsyncSession = Depends(get_db),
):
    """Deploy a prompt to production (mark as active)."""
    result = await db.execute(select(PromptVersion).where(PromptVersion.prompt_id == prompt_id))
    prompt = result.scalar_one_or_none()
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    # Deactivate all other versions of the same category
    all_cat = await db.execute(
        select(PromptVersion).where(PromptVersion.category == prompt.category)
    )
    for p in all_cat.scalars().all():
        p.is_deployed = False
        p.is_active = False
    
    prompt.is_deployed = True
    prompt.is_active = True
    prompt.deployed_at = datetime.utcnow()
    await db.commit()
    
    return {"message": f"Prompt v{prompt.version} deployed for {prompt.category}", "prompt_id": prompt_id}

@prompt_router.delete("/{prompt_id}")
async def delete_prompt(
    prompt_id: str,
    user: User = Depends(require_roles("system_admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(PromptVersion).where(PromptVersion.prompt_id == prompt_id))
    prompt = result.scalar_one_or_none()
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    # If prompt is deployed, just delete it. The workflow will fallback to default.
    # The user asked to undeploy then delete, which is effectively deleting it.
    await db.delete(prompt)
    await db.commit()
    return {"message": "Prompt deleted"}

@prompt_router.get("/compare/{id_a}/{id_b}")
async def compare_prompts(
    id_a: str,
    id_b: str,
    user: User = Depends(require_roles("system_admin", "ops_manager")),
    db: AsyncSession = Depends(get_db),
):
    """Compare two prompt versions side by side."""
    res_a = await db.execute(select(PromptVersion).where(PromptVersion.prompt_id == id_a))
    res_b = await db.execute(select(PromptVersion).where(PromptVersion.prompt_id == id_b))
    pa = res_a.scalar_one_or_none()
    pb = res_b.scalar_one_or_none()
    if not pa or not pb:
        raise HTTPException(status_code=404, detail="One or both prompts not found")
    return {
        "prompt_a": {"prompt_id": pa.prompt_id, "prompt_name": pa.prompt_name, "version": pa.version,
                     "category": pa.category, "content": pa.content, "is_deployed": pa.is_deployed,
                     "created_at": pa.created_at.isoformat() if pa.created_at else None},
        "prompt_b": {"prompt_id": pb.prompt_id, "prompt_name": pb.prompt_name, "version": pb.version,
                     "category": pb.category, "content": pb.content, "is_deployed": pb.is_deployed,
                     "created_at": pb.created_at.isoformat() if pb.created_at else None},
    }
