import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


def _error(status_code: int, message: str) -> JSONResponse:
    """Gói lỗi vào ĐÚNG vỏ BaseResponse để client chỉ phải xử lý một hình dạng."""
    return JSONResponse(
        status_code=status_code,
        content={"status": "error", "message": message, "data": None},
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return _error(exc.status_code, str(exc.detail))


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Gộp các lỗi validate thành một câu đọc được, thay vì mảng lồng nhau khó parse
    problems = "; ".join(
        f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in exc.errors()
    )
    return _error(422, f"Dữ liệu gửi lên không hợp lệ. {problems}")


async def unhandled_exception_handler(request: Request, exc: Exception):
    # Không lộ chi tiết lỗi nội bộ ra ngoài — ghi log để lập trình viên tự tra
    logger.exception("Loi khong mong doi tai %s", request.url.path)
    return _error(500, "Đã xảy ra lỗi phía máy chủ.")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
