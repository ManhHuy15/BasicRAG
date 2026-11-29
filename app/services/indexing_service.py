import logging

from langchain_core.documents import Document
from langchain_postgres import PGVector

from interfaces import ChunkerInterface, ChunkRepositoryInterface

logger = logging.getLogger(__name__)


class IndexingService:
    """Document → (Chunker cắt) → embed → lưu vector store.

    Nạp lại cùng một document_id sẽ GHI ĐÈ: xoá sạch chunk cũ của tài liệu đó
    trước khi thêm chunk mới. Nếu không làm vậy, upload lại lần 2 sẽ nhân đôi
    dữ liệu — retriever kéo về toàn bản sao, lãng phí ngữ cảnh và làm câu trả lời kém đi.
    """

    def __init__(
        self,
        chunker: ChunkerInterface,
        vector_store: PGVector,
        repository: ChunkRepositoryInterface,
    ):
        self.chunker = chunker
        self.vector_store = vector_store
        self.repository = repository

    async def index_documents(self, docs: list[Document]) -> int:
        if not docs:
            return 0

        try:
            source = docs[0].metadata.get("source")
            if source:
                deleted = await self.repository.delete_by_source(source)
                if deleted:
                    logger.info(f"Ghi de '{source}': da xoa {deleted} chunk cu")

            chunks = self.chunker.chunk(docs)
            await self.vector_store.aadd_documents(chunks)
            logger.info(f"Da luu {len(chunks)} chunk vao vector store")
            return len(chunks)
        except Exception as e:
            logger.error(f"Loi khi index documents: {e}")
            raise
