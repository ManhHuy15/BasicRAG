from typing import AsyncIterator, Protocol

from langchain_core.documents import Document

from dto.request import ChatMessage, TrainFileRequest
from dto.response import (
    BaseResponse,
    ChunkListData,
    DeleteChunkData,
    DeleteData,
    SummarizeData,
    TrainingData,
)


class IndexingServiceInterface(Protocol):
    """Ingest documents into the vector store: Document -> chunk -> embed -> store."""

    async def index_documents(self, docs: list[Document]) -> int: ...


class ChatServiceInterface(Protocol):
    """Answer user questions grounded in the knowledge base."""

    def answer_stream(
        self,
        question: str,
        history: list[ChatMessage] | None = None,
        summary: str = "",
    ) -> AsyncIterator[str]: ...

    async def summarize_history(
        self,
        messages: list[ChatMessage],
        existing_summary: str = "",
    ) -> BaseResponse[SummarizeData]: ...


class TrainingServiceInterface(Protocol):
    """Ingest knowledge from uploaded files (single responsibility)."""

    async def train_from_file(
        self, file_request: TrainFileRequest
    ) -> BaseResponse[TrainingData]: ...


class KnowledgeServiceInterface(Protocol):
    """Manage the knowledge base — inspect chunks, delete documents, or delete individual chunks."""

    async def delete_document(self, document_id: str) -> BaseResponse[DeleteData]: ...

    async def get_chunks(self, document_id: str) -> BaseResponse[ChunkListData]: ...

    async def delete_chunk(self, chunk_id: str) -> BaseResponse[DeleteChunkData]: ...
