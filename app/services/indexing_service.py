import logging

from langchain_core.documents import Document
from langchain_postgres import PGVector

from interfaces import ChunkerInterface, ChunkRepositoryInterface

logger = logging.getLogger(__name__)


class IndexingService:
    """Document -> Chunker -> embed -> store in vector database.

    Re-ingesting the same `document_id` OVERWRITES existing data: old chunks for that
    document are deleted before inserting new ones, preventing duplicate chunks from
    polluting retrieval results.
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
                    logger.info(f"Overwriting '{source}': deleted {deleted} existing chunk(s)")

            chunks = self.chunker.chunk(docs)
            await self.vector_store.aadd_documents(chunks)
            logger.info(f"Stored {len(chunks)} chunk(s) in vector store")
            return len(chunks)
        except Exception as e:
            logger.error(f"Error indexing documents: {e}")
            raise
