"""MedChain Configuration & Dependencies"""
import os
from functools import lru_cache
from pydantic_settings import BaseSettings
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseSettings):
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "models/text-embedding-004")
    jwt_secret: str = os.getenv("JWT_SECRET", "medchain_secret")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./medchain.db")
    chroma_persist_dir: str = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    mcp_port_coldchain: int = 8001
    mcp_port_inventory: int = 8002
    mcp_port_epidemiology: int = 8003
    mcp_port_workforce: int = 8004
    mcp_port_supplychain: int = 8005
    
    class Config:
        env_file = ".env"
        extra = "ignore"

@lru_cache()
def get_settings() -> Settings:
    return Settings()

settings = get_settings()

# Async DB engine
async_db_url = settings.database_url.replace("sqlite:///", "sqlite+aiosqlite:///")
engine = create_async_engine(async_db_url, echo=False, connect_args={"check_same_thread": False})
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
