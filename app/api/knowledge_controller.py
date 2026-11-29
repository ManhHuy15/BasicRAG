from fastapi import APIRouter, Depends, Path, Query

from core.security import verify_service_key
from dependencies import get_knowledge_service
from dto.response import BaseResponse, ChunkListData, DeleteChunkData, DeleteData
from interfaces import KnowledgeServiceInterface

router = APIRouter(
    prefix="/api/knowledge",
    tags=["Knowledge"],
    dependencies=[Depends(verify_service_key)],
)


@router.delete("/documents", response_model=BaseResponse[DeleteData])
async def delete_document(
    document_id: str = Query(..., description="Document identifier (document_id)"),
    knowledge_service: KnowledgeServiceInterface = Depends(get_knowledge_service),
):
    """Delete all indexed chunks belonging to a document."""
    return await knowledge_service.delete_document(document_id)


@router.get("/chunks", response_model=BaseResponse[ChunkListData])
async def get_chunks(
    document_id: str = Query(..., description="Document identifier (document_id)"),
    knowledge_service: KnowledgeServiceInterface = Depends(get_knowledge_service),
):
    """List all indexed chunks belonging to a document."""
    return await knowledge_service.get_chunks(document_id)


@router.delete("/chunks/{chunk_id}", response_model=BaseResponse[DeleteChunkData])
async def delete_chunk(
    chunk_id: str = Path(..., description="Chunk UUID"),
    knowledge_service: KnowledgeServiceInterface = Depends(get_knowledge_service),
):
    """Delete a single chunk from the knowledge base."""
    return await knowledge_service.delete_chunk(chunk_id)
