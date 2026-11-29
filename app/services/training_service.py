import asyncio
import logging

from fastapi import HTTPException

from core.exceptions import EmptyContentError, FileReadError, UnsupportedFileError
from dto.request import TrainFileRequest
from dto.response import BaseResponse, TrainingData
from interfaces import FileLoaderInterface, IndexingServiceInterface

logger = logging.getLogger(__name__)


class TrainingService:
    """NẠP kiến thức: file upload → loader → indexing → response.

    Chỉ làm một việc. Xem/xoá kho kiến thức là việc của KnowledgeService.
    """

    def __init__(
        self,
        loader: FileLoaderInterface,
        indexing: IndexingServiceInterface,
    ):
        self.loader = loader
        self.indexing = indexing

    async def train_from_file(
        self, file_request: TrainFileRequest
    ) -> BaseResponse[TrainingData]:
        file = file_request.file
        file_bytes = await file.read()
        metadata = {
            "type": "training_data",
            # source = khoá kỹ thuật để xoá/ghi đè. KHÔNG đem đi embedding.
            "source": file_request.document_id,
            # file_name = tên đọc được, dùng làm ngữ cảnh cho chunk khi embedding.
            "file_name": file.filename,
        }

        try:
            # pypdf và OCR chạy đồng bộ, nặng CPU → đẩy sang thread để không chặn event loop
            docs = await asyncio.to_thread(
                self.loader.load, file.filename, file_bytes, metadata
            )
        except (UnsupportedFileError, EmptyContentError, FileReadError) as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            logger.error(f"Lỗi khi đọc file '{file.filename}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        try:
            chunks_count = await self.indexing.index_documents(docs)
        except Exception as e:
            logger.error(f"Lỗi khi index file '{file.filename}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        return BaseResponse[TrainingData](
            message=f"Training thành công! Đã học được {chunks_count} đoạn từ '{file.filename}'.",
            data=TrainingData(
                document_id=file_request.document_id,
                chunks=chunks_count,
            ),
        )
