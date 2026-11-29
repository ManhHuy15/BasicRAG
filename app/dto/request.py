from dataclasses import dataclass
from typing import Literal

from fastapi import File, Form, UploadFile
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str
    history: list[ChatMessage] = Field(default_factory=list)
    summary: str = Field(
        default="",
        description="Tóm tắt các lượt hội thoại cũ hơn (tuỳ chọn, do backend lưu và gửi sang)",
    )


class SummarizeRequest(BaseModel):
    existing_summary: str = Field(
        default="",
        description="Bản tóm tắt cũ trước đó (để trống nếu tóm tắt lần đầu)",
    )
    messages: list[ChatMessage] = Field(
        ...,
        min_length=1,
        description="Danh sách tin nhắn mới cần gộp vào bản tóm tắt (thứ tự cũ -> mới)",
    )


@dataclass
class TrainFileRequest:
    file: UploadFile = File(..., description="Tải lên file (TXT, MD, PDF, PNG, JPG)")
    document_id: str = Form(..., description="Mã định danh tài liệu (document_id)")
