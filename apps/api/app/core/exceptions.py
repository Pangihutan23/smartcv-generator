import logging
from collections.abc import Awaitable, Callable
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as DatabaseTimeout
from starlette.exceptions import HTTPException
from starlette.responses import Response

from app.core.logging import log_failure
from app.schemas.health import ErrorBody, ErrorResponse


class DependencyUnavailable(Exception):
    code = "dependency_unavailable"
    message = "A required dependency is unavailable."


class DatabaseUnavailable(DependencyUnavailable):
    code = "database_unavailable"
    message = "The SmartCV AI database is unavailable."


class VectorUnavailable(DependencyUnavailable):
    code = "vector_unavailable"
    message = "The vector extension is unavailable."


class ApplicationError(Exception):
    status = 400
    code = "request_error"
    message = "The request failed."


class InvalidCredentials(ApplicationError):
    status = 401
    code = "invalid_credentials"
    message = "Invalid email or password."


class InvalidToken(ApplicationError):
    status = 401
    code = "invalid_token"
    message = "Invalid or expired token."


class OriginRejected(ApplicationError):
    status = 403
    code = "origin_rejected"
    message = "Request origin is not allowed."


class ResourceNotFound(ApplicationError):
    status = 404
    code = "not_found"
    message = "The resource was not found."


class EmailAlreadyRegistered(ApplicationError):
    status = 409
    code = "email_already_registered"
    message = "Email is already registered."


class PasswordPolicyError(ApplicationError):
    status = 422
    code = "password_policy"
    message = "Password does not meet the length requirements."


class AuthenticationUnavailable(DependencyUnavailable):
    code = "authentication_unavailable"
    message = "Authentication is not configured."


class PasswordResetUnavailable(DependencyUnavailable):
    code = "password_reset_unavailable"
    message = "Password reset is not available."


async def handle_application_error(_request: Request, exc: ApplicationError) -> JSONResponse:
    headers = {"Cache-Control": "no-store"}
    if exc.status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    return error_response(exc.status, exc.code, exc.message, headers=headers)


def error_response(
    status: int, code: str, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    payload = ErrorResponse(error=ErrorBody(code=code, message=message))
    return JSONResponse(payload.model_dump(), status_code=status, headers=headers)


async def handle_http_error(_request: Request, exc: HTTPException) -> JSONResponse:
    if exc.status_code >= 500:
        log_failure("http_error", exc)
        return error_response(exc.status_code, "internal_error", "An internal error occurred.")
    try:
        message = HTTPStatus(exc.status_code).phrase
    except ValueError:
        message = "The request failed."
    return error_response(exc.status_code, "http_error", message, headers=exc.headers)


async def handle_validation_error(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    return error_response(422, "validation_error", "The request did not pass validation.")


async def handle_dependency_error(_request: Request, exc: DependencyUnavailable) -> JSONResponse:
    log_failure(exc.code, exc, level=logging.WARNING)
    return error_response(503, exc.code, exc.message)


async def handle_connection_error(_request: Request, exc: Exception) -> JSONResponse:
    log_failure(DatabaseUnavailable.code, exc, level=logging.WARNING)
    return error_response(503, DatabaseUnavailable.code, DatabaseUnavailable.message)


async def handle_unexpected_errors(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    try:
        return await call_next(request)
    except Exception as exc:  # noqa: BLE001 -- application boundary; keep raw errors out of ASGI logs
        log_failure("internal_error", exc)
        return error_response(500, "internal_error", "An internal error occurred.")


def configure_error_handling(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(ApplicationError, handle_application_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(DependencyUnavailable, handle_dependency_error)
    for error_type in (OperationalError, InterfaceError, DatabaseTimeout):
        app.add_exception_handler(error_type, handle_connection_error)
    app.middleware("http")(handle_unexpected_errors)
