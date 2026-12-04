"""Versioned, idempotent schema migrations.

`Base.metadata.create_all` creates missing *tables* but never alters existing ones,
so new columns on existing tables are added here. Every migration:

* runs once and is recorded in `schema_migrations`;
* inspects the live schema first, so it is a no-op on a database that `create_all`
  has just created with the current models;
* keeps existing rows (columns are added with safe defaults, values are converted
  in place, nothing is dropped until its data has been copied).

Works on SQLite (3.35+, bundled with Python 3.12) and PostgreSQL.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine

from ..models import ProofDocument, RateLimitHit

logger = logging.getLogger("legalshield.migrations")


def _columns(conn: Connection, table: str) -> dict[str, str]:
    inspector = inspect(conn)
    if not inspector.has_table(table):
        return {}
    return {column["name"]: str(column["type"]).upper() for column in inspector.get_columns(table)}


def _false(conn: Connection) -> str:
    return "false" if conn.dialect.name == "postgresql" else "0"


def _add_column(conn: Connection, table: str, column: str, ddl: str) -> None:
    if not _columns(conn, table):
        return  # table is created by create_all with the full current definition
    if column not in _columns(conn, table):
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
        logger.info("Added column %s.%s", table, column)


def _m0001_statute_trial_court_and_compoundability(conn: Connection) -> None:
    """Trial court, three-valued compoundability, review metadata and admin-edit tracking."""
    table = "statute_sections"
    columns = _columns(conn, table)
    if not columns:
        return
    _add_column(conn, table, "trial_court", "VARCHAR(255)")
    _add_column(conn, table, "review_status", "VARCHAR(32) NOT NULL DEFAULT 'pending_legal_review'")
    _add_column(conn, table, "review_notes", "TEXT")
    _add_column(conn, table, "edited_by_admin", f"BOOLEAN NOT NULL DEFAULT {_false(conn)}")
    _add_column(conn, table, "updated_at", "TIMESTAMP")
    conn.execute(
        text(
            f"UPDATE {table} SET review_status = 'advisor_reviewed' "
            f"WHERE reviewed_by_advisor = {'true' if conn.dialect.name == 'postgresql' else '1'}"
        )
    )

    # compoundable: BOOLEAN (yes/no/unknown) -> VARCHAR(32) with a third value,
    # "with_court_permission". Values are copied before the old column is dropped.
    if "BOOL" in columns.get("compoundable", "") or columns.get("compoundable") == "BOOLEAN":
        conn.execute(text(f"ALTER TABLE {table} RENAME COLUMN compoundable TO compoundable_legacy"))
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN compoundable VARCHAR(32)"))
        conn.execute(
            text(
                f"UPDATE {table} SET compoundable = CASE "
                "WHEN compoundable_legacy IS NULL THEN NULL "
                "WHEN compoundable_legacy = true THEN 'compoundable' "
                "ELSE 'non_compoundable' END"
                if conn.dialect.name == "postgresql"
                else f"UPDATE {table} SET compoundable = CASE "
                "WHEN compoundable_legacy IS NULL THEN NULL "
                "WHEN compoundable_legacy = 1 THEN 'compoundable' "
                "ELSE 'non_compoundable' END"
            )
        )
        conn.execute(text(f"ALTER TABLE {table} DROP COLUMN compoundable_legacy"))
        logger.info("Converted statute_sections.compoundable to a three-valued text column")


def _m0002_lawyer_directory_fields(conn: Connection) -> None:
    """cities, pro_bono, sos_opt_in (opt-in defaults to False for existing lawyers), bio, proof timestamp."""
    false = _false(conn)
    json_empty = "'[]'::json" if conn.dialect.name == "postgresql" else "'[]'"
    _add_column(conn, "lawyer_profiles", "cities", f"JSON NOT NULL DEFAULT {json_empty}")
    _add_column(conn, "lawyer_profiles", "pro_bono", f"BOOLEAN NOT NULL DEFAULT {false}")
    _add_column(conn, "lawyer_profiles", "sos_opt_in", f"BOOLEAN NOT NULL DEFAULT {false}")
    _add_column(conn, "lawyer_profiles", "bio", "TEXT")
    _add_column(conn, "lawyer_profiles", "proof_uploaded_at", "TIMESTAMP")
    _add_column(conn, "ngo_profiles", "proof_uploaded_at", "TIMESTAMP")


def _m0003_admin_decision_and_device_details(conn: Connection) -> None:
    _add_column(conn, "users", "admin_decision_at", "TIMESTAMP")
    _add_column(conn, "users", "admin_decision_reason", "VARCHAR(500)")
    _add_column(conn, "users", "admin_decided_by_id", "INTEGER")
    _add_column(conn, "devices", "device_name", "VARCHAR(120)")
    _add_column(conn, "devices", "app_version", "VARCHAR(32)")


def _m0004_proof_documents_and_rate_limits(conn: Connection) -> None:
    """Proof documents move from files on disk into `proof_documents`.

    The old `proof_document_path` column is left in place; files that can still be
    found are copied into the database.
    """
    ProofDocument.__table__.create(conn, checkfirst=True)
    RateLimitHit.__table__.create(conn, checkfirst=True)
    project_root = Path(__file__).resolve().parents[2]
    for table in ("lawyer_profiles", "ngo_profiles"):
        if "proof_document_path" not in _columns(conn, table):
            continue
        rows = conn.execute(
            text(f"SELECT user_id, proof_document_path FROM {table} WHERE proof_document_path IS NOT NULL")
        ).all()
        for user_id, stored in rows:
            path = Path(stored) if Path(stored).is_absolute() else project_root / stored
            extension = {".jpg": "jpg", ".jpeg": "jpg", ".png": "png", ".pdf": "pdf"}.get(path.suffix.lower())
            if extension is None or not path.is_file():
                logger.warning("Proof document for user %s was not found; it must be uploaded again", user_id)
                continue
            conn.execute(
                ProofDocument.__table__.insert().values(user_id=user_id, extension=extension, content=path.read_bytes())
            )


MIGRATIONS: list[tuple[str, Callable[[Connection], None]]] = [
    ("0001_statute_trial_court_and_compoundability", _m0001_statute_trial_court_and_compoundability),
    ("0002_lawyer_directory_fields", _m0002_lawyer_directory_fields),
    ("0003_admin_decision_and_device_details", _m0003_admin_decision_and_device_details),
    ("0004_proof_documents_and_rate_limits", _m0004_proof_documents_and_rate_limits),
]


def run_migrations(engine: Engine) -> list[str]:
    """Apply pending migrations; returns the versions applied in this run."""
    applied_now: list[str] = []
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version VARCHAR(128) PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        done = {row[0] for row in conn.execute(text("SELECT version FROM schema_migrations"))}
    for version, migrate in MIGRATIONS:
        if version in done:
            continue
        with engine.begin() as conn:  # each migration is atomic
            migrate(conn)
            conn.execute(text("INSERT INTO schema_migrations (version) VALUES (:v)"), {"v": version})
        applied_now.append(version)
        logger.info("Applied migration %s", version)
    return applied_now
