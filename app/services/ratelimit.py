"""Sliding-window rate limiter backed by the database.

Serverless deployments run several short-lived instances, so counters kept in memory
would reset constantly and never be shared.
"""
from __future__ import annotations

import time

from fastapi import HTTPException, status
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from ..core.security import keyed_hash
from ..models import RateLimitHit


class RateLimiter:
    def hit(self, db: Session, key: str, *, limit: int, window_seconds: float, detail: str = "Too many requests") -> None:
        """Count one request for `key`, or raise 429 if the window is already full. Commits."""
        hashed = keyed_hash(key, purpose="rate-limit")
        now = time.time()
        if db.get_bind().dialect.name == "postgresql":
            # Serialise concurrent requests for the same key until the commit below.
            db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": hashed})
        db.execute(delete(RateLimitHit).where(RateLimitHit.key == hashed, RateLimitHit.hit_at <= now - window_seconds))
        hits = db.scalars(select(RateLimitHit.hit_at).where(RateLimitHit.key == hashed).order_by(RateLimitHit.hit_at)).all()
        if len(hits) >= limit:
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=detail,
                headers={"Retry-After": str(int(window_seconds - (now - hits[0])) + 1)},
            )
        db.add(RateLimitHit(key=hashed, hit_at=now))
        db.commit()

    def reset(self, db: Session) -> None:
        db.execute(delete(RateLimitHit))
        db.commit()


rate_limiter = RateLimiter()
