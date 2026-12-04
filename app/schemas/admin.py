"""Administrator decisions."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..models import AccountStatus


class AccountStatusUpdate(BaseModel):
    status: AccountStatus


class AdminDecisionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
