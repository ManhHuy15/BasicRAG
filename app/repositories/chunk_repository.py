import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from dto.response import ChunkData

logger = logging.getLogger(__name__)

# =============================================================================
# Nơi DUY NHẤT chạy SQL thô lên bảng của LangChain.
#
# Vì sao gom một chỗ: langchain_pg_embedding / langchain_pg_collection là bảng do
# THƯ VIỆN NGOÀI tạo và sở hữu. Nếu LangChain đổi schema khi nâng version, ta chỉ
# phải sửa đúng file này. Rải SQL khắp các service là mỗi lần nâng version lại đi
# dò từng chỗ.
#
# Vì sao phải viết SQL thô: PGVector 0.0.17 chỉ xoá được theo id (adelete(ids=...)),
# KHÔNG hỗ trợ xoá theo metadata filter, cũng không có API liệt kê chunk.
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

# Vẫn ràng buộc theo collection để không lỡ tay xoá chunk của collection khác.
_DELETE_BY_ID_SQL = text(
    """
    DELETE FROM langchain_pg_embedding e
    USING langchain_pg_collection c
    WHERE e.collection_id = c.uuid
      AND c.name = :collection
      AND e.id = :chunk_id
    """
)

# KHÔNG lấy cột `embedding` — vector 1536 chiều, kéo về chỉ tổ nặng mà UI không dùng.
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
    """Truy cập trực tiếp bảng vector của LangChain."""

    def __init__(self, engine: AsyncEngine, collection_name: str):
        self.engine = engine
        self.collection_name = collection_name

    async def delete_by_source(self, source: str) -> int:
        """Xoá mọi chunk của một tài liệu. Trả về số chunk đã xoá."""
        async with self.engine.begin() as conn:
            result = await conn.execute(
                _DELETE_BY_SOURCE_SQL,
                {"collection": self.collection_name, "source": source},
            )
            return result.rowcount or 0

    async def get_by_source(self, source: str) -> list[ChunkData]:
        """Liệt kê chunk của một tài liệu, theo đúng thứ tự trong tài liệu.
        """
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
        """Xoá một chunk lẻ. Trả về True nếu có xoá được."""
        async with self.engine.begin() as conn:
            result = await conn.execute(
                _DELETE_BY_ID_SQL,
                {"collection": self.collection_name, "chunk_id": chunk_id},
            )
            return (result.rowcount or 0) > 0
