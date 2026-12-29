"""Every error leaves in one shape: {"error": {code, message, request_id}} (docs/06)."""
import logging
import socket

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.exceptions import HTTPException

from app.logging_setup import request_id

log = logging.getLogger("sentinel.api")

CODES = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed",
         409: "conflict", 413: "payload_too_large", 422: "validation_error", 429: "rate_limited",
         500: "internal_error", 503: "unavailable"}


class ApiError(Exception):
    def __init__(self, status: int, message: str, headers: dict | None = None):
        super().__init__(message)
        self.status, self.message, self.headers = status, message, headers


def error_response(status: int, message: str, headers: dict | None = None) -> JSONResponse:
    body = {"error": {"code": CODES.get(status, "error"), "message": message, "request_id": request_id.get()}}
    return JSONResponse(body, status_code=status, headers=headers)


def database_unavailable(exc: Exception) -> bool:
    """True when retrying later can succeed: no connection, a lost one, or a server short of resources."""
    if isinstance(exc, PoolTimeout):
        return True
    if isinstance(exc, DBAPIError):
        state = str(getattr(exc.orig, "sqlstate", "") or "")
        return exc.connection_invalidated or state[:2] in ("08", "53") or state in ("57P01", "57P02", "57P03")
    # asyncpg raises these unwrapped while connecting; a plain OSError means every address failed.
    return isinstance(exc, (ConnectionError, TimeoutError, socket.gaierror)) or type(exc) is OSError


def install(app: FastAPI) -> None:
    async def unavailable(_, exc: Exception):
        if not database_unavailable(exc):
            raise exc  # anything else is a fault of ours and stays a 500
        log.warning("database_unavailable", extra={"kind": type(exc).__name__})
        return error_response(503, "database unavailable", {"Retry-After": "5"})

    for kind in (OSError, DBAPIError, PoolTimeout):
        app.add_exception_handler(kind, unavailable)

    @app.exception_handler(ApiError)
    async def api_error(_, exc: ApiError):
        return error_response(exc.status, exc.message, exc.headers)

    @app.exception_handler(HTTPException)
    async def http_error(_, exc: HTTPException):
        return error_response(exc.status_code, str(exc.detail), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def invalid(_, exc: RequestValidationError):
        # Location and reason only: echoing the input would reflect hostile alert content.
        parts = [f"{'.'.join(str(p) for p in e['loc'])[:100]}: {e['msg']}" for e in exc.errors()[:5]]
        return error_response(422, "; ".join(parts))
