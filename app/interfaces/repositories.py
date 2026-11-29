from typing import Protocol

from dto.response import ChunkData


class ChunkRepositoryInterface(Protocol):
    """Truy cập bảng vector của LangChain.

    Là nơi DUY NHẤT chạy SQL thô lên langchain_pg_embedding / langchain_pg_collection.
    Bảng đó do THƯ VIỆN NGOÀI tạo và sở hữu — gom một chỗ để nâng version LangChain
    thì chỉ phải sửa một file.
    """

    async def delete_by_source(self, source: str) -> int: ...

    async def get_by_source(self, source: str) -> list[ChunkData]: ...

    async def delete_by_id(self, chunk_id: str) -> bool: ...
