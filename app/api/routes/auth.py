from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.session import get_db
from ...core.config import get_settings
from ..deps import get_optional_user
from ...models import AccountStatus, AdminApprovalStatus, OtpPurpose, User, UserRole, VerificationStatus
from ...schemas import (
    LoginRequest,
    LogoutRequest,
    OtpRequest,
    OtpResponse,
    OtpVerifyRequest,
    OtpVerifyResponse,
    PasswordResetCodeCheck,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
)
from ...core.security import hash_password, normalize_email
from ...services.ratelimit import rate_limiter
from ...services.auth import authenticate_user, register_user
from ...services.proofs import check_proof, read_upload
from ...services.otp import otp_service
from ...services.tokens import revoke_all_refresh_tokens, revoke_refresh_token, rotate_refresh_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    user, otp_id, expires_at = register_user(db, data)
    return RegisterResponse(user=user, otp_id=otp_id, expires_at=expires_at)


def _split(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").replace("\n", ",").split(",") if item.strip()]


@router.post("/register/professional", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_professional(
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    phone: str | None = Form(default=None),
    cnic: str | None = Form(default=None),
    bar_council_no: str | None = Form(default=None),
    specializations: str | None = Form(default=None, description="Comma-separated"),
    organisation_name: str | None = Form(default=None),
    districts: str | None = Form(default=None, description="Comma-separated"),
    cities: str | None = Form(default=None, description="Comma-separated cities a lawyer serves"),
    pro_bono: bool = Form(default=False),
    sos_opt_in: bool = Form(default=False),
    proof_document: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> RegisterResponse:
    """Lawyer / NGO monitor registration with the mandatory proof document (JPG, PNG or PDF, up to 4 MB)."""
    if role not in ("lawyer", "ngo_monitor"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="role must be lawyer or ngo_monitor")
    try:
        data = RegisterRequest(
            full_name=full_name, email=email, password=password, role=role, phone=phone, cnic=cnic,
            bar_council_no=bar_council_no, specializations=_split(specializations),
            organisation_name=organisation_name, districts=_split(districts),
            cities=_split(cities) if role == "lawyer" else [],
            pro_bono=pro_bono if role == "lawyer" else False,
            sos_opt_in=sos_opt_in if role == "lawyer" else False,
        )
    except ValidationError as exc:
        first = exc.errors()[0]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{'.'.join(str(p) for p in first['loc'])}: {first['msg'].removeprefix('Value error, ')}",
        ) from exc
    content = await read_upload(proof_document)
    extension = check_proof(content)
    user, otp_id, expires_at = register_user(db, data, proof=(content, extension))
    return RegisterResponse(user=user, otp_id=otp_id, expires_at=expires_at)


@router.post("/otp/request", response_model=OtpResponse)
def request_otp(
    data: OtpRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> OtpResponse:
    email = normalize_email(data.email)
    user = db.scalar(select(User).where(User.email == email))
    if data.purpose == OtpPurpose.SIGNUP:
        if user is None or user.email_verified:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No pending registration exists for this email")
    elif data.purpose == OtpPurpose.PHONE_CHANGE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Phone-change OTPs are not part of email verification")
    elif data.purpose == OtpPurpose.PASSWORD_RESET and user is None:
        # Do not reveal whether an email address is registered.
        return OtpResponse(message="If an account exists, a verification code has been sent.")
    if data.purpose == OtpPurpose.PASSWORD_RESET and current_user is not None and current_user.email != email:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only request a code for your own account")
    otp = otp_service.issue(db, email=email, purpose=data.purpose)
    return OtpResponse(otp_id=otp.id, expires_at=otp.expires_at, message="Verification code sent")


@router.post("/otp/verify", response_model=OtpVerifyResponse)
def verify_otp(data: OtpVerifyRequest, db: Session = Depends(get_db)) -> OtpVerifyResponse:
    if data.purpose == OtpPurpose.PHONE_CHANGE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Phone-change OTPs are not part of email verification")
    otp_service.verify(db, email=data.email, purpose=data.purpose, code=data.code)
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    if data.purpose != OtpPurpose.SIGNUP:
        return OtpVerifyResponse(verified=True, message="Verification code accepted")
    user.email_verified = True
    # Citizens are verified by email alone. Lawyer/NGO accounts stay "pending" until an admin reviews their proof.
    if user.role == UserRole.CITIZEN or user.requested_admin:
        user.verification_status = VerificationStatus.VERIFIED
    user.account_status = (
        AccountStatus.PENDING_ADMIN_APPROVAL
        if user.requested_admin and user.admin_approval_status == AdminApprovalStatus.PENDING
        else AccountStatus.ACTIVE
    )
    db.commit()
    if user.requested_admin:
        message = "Email verified. Your admin registration is pending approval."
    elif user.role in (UserRole.LAWYER, UserRole.NGO_MONITOR):
        message = "Email verified. You can log in; upload your proof document so an administrator can verify your account."
    else:
        message = "Email verified. You can now log in."
    return OtpVerifyResponse(verified=True, message=message)


@router.post("/password/verify-code", response_model=OtpVerifyResponse)
def verify_password_reset_code(data: PasswordResetCodeCheck, db: Session = Depends(get_db)) -> OtpVerifyResponse:
    """Step 2 of password reset: check the emailed code before asking for a new password.

    The code is not consumed here; /password/reset checks it again and consumes it.
    """
    otp_service.verify(db, email=data.email, purpose=OtpPurpose.PASSWORD_RESET, code=data.code, consume=False)
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not user.email_verified:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid password reset request")
    return OtpVerifyResponse(verified=True, message="Code verified. Choose a new password.")


@router.post("/password/reset", response_model=OtpVerifyResponse)
def reset_password(data: PasswordResetRequest, db: Session = Depends(get_db)) -> OtpVerifyResponse:
    otp_service.verify(db, email=data.email, purpose=OtpPurpose.PASSWORD_RESET, code=data.code)
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not user.email_verified:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid password reset request")
    user.password_hash = hash_password(data.new_password)
    revoke_all_refresh_tokens(db, user.id)
    db.commit()
    return OtpVerifyResponse(verified=True, message="Password changed successfully")


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    settings = get_settings()
    rate_limiter.hit(
        db,
        f"login:{data.email}",
        limit=settings.login_rate_limit,
        window_seconds=settings.login_rate_window_minutes * 60,
        detail="Too many sign-in attempts. Please try again later.",
    )
    _, access_token, refresh_token, expires_in = authenticate_user(db, data.email, data.password)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, expires_in=expires_in)


@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    _, access_token, refresh_token, expires_in = rotate_refresh_token(db, data.refresh_token)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, expires_in=expires_in)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    data: LogoutRequest,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> Response:
    """Revoke the presented refresh token (no access token needed) or, with all_sessions, every session."""
    if data.all_sessions:
        if current_user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
        revoke_all_refresh_tokens(db, current_user.id)
    elif data.refresh_token:
        revoke_refresh_token(db, data.refresh_token)
    else:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="refresh_token is required")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
