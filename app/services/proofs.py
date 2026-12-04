"""Lawyer / NGO proof documents: JPG, PNG or PDF, validated by file signature."""
from __future__ import annotations

from fastapi import HTTPException, Response, UploadFile, status

from ..core.config import get_settings
from ..models import ProofDocument, User

SIGNATURES = (
    (b"\xff\xd8\xff", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"%PDF-", "pdf"),
)
MEDIA_TYPES = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}


def check_proof(content: bytes) -> str:
    """Return the file extension for valid content or raise a 4xx error."""
    if not content:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="The proof document is empty")
    limit = get_settings().proof_max_bytes
    if len(content) > limit:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"The file must be {limit // (1024 * 1024)} MB or smaller",
        )
    for signature, extension in SIGNATURES:
        if content.startswith(signature):
            return extension
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only JPG, PNG or PDF files are accepted")


async def read_upload(file: UploadFile) -> bytes:
    """Read at most one byte more than allowed, enough for `check_proof` to reject it."""
    return await file.read(get_settings().proof_max_bytes + 1)


def save_proof(user: User, content: bytes, extension: str) -> None:
    """Attach or replace the user's document; the caller commits."""
    if user.proof_document is None:
        user.proof_document = ProofDocument(extension=extension, content=content)
    else:
        user.proof_document.extension = extension
        user.proof_document.content = content


def proof_response(user: User | None) -> Response:
    """Serve a stored document inline, never cached, with its real content type."""
    document = user.proof_document if user is not None else None
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No proof document on file")
    return Response(
        content=document.content,
        media_type=MEDIA_TYPES.get(document.extension, "application/octet-stream"),
        headers={
            "Content-Disposition": f'inline; filename="proof-document.{document.extension}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
