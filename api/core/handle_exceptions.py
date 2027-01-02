import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


def success_response(
    data: Any = None,
    message: str = "Request successful",
) -> dict:
    return {
        "success": True,
        "message": message,
        "data": data,
    }


def error_response(
    message: str,
    code: str = "INTERNAL_SERVER_ERROR",
    details: Any = None,
    request_id: str | None = None,
) -> dict:
    return {
        "success": False,
        "message": message,
        "error": {
            "code": code,
            "details": details,
        },
        "request_id": request_id,
    }


class AppException(Exception):
    """Lightweight application exception for expected domain/business errors."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "BAD_REQUEST",
        details: Any = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details
        super().__init__(message)


_STATUS_CODE_MAP: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
    status.HTTP_401_UNAUTHORIZED: "UNAUTHORIZED",
    status.HTTP_403_FORBIDDEN: "FORBIDDEN",
    status.HTTP_404_NOT_FOUND: "NOT_FOUND",
    status.HTTP_405_METHOD_NOT_ALLOWED: "METHOD_NOT_ALLOWED",
    status.HTTP_409_CONFLICT: "CONFLICT",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "VALIDATION_ERROR",
    status.HTTP_429_TOO_MANY_REQUESTS: "TOO_MANY_REQUESTS",
    status.HTTP_503_SERVICE_UNAVAILABLE: "SERVICE_UNAVAILABLE",
}


def _get_request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _format_validation_errors(errors: list[dict[str, Any]]) -> list[dict[str, str]]:
    formatted: list[dict[str, str]] = []
    for err in errors:
        loc_parts = [str(part) for part in err.get("loc", ()) if part != "body"]
        field = ".".join(loc_parts) if loc_parts else "request"
        msg = str(err.get("msg", "Invalid value"))
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        formatted.append({"field": field, "message": msg})
    return formatted


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized exception handlers to the FastAPI application."""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response(
                message=exc.message,
                code=exc.code,
                details=exc.details,
                request_id=_get_request_id(request),
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        code = _STATUS_CODE_MAP.get(exc.status_code, "HTTP_ERROR")
        message = (
            exc.detail
            if isinstance(exc.detail, str) and exc.detail.strip()
            else "Request could not be processed."
        )
        details = None if isinstance(exc.detail, str) else exc.detail
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response(
                message=message,
                code=code,
                details=details,
                request_id=_get_request_id(request),
            ),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        details = _format_validation_errors(list(exc.errors()))
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=error_response(
                message="Validation failed. Please check the submitted fields.",
                code="VALIDATION_ERROR",
                details=details,
                request_id=_get_request_id(request),
            ),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(
        request: Request,
        exc: IntegrityError,
    ) -> JSONResponse:
        logger.warning("Database integrity error: %s", exc)
        pgcode = getattr(exc.orig, "pgcode", None)
        if pgcode == "23505":
            status_code = status.HTTP_409_CONFLICT
            code = "CONFLICT"
            message = "A record with the same unique values already exists."
        elif pgcode == "23514":
            status_code = status.HTTP_400_BAD_REQUEST
            code = "VALIDATION_ERROR"
            message = "One or more values violate data validation rules."
        elif pgcode == "23503":
            status_code = status.HTTP_400_BAD_REQUEST
            code = "BAD_REQUEST"
            message = "Referenced resource does not exist or cannot be modified."
        elif pgcode == "23502":
            status_code = status.HTTP_400_BAD_REQUEST
            code = "VALIDATION_ERROR"
            message = "A required field is missing."
        else:
            status_code = status.HTTP_409_CONFLICT
            code = "CONFLICT"
            message = "The request could not be completed due to a data conflict."

        return JSONResponse(
            status_code=status_code,
            content=error_response(
                message=message,
                code=code,
                details=None,
                request_id=_get_request_id(request),
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(
        request: Request,
        exc: SQLAlchemyError,
    ) -> JSONResponse:
        logger.exception("Unhandled database error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response(
                message="A database error occurred. Please try again later.",
                code="DATABASE_ERROR",
                details=None,
                request_id=_get_request_id(request),
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception("Unhandled server error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response(
                message="An unexpected error occurred. Please try again later.",
                code="INTERNAL_SERVER_ERROR",
                details=None,
                request_id=_get_request_id(request),
            ),
        )
