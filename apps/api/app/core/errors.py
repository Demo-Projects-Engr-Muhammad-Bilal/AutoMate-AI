"""Structured application errors and their HTTP mapping.

Every error response uses the shape {"error": {"code": str, "message": str}}.
Internal details (stack traces, provider messages) are logged, never returned.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code = 500
    code = "internal_error"
    public_message = "Something went wrong. Please try again."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.public_message)
        self.message = message or self.public_message
        self.conversation_id = None  # set when the error happened inside a conversation
        self.retry_after: int | None = None  # seconds, sent as Retry-After


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    public_message = "The requested resource was not found."


class BadRequestError(AppError):
    status_code = 400
    code = "bad_request"
    public_message = "The request could not be processed."


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    public_message = "This conflicts with existing data."


class AuthenticationError(AppError):
    status_code = 401
    code = "unauthenticated"
    public_message = "Please sign in."


class PermissionDeniedError(AppError):
    status_code = 403
    code = "forbidden"
    public_message = "You do not have permission to do this."


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"
    public_message = "Too many attempts. Please wait a minute and try again."


class ServiceNotConfiguredError(AppError):
    status_code = 503
    code = "not_configured"
    public_message = "This feature is not configured on the server yet."


class ExternalServiceError(AppError):
    status_code = 502
    code = "upstream_error"
    public_message = "An external service did not respond correctly. Please try again."


class AIServiceUnavailableError(AppError):
    status_code = 503
    code = "ai_unavailable"
    public_message = "The assistant is temporarily unavailable. Please try again shortly."


class AIRateLimitedError(AppError):
    status_code = 429
    code = "ai_rate_limited"
    public_message = "The assistant is receiving too many requests. Please wait a moment and try again."


def _error_body(code: str, message: str, **extra) -> dict:
    return {"error": {"code": code, "message": message, **extra}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        extra = {"conversation_id": str(exc.conversation_id)} if exc.conversation_id else {}
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
        return JSONResponse(status_code=exc.status_code, headers=headers,
                            content=_error_body(exc.code, exc.message, **extra))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"field": ".".join(str(p) for p in err["loc"] if p != "body"), "message": err["msg"]}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_error_body("validation_error", "The request is invalid.", details=details),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_error_body("http_error", str(exc.detail)))

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content=_error_body(AppError.code, AppError.public_message))
