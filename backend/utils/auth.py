"""JWT Authentication - no password, email + role login"""
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.utils.config import settings
from backend.models.database import User, get_db

security = HTTPBearer()

ROLE_PERMISSIONS = {
    "system_admin": ["*"],
    "ops_manager": ["dashboard:all", "approval:reorder", "approval:transfer", "chat:all", "reports:all"],
    "compliance_lead": ["dashboard:compliance", "approval:quarantine", "approval:regulatory", "chat:all", "reports:compliance"],
    "store_manager": ["dashboard:store", "approval:local", "chat:store", "reports:store"],
    "pharmacist": ["dashboard:alerts", "chat:store", "reports:operational"],
}

def create_token(user_id: str, email: str, role: str, store_id: Optional[str] = None) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "store_id": store_id,
        "exp": datetime.utcnow() + timedelta(minutes=settings.jwt_expire_minutes),
        "iat": datetime.utcnow(),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)

def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    payload = decode_token(credentials.credentials)
    result = await db.execute(select(User).where(User.user_id == payload["sub"]))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def require_roles(*roles):
    async def checker(user: User = Depends(get_current_user)):
        if user.role not in roles and user.role != "system_admin":
            raise HTTPException(status_code=403, detail=f"Access denied. Required: {roles}")
        return user
    return checker
