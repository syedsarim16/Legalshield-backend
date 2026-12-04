"""Administrator API (`/admin/*`)."""
from fastapi import APIRouter

from . import sections, users

router = APIRouter(prefix="/admin", tags=["admin"])
router.include_router(users.router)
router.include_router(sections.router)
