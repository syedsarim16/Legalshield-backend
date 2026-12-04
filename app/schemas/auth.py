"""Registration, verification and session schemas."""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from ..core.security import format_cnic, normalize_email, normalize_pk_mobile
from ..models import OtpPurpose, UserRole
from .common import EmailRequest, clean_place_list
from .users import UserOut


class RoleValue(StrEnum):
    CITIZEN = UserRole.CITIZEN.value
    LAWYER = UserRole.LAWYER.value
    NGO_MONITOR = UserRole.NGO_MONITOR.value
    ADMIN = UserRole.ADMIN.value


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=8, max_length=72)
    role: RoleValue = RoleValue.CITIZEN
    phone: str | None = Field(default=None, min_length=10, max_length=24)
    cnic: str | None = Field(default=None, min_length=13, max_length=20)
    bar_council_no: str | None = Field(default=None, max_length=100)
    specializations: list[str] = Field(default_factory=list, max_length=20)
    organisation_name: str | None = Field(default=None, max_length=200)
    districts: list[str] = Field(default_factory=list, max_length=50)
    cities: list[str] = Field(default_factory=list, max_length=20)
    pro_bono: bool = False
    sos_opt_in: bool = False

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("cities")
    @classmethod
    def clean_cities(cls, value: list[str]) -> list[str]:
        return clean_place_list(value)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            return normalize_pk_mobile(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc

    @field_validator("cnic")
    @classmethod
    def clean_cnic(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            return format_cnic(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc


class RegisterResponse(BaseModel):
    user: UserOut
    otp_id: int
    expires_at: datetime
    message: str = "Registration created. Verify the code sent to your email before logging in."


class OtpRequest(EmailRequest):
    purpose: OtpPurpose


class OtpVerifyRequest(OtpRequest):
    code: str = Field(pattern=r"^\d{6}$")


class OtpResponse(BaseModel):
    otp_id: int | None = None
    expires_at: datetime | None = None
    message: str


class LoginRequest(EmailRequest):
    password: str = Field(min_length=1, max_length=72)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, min_length=20)
    all_sessions: bool = False


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class OtpVerifyResponse(BaseModel):
    verified: bool
    message: str


class PasswordResetCodeCheck(EmailRequest):
    code: str = Field(pattern=r"^\d{6}$")


class PasswordResetRequest(PasswordResetCodeCheck):
    new_password: str = Field(min_length=8, max_length=72)
