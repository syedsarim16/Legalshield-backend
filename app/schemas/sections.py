"""Statute section schemas."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from ..models import COMPOUNDABILITY_LABELS, Compoundability, ReviewStatus


SectionKind = Literal["offence", "procedure", "definition", "general"]


class StatuteSectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    law: str
    section_number: str
    title: str
    chapter: str
    text_en: str
    kind: str
    bailable: bool | None
    cognizable: bool | None
    compoundable: Compoundability | None
    trial_court: str | None = None
    punishment: str | None
    source_ref: str
    version: str
    reviewed_by_advisor: bool
    review_status: str = ReviewStatus.PENDING_LEGAL_REVIEW.value
    review_notes: str | None = None
    edited_by_admin: bool = False
    updated_at: datetime | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def compoundable_label(self) -> str | None:
        return COMPOUNDABILITY_LABELS[self.compoundable] if self.compoundable else None


def _clean_section_number(value: str) -> str:
    cleaned = "".join(value.split()).upper()
    if not re.fullmatch(r"\d{1,4}(-?[A-Z]{1,3})?", cleaned):
        raise ValueError("Section number must look like 302, 489-F or 561-A")
    if re.fullmatch(r"\d+[A-Z]+", cleaned):
        cleaned = re.sub(r"^(\d+)([A-Z]+)$", r"\1-\2", cleaned)
    return cleaned


class StatuteSectionCreate(BaseModel):
    """Administrator input for a new statute record."""

    law: Literal["PPC", "CrPC"]
    section_number: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=2, max_length=255)
    chapter: str = Field(min_length=2, max_length=255)
    text_en: str = Field(min_length=10, max_length=20000)
    kind: SectionKind
    bailable: bool | None = None
    cognizable: bool | None = None
    compoundable: Compoundability | None = None
    trial_court: str | None = Field(default=None, max_length=255)
    punishment: str | None = Field(default=None, max_length=2000)
    source_ref: str = Field(min_length=3, max_length=255)
    version: str = Field(min_length=1, max_length=64)
    reviewed_by_advisor: bool = False
    review_notes: str | None = Field(default=None, max_length=4000)

    @field_validator("section_number")
    @classmethod
    def clean_number(cls, value: str) -> str:
        return _clean_section_number(value)

    @field_validator("title", "chapter", "trial_court", "punishment", "source_ref", "version", "review_notes")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class StatuteSectionUpdate(BaseModel):
    """Partial update; only the fields sent are changed. Send null to clear an optional field."""

    law: Literal["PPC", "CrPC"] | None = None
    section_number: str | None = Field(default=None, min_length=1, max_length=32)
    title: str | None = Field(default=None, min_length=2, max_length=255)
    chapter: str | None = Field(default=None, min_length=2, max_length=255)
    text_en: str | None = Field(default=None, min_length=10, max_length=20000)
    kind: SectionKind | None = None
    bailable: bool | None = None
    cognizable: bool | None = None
    compoundable: Compoundability | None = None
    trial_court: str | None = Field(default=None, max_length=255)
    punishment: str | None = Field(default=None, max_length=2000)
    source_ref: str | None = Field(default=None, min_length=3, max_length=255)
    version: str | None = Field(default=None, min_length=1, max_length=64)
    reviewed_by_advisor: bool | None = None
    review_notes: str | None = Field(default=None, max_length=4000)

    @field_validator("section_number")
    @classmethod
    def clean_number(cls, value: str | None) -> str | None:
        return _clean_section_number(value) if value is not None else None

    @field_validator("trial_court", "punishment", "review_notes")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class SectionSearchResponse(BaseModel):
    query: str | None
    law: str | None
    covered: bool
    message: str | None = None
    results: list[StatuteSectionOut]


class SectionLookupResponse(BaseModel):
    """Direct lookup result. A missing section is a not-covered result, never a guess."""

    covered: bool
    law: str
    section_number: str
    message: str | None = None
    section: StatuteSectionOut | None = None
