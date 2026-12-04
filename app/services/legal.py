from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..models import StatuteSection
from .bm25 import BM25Index

MAX_SEARCH_RESULTS = 25
LAW_NAMES = {"PPC": "PPC", "CRPC": "CrPC"}


def canonical_law(law: str | None) -> str | None:
    if law is None:
        return None
    return LAW_NAMES.get(law.strip().upper())


def normalize_section_number(number: str) -> str:
    """'489-F', '489F' and '489 f' all compare equal."""
    return "".join(ch for ch in number.lower() if ch.isalnum())


def _number_key(column):
    return func.replace(func.replace(func.lower(column), "-", ""), " ", "")


def _visible(statement):
    """Serve only advisor-reviewed records unless the dev setting allows otherwise."""
    if not get_settings().serve_unreviewed_sections:
        statement = statement.where(StatuteSection.reviewed_by_advisor.is_(True))
    return statement


def visible_records(db: Session, law: str | None = None) -> list[StatuteSection]:
    statement = select(StatuteSection)
    if law:
        statement = statement.where(func.upper(StatuteSection.law) == law.upper())
    statement = _visible(statement).order_by(StatuteSection.law, StatuteSection.section_number)
    return list(db.scalars(statement).all())


def search_sections(db: Session, *, query: str | None, law: str | None, limit: int = MAX_SEARCH_RESULTS) -> list[StatuteSection]:
    """Exact section-number matches first, then BM25 keyword matches (max 25).

    The BM25 index is built from the database rows on every search, so inserted or
    edited sections are searchable immediately.
    """
    limit = max(1, min(limit, MAX_SEARCH_RESULTS))
    records = visible_records(db, law)
    text = (query or "").strip()
    if not text:
        return records[:limit]
    wanted = normalize_section_number(text)
    exact = [record for record in records if normalize_section_number(record.section_number) == wanted]
    exact_ids = {record.id for record in exact}
    ranked = [
        record
        for record, _ in BM25Index(records).search(text, limit=limit + len(exact))
        if record.id not in exact_ids
    ]
    return (exact + ranked)[:limit]


def get_section(db: Session, law: str, number: str) -> StatuteSection | None:
    statement = select(StatuteSection).where(
        func.upper(StatuteSection.law) == law.upper(),
        _number_key(StatuteSection.section_number) == normalize_section_number(number),
    )
    return db.scalar(_visible(statement))


def find_section_any_visibility(db: Session, law: str, number: str) -> StatuteSection | None:
    """Admin lookup that ignores the review gate (used for duplicate checks)."""
    return db.scalar(
        select(StatuteSection).where(
            func.upper(StatuteSection.law) == law.upper(),
            _number_key(StatuteSection.section_number) == normalize_section_number(number),
        )
    )
