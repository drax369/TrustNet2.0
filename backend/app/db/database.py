from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os

# ─── Database URL ─────────────────────────────────────────────────────────
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://trustnet_user:trustnet*369#@localhost:5432/trustnet_db"
)

# ─── Engine ───────────────────────────────────────────────────────────────
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,       # auto-reconnect on stale connections
    pool_size=10,             # max 10 connections in pool
    max_overflow=20           # allow 20 extra on spike
)

# ─── Session ──────────────────────────────────────────────────────────────
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# ─── Base ─────────────────────────────────────────────────────────────────
Base = declarative_base()


# ─── Dependency ───────────────────────────────────────────────────────────
def get_db():
    """FastAPI dependency — yields a DB session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()