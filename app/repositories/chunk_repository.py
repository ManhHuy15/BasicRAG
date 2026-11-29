import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from dto.response import ChunkData

logger = logging.getLogger(__name__)

# =============================================================================
# The ONLY place that runs raw SQL against LangChain's tables.
#
# Why isolate it here: langchain_pg_embedding / langchain_pg_collection are
# created and owned by an EXTERNAL library. If LangChain changes its schema on
# upgrade, only this file needs updating instead of hunting SQL across services.
#
# Why raw SQL is needed: PGVector only supports deletion by ID (adelete(ids=...));
# it does not provide metadata-filtered deletion or chunk listing APIs.
# =============================================================================

_DELETE_BY_SOURCE_SQL = text(
    """
    DELETE FROM langchain_pg_embedding e
    USING langchain_pg_collection c
    WHERE e.collection_id = c.uuid
      AND c.name = :collection
      AND e.cmetadata->>'source' = :source
    """
)

# Scoped to the collection so we never accidentally delete chunks from another collection.
_DELETE_BY_ID_SQL = text(
    """
    DELETE FROM langchain_pg_embedding e
    USING langchain_pg_collection c
    WHERE e.collection_id = c.uuid
      AND c.name = :collection
      AND e.id = :chunk_id
    """
)

# Intentionally omit the `embedding` column — 1536-dim vectors are heavy and unused by the UI.
_SELECT_BY_SOURCE_SQL = text(
    """
    SELECT e.id, e.document, e.cmetadata
    FROM langchain_pg_embedding e
    JOIN langchain_pg_collection c ON e.collection_id = c.uuid
    WHERE c.name = :collection
      AND e.cmetadata->>'source' = :source
    ORDER BY (e.cmetadata->>'chunk_index')::int NULLS LAST, e.id
    """
)


class ChunkRepository:
    """Direct repository for LangChain's pgvector tables."""

    def __init__(self, engine: AsyncEngine, collection_name: str):
        self.engine = engine
        self.collection_name = collection_name

    async def delete_by_source(self, source: str) -> int:
        """Delete all chunks belonging to a document. Returns the number of deleted rows."""
        async with self.engine.begin() as conn:
            result = await conn.execute(
                _DELETE_BY_SOURCE_SQL,
                {"collection": self.collection_name, "source": source},
            )
            return result.rowcount or 0

    async def get_by_source(self, source: str) -> list[ChunkData]:
        """List all chunks for a document in their original document order."""
        async with self.engine.connect() as conn:
            result = await conn.execute(
                _SELECT_BY_SOURCE_SQL,
                {"collection": self.collection_name, "source": source},
            )
            return [
                ChunkData(
                    id=str(row.id),
                    content=row.document,
                    metadata=row.cmetadata or {},
                )
                for row in result
            ]

    async def delete_by_id(self, chunk_id: str) -> bool:
        """Delete a single chunk by ID. Returns True if a row was deleted."""
        async with self.engine.begin() as conn:
            result = await conn.execute(
                _DELETE_BY_ID_SQL,
                {"collection": self.collection_name, "chunk_id": chunk_id},
            )
            return (result.rowcount or 0) > 0
