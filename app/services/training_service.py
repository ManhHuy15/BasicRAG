import asyncio
import logging

from fastapi import HTTPException

from core.exceptions import EmptyContentError, FileReadError, UnsupportedFileError
from dto.request import TrainFileRequest
from dto.response import BaseResponse, TrainingData
from interfaces import FileLoaderInterface, IndexingServiceInterface

logger = logging.getLogger(__name__)


class TrainingService:
    """Knowledge ingestion: uploaded file -> loader -> indexing -> response.

    Single responsibility. Inspecting/deleting knowledge belongs to KnowledgeService.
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
            # source = technical key used for overwrite/deletion. NOT embedded.
            "source": file_request.document_id,
            # file_name = human-readable name used as context prefix for embeddings.
            "file_name": file.filename,
        }

        try:
            # PyMuPDF and OCR are synchronous & CPU-bound -> offload to a thread to avoid blocking the event loop
            docs = await asyncio.to_thread(
                self.loader.load, file.filename, file_bytes, metadata
            )
        except (UnsupportedFileError, EmptyContentError, FileReadError) as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            logger.error(f"Error reading file '{file.filename}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        try:
            chunks_count = await self.indexing.index_documents(docs)
        except Exception as e:
            logger.error(f"Error indexing file '{file.filename}': {e}")
            raise HTTPException(status_code=500, detail=str(e))

        return BaseResponse[TrainingData](
            message=f"Training succeeded! Indexed {chunks_count} chunk(s) from '{file.filename}'.",
            data=TrainingData(
                document_id=file_request.document_id,
                chunks=chunks_count,
            ),
        )
