"""Administrator: statute records and legal review."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ....core.security import utcnow
from ....db.session import get_db
from ....models import ReviewStatus, StatuteSection, User
from ....schemas import StatuteSectionCreate, StatuteSectionOut, StatuteSectionUpdate
from ....services.legal import canonical_law, find_section_any_visibility, normalize_section_number
from .common import require_active_admin

router = APIRouter()


# ---------------------------------------------------------------- legal sections
@router.get("/sections", response_model=list[StatuteSectionOut])
def admin_list_sections(
    q: str | None = Query(default=None, max_length=200),
    law: str | None = Query(default=None, pattern="^(PPC|CrPC|ppc|crpc|CRPC)$"),
    _: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> list[StatuteSection]:
    """All statute records, including those still pending legal review."""
    statement = select(StatuteSection).order_by(StatuteSection.law, StatuteSection.id)
    if law:
        statement = statement.where(StatuteSection.law == canonical_law(law))
    rows = list(db.scalars(statement).all())
    if q and q.strip():
        needle = q.strip().lower()
        wanted = normalize_section_number(needle)
        rows = [
            row for row in rows
            if normalize_section_number(row.section_number) == wanted or needle in row.title.lower()
        ]
    return rows


@router.get("/sections/{section_id}", response_model=StatuteSectionOut)
def admin_get_section(
    section_id: int,
    _: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> StatuteSection:
    record = db.get(StatuteSection, section_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")
    return record


def _apply_review(record: StatuteSection, reviewed: bool | None) -> None:
    if reviewed is None:
        return
    record.reviewed_by_advisor = reviewed
    record.review_status = (ReviewStatus.ADVISOR_REVIEWED if reviewed else ReviewStatus.PENDING_LEGAL_REVIEW).value


def _check_classification(record: StatuteSection) -> None:
    if record.kind != "offence" and any(
        value is not None for value in (record.bailable, record.cognizable, record.compoundable)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Only offence sections can be bailable, cognizable or compoundable",
        )


@router.post("/sections", response_model=StatuteSectionOut, status_code=status.HTTP_201_CREATED)
def admin_create_section(
    data: StatuteSectionCreate,
    _: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> StatuteSection:
    if find_section_any_visibility(db, data.law, data.section_number) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"{data.law} section {data.section_number} already exists")
    values = data.model_dump(exclude={"reviewed_by_advisor"})
    record = StatuteSection(**values, edited_by_admin=True, updated_at=utcnow())
    _apply_review(record, data.reviewed_by_advisor)
    _check_classification(record)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.patch("/sections/{section_id}", response_model=StatuteSectionOut)
def admin_update_section(
    section_id: int,
    data: StatuteSectionUpdate,
    _: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> StatuteSection:
    """Update an existing record in place (never creates a second row).

    The change is committed to the database and is visible to search, lookup and the
    chatbot on the next request, because the BM25 index is built from the database.
    The record is marked as edited by an administrator so start-up seeding keeps it.
    """
    record = db.get(StatuteSection, section_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")
    changes = data.model_dump(exclude_unset=True)
    reviewed = changes.pop("reviewed_by_advisor", None)
    for required in ("law", "section_number", "title", "chapter", "text_en", "kind", "source_ref", "version"):
        if required in changes and changes[required] is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{required} cannot be empty")
    new_law = changes.get("law", record.law)
    new_number = changes.get("section_number", record.section_number)
    if (new_law, normalize_section_number(new_number)) != (record.law, normalize_section_number(record.section_number)):
        clash = find_section_any_visibility(db, new_law, new_number)
        if clash is not None and clash.id != record.id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"{new_law} section {new_number} already exists")
    for field, value in changes.items():
        setattr(record, field, value)
    _apply_review(record, reviewed)
    _check_classification(record)
    record.edited_by_admin = True
    record.updated_at = utcnow()
    db.commit()
    db.refresh(record)
    return record
