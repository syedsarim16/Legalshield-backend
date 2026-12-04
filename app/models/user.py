"""Accounts, professional profiles, devices and emergency contacts."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.session import Base
from .enums import AccountStatus, AdminApprovalStatus, UserRole, VerificationStatus

if TYPE_CHECKING:
    from .auth import RefreshToken
    from .chat import ChatSession
    from .document import ProofDocument


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, native_enum=False), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)
    # The database column is named `cnic`, but only encrypted ciphertext is stored.
    cnic_ciphertext: Mapped[str | None] = mapped_column("cnic", String(512), nullable=True)
    cnic_lookup_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False),
        default=VerificationStatus.PENDING,
        nullable=False,
        index=True,
    )
    account_status: Mapped[AccountStatus] = mapped_column(
        Enum(AccountStatus, native_enum=False),
        default=AccountStatus.PENDING_EMAIL,
        nullable=False,
        index=True,
    )
    admin_approval_status: Mapped[AdminApprovalStatus] = mapped_column(
        Enum(AdminApprovalStatus, native_enum=False),
        default=AdminApprovalStatus.NONE,
        nullable=False,
        index=True,
    )
    requested_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Latest administrator decision on an admin / lawyer / NGO registration request.
    admin_decision_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_decision_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    admin_decided_by_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    lawyer_profile: Mapped[LawyerProfile | None] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan", lazy="selectin")
    ngo_profile: Mapped[NgoProfile | None] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan", lazy="selectin")
    proof_document: Mapped[ProofDocument | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan", lazy="selectin"
    )
    devices: Mapped[list[Device]] = relationship(back_populates="user", cascade="all, delete-orphan")
    emergency_contacts: Mapped[list[EmergencyContact]] = relationship(back_populates="user", cascade="all, delete-orphan")
    refresh_tokens: Mapped[list[RefreshToken]] = relationship(back_populates="user", cascade="all, delete-orphan")
    chat_sessions: Mapped[list[ChatSession]] = relationship(back_populates="user", cascade="all, delete-orphan")


class LawyerProfile(Base):
    __tablename__ = "lawyer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    bar_council_no: Mapped[str] = mapped_column(String(100), nullable=False)
    specializations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    # Cities in which the lawyer offers legal services (directory filtering, SOS matching).
    cities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    pro_bono: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Lawyers are only ever matched to SOS requests after opting in.
    sos_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    proof_uploaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="lawyer_profile")

    @property
    def proof_document_uploaded(self) -> bool:
        return self.user.proof_document is not None

    @property
    def proof_document_type(self) -> str | None:
        return self.user.proof_document.extension if self.user.proof_document else None


class NgoProfile(Base):
    __tablename__ = "ngo_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    organisation_name: Mapped[str] = mapped_column(String(200), nullable=False)
    districts: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    proof_uploaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="ngo_profile")

    @property
    def proof_document_uploaded(self) -> bool:
        return self.user.proof_document is not None

    @property
    def proof_document_type(self) -> str | None:
        return self.user.proof_document.extension if self.user.proof_document else None


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (UniqueConstraint("user_id", "token", name="uq_device_user_token"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    token: Mapped[str] = mapped_column(String(512), nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    device_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    app_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user: Mapped[User] = relationship(back_populates="devices")


class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    relationship_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped[User] = relationship(back_populates="emergency_contacts")

    @property
    def relationship(self) -> str | None:
        return self.relationship_label
