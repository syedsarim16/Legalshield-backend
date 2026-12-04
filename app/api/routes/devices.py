"""Devices registered to the signed-in user."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.session import get_db
from ...models import Device, User
from ...schemas import DeviceIn, DeviceOut
from ..deps import get_current_user

router = APIRouter(prefix="/users/me/devices", tags=["devices"])


@router.get("", response_model=list[DeviceOut])
def list_devices(
    include_revoked: bool = False,
    current_user: User = Depends(get_current_user),
) -> list[Device]:
    """Registered devices of the signed-in user; removed (revoked) devices only on request."""
    return [device for device in current_user.devices if include_revoked or not device.revoked]


@router.post("", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def register_device(
    data: DeviceIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Device:
    device = db.scalar(select(Device).where(Device.user_id == current_user.id, Device.token == data.token))
    now = datetime.now(timezone.utc)
    if device is None:
        device = Device(
            user_id=current_user.id,
            token=data.token,
            platform=data.platform,
            device_name=data.device_name,
            app_version=data.app_version,
        )
        db.add(device)
    else:
        device.platform = data.platform
        device.device_name = data.device_name
        device.app_version = data.app_version
        device.revoked = False
        device.last_seen_at = now
    db.commit()
    db.refresh(device)
    return device


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def revoke_device(
    device_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Remove a device from the account. The row is kept as revoked (audit trail) and is
    re-activated if the same device registers again after signing in."""
    device = db.scalar(select(Device).where(Device.id == device_id, Device.user_id == current_user.id))
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    device.revoked = True
    db.commit()
