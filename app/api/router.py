"""Every versioned endpoint, mounted under `API_PREFIX` (default `/api/v1`)."""
from fastapi import APIRouter

from .routes import admin, auth, chat, contacts, devices, directory, sections, system, users

api_router = APIRouter()
for router in (
    system.router,
    auth.router,
    users.router,
    devices.router,
    contacts.router,
    chat.router,
    sections.router,
    directory.router,
    directory.organisations_router,
    admin.router,
):
    api_router.include_router(router)
