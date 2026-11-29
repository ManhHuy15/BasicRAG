import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from core.security import verify_service_key
from core.sse import format_sse
from dependencies import get_chat_service
from dto.request import ChatMessage, ChatRequest, SummarizeRequest
from dto.response import BaseResponse, StreamEvent, StreamEventType, SummarizeData
from interfaces import ChatServiceInterface

logger = logging.getLogger(__name__)

# dependencies ở cấp ROUTER: áp cho MỌI endpoint bên trong, không cái nào lọt lưới
# vì lỡ quên gắn. Thêm endpoint mới là tự động được bảo vệ.
router = APIRouter(
    prefix="/api/chat",
    tags=["Chat"],
    dependencies=[Depends(verify_service_key)],
)


async def _stream_events(
    chat_service: ChatServiceInterface,
    question: str,
    history: list[ChatMessage],
    summary: str,
) -> AsyncIterator[str]:
    try:
        async for token in chat_service.answer_stream(question, history, summary):
            yield format_sse(StreamEvent(type=StreamEventType.TOKEN, content=token))
        yield format_sse(StreamEvent(type=StreamEventType.DONE))
    except Exception:
        logger.exception("Loi giua chung khi stream cau tra loi")
        yield format_sse(
            StreamEvent(
                type=StreamEventType.ERROR,
                message="Something went wrong while generating answer",
            )
        )


@router.post("/ask-stream")
async def ask_stream(
    request: ChatRequest,
    chat_service: ChatServiceInterface = Depends(get_chat_service),
):
    """Trả lời câu hỏi theo kiểu streaming (Server-Sent Events).

    Mỗi dòng là một sự kiện JSON:

        data: {"type":"token","content":"Mạng"}
        data: {"type":"token","content":" lưới"}
        data: {"type":"done"}

    Nếu lỗi giữa chừng:

        data: {"type":"error","message":"..."}

    Client PHẢI đọc `type` để biết đã xong hay đã lỗi — đừng cho rằng
    hết dữ liệu nghĩa là trả lời xong.

    Quản lý ngữ cảnh theo cơ chế Hybrid:
    - `summary` (tuỳ chọn): bản tóm tắt các lượt hội thoại cũ hơn do backend lưu.
    - `history` (tuỳ chọn, thứ tự CŨ -> MỚI): các lượt gần nhất; tự động cắt theo
      `MAX_HISTORY_MESSAGES` và `MAX_HISTORY_CHARS` để không tràn context window.
    """
    return StreamingResponse(
        _stream_events(chat_service, request.question, request.history, request.summary),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # chặn nginx buffer làm mất hiệu ứng streaming
        },
    )


@router.post("/summarize", response_model=BaseResponse[SummarizeData])
async def summarize_history(
    request: SummarizeRequest,
    chat_service: ChatServiceInterface = Depends(get_chat_service),
):
    """Tóm tắt / cập nhật bản tóm tắt hội thoại (Rolling Summary).

    Backend chính nên gọi endpoint này bất đồng bộ (background job) sau mỗi N lượt
    để gộp các tin nhắn cũ vào `existing_summary`, lưu lại rồi truyền vào trường `summary`
    của `/api/chat/ask-stream`.
    """
    return await chat_service.summarize_history(
        messages=request.messages,
        existing_summary=request.existing_summary,
    )
