import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.errors import ServiceError

logger = logging.getLogger(__name__)


def error_response(status_code, code, message, details=None):
    """Build our standard error JSON in one place."""
    return JSONResponse(
        status_code=status_code,
        content={"success": False,
                 "error": {"code": code, "message": message, "details": details or {}}},
    )


def register_error_handlers(app):
    """Attach our error handlers to the app."""

    @app.exception_handler(ServiceError)
    def handle_service_error(request: Request, exc: ServiceError):
        return error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(request: Request, exc: RequestValidationError):
        return error_response(422, "VALIDATION_ERROR", "Some input values are not valid.",
                              {"errors": exc.errors()})

    @app.exception_handler(StarletteHTTPException)
    def handle_http_error(request: Request, exc: StarletteHTTPException):
        return error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))

    @app.exception_handler(Exception)
    def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("Unexpected error on %s", request.url.path)
        return error_response(500, "INTERNAL_ERROR", "Something went wrong. Please try again.")
