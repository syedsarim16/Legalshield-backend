"""PPC / CrPC statute records."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..db.session import Base
from .enums import ReviewStatus


class StatuteSection(Base):
    __tablename__ = "statute_sections"
    __table_args__ = (UniqueConstraint("law", "section_number", name="uq_statute_law_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    law: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    section_number: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    chapter: Mapped[str] = mapped_column(String(255), nullable=False)
    text_en: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    bailable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    cognizable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # One of Compoundability's values, or None where it does not apply (procedural sections).
    compoundable: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # CrPC Schedule II, column 8: "By what Court triable".
    trial_court: Mapped[str | None] = mapped_column(String(255), nullable=True)
    punishment: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewed_by_advisor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), default="pending_legal_review", nullable=False)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Set when an administrator edits the record; seeding never overwrites such records.
    edited_by_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
