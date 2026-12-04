from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    AccountStatus,
    AdminApprovalStatus,
    LawyerProfile,
    NgoProfile,
    OtpPurpose,
    User,
    UserRole,
    VerificationStatus,
)
from ..schemas import RegisterRequest
from ..core.security import cnic_lookup_hash, encrypt_cnic, hash_password, normalize_email, utcnow, verify_password
from .otp import otp_service
from .proofs import save_proof
from .tokens import issue_token_pair


def register_user(
    db: Session, data: RegisterRequest, proof: tuple[bytes, str] | None = None
) -> tuple[User, int, object]:
    email = normalize_email(data.email)
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account already exists for this email")
    if data.phone and db.scalar(select(User).where(User.phone == data.phone)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account already exists for this phone")
    if data.cnic and db.scalar(select(User).where(User.cnic_lookup_hash == cnic_lookup_hash(data.cnic))) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account already exists for this CNIC")
    if data.role == UserRole.LAWYER and not data.bar_council_no:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bar council number is required")
    if data.role == UserRole.NGO_MONITOR and not data.organisation_name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Organisation name is required")
    if data.role == UserRole.NGO_MONITOR and not [d for d in data.districts if d.strip()]:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="At least one district is required")

    if data.role in (UserRole.LAWYER, UserRole.NGO_MONITOR) and proof is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A proof document is required. Register through /auth/register/professional.",
        )
    requested_admin = data.role == UserRole.ADMIN
    professional = data.role in (UserRole.LAWYER, UserRole.NGO_MONITOR)
    user = User(
        # A pending admin request is deliberately stored as a non-admin role.
        # The role changes to ADMIN only inside an authorized approval transaction.
        role=UserRole.CITIZEN if requested_admin else UserRole(data.role.value),
        full_name=data.full_name,
        email=email,
        phone=data.phone,
        cnic_ciphertext=encrypt_cnic(data.cnic) if data.cnic else None,
        cnic_lookup_hash=cnic_lookup_hash(data.cnic) if data.cnic else None,
        password_hash=hash_password(data.password),
        phone_verified=False,
        email_verified=False,
        verification_status=VerificationStatus.PENDING,
        account_status=AccountStatus.PENDING_EMAIL,
        # Lawyer and NGO accounts stay pending until an administrator reviews the proof document.
        admin_approval_status=AdminApprovalStatus.PENDING if (requested_admin or professional) else AdminApprovalStatus.NONE,
        requested_admin=requested_admin,
    )
    db.add(user)
    db.flush()
    uploaded_at = utcnow() if proof else None
    if user.role == UserRole.LAWYER:
        db.add(
            LawyerProfile(
                user_id=user.id,
                bar_council_no=data.bar_council_no or "",
                specializations=data.specializations,
                cities=data.cities,
                pro_bono=data.pro_bono,
                sos_opt_in=data.sos_opt_in,
                proof_uploaded_at=uploaded_at,
            )
        )
    elif user.role == UserRole.NGO_MONITOR:
        db.add(
            NgoProfile(
                user_id=user.id,
                organisation_name=data.organisation_name or "",
                districts=[d.strip() for d in data.districts if d.strip()],
                proof_uploaded_at=uploaded_at,
            )
        )
    if proof and professional:
        save_proof(user, *proof)
    db.commit()
    db.refresh(user)
    try:
        otp = otp_service.issue(db, email=user.email, purpose=OtpPurpose.SIGNUP)
    except HTTPException:
        # The verification email could not be sent (or was rate limited).
        # Remove the half-created account so the person can simply register again
        # instead of being stuck with an unverified account and no code.
        db.delete(user)
        db.commit()
        raise
    return user, otp.id, otp.expires_at


def authenticate_user(db: Session, email: str, password: str) -> tuple[User, str, str, int]:
    email = normalize_email(email)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.email_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verify your email before logging in")
    if user.account_status == AccountStatus.PENDING_ADMIN_APPROVAL:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin registration is pending approval")
    if user.account_status in {
        AccountStatus.SUSPENDED,
        AccountStatus.DEACTIVATED,
        AccountStatus.REJECTED,
    }:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is not active")
    if user.account_status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is not active")
    access_token, refresh_token, expires_in = issue_token_pair(db, user)
    return user, access_token, refresh_token, expires_in
