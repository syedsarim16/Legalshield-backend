from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...db.session import get_db
from ..deps import get_current_user
from ...models import User
from ...schemas import SectionLookupResponse, SectionSearchResponse
from ...services.legal import MAX_SEARCH_RESULTS, canonical_law, get_section, search_sections

router = APIRouter(prefix="/sections", tags=["sections"])

NOT_COVERED = "This section is not covered by the LegalShield records. Please check an official source or consult a qualified lawyer."


@router.get("/search", response_model=SectionSearchResponse)
def search(
    q: str | None = Query(default=None, max_length=200),
    law: str | None = Query(default=None, pattern="^(PPC|CrPC|ppc|crpc|CRPC)$"),
    limit: int = Query(default=20, ge=1, le=MAX_SEARCH_RESULTS),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SectionSearchResponse:
    results = search_sections(db, query=q, law=canonical_law(law), limit=limit)
    return SectionSearchResponse(
        query=q,
        law=canonical_law(law),
        covered=bool(results),
        message=None if results else NOT_COVERED,
        results=results,
    )


@router.get("/{law}/{number}", response_model=SectionLookupResponse)
def lookup(
    law: str,
    number: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SectionLookupResponse:
    canonical = canonical_law(law)
    if canonical is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="law must be PPC or CrPC")
    record = get_section(db, canonical, number)
    if record is None:
        return SectionLookupResponse(covered=False, law=canonical, section_number=number, message=NOT_COVERED)
    return SectionLookupResponse(covered=True, law=canonical, section_number=record.section_number, section=record)
