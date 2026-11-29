import logging

from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from core.config import Settings

logger = logging.getLogger(__name__)


class Chunker:
    """Three-stage chunking pipeline:
      1. Structure-based — split by intrinsic document structure (Markdown headings).
      2. Recursive       — size-based safety net applied to ALL file types.
      3. Contextual      — prepend context (file name + heading hierarchy) to each chunk.
    """

    def __init__(self, settings: Settings):
        self.md_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "h1"),
                ("##", "h2"),
                ("###", "h3"),
                ("####", "h4"),
            ],
            strip_headers=False,  # Keep headings inside content so chunks retain context
        )
        self.recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", ". ", "? ", "! ", " ", ""],
        )

    def chunk(self, docs: list[Document]) -> list[Document]:
        structured = self._split_by_structure(docs)
        # split_documents (unlike split_text) preserves each chunk's metadata
        chunks = self.recursive_splitter.split_documents(structured)

        for i, c in enumerate(chunks):
            # Chunk IDs in the DB are random UUIDs with no natural ordering.
            # Storing chunk_index lets the admin UI display chunks in document order.
            c.metadata["chunk_index"] = i
            self._add_context_prefix(c)

        logger.info(f"Chunking: {len(docs)} document(s) -> {len(chunks)} chunk(s)")
        return chunks

    def _split_by_structure(self, docs: list[Document]) -> list[Document]:
        """Stage 1: Split by Markdown headings (applies to .md and PDF-to-Markdown).

        Unstructured formats (.txt, OCR images) pass through untouched to Stage 2.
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
        """Stage 3: Prepend document and heading hierarchy to preserve context.

        Isolated chunks can lose their high-level topic; prefixing the file name
        and headings ensures embeddings capture both global and local context.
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
