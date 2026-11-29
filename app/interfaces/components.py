from typing import Protocol

from langchain_core.documents import Document


class FileLoaderInterface(Protocol):
    """File -> list[Document]. Reading only — no chunking.

    All chunking decisions belong to Chunker.
    """

    def load(self, filename: str, file_bytes: bytes, metadata: dict) -> list[Document]: ...


class ChunkerInterface(Protocol):
    """Single source of truth for all chunking logic (all *TextSplitter usage)."""

    def chunk(self, docs: list[Document]) -> list[Document]: ...
