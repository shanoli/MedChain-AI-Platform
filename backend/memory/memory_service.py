"""
MedChain Memory Service
- Short-term: session-based, SQLite, TTL
- Long-term: entity-based patterns, SQLite
"""
import uuid
import json
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, and_
from backend.models.database import ShortTermMemory, LongTermMemory

# ─── Short-Term Memory ────────────────────────────────────────────────────────

async def stm_set(db: AsyncSession, session_id: str, key: str, value: any, ttl_minutes: int = 60, user_id: str = None):
    expires = datetime.utcnow() + timedelta(minutes=ttl_minutes)
    # Check if exists
    result = await db.execute(
        select(ShortTermMemory).where(
            and_(ShortTermMemory.session_id == session_id, ShortTermMemory.key == key)
        )
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        existing.value = json.dumps(value)
        existing.expires_at = expires
    else:
        mem = ShortTermMemory(
            memory_id=str(uuid.uuid4()),
            session_id=session_id,
            user_id=user_id,
            key=key,
            value=json.dumps(value),
            created_at=datetime.utcnow(),
            expires_at=expires,
        )
        db.add(mem)
    await db.commit()

async def stm_get(db: AsyncSession, session_id: str, key: str) -> any:
    result = await db.execute(
        select(ShortTermMemory).where(
            and_(
                ShortTermMemory.session_id == session_id,
                ShortTermMemory.key == key,
                ShortTermMemory.expires_at > datetime.utcnow()
            )
        )
    )
    mem = result.scalar_one_or_none()
    if mem:
        try:
            return json.loads(mem.value)
        except Exception:
            return mem.value
    return None

async def stm_get_session(db: AsyncSession, session_id: str) -> dict:
    """Get all active session memory."""
    result = await db.execute(
        select(ShortTermMemory).where(
            and_(
                ShortTermMemory.session_id == session_id,
                ShortTermMemory.expires_at > datetime.utcnow()
            )
        )
    )
    mems = result.scalars().all()
    return {m.key: json.loads(m.value) for m in mems}

# ─── Long-Term Memory ─────────────────────────────────────────────────────────

async def ltm_set(db: AsyncSession, entity_type: str, entity_id: str, key: str, value: any, confidence: float = 1.0):
    result = await db.execute(
        select(LongTermMemory).where(
            and_(
                LongTermMemory.entity_type == entity_type,
                LongTermMemory.entity_id == entity_id,
                LongTermMemory.key == key,
            )
        )
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        existing.value = json.dumps(value)
        existing.confidence = confidence
        existing.updated_at = datetime.utcnow()
    else:
        mem = LongTermMemory(
            memory_id=str(uuid.uuid4()),
            entity_type=entity_type,
            entity_id=entity_id,
            key=key,
            value=json.dumps(value),
            confidence=confidence,
            updated_at=datetime.utcnow(),
        )
        db.add(mem)
    await db.commit()

async def ltm_get(db: AsyncSession, entity_type: str, entity_id: str, key: str = None) -> dict:
    query = select(LongTermMemory).where(
        and_(LongTermMemory.entity_type == entity_type, LongTermMemory.entity_id == entity_id)
    )
    if key:
        query = query.where(LongTermMemory.key == key)
    
    result = await db.execute(query)
    mems = result.scalars().all()
    return {m.key: {"value": json.loads(m.value), "confidence": m.confidence, "updated": m.updated_at.isoformat()} for m in mems}

async def ltm_store_agent_pattern(db: AsyncSession, store_id: str, pattern_type: str, pattern_data: dict):
    """Store learned agent patterns for a store."""
    await ltm_set(db, "store_pattern", store_id, pattern_type, pattern_data)

async def save_chat_session(db: AsyncSession, session_id: str, user_id: str, messages: list):
    """Save chat messages to short-term memory."""
    await stm_set(db, session_id, "chat_history", messages, ttl_minutes=240, user_id=user_id)

async def get_chat_session(db: AsyncSession, session_id: str) -> list:
    """Retrieve chat history from memory."""
    return await stm_get(db, session_id, "chat_history") or []
