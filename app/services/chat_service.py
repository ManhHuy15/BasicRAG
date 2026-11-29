import logging
from typing import AsyncIterator

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain_postgres import PGVector

from core.config import Settings
from core.const import (
    DEFAULT_SYSTEM_PROMPT,
    PROMPT_TEMPLATE,
    REWRITE_PROMPT_TEMPLATE,
    SUMMARIZE_PROMPT_TEMPLATE,
)
from dto.request import ChatMessage
from dto.response import BaseResponse, SummarizeData

logger = logging.getLogger(__name__)


def _truncate_text(text: str, max_chars: int) -> str:
    cleaned = text.strip()
    if max_chars <= 0 or not cleaned:
        return ""
    if len(cleaned) <= max_chars:
        return cleaned
    if max_chars <= 3:
        return cleaned[:max_chars]
    return cleaned[: max_chars - 3].rstrip() + "..."


def _format_message_line(msg: ChatMessage) -> str:
    role_label = "Người dùng" if msg.role == "user" else "Trợ lý"
    return f"{role_label}: {msg.content}"


def format_docs(docs, max_chars: int | None = None) -> str:
    """Ghép các chunk theo thứ tự độ tương đồng và cắt an toàn theo ngân sách ký tự."""
    if not docs:
        return ""
    if max_chars is None or max_chars <= 0:
        return "\n\n".join(doc.page_content for doc in docs)

    selected: list[str] = []
    used = 0
    for doc in docs:
        content = doc.page_content.strip()
        if not content:
            continue
        sep_len = 2 if selected else 0
        if used + sep_len + len(content) <= max_chars:
            selected.append(content)
            used += sep_len + len(content)
        elif not selected:
            # Chunk đầu tiên đơn lẻ vượt trần -> cắt gọn thay vì trả về rỗng
            selected.append(_truncate_text(content, max_chars))
            break
        else:
            break
    return "\n\n".join(selected)


def trim_history(
    history: list[ChatMessage],
    max_messages: int,
    max_chars: int,
) -> list[ChatMessage]:
    """Sliding Window + Char Budget: giữ các tin nhắn gần nhất trong ngân sách ký tự."""
    if not history or max_messages <= 0 or max_chars <= 0:
        return []

    recent = history[-max_messages:]
    kept: list[ChatMessage] = []
    used = 0

    for msg in reversed(recent):
        line = _format_message_line(msg)
        sep_len = 1 if kept else 0
        needed = sep_len + len(line)
        if used + needed <= max_chars:
            kept.append(msg)
            used += needed
        elif not kept:
            # Tin nhắn mới nhất đơn lẻ vượt ngân sách -> cắt gọn phần nội dung
            prefix_len = len(_format_message_line(ChatMessage(role=msg.role, content="")))
            avail = max_chars - prefix_len
            if avail > 0:
                kept.append(
                    ChatMessage(
                        role=msg.role,
                        content=_truncate_text(msg.content, avail),
                    )
                )
            break
        else:
            break

    kept.reverse()
    return kept


def format_history(history: list[ChatMessage]) -> str:
    if not history:
        return "(chưa có)"
    return "\n".join(_format_message_line(m) for m in history)


def format_conversation_memory(
    history: list[ChatMessage],
    summary: str,
    max_messages: int,
    max_chars: int,
    max_summary_chars: int,
) -> str:
    """Kết hợp Hybrid memory: Rolling Summary (nếu có) + Sliding Window history."""
    trimmed_summary = _truncate_text(summary, max_summary_chars)
    trimmed_history = trim_history(history, max_messages=max_messages, max_chars=max_chars)

    if not trimmed_summary and not trimmed_history:
        return "(chưa có)"
    if trimmed_summary and not trimmed_history:
        return f"[Tóm tắt hội thoại trước đó]\n{trimmed_summary}"
    if not trimmed_summary:
        return format_history(trimmed_history)

    return (
        f"[Tóm tắt hội thoại trước đó]\n{trimmed_summary}\n\n"
        f"[Các lượt gần nhất]\n{format_history(trimmed_history)}"
    )


class ChatService:
    """Câu hỏi → viết lại → tìm ngữ cảnh → prompt → LLM → câu trả lời."""

    def __init__(
        self,
        settings: Settings,
        vector_store: PGVector,
        llm: ChatOpenAI,
        rewrite_llm: ChatOpenAI,
    ):
        self.settings = settings
        self.vector_store = vector_store
        self.llm = llm
        self.rewrite_llm = rewrite_llm
        self.prompt = PromptTemplate.from_template(PROMPT_TEMPLATE)
        self.rewrite_prompt = PromptTemplate.from_template(REWRITE_PROMPT_TEMPLATE)
        self.summarize_prompt = PromptTemplate.from_template(SUMMARIZE_PROMPT_TEMPLATE)
        self.system_prompt = (
            settings.SYSTEM_PROMPT.strip() or DEFAULT_SYSTEM_PROMPT
        )

    def _build_memory(self, history: list[ChatMessage], summary: str) -> str:
        return format_conversation_memory(
            history=history,
            summary=summary,
            max_messages=self.settings.MAX_HISTORY_MESSAGES,
            max_chars=self.settings.MAX_HISTORY_CHARS,
            max_summary_chars=self.settings.MAX_SUMMARY_CHARS,
        )

    async def _rewrite_question(
        self,
        question: str,
        history: list[ChatMessage],
        summary: str = "",
    ) -> str:
        """Biến câu hỏi nối tiếp thành câu độc lập, để retriever tìm đúng.

        BỎ QUA khi tắt ENABLE_QUERY_REWRITE hoặc chưa có lịch sử/tóm tắt — câu hỏi đầu tiên
        luôn tự đủ nghĩa, tiết kiệm một lần gọi LLM và giảm độ trễ trước khi stream.
        """
        if not self.settings.ENABLE_QUERY_REWRITE or (not history and not summary.strip()):
            return question

        memory_text = self._build_memory(history, summary)
        chain = self.rewrite_prompt | self.rewrite_llm | StrOutputParser()
        rewritten = (
            await chain.ainvoke({"history": memory_text, "question": question})
        ).strip()

        logger.info("Viet lai cau hoi: %r -> %r", question, rewritten)
        return rewritten or question

    async def _retrieve_context(self, search_query: str) -> str:
        retriever = self.vector_store.as_retriever(
            search_kwargs={"k": self.settings.RETRIEVER_K}
        )
        docs = await retriever.ainvoke(search_query)
        logger.info("Retriever lay duoc %d doan cho %r", len(docs), search_query)
        return format_docs(docs, max_chars=self.settings.MAX_CONTEXT_CHARS)

    async def answer_stream(
        self,
        question: str,
        history: list[ChatMessage] | None = None,
        summary: str = "",
    ) -> AsyncIterator[str]:
        history = history or []
        try:
            # 1. Viết lại câu hỏi -> dùng để TÌM KIẾM
            search_query = await self._rewrite_question(question, history, summary)

            # 2. Tìm ngữ cảnh bằng câu ĐÃ VIẾT LẠI (cắt an toàn theo MAX_CONTEXT_CHARS)
            context = await self._retrieve_context(search_query)

            # 3. Trả lời bằng câu hỏi GỐC (giữ đúng giọng người dùng), kèm Hybrid memory
            memory_text = self._build_memory(history, summary)
            chain = self.prompt | self.llm | StrOutputParser()
            async for chunk in chain.astream(
                {
                    "system_prompt": self.system_prompt,
                    "context": context,
                    "history": memory_text,
                    "question": question,
                }
            ):
                yield chunk
        except Exception:
            logger.exception("Loi khi stream cau tra loi")
            raise

    async def summarize_history(
        self,
        messages: list[ChatMessage],
        existing_summary: str = "",
    ) -> BaseResponse[SummarizeData]:
        """Gộp bản tóm tắt cũ + các tin nhắn mới thành bản tóm tắt ngắn gọn (Rolling Summary).

        Dùng `rewrite_llm` (model nhẹ/rẻ) để backend chính có thể gọi chạy nền sau mỗi N lượt.
        """
        trimmed_existing = _truncate_text(
            existing_summary, self.settings.MAX_SUMMARY_CHARS
        ) or "(chưa có)"
        # Cho phép đầu vào tóm tắt gấp đôi MAX_HISTORY_CHARS nhưng vẫn có trần an toàn
        input_budget = max(self.settings.MAX_HISTORY_CHARS * 2, 4000)
        trimmed_messages = trim_history(
            messages,
            max_messages=len(messages),
            max_chars=input_budget,
        )

        chain = self.summarize_prompt | self.rewrite_llm | StrOutputParser()
        raw_summary = (
            await chain.ainvoke(
                {
                    "existing_summary": trimmed_existing,
                    "messages": format_history(trimmed_messages),
                    "max_chars": self.settings.MAX_SUMMARY_CHARS,
                }
            )
        ).strip()

        final_summary = _truncate_text(raw_summary, self.settings.MAX_SUMMARY_CHARS)
        return BaseResponse[SummarizeData](
            status="success",
            message="Conversation summarized successfully",
            data=SummarizeData(summary=final_summary),
        )
