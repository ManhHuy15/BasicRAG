import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

from core.config import get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_service_key(
    x_api_key: str | None = Depends(api_key_header),
) -> None:
    """Authenticate service-to-service calls via the X-API-Key header.

    The header is optional in the signature so a missing key returns 401 (Unauthorized)
    instead of 422 (Validation Error), which is more accurate HTTP semantics.

    Uses secrets.compare_digest instead of `==` to prevent timing attacks: normal string
    comparison short-circuits on the first mismatched character, whereas compare_digest
    runs in constant time.
    """
    settings = get_settings()

    if not x_api_key or not secrets.compare_digest(x_api_key, settings.SERVICE_API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key or missing X-API-Key header.",
        )
