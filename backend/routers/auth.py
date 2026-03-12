"""Auth Router - email + role login, no password"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from backend.models.database import User, get_db
from backend.utils.auth import create_token

router = APIRouter(prefix="/auth", tags=["Authentication"])

class LoginRequest(BaseModel):
    email: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    name: str
    role: str
    store_id: Optional[str]
    email: str

@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Login with email only. Role is assigned from user profile."""
    result = await db.execute(select(User).where(User.email == request.email))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(status_code=401, detail=f"User not found: {request.email}")
    if not user.is_active:
        raise HTTPException(status_code=401, detail="Account inactive")
    
    token = create_token(user.user_id, user.email, user.role, user.store_id)
    
    return LoginResponse(
        access_token=token,
        user_id=user.user_id,
        name=user.name,
        role=user.role,
        store_id=user.store_id,
        email=user.email,
    )

@router.get("/users")
async def list_users(db: AsyncSession = Depends(get_db)):
    """List all users for login selection (demo only)."""
    result = await db.execute(select(User).where(User.is_active == True))
    users = result.scalars().all()
    return [{"email": u.email, "name": u.name, "role": u.role, "store_id": u.store_id} for u in users]
