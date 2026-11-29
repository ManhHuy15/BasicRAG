import logging

from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from core.config import Settings

logger = logging.getLogger(__name__)


class Chunker:
    """
    Ba giai đoạn:
      1. Structure-based — cắt theo cấu trúc nội tại (heading markdown).
      2. Recursive       — lưới an toàn theo kích thước, áp dụng cho MỌI loại file.
      3. Contextual      — gắn ngữ cảnh (tên file + heading) vào đầu mỗi chunk.

    """

    def __init__(self, settings: Settings):
        self.md_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "h1"),
                ("##", "h2"),
                ("###", "h3"),
                ("####", "h4"),
            ],
            strip_headers=False,  # giữ heading trong nội dung để chunk có ngữ cảnh
        )
        self.recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", ". ", "? ", "! ", " ", ""],
        )

    def chunk(self, docs: list[Document]) -> list[Document]:
        structured = self._split_by_structure(docs)
        # split_documents (khác split_text) giữ nguyên metadata của từng chunk
        chunks = self.recursive_splitter.split_documents(structured)

        for i, c in enumerate(chunks):
            # id của chunk trong DB là UUID ngẫu nhiên -> không có thứ tự tự nhiên.
            # Không có chunk_index thì trang admin sẽ hiện chunk lộn xộn, không lần
            # được đâu là đầu đâu là cuối tài liệu.
            c.metadata["chunk_index"] = i
            self._add_context_prefix(c)

        logger.info(f"Chunking: {len(docs)} document → {len(chunks)} chunk")
        return chunks

    def _split_by_structure(self, docs: list[Document]) -> list[Document]:
        """Giai đoạn 1: tách theo heading Markdown (áp dụng cho cả .md và PDF đã chuyển sang Markdown).

        Các loại không có cấu trúc heading (.txt, ảnh OCR) giữ nguyên để qua giai đoạn 2.
        """
        result = []
        for doc in docs:
            if doc.metadata.get("file_type") in ("md", "pdf_md"):
                result.extend(self._split_markdown(doc))
            else:
                result.append(doc)
        return result

    def _split_markdown(self, doc: Document) -> list[Document]:
        sections = self.md_splitter.split_text(doc.page_content)
        return [
            Document(
                page_content=section.page_content,
                metadata={**doc.metadata, **section.metadata},
            )
            for section in sections
            if section.page_content.strip()
        ]

    @staticmethod
    def _add_context_prefix(doc: Document) -> None:
        """Giai đoạn 3: chunk bị tách ra sẽ mất ngữ cảnh.

        Một đoạn nhỏ đứng tách rời dễ bị thiếu ngữ cảnh chủ đề. Prefix tên file
        và heading giúp vector mang cả ngữ cảnh tổng quan lẫn chi tiết.
        """
        parts = [
            doc.metadata.get("file_name", ""),
            doc.metadata.get("h1", ""),
            doc.metadata.get("h2", ""),
            doc.metadata.get("h3", ""),
            doc.metadata.get("h4", ""),
        ]
        context = " > ".join(str(p) for p in parts if p)
        if context:
            doc.page_content = f"[{context}]\n{doc.page_content}"
