import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


def _error(status_code: int, message: str) -> JSONResponse:
    """Wrap errors in the exact BaseResponse envelope so clients only handle one shape."""
    return JSONResponse(
        status_code=status_code,
        content={"status": "error", "message": message, "data": None},
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return _error(exc.status_code, str(exc.detail))


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Flatten validation errors into a readable string instead of nested dicts
    problems = "; ".join(
        f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in exc.errors()
    )
    return _error(422, f"Invalid request payload. {problems}")


async def unhandled_exception_handler(request: Request, exc: Exception):
    # Never leak internal error details to clients — log the full traceback server-side
    logger.exception("Unexpected error at %s", request.url.path)
    return _error(500, "Internal server error.")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
