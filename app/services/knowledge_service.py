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
    """Quản trị kho kiến thức: xem AI đã học được gì, xoá tài liệu / xoá đoạn."""

    def __init__(self, repository: ChunkRepositoryInterface):
        self.repository = repository

    async def delete_document(self, document_id: str) -> BaseResponse[DeleteData]:
        """Xoá toàn bộ kiến thức đến từ một tài liệu."""
        try:
            deleted = await self.repository.delete_by_source(document_id)
        except Exception as e:
            logger.error(f"Loi khi xoa tai lieu '{document_id}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        if deleted == 0:
            raise HTTPException(
                status_code=404,
                detail=f"Khong tim thay tai lieu '{document_id}' trong kho kien thuc.",
            )

        return BaseResponse[DeleteData](
            message=f"Đã xoá tài liệu khỏi kho kiến thức ({deleted} đoạn).",
            data=DeleteData(document_id=document_id, deleted_chunks=deleted),
        )

    async def get_chunks(self, document_id: str) -> BaseResponse[ChunkListData]:
        """Liệt kê chunk của một tài liệu, theo đúng thứ tự trong tài liệu."""
        try:
            chunks = await self.repository.get_by_source(document_id)
        except Exception as e:
            logger.error(f"Loi khi lay chunk cua '{document_id}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        if not chunks:
            raise HTTPException(
                status_code=404,
                detail=f"Khong tim thay tai lieu '{document_id}' trong kho kien thuc.",
            )

        return BaseResponse[ChunkListData](
            message=f"Tài liệu có {len(chunks)} đoạn.",
            data=ChunkListData(
                document_id=document_id,
                total=len(chunks),
                chunks=chunks,
            ),
        )

    async def delete_chunk(self, chunk_id: str) -> BaseResponse[DeleteChunkData]:
        """Xoá một đoạn không còn phù hợp.

        CẢNH BÁO cho phía UI: upload lại tài liệu sẽ TÁI TẠO đoạn này, vì vector
        store là sản phẩm phái sinh từ file gốc. Muốn bỏ hẳn phải sửa file gốc.
        """
        try:
            deleted = await self.repository.delete_by_id(chunk_id)
        except Exception as e:
            logger.error(f"Loi khi xoa chunk '{chunk_id}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail=f"Khong tim thay chunk '{chunk_id}'.",
            )

        return BaseResponse[DeleteChunkData](
            message="Đã xoá đoạn khỏi kho kiến thức. Lưu ý: upload lại tài liệu sẽ tạo lại đoạn này.",
            data=DeleteChunkData(chunk_id=chunk_id),
        )
