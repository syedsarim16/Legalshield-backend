"""Application entry point. Vercel and uvicorn both load `app` from this module."""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .api.router import api_router
from .core.config import get_settings
from .core.errors import register_error_handlers
from .db.bootstrap import prepare_database_on_startup

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    prepare_database_on_startup()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Authentication and roles, legal chat, PPC/CrPC sections, lawyer directory and administration.",
        lifespan=lifespan,
    )
    origins = settings.cors_origin_list
    wildcard = "*" in origins
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if wildcard else origins,
        allow_credentials=not wildcard,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(application)
    application.include_router(api_router, prefix=settings.api_prefix)

    @application.get("/", tags=["system"])
    def index() -> dict[str, str]:
        return {"name": settings.app_name, "version": __version__, "api": settings.api_prefix, "docs": "/docs"}

    @application.get("/health", tags=["system"])
    def liveness() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
