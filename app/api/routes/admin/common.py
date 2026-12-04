"""Access control shared by the administrator routes."""
from __future__ import annotations

from fastapi import Depends, HTTPException, status

from ....models import AccountStatus, User, UserRole
from ...deps import require_roles


def require_active_admin(user: User = Depends(require_roles(UserRole.ADMIN))) -> User:
    if user.account_status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator account is not active")
    return user
