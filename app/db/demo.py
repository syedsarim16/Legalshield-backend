"""Ready-made accounts for trying the app on a development machine."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import Settings
from ..core.security import hash_password
from ..models import AccountStatus, AdminApprovalStatus, LawyerProfile, User, UserRole, VerificationStatus

DEMO_ACCOUNTS = (
    (UserRole.CITIZEN, "citizen@legalshield.test", "Demo Citizen"),
    (UserRole.LAWYER, "lawyer@legalshield.test", "Demo Lawyer"),
    (UserRole.ADMIN, "admin@legalshield.test", "Demo Admin"),
)


def seed_demo_accounts(db: Session, settings: Settings) -> list[str]:
    """Create the missing accounts and reset their password to DEMO_PASSWORD. Safe to repeat.

    Refuses to run anywhere but a local SQLite database: these accounts have a shared,
    known password.
    """
    if settings.is_deployed or not settings.sqlalchemy_url.startswith("sqlite"):
        raise ValueError("Demo accounts are only created on a local development database")
    password = settings.demo_password
    if not password or len(password) < 8:
        raise ValueError("Set DEMO_PASSWORD (at least 8 characters) in .env")
    emails = []
    for role, email, name in DEMO_ACCOUNTS:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(role=role, full_name=name, email=email, password_hash="")
            if role == UserRole.LAWYER:
                user.lawyer_profile = LawyerProfile(
                    bar_council_no="DEMO-001",
                    specializations=["Criminal law", "Bail"],
                    cities=["Islamabad", "Lahore"],
                    pro_bono=True,
                    sos_opt_in=True,
                    bio="Sample lawyer for local testing.",
                )
            db.add(user)
        user.password_hash = hash_password(password)
        user.email_verified = True
        user.account_status = AccountStatus.ACTIVE
        user.verification_status = VerificationStatus.VERIFIED
        user.admin_approval_status = (
            AdminApprovalStatus.NONE if role == UserRole.CITIZEN else AdminApprovalStatus.APPROVED
        )
        emails.append(email)
    db.commit()
    return emails
