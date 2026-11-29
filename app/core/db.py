import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

logger = logging.getLogger(__name__)


async def init_database(engine: AsyncEngine) -> None:
    """Prepare the database on application startup.

    Enables the pgvector extension only — safe to run on every startup because it is idempotent.

    Note: Do NOT create the database here. The application must already be able to connect
    to the target database, so database creation belongs to one-time provisioning
    (manual SQL or docker-compose), not application startup.
    """
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    logger.info("pgvector extension is ready")
