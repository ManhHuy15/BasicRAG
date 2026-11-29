from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class BaseResponse(BaseModel, Generic[T]):
    """Vỏ bọc chung cho mọi response.

    Generic để `data` có KIỂU CỤ THỂ trong OpenAPI. Nếu để `Any`, Swagger chỉ
    hiện `data: {}` và các client không sinh được model typed từ schema.
    """

    status: str = "success"
    message: str = ""
    data: T | None = None


class TrainingData(BaseModel):
    """Kết quả nạp kiến thức (trả về document_id và tổng số chunk đã lưu)."""

    document_id: str
    chunks: int


class DeleteData(BaseModel):
    """Kết quả xoá tài liệu."""

    document_id: str
    deleted_chunks: int


class ChunkData(BaseModel):
    """Một chunk trong vector store — dùng cho trang quản trị."""

    id: str  # UUID của chunk trong langchain_pg_embedding
    content: str
    metadata: dict


class ChunkListData(BaseModel):
    """Danh sách chunk của một tài liệu."""

    document_id: str
    total: int
    chunks: list[ChunkData]


class DeleteChunkData(BaseModel):
    """Kết quả xoá một chunk lẻ."""

    chunk_id: str


class HealthData(BaseModel):
    """Thông tin service cho endpoint health check."""

    service: str
    version: str


class SummarizeData(BaseModel):
    """Kết quả tóm tắt lịch sử hội thoại (dùng cho Rolling Summary ở backend)."""

    summary: str


class StreamEventType(str, Enum):
    TOKEN = "token"  # một mẩu chữ tiếp theo
    DONE = "done"  # đã trả lời xong
    ERROR = "error"  # lỗi giữa chừng


class StreamEvent(BaseModel):
    """Một sự kiện trong luồng SSE của /ask-stream.

    Streaming KHÔNG dùng được vỏ BaseResponse: vỏ đó là một khối JSON hoàn chỉnh,
    chỉ đóng lại được khi đã có toàn bộ câu trả lời — ép vào thì mất hẳn streaming.
    Nên nó có hợp đồng riêng: mỗi mẩu là một sự kiện có `type`.
    """

    type: StreamEventType
    content: str | None = None  # chỉ có khi type = token
    message: str | None = None  # chỉ có khi type = error
