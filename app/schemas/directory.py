"""Public lawyer / organisation directory schemas."""
from __future__ import annotations

from pydantic import BaseModel


class LawyerDirectoryEntry(BaseModel):
    """Public directory card for a verified, active lawyer."""

    id: int
    full_name: str
    phone: str | None
    cities: list[str]
    specializations: list[str]
    pro_bono: bool
    sos_opt_in: bool
    bio: str | None


class OrganisationEntry(BaseModel):
    id: int
    organisation_name: str
    districts: list[str]
    phone: str | None


class SosRespondersResponse(BaseModel):
    city: str | None
    count: int
    lawyers: list[LawyerDirectoryEntry]
