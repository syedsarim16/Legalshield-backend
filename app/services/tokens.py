from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..models import AccountStatus, RefreshToken, User
from ..core.security import as_utc, create_access_token, create_refresh_token, hash_refresh_token, utcnow


def issue_token_pair(db: Session, user: User) -> tuple[str, str, int]:
    settings = get_settings()
    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh_token),
            expires_at=utcnow() + timedelta(days=settings.refresh_token_days),
        )
    )
    db.commit()
    return access_token, refresh_token, settings.access_token_minutes * 60


def rotate_refresh_token(db: Session, refresh_token: str) -> tuple[User, str, str, int]:
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh_token)))
    if record is None or as_utc(record.expires_at) <= utcnow():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    user = db.get(User, record.user_id)
    if user is None or user.account_status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    if record.revoked:
        # Reuse of a rotated token invalidates the remaining session family.
        revoke_all_refresh_tokens(db, user.id)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token reuse detected")

    settings = get_settings()
    new_refresh = create_refresh_token()
    replacement = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(new_refresh),
        expires_at=utcnow() + timedelta(days=settings.refresh_token_days),
    )
    db.add(replacement)
    db.flush()
    record.revoked = True
    record.replaced_by_id = replacement.id
    db.commit()
    return user, create_access_token(user.id, user.role), new_refresh, settings.access_token_minutes * 60


def revoke_refresh_token(db: Session, refresh_token: str) -> None:
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh_token)))
    if record is not None:
        record.revoked = True
        db.commit()


def revoke_all_refresh_tokens(db: Session, user_id: int) -> None:
    records = db.scalars(select(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False))).all()
    for record in records:
        record.revoked = True
    db.commit()
