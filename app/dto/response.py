from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class BaseResponse(BaseModel, Generic[T]):
    """Standard envelope for all JSON responses.

    Generic so `data` has a concrete type in OpenAPI. Using `Any` would cause
    Swagger to render `data: {}` and prevent typed client code generation.
    """

    status: str = "success"
    message: str = ""
    data: T | None = None


class TrainingData(BaseModel):
    """Result of knowledge ingestion (document_id and total stored chunks)."""

    document_id: str
    chunks: int


class DeleteData(BaseModel):
    """Result of deleting all chunks for a document."""

    document_id: str
    deleted_chunks: int


class ChunkData(BaseModel):
    """A single chunk stored in the vector store (for admin inspection)."""

    id: str  # Chunk UUID in langchain_pg_embedding
    content: str
    metadata: dict


class ChunkListData(BaseModel):
    """List of chunks belonging to a document."""

    document_id: str
    total: int
    chunks: list[ChunkData]


class DeleteChunkData(BaseModel):
    """Result of deleting a single chunk."""

    chunk_id: str


class HealthData(BaseModel):
    """Service metadata returned by the health check endpoint."""

    service: str
    version: str


class SummarizeData(BaseModel):
    """Conversation summary result (used by the backend for Rolling Summary)."""

    summary: str


class StreamEventType(str, Enum):
    TOKEN = "token"  # Next text delta
    DONE = "done"  # Answer completed
    ERROR = "error"  # Mid-stream error


class StreamEvent(BaseModel):
    """A single event in the /ask-stream SSE stream.

    Streaming cannot use the BaseResponse envelope because a single JSON object
    can only close after the entire answer finishes. Each SSE frame instead
    carries a typed StreamEvent payload.
    """

    type: StreamEventType
    content: str | None = None  # Present when type = token
    message: str | None = None  # Present when type = error
