"""One JSON error shape for every failure: FastAPI's `detail` plus a stable `error` object."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("legalshield")


def error_response(status_code: int, detail, message: str, headers: dict | None = None) -> JSONResponse:
    body = {"detail": detail, "error": {"status": status_code, "message": message}}
    return JSONResponse(status_code=status_code, content=jsonable_encoder(body), headers=headers)


async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return error_response(exc.status_code, exc.detail, message, getattr(exc, "headers", None))


async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Submitted values (passwords, codes) are never echoed back.
    errors = [{key: value for key, value in item.items() if key not in ("input", "ctx", "url")} for item in exc.errors()]
    first = errors[0] if errors else {}
    field = ".".join(str(part) for part in first.get("loc", []) if part not in ("body", "query", "path"))
    text = str(first.get("msg", "Invalid request")).removeprefix("Value error, ")
    return error_response(422, errors, f"{field}: {text}" if field else text)


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    message = "Something went wrong on the server. Please try again."
    return error_response(500, message, message)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unexpected_error)
