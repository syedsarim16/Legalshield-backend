"""The signed-in user's profile, proof document and account deletion."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.session import get_db
from ...models import AccountStatus, OtpCode, User, UserRole
from ...schemas import DeleteAccountRequest, UserOut, UserProfileUpdate
from ...core.security import utcnow, verify_password
from ...services.proofs import check_proof, proof_response, read_upload, save_proof
from ..deps import get_current_user

router = APIRouter(prefix="/users/me", tags=["users"])


@router.get("", response_model=UserOut)
def get_profile(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.patch("", response_model=UserOut)
def update_profile(
    data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if data.full_name is not None:
        current_user.full_name = " ".join(data.full_name.split())
    lawyer, ngo = current_user.lawyer_profile, current_user.ngo_profile
    lawyer_fields = (data.cities, data.pro_bono, data.sos_opt_in, data.bio, data.bar_council_no, data.specializations)
    if lawyer is None and any(value is not None for value in lawyer_fields):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only lawyer accounts have a directory profile")
    if lawyer is not None:
        if data.bar_council_no is not None:
            lawyer.bar_council_no = data.bar_council_no.strip()
        if data.specializations is not None:
            lawyer.specializations = [s.strip() for s in data.specializations if s.strip()]
        if data.cities is not None:
            lawyer.cities = data.cities
        if data.pro_bono is not None:
            lawyer.pro_bono = data.pro_bono
        if data.sos_opt_in is not None:
            lawyer.sos_opt_in = data.sos_opt_in
        if data.bio is not None:
            lawyer.bio = data.bio.strip() or None
    if ngo is not None:
        if data.organisation_name is not None:
            ngo.organisation_name = data.organisation_name.strip()
        if data.districts is not None:
            districts = [d.strip() for d in data.districts if d.strip()]
            if not districts:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="At least one district is required")
            ngo.districts = districts
    db.commit()
    db.refresh(current_user)
    return current_user


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    data: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Permanently delete the signed-in account after re-checking the password.

    Removed with it: refresh tokens (so every session ends), devices, emergency contacts,
    chat conversations, the lawyer / NGO profile with its proof document, and any
    pending verification codes. Access tokens already issued stop working at once because
    every request re-loads the user, which no longer exists.
    """
    if not verify_password(data.password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Password is incorrect")
    if current_user.role == UserRole.ADMIN:
        other_admins = db.scalar(
            select(User.id).where(
                User.role == UserRole.ADMIN, User.account_status == AccountStatus.ACTIVE, User.id != current_user.id
            ).limit(1)
        )
        if other_admins is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The last active administrator cannot be deleted")
    for otp in db.scalars(select(OtpCode).where(OtpCode.email == current_user.email)).all():
        db.delete(otp)
    db.delete(current_user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/proof-document", response_model=UserOut)
async def upload_proof_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Replace the lawyer / NGO proof document (JPG, PNG or PDF up to 4 MB, checked by file signature)."""
    profile = current_user.lawyer_profile or current_user.ngo_profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only lawyer and NGO accounts upload proof documents")
    content = await read_upload(file)
    extension = check_proof(content)
    save_proof(current_user, content, extension)
    profile.proof_uploaded_at = utcnow()
    db.commit()
    db.refresh(current_user)
    return current_user


@router.get("/proof-document")
def get_own_proof_document(current_user: User = Depends(get_current_user)) -> Response:
    """The signed-in lawyer / NGO monitor can view the document they submitted."""
    return proof_response(current_user)
