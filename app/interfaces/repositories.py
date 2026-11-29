from typing import Protocol

from dto.response import ChunkData


class ChunkRepositoryInterface(Protocol):
    """Direct access to LangChain's vector tables.

    The ONLY place that runs raw SQL against langchain_pg_embedding / langchain_pg_collection.
    Those tables are owned by an external library — isolating SQL here limits blast radius
    if LangChain changes its schema across upgrades.
    """

    async def delete_by_source(self, source: str) -> int: ...

    async def get_by_source(self, source: str) -> list[ChunkData]: ...

    async def delete_by_id(self, chunk_id: str) -> bool: ...
