"""Operational tables."""
from __future__ import annotations

from sqlalchemy import Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..db.session import Base


class RateLimitHit(Base):
    """One counted request. Shared by all server instances, unlike an in-memory counter."""

    __tablename__ = "rate_limit_hits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)  # keyed hash, never raw e-mail
    hit_at: Mapped[float] = mapped_column(Float, nullable=False)  # Unix time
