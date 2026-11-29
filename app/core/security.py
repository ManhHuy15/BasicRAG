import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

from core.config import get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_service_key(
    x_api_key: str | None = Depends(api_key_header),
) -> None:
    """Xác thực service-to-service qua header X-API-Key.

    Header để None thay vì bắt buộc, để khi THIẾU key trả 401 (Unauthorized)
    thay vì 422 (Validation Error) — đúng ngữ nghĩa HTTP hơn.

    Dùng compare_digest chứ không dùng `==`: so sánh chuỗi thông thường DỪNG NGAY
    ở ký tự đầu tiên khác nhau, nên thời gian phản hồi tiết lộ "đoán đúng được mấy
    ký tự". Kẻ tấn công đo thời gian có thể dò ra key từng ký tự một (timing attack).
    compare_digest luôn chạy hết, thời gian không đổi.
    """
    settings = get_settings()

    if not x_api_key or not secrets.compare_digest(x_api_key, settings.SERVICE_API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key không hợp lệ hoặc thiếu header X-API-Key.",
        )
