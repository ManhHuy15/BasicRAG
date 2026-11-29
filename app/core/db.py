import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

logger = logging.getLogger(__name__)


async def init_database(engine: AsyncEngine) -> None:
    """Chuẩn bị database lúc app khởi động.

    Chỉ bật extension pgvector — an toàn để chạy mỗi lần khởi động vì idempotent.

    Lưu ý: KHÔNG tạo database ở đây. App muốn chạy thì phải kết nối được vào
    database trước đã, nên việc tạo database là bước provisioning (làm 1 lần
    bằng tay hoặc docker-compose), không phải việc của app.
    """
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    logger.info("Extension pgvector da san sang")
