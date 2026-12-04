"""Engine and session factory (SQLite locally, PostgreSQL when deployed)."""
import os
from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from ..core.config import get_settings


class Base(DeclarativeBase):
    pass


def _engine_options(url: str) -> dict:
    if url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    options: dict = {"pool_pre_ping": True}
    if url.startswith("postgresql+psycopg"):
        # Hosted poolers (Neon, Supabase) run in transaction mode: no prepared statements.
        options["connect_args"] = {"prepare_threshold": None}
    if os.environ.get("VERCEL"):
        options["poolclass"] = NullPool  # functions are short-lived; the provider pools
    return options


def make_engine(url: str) -> Engine:
    return create_engine(url, **_engine_options(url))


engine = make_engine(get_settings().sqlalchemy_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
