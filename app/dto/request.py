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
        description="Summary of older conversation turns (optional, persisted and sent by the backend)",
    )


class SummarizeRequest(BaseModel):
    existing_summary: str = Field(
        default="",
        description="Previous rolling summary (leave empty on the first summarization)",
    )
    messages: list[ChatMessage] = Field(
        ...,
        min_length=1,
        description="New messages to merge into the summary (oldest to newest)",
    )


@dataclass
class TrainFileRequest:
    file: UploadFile = File(..., description="Uploaded file (TXT, MD, PDF, PNG, JPG)")
    document_id: str = Form(..., description="Document identifier (document_id)")
