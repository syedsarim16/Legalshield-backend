"""Create / upgrade the schema and load the statute records."""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..models import StatuteSection
from .migrations import MIGRATIONS, run_migrations
from .seed import seed_statutes
from .session import Base, engine

logger = logging.getLogger("legalshield")
_INIT_LOCK_ID = 727_401


@contextmanager
def _init_lock() -> Iterator[None]:
    """Stop two cold-starting instances from initialising PostgreSQL at the same time."""
    if engine.dialect.name != "postgresql":
        yield
        return
    with engine.begin() as conn:  # held by this transaction, so it also works through a pooler
        conn.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": _INIT_LOCK_ID})
        yield


def init_database() -> dict[str, int]:
    """Idempotent: safe to run on every start and from `python -m app.cli init-db`."""
    with _init_lock():
        Base.metadata.create_all(bind=engine)
        applied = run_migrations(engine)
        if applied:
            logger.info("Database migrations applied: %s", ", ".join(applied))
        with Session(engine) as db:
            counts = seed_statutes(db)
    logger.info("Statute seed: %s", counts)
    return counts


def schema_is_current() -> bool:
    """Cheap check used on deployed cold starts instead of a full initialisation."""
    with engine.connect() as conn:
        if not inspect(conn).has_table("schema_migrations"):
            return False
        done = {row[0] for row in conn.execute(text("SELECT version FROM schema_migrations"))}
        if not {version for version, _ in MIGRATIONS} <= done:
            return False
        return conn.execute(select(StatuteSection.id).limit(1)).first() is not None


def prepare_database_on_startup() -> None:
    settings = get_settings()
    if not settings.auto_init_db:
        return
    if settings.is_deployed and schema_is_current():
        return
    init_database()
