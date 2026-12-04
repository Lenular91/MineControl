"""Translate every failure into the single ``ErrorResponse`` format.

    {"error": {"code": "not_found", "message": "Not Found", "details": []}}

``code`` is stable and meant for the frontend; ``message`` is for humans.
Unexpected exceptions never leak their message (paths, internals) to clients.
"""

from collections.abc import Mapping, Sequence
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from minecontrol.schemas.errors import ErrorBody, ErrorDetail, ErrorResponse
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
    UnavailableError,
)


class ApiError(Exception):
    """An expected failure with its own error code, e.g. ``server_running``."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


_SERVICE_STATUS: dict[type[ServiceError], int] = {
    NotFoundError: 404,
    ConflictError: 409,
    RuleViolationError: 422,
    UnavailableError: 503,
}


def status_code_name(status_code: int) -> str:
    """``404`` → ``not_found``; ``405`` → ``method_not_allowed``."""
    try:
        phrase = HTTPStatus(status_code).phrase
    except ValueError:
        return "error"
    return phrase.lower().replace(" ", "_").replace("-", "_").replace("'", "")


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: Sequence[ErrorDetail] = (),
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=list(details)))
    return JSONResponse(body.model_dump(mode="json"), status_code=status_code, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = (
            exc.detail
            if isinstance(exc.detail, str) and exc.detail
            else HTTPStatus(exc.status_code).phrase
        )
        return error_response(
            exc.status_code, status_code_name(exc.status_code), message, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # The submitted value ("input") is deliberately not echoed back.
        details = [
            ErrorDetail(location=list(err["loc"]), message=err["msg"], type=err["type"])
            for err in exc.errors()
        ]
        return error_response(422, "validation_error", "Invalid request data.", details)

    @app.exception_handler(ApiError)
    async def api_error(_: Request, exc: ApiError) -> JSONResponse:
        return error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(ServiceError)
    async def service_error(_: Request, exc: ServiceError) -> JSONResponse:
        status_code = next(
            (code for kind, code in _SERVICE_STATUS.items() if isinstance(exc, kind)), 400
        )
        return error_response(status_code, exc.code, exc.message)

    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, __: Exception) -> JSONResponse:
        # Starlette still re-raises the exception afterwards, so uvicorn logs the traceback.
        return error_response(500, "internal_error", "An unexpected error occurred.")
