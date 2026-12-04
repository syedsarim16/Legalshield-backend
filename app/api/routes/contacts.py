"""Emergency contacts of the signed-in citizen."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.security import normalize_phone
from ...db.session import get_db
from ...models import EmergencyContact, User, UserRole
from ...schemas import EmergencyContactIn, EmergencyContactOut
from ..deps import get_current_user

router = APIRouter(prefix="/users/me/emergency-contacts", tags=["emergency contacts"])


@router.get("", response_model=list[EmergencyContactOut])
def list_emergency_contacts(current_user: User = Depends(get_current_user)) -> list[EmergencyContact]:
    return current_user.emergency_contacts


@router.post("", response_model=EmergencyContactOut, status_code=status.HTTP_201_CREATED)
def create_emergency_contact(
    data: EmergencyContactIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmergencyContact:
    if current_user.role != UserRole.CITIZEN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only citizens can manage emergency contacts")
    if data.is_primary:
        for contact in current_user.emergency_contacts:
            contact.is_primary = False
    contact = EmergencyContact(
        user_id=current_user.id,
        name=data.name,
        phone=normalize_phone(data.phone),
        relationship_label=data.relationship,
        is_primary=data.is_primary,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@router.patch("/{contact_id}", response_model=EmergencyContactOut)
def update_emergency_contact(
    contact_id: int,
    data: EmergencyContactIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmergencyContact:
    contact = db.scalar(select(EmergencyContact).where(EmergencyContact.id == contact_id, EmergencyContact.user_id == current_user.id))
    if contact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found")
    if data.is_primary:
        for item in current_user.emergency_contacts:
            item.is_primary = False
    contact.name = data.name
    contact.phone = normalize_phone(data.phone)
    contact.relationship_label = data.relationship
    contact.is_primary = data.is_primary
    db.commit()
    db.refresh(contact)
    return contact


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_emergency_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    contact = db.scalar(select(EmergencyContact).where(EmergencyContact.id == contact_id, EmergencyContact.user_id == current_user.id))
    if contact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found")
    db.delete(contact)
    db.commit()
