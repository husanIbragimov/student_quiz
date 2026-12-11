import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base of every business error. Services raise it, the handler turns it into JSON."""

    status_code = 400
    code = "bad_request"
    message = "Bad request"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.message
        super().__init__(self.message)


class UnauthorizedError(AppError):
    status_code, code, message = 401, "unauthorized", "Authentication required"


class ForbiddenError(AppError):
    status_code, code, message = 403, "forbidden", "You do not have permission"


class NotFoundError(AppError):
    status_code, code, message = 404, "not_found", "Not found"


class ConflictError(AppError):
    status_code, code, message = 409, "conflict", "Already exists"


class TooManyRequestsError(AppError):
    status_code, code, message = 429, "too_many_requests", "Too many requests, try again later"


class IntegrationError(AppError):
    """An external service failed or did not answer."""

    status_code, code, message = 502, "integration_error", "External service is unavailable"


def error_response(status_code: int, code: str, message: str, **extra) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    body = {"code": code, "message": message, **extra}
    return JSONResponse(jsonable_encoder(body), status_code, headers)


async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message)


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # The rejected value is left out: it may be a password.
    errors = [
        {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()
    ]
    return error_response(422, "invalid_input", "Invalid input", errors=errors)


async def handle_integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
    # Last line of defence: two requests raced past the checks in the service.
    sqlstate = getattr(exc.orig, "sqlstate", None)
    if sqlstate == "23505":  # unique violation
        return error_response(409, "conflict", "Already exists")
    if sqlstate in ("23503", "23001"):  # foreign key violation
        return error_response(409, "conflict", "Related object is missing or still in use")
    return await handle_unexpected_error(request, exc)


async def handle_redis_error(request: Request, exc: RedisError) -> JSONResponse:
    logger.error("Redis is unavailable: %s", exc)
    return error_response(503, "service_unavailable", "Service is temporarily unavailable")


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error on %s", request.url.path, exc_info=exc)
    return error_response(500, "server_error", "Internal server error")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(IntegrityError, handle_integrity_error)
    app.add_exception_handler(RedisError, handle_redis_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
