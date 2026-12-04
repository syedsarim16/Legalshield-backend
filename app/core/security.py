from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from .config import get_settings
from ..models import UserRole


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    """Normalize SQLite's naive datetime values and timezone-aware values."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def normalize_phone(phone: str) -> str:
    value = "".join(ch for ch in phone.strip() if ch.isdigit() or ch == "+")
    if value.startswith("00"):
        value = "+" + value[2:]
    elif value.startswith("0"):
        value = "+92" + value[1:]
    elif not value.startswith("+"):
        value = "+" + value
    if len(value) < 10 or len(value) > 16 or not value[1:].isdigit():
        raise ValueError("Phone number must be a valid international number")
    return value


def normalize_pk_mobile(phone: str) -> str:
    """Pakistani mobile numbers only: 03XXXXXXXXX, 3XXXXXXXXX, 923XXXXXXXXX, +923XXXXXXXXX or 00923XXXXXXXXX."""
    digits = "".join(ch for ch in phone.strip() if ch.isdigit())
    if digits.startswith("0092"):
        digits = digits[4:]
    elif digits.startswith("92"):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or not digits.startswith("3"):
        raise ValueError("Enter a valid Pakistani mobile number, e.g. 0300 1234567")
    return "+92" + digits


def format_cnic(value: str) -> str:
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) != 13 or any(ch not in "0123456789- " for ch in value.strip()):
        raise ValueError("CNIC must contain 13 digits, e.g. 35202-1234567-1")
    return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"


def normalize_email(email: str) -> str:
    value = email.strip().lower()
    if (
        len(value) > 320
        or "@" not in value
        or value.startswith("@")
        or value.endswith("@")
        or value.count("@") != 1
        or "." not in value.split("@", 1)[1]
    ):
        raise ValueError("Email address must be valid")
    return value


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def keyed_hash(value: str, *, purpose: str = "") -> str:
    settings = get_settings()
    message = f"{purpose}:{value}".encode("utf-8")
    return hmac.new(settings.otp_pepper.encode("utf-8"), message, hashlib.sha256).hexdigest()


def hash_refresh_token(token: str) -> str:
    return keyed_hash(token, purpose="refresh-token")


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(email: str, purpose: str, code: str) -> str:
    return keyed_hash(f"{email}:{purpose}:{code}", purpose="otp")


def create_access_token(user_id: int, role: UserRole) -> str:
    settings = get_settings()
    now = utcnow()
    payload = {
        "sub": str(user_id),
        "role": role.value,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_minutes)).timestamp()),
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("Invalid or expired access token") from exc
    if payload.get("type") != "access" or not payload.get("sub"):
        raise ValueError("Invalid access token")
    return payload


def create_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def _fernet() -> Fernet:
    settings = get_settings()
    key = settings.cnic_encryption_key
    if not key:
        # Development fallback only. Production requires an explicit Fernet key.
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.jwt_secret_key.encode()).digest()).decode()
    return Fernet(key.encode())


def encrypt_cnic(cnic: str) -> str:
    return _fernet().encrypt(cnic.encode("utf-8")).decode("utf-8")


def decrypt_cnic(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt CNIC") from exc


def cnic_lookup_hash(cnic: str) -> str:
    return keyed_hash(cnic.strip(), purpose="cnic-lookup")
