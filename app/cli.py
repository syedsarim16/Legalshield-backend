"""Administration commands: `python -m app.cli --help`."""
from __future__ import annotations

import argparse
import getpass
import secrets

from cryptography.fernet import Fernet
from sqlalchemy import select

from .core.config import get_settings
from .core.security import cnic_lookup_hash, encrypt_cnic, format_cnic, hash_password, normalize_email, normalize_phone
from .db.bootstrap import init_database
from .db.demo import seed_demo_accounts
from .db.session import SessionLocal, engine
from .models import AccountStatus, AdminApprovalStatus, User, UserRole, VerificationStatus


def init_db() -> None:
    counts = init_database()
    print(f"Database ready ({engine.url.render_as_string(hide_password=True)}). Statute records: {counts}")


def create_admin(email: str, name: str, phone: str | None, cnic: str | None) -> None:
    email = normalize_email(email)
    phone = normalize_phone(phone) if phone else None
    cnic = format_cnic(cnic) if cnic else None
    password = getpass.getpass("Administrator password: ")
    if len(password) < 8:
        raise SystemExit("Password must contain at least 8 characters")
    init_database()
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)) is not None:
            raise SystemExit("An account already exists for this email")
        db.add(
            User(
                role=UserRole.ADMIN,
                full_name=name,
                email=email,
                phone=phone,
                cnic_ciphertext=encrypt_cnic(cnic) if cnic else None,
                cnic_lookup_hash=cnic_lookup_hash(cnic) if cnic else None,
                password_hash=hash_password(password),
                phone_verified=True,
                email_verified=True,
                verification_status=VerificationStatus.VERIFIED,
                account_status=AccountStatus.ACTIVE,
                admin_approval_status=AdminApprovalStatus.APPROVED,
                requested_admin=False,
            )
        )
        db.commit()
    print("Administrator created.")


def seed_demo() -> None:
    init_database()
    with SessionLocal() as db:
        try:
            emails = seed_demo_accounts(db, get_settings())
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc
    print("Demo accounts ready (password: DEMO_PASSWORD in .env):")
    for email in emails:
        print(f"  {email}")


def generate_secrets() -> None:
    """Fresh values for the deployment environment variables."""
    print(f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}")
    print(f"OTP_PEPPER={secrets.token_urlsafe(48)}")
    print(f"CNIC_ENCRYPTION_KEY={Fernet.generate_key().decode()}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="LegalShield backend administration")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db", help="create / upgrade tables and load the statute records")
    commands.add_parser("seed-demo", help="create local test accounts (development only)")
    commands.add_parser("generate-secrets", help="print new random secrets for deployment")
    admin = commands.add_parser("create-admin", help="provision an administrator account")
    admin.add_argument("--email", required=True)
    admin.add_argument("--name", required=True)
    admin.add_argument("--phone")
    admin.add_argument("--cnic")
    args = parser.parse_args()
    if args.command == "init-db":
        init_db()
    elif args.command == "seed-demo":
        seed_demo()
    elif args.command == "generate-secrets":
        generate_secrets()
    else:
        create_admin(args.email, args.name, args.phone, args.cnic)


if __name__ == "__main__":
    main()
