"""Lawyer directory (listing / filtering) and SOS responder matching.

Only lawyers whose licence an administrator has verified and whose account is
active are listed. SOS matching additionally requires `sos_opt_in` - lawyers who
have not opted in are never returned as SOS responders.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ...db.session import get_db
from ..deps import get_current_user
from ...models import AccountStatus, LawyerProfile, NgoProfile, User, UserRole, VerificationStatus
from ...schemas import LawyerDirectoryEntry, OrganisationEntry, SosRespondersResponse

router = APIRouter(prefix="/lawyers", tags=["lawyers"])
organisations_router = APIRouter(prefix="/organisations", tags=["lawyers"])


def _entry(user: User) -> LawyerDirectoryEntry:
    profile = user.lawyer_profile
    return LawyerDirectoryEntry(
        id=user.id,
        full_name=user.full_name,
        phone=user.phone,
        cities=list(profile.cities or []),
        specializations=list(profile.specializations or []),
        pro_bono=profile.pro_bono,
        sos_opt_in=profile.sos_opt_in,
        bio=profile.bio,
    )


def _verified_lawyers(db: Session) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .join(LawyerProfile, LawyerProfile.user_id == User.id)
            .options(joinedload(User.lawyer_profile))
            .where(
                User.role == UserRole.LAWYER,
                User.account_status == AccountStatus.ACTIVE,
                User.verification_status == VerificationStatus.VERIFIED,
            )
            .order_by(User.full_name)
        )
        .unique()
        .all()
    )


def _serves(user: User, city: str | None) -> bool:
    if not city:
        return True
    wanted = city.strip().lower()
    return any(c.strip().lower() == wanted for c in (user.lawyer_profile.cities or []))


def sos_responders(db: Session, city: str | None) -> list[User]:
    """Verified, active lawyers who opted in to SOS and serve the city (any city if none given)."""
    return [user for user in _verified_lawyers(db) if user.lawyer_profile.sos_opt_in and _serves(user, city)]


@router.get("", response_model=list[LawyerDirectoryEntry])
def list_lawyers(
    city: str | None = Query(default=None, max_length=80),
    pro_bono: bool | None = Query(default=None),
    specialization: str | None = Query(default=None, max_length=80),
    q: str | None = Query(default=None, max_length=120),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LawyerDirectoryEntry]:
    results = []
    for user in _verified_lawyers(db):
        profile = user.lawyer_profile
        if not _serves(user, city):
            continue
        if pro_bono is not None and profile.pro_bono != pro_bono:
            continue
        if specialization and specialization.strip().lower() not in {s.lower() for s in profile.specializations or []}:
            continue
        if q and q.strip().lower() not in " ".join(
            [user.full_name, *(profile.specializations or []), *(profile.cities or []), profile.bio or ""]
        ).lower():
            continue
        results.append(_entry(user))
    return results


@router.get("/cities", response_model=list[str])
def directory_cities(_: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[str]:
    """Cities served by at least one listed lawyer (for the directory filter)."""
    cities: dict[str, str] = {}
    for user in _verified_lawyers(db):
        for city in user.lawyer_profile.cities or []:
            cities.setdefault(city.strip().lower(), city.strip())
    return sorted(cities.values(), key=str.lower)


@router.get("/sos-responders", response_model=SosRespondersResponse)
def get_sos_responders(
    city: str | None = Query(default=None, max_length=80),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SosRespondersResponse:
    responders = sos_responders(db, city)
    return SosRespondersResponse(city=city, count=len(responders), lawyers=[_entry(user) for user in responders])


@router.get("/{lawyer_id}", response_model=LawyerDirectoryEntry)
def get_lawyer(lawyer_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)) -> LawyerDirectoryEntry:
    for user in _verified_lawyers(db):
        if user.id == lawyer_id:
            return _entry(user)
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lawyer not found in the directory")


@organisations_router.get("", response_model=list[OrganisationEntry])
def list_organisations(
    district: str | None = Query(default=None, max_length=80),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrganisationEntry]:
    """Verified, active NGO monitors / legal-aid organisations (optionally for one district)."""
    users = (
        db.scalars(
            select(User)
            .join(NgoProfile, NgoProfile.user_id == User.id)
            .options(joinedload(User.ngo_profile))
            .where(
                User.role == UserRole.NGO_MONITOR,
                User.account_status == AccountStatus.ACTIVE,
                User.verification_status == VerificationStatus.VERIFIED,
            )
            .order_by(NgoProfile.organisation_name)
        )
        .unique()
        .all()
    )
    wanted = district.strip().lower() if district else None
    return [
        OrganisationEntry(
            id=user.id,
            organisation_name=user.ngo_profile.organisation_name,
            districts=list(user.ngo_profile.districts or []),
            phone=user.phone,
        )
        for user in users
        if wanted is None or wanted in {d.strip().lower() for d in user.ngo_profile.districts or []}
    ]
