"""Validators shared by several request schemas."""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from ..core.security import normalize_email


def clean_place_list(value: list[str]) -> list[str]:
    """Trim, collapse spaces, drop blanks and case-insensitive duplicates; keep order."""
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in value:
        name = " ".join(str(item).split())
        if not name:
            continue
        if len(name) > 80:
            raise ValueError("Each city or district must be 80 characters or fewer")
        if name.lower() not in seen:
            seen.add(name.lower())
            cleaned.append(name)
    return cleaned


class EmailRequest(BaseModel):
    """Any request identified by an email address (stored trimmed and lower-cased)."""

    email: str = Field(min_length=5, max_length=320)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return normalize_email(value)
