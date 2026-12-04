"""Enumerations shared by the models, schemas and services."""
from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    CITIZEN = "citizen"
    LAWYER = "lawyer"
    NGO_MONITOR = "ngo_monitor"
    ADMIN = "admin"


class VerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    SUSPENDED = "suspended"
    REJECTED = "rejected"


class AccountStatus(StrEnum):
    PENDING_EMAIL = "pending_email"
    PENDING_ADMIN_APPROVAL = "pending_admin_approval"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"
    REJECTED = "rejected"


class AdminApprovalStatus(StrEnum):
    NONE = "none"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class OtpPurpose(StrEnum):
    SIGNUP = "signup"
    PASSWORD_RESET = "password_reset"
    PHONE_CHANGE = "phone_change"


class Compoundability(StrEnum):
    """CrPC s.345: (1) compoundable by the parties, (2) only with the Court's permission."""

    COMPOUNDABLE = "compoundable"
    WITH_COURT_PERMISSION = "with_court_permission"
    NON_COMPOUNDABLE = "non_compoundable"


COMPOUNDABILITY_LABELS = {
    Compoundability.COMPOUNDABLE: "Compoundable",
    Compoundability.WITH_COURT_PERMISSION: "Compoundable with court permission",
    Compoundability.NON_COMPOUNDABLE: "Non-compoundable",
}


class ReviewStatus(StrEnum):
    PENDING_LEGAL_REVIEW = "pending_legal_review"
    ADVISOR_REVIEWED = "advisor_reviewed"
