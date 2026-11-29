from typing import Protocol

from langchain_core.documents import Document


class FileLoaderInterface(Protocol):
    """File → List[Document]. CHỈ đọc, không cắt.

    Mọi quyết định CẮT thuộc về Chunker.
    """

    def load(self, filename: str, file_bytes: bytes, metadata: dict) -> list[Document]: ...


class ChunkerInterface(Protocol):
    """Nơi DUY NHẤT chứa mọi logic chunking (mọi *TextSplitter)."""

    def chunk(self, docs: list[Document]) -> list[Document]: ...
