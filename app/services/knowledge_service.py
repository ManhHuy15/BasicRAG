import logging

from fastapi import HTTPException

from dto.response import (
    BaseResponse,
    ChunkListData,
    DeleteChunkData,
    DeleteData,
)
from interfaces import ChunkRepositoryInterface

logger = logging.getLogger(__name__)


class KnowledgeService:
    """Knowledge base administration: inspect indexed chunks and delete documents or chunks."""

    def __init__(self, repository: ChunkRepositoryInterface):
        self.repository = repository

    async def delete_document(self, document_id: str) -> BaseResponse[DeleteData]:
        """Delete all indexed chunks belonging to a document."""
        try:
            deleted = await self.repository.delete_by_source(document_id)
        except Exception as e:
            logger.error(f"Error deleting document '{document_id}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        if deleted == 0:
            raise HTTPException(
                status_code=404,
                detail=f"Document '{document_id}' not found in the knowledge base.",
            )

        return BaseResponse[DeleteData](
            message=f"Deleted document from knowledge base ({deleted} chunk(s)).",
            data=DeleteData(document_id=document_id, deleted_chunks=deleted),
        )

    async def get_chunks(self, document_id: str) -> BaseResponse[ChunkListData]:
        """List chunks of a document in their original document order."""
        try:
            chunks = await self.repository.get_by_source(document_id)
        except Exception as e:
            logger.error(f"Error fetching chunks for '{document_id}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        if not chunks:
            raise HTTPException(
                status_code=404,
                detail=f"Document '{document_id}' not found in the knowledge base.",
            )

        return BaseResponse[ChunkListData](
            message=f"Document has {len(chunks)} chunk(s).",
            data=ChunkListData(
                document_id=document_id,
                total=len(chunks),
                chunks=chunks,
            ),
        )

    async def delete_chunk(self, chunk_id: str) -> BaseResponse[DeleteChunkData]:
        """Delete a single chunk that is no longer relevant.

        NOTE for UI callers: re-uploading the source document will RECREATE this chunk,
        since the vector store is derived from the source file. To remove it permanently,
        update the source file.
        """
        try:
            deleted = await self.repository.delete_by_id(chunk_id)
        except Exception as e:
            logger.error(f"Error deleting chunk '{chunk_id}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail=f"Chunk '{chunk_id}' not found.",
            )

        return BaseResponse[DeleteChunkData](
            message="Chunk deleted from knowledge base. Note: re-uploading the document will recreate it.",
            data=DeleteChunkData(chunk_id=chunk_id),
        )
