"""Profile, device and emergency-contact schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.security import normalize_pk_mobile
from ..models import AccountStatus, AdminApprovalStatus, UserRole, VerificationStatus
from .common import clean_place_list


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    bar_council_no: str | None = Field(default=None, min_length=2, max_length=100)
    specializations: list[str] | None = Field(default=None, max_length=20)
    organisation_name: str | None = Field(default=None, min_length=2, max_length=200)
    districts: list[str] | None = Field(default=None, max_length=50)
    # Lawyer directory fields
    cities: list[str] | None = Field(default=None, max_length=20)
    pro_bono: bool | None = None
    sos_opt_in: bool | None = None
    bio: str | None = Field(default=None, max_length=1000)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value is not None else None

    @field_validator("cities", "districts")
    @classmethod
    def clean_places(cls, value: list[str] | None) -> list[str] | None:
        return clean_place_list(value) if value is not None else None


class LawyerProfileIn(BaseModel):
    bar_council_no: str = Field(min_length=2, max_length=100)
    specializations: list[str] = Field(default_factory=list, max_length=20)
    cities: list[str] = Field(default_factory=list, max_length=20)
    pro_bono: bool = False
    sos_opt_in: bool = False
    bio: str | None = None


class NgoProfileIn(BaseModel):
    organisation_name: str = Field(min_length=2, max_length=200)
    districts: list[str] = Field(default_factory=list, max_length=50)


class LawyerProfileOut(LawyerProfileIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    proof_document_uploaded: bool = False
    proof_document_type: str | None = None
    proof_uploaded_at: datetime | None = None


class NgoProfileOut(NgoProfileIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    proof_document_uploaded: bool = False
    proof_document_type: str | None = None
    proof_uploaded_at: datetime | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: UserRole
    full_name: str
    email: str
    phone: str | None
    email_verified: bool
    phone_verified: bool
    verification_status: VerificationStatus
    account_status: AccountStatus
    admin_approval_status: AdminApprovalStatus
    requested_admin: bool
    created_at: datetime
    admin_decision_at: datetime | None = None
    admin_decision_reason: str | None = None
    lawyer_profile: LawyerProfileOut | None = None
    ngo_profile: NgoProfileOut | None = None


class DeviceIn(BaseModel):
    token: str = Field(min_length=8, max_length=512)
    platform: str = Field(min_length=2, max_length=32)
    device_name: str | None = Field(default=None, max_length=120)
    app_version: str | None = Field(default=None, max_length=32)


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=72)


class DeviceOut(DeviceIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    revoked: bool
    created_at: datetime
    last_seen_at: datetime


class EmergencyContactIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=10, max_length=24)
    relationship: str | None = Field(default=None, max_length=80)
    is_primary: bool = False

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        try:
            return normalize_pk_mobile(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc


class EmergencyContactOut(EmergencyContactIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
