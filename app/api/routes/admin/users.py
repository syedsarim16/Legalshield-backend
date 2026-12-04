"""Administrator: accounts, registration requests and proof documents."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ....core.security import utcnow
from ....db.session import get_db
from ....models import AccountStatus, AdminApprovalStatus, User, UserRole, VerificationStatus
from ....schemas import AccountStatusUpdate, AdminDecisionRequest, UserOut
from ....services.delivery import get_email_delivery
from ....services.proofs import proof_response
from ....services.tokens import revoke_all_refresh_tokens
from .common import require_active_admin

router = APIRouter()


@router.get("/users", response_model=list[UserOut])
def list_users(
    _: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at.desc())).all())


@router.get("/users/{user_id}", response_model=UserOut)
def get_user(
    user_id: int,
    _: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.get("/users/{user_id}/proof-document")
def get_proof_document(
    user_id: int,
    _: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> Response:
    """The uploaded licence / registration document, for review before a decision."""
    user = db.get(User, user_id)
    return proof_response(user)


@router.get("/requests", response_model=list[UserOut])
def pending_admin_requests(
    _: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .where(
                User.admin_approval_status == AdminApprovalStatus.PENDING,
                User.email_verified.is_(True),
            )
            .order_by(User.created_at.asc())
        ).all()
    )


@router.post("/requests/{user_id}/approve", response_model=UserOut)
def approve_admin_request(
    user_id: int,
    admin: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> User:
    user = _pending_admin(db, user_id)
    if user.requested_admin:
        user.role = UserRole.ADMIN
    else:
        profile = user.lawyer_profile or user.ngo_profile
        if profile is None or user.proof_document is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The proof document must be uploaded before approval")
    user.admin_approval_status = AdminApprovalStatus.APPROVED
    user.account_status = AccountStatus.ACTIVE
    user.verification_status = VerificationStatus.VERIFIED
    _record_decision(user, admin, reason=None)
    _send_admin_decision_or_fail(user.email, approved=True, reason=None)
    db.commit()
    db.refresh(user)
    return user


@router.post("/requests/{user_id}/reject", response_model=UserOut)
def reject_admin_request(
    user_id: int,
    data: AdminDecisionRequest,
    admin: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> User:
    user = _pending_admin(db, user_id)
    user.admin_approval_status = AdminApprovalStatus.REJECTED
    user.account_status = AccountStatus.REJECTED
    user.verification_status = VerificationStatus.REJECTED
    _record_decision(user, admin, reason=data.reason)
    _send_admin_decision_or_fail(user.email, approved=False, reason=data.reason)
    revoke_all_refresh_tokens(db, user.id)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}/status", response_model=UserOut)
def update_user_status(
    user_id: int,
    data: AccountStatusUpdate,
    admin: User = Depends(require_active_admin),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin.id and data.status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="An administrator cannot deactivate their own account")
    if data.status == AccountStatus.PENDING_EMAIL or data.status == AccountStatus.PENDING_ADMIN_APPROVAL:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pending states are controlled by registration workflows")
    user.account_status = data.status
    if data.status == AccountStatus.SUSPENDED:
        user.verification_status = VerificationStatus.SUSPENDED
    elif data.status == AccountStatus.REJECTED:
        user.verification_status = VerificationStatus.REJECTED
    elif data.status == AccountStatus.ACTIVE:
        user.verification_status = VerificationStatus.VERIFIED
    if data.status in {AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED, AccountStatus.REJECTED}:
        revoke_all_refresh_tokens(db, user.id)
    db.commit()
    db.refresh(user)
    return user


def _pending_admin(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.admin_approval_status != AdminApprovalStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User has no pending approval request")
    if not user.email_verified:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User must verify email before approval")
    return user


def _record_decision(user: User, admin: User, *, reason: str | None) -> None:
    user.admin_decision_at = utcnow()
    user.admin_decided_by_id = admin.id
    user.admin_decision_reason = (reason or "").strip() or None


def _send_admin_decision_or_fail(email: str, *, approved: bool, reason: str | None) -> None:
    try:
        get_email_delivery().send_admin_decision(email=email, approved=approved, reason=reason)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Email notification is unavailable") from exc
