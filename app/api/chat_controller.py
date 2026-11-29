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

# Router-level dependencies apply to EVERY endpoint in this router so new endpoints
# are automatically protected without risk of forgetting to attach auth.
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
        logger.exception("Error while streaming answer")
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
    """Stream an answer using Server-Sent Events (SSE).

    Each frame is a JSON event:

        data: {"type":"token","content":"Hello"}
        data: {"type":"token","content":" world"}
        data: {"type":"done"}

    On mid-stream error:

        data: {"type":"error","message":"..."}

    Clients MUST inspect `type` to determine completion vs. failure — do not
    assume EOF means success.

    Hybrid context window management:
    - `summary` (optional): rolling summary of older turns persisted by the backend.
    - `history` (optional, oldest -> newest): recent turns, automatically trimmed
      against `MAX_HISTORY_MESSAGES` and `MAX_HISTORY_CHARS`.
    """
    return StreamingResponse(
        _stream_events(chat_service, request.question, request.history, request.summary),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Disable nginx buffering to preserve real-time streaming
        },
    )


@router.post("/summarize", response_model=BaseResponse[SummarizeData])
async def summarize_history(
    request: SummarizeRequest,
    chat_service: ChatServiceInterface = Depends(get_chat_service),
):
    """Create or update a rolling conversation summary.

    The main backend should call this asynchronously (background job) every N turns
    to fold older messages into `existing_summary`, persist the result, and pass it
    as `summary` on subsequent `/api/chat/ask-stream` calls.
    """
    return await chat_service.summarize_history(
        messages=request.messages,
        existing_summary=request.existing_summary,
    )
