from __future__ import annotations

from datetime import timedelta
import hmac
import logging

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..models import OtpCode, OtpPurpose
from ..core.security import as_utc, generate_otp, hash_otp, normalize_email, utcnow
from .delivery import get_email_delivery

logger = logging.getLogger("legalshield.otp")


class OtpService:
    def issue(self, db: Session, *, email: str, purpose: OtpPurpose) -> OtpCode:
        settings = get_settings()
        email = normalize_email(email)
        window_start = utcnow() - timedelta(minutes=settings.otp_request_window_minutes)
        recent = db.scalars(
            select(OtpCode.id).where(
                OtpCode.email == email,
                OtpCode.purpose == purpose,
                OtpCode.created_at >= window_start,
            )
        ).all()
        if len(recent) >= settings.otp_request_limit:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many verification requests")

        # A new request invalidates every earlier unconsumed code for this email/purpose.
        db.execute(
            update(OtpCode)
            .where(OtpCode.email == email, OtpCode.purpose == purpose, OtpCode.consumed.is_(False))
            .values(consumed=True)
        )
        code = generate_otp()
        otp = OtpCode(
            email=email,
            purpose=purpose,
            code_hash=hash_otp(email, purpose.value, code),
            expires_at=utcnow() + timedelta(minutes=settings.otp_expire_minutes),
        )
        db.add(otp)
        db.commit()
        db.refresh(otp)
        try:
            get_email_delivery().send_verification_code(
                email=email,
                code=code,
                expires_minutes=settings.otp_expire_minutes,
                purpose=purpose.value,
            )
        except Exception as exc:
            # The code remains hashed in the database and can be requested again;
            # it is never returned in an API response or written to logs.
            # Log only the failure reason (SMTP error), never the code itself.
            logger.error("Email delivery failed for %s OTP: %s: %s", purpose.value, type(exc).__name__, exc)
            otp.consumed = True
            db.commit()
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Email delivery is unavailable")
        return otp

    def verify(self, db: Session, *, email: str, purpose: OtpPurpose, code: str, consume: bool = True) -> OtpCode:
        """Check a code. With consume=False a correct code stays usable (wrong guesses still count)."""
        settings = get_settings()
        email = normalize_email(email)
        otp = db.scalar(
            select(OtpCode)
            .where(
                OtpCode.email == email,
                OtpCode.purpose == purpose,
                OtpCode.consumed.is_(False),
            )
            .order_by(OtpCode.id.desc())
            .limit(1)
        )
        if otp is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code")
        if as_utc(otp.expires_at) <= utcnow():
            otp.consumed = True
            db.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code")
        if otp.attempts >= settings.otp_max_attempts:
            otp.consumed = True
            db.commit()
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Verification attempt limit exceeded")

        otp.attempts += 1
        valid = hmac.compare_digest(hash_otp(email, purpose.value, code), otp.code_hash)
        if not valid:
            if otp.attempts >= settings.otp_max_attempts:
                otp.consumed = True
            db.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code")
        if consume:
            otp.consumed = True
        db.commit()
        return otp


otp_service = OtpService()
