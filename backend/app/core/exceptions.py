"""Centralized exception definitions and structured JSON error handlers."""

from http import HTTPStatus
import logging
from typing import Any
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException


logger = logging.getLogger("arogyaone.exceptions")


class ErrorDetail(BaseModel):
    """Consistent error envelope payload."""

    code: str
    message: str
    details: Any = None
    request_id: str


class ErrorResponse(BaseModel):
    """Top-level error response model."""

    error: ErrorDetail


class AppException(Exception):
    """Base domain/application exception producing structured error responses."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def get_request_id(request: Request) -> str:
    """Retrieve the active request ID from request state or generate a fallback."""
    req_id = getattr(request.state, "request_id", None)
    if isinstance(req_id, str) and req_id:
        return req_id
    return f"req_{uuid.uuid4().hex[:12]}"


def _build_error_response(
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    details: Any = None,
) -> JSONResponse:
    """Build a JSONResponse adhering to the standardized ErrorResponse schema."""
    payload = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            details=details,
            request_id=request_id,
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(),
        headers={"X-Request-ID": request_id},
    )


def _http_status_to_code(status_code: int) -> str:
    """Map HTTP status codes to consistent uppercase error codes."""
    mapping = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMIT_EXCEEDED",
    }
    if status_code in mapping:
        return mapping[status_code]
    try:
        return HTTPStatus(status_code).name
    except ValueError:
        return "HTTP_ERROR"


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized exception handlers on the FastAPI application."""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        request_id = get_request_id(request)
        return _build_error_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            request_id=request_id,
            details=exc.details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        request_id = get_request_id(request)
        code = _http_status_to_code(exc.status_code)
        message = (
            "The requested resource was not found."
            if exc.status_code == 404 and exc.detail == "Not Found"
            else str(exc.detail)
        )
        return _build_error_response(
            status_code=exc.status_code,
            code=code,
            message=message,
            request_id=request_id,
            details=None,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        request_id = get_request_id(request)
        sanitized_errors = [
            {
                "loc": list(err.get("loc", ())),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return _build_error_response(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            request_id=request_id,
            details=sanitized_errors,
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(
        request: Request,
        exc: SQLAlchemyError,
    ) -> JSONResponse:
        request_id = get_request_id(request)
        logger.error(
            "Database query error (%s) on %s %s",
            type(exc).__name__,
            request.method,
            request.url.path,
            extra={"request_id": request_id},
        )
        return _build_error_response(
            status_code=503,
            code="DATABASE_UNAVAILABLE",
            message="A temporary database error occurred.",
            request_id=request_id,
            details=None,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        request_id = get_request_id(request)
        logger.exception(
            "Unhandled application exception on %s %s",
            request.method,
            request.url.path,
            extra={"request_id": request_id},
        )
        return _build_error_response(
            status_code=500,
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected error occurred.",
            request_id=request_id,
            details=None,
        )
