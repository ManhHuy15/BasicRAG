from functools import lru_cache

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres import PGVector
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from chunking.chunker import Chunker
from core.config import get_settings
from interfaces import (
    ChatServiceInterface,
    ChunkerInterface,
    ChunkRepositoryInterface,
    FileLoaderInterface,
    IndexingServiceInterface,
    KnowledgeServiceInterface,
    TrainingServiceInterface,
)
from loaders.file_loader import FileLoader
from repositories.chunk_repository import ChunkRepository
from services.chat_service import ChatService
from services.indexing_service import IndexingService
from services.knowledge_service import KnowledgeService
from services.training_service import TrainingService


@lru_cache
def get_db_engine() -> AsyncEngine:
    """Manage the SQLAlchemy engine explicitly instead of letting PGVector create one implicitly.

    This allows lifespan to run CREATE EXTENSION on startup and explicitly dispose
    the connection pool on shutdown without touching private attributes.
    """
    return create_async_engine(get_settings().DATABASE_URL, pool_pre_ping=True)


def _build_chat_llm(model: str) -> ChatOpenAI:
    settings = get_settings()
    kwargs: dict = {
        "model": model,
        "api_key": settings.LLM_API_KEY,
    }
    if settings.LLM_BASE_URL:
        kwargs["base_url"] = settings.LLM_BASE_URL
    if settings.LLM_TEMPERATURE is not None:
        kwargs["temperature"] = settings.LLM_TEMPERATURE
    return ChatOpenAI(**kwargs)


@lru_cache
def get_vector_store() -> PGVector:
    settings = get_settings()
    emb_kwargs: dict = {
        "model": settings.EMBEDDING_MODEL,
        "api_key": settings.effective_embedding_api_key,
    }
    if settings.effective_embedding_base_url:
        emb_kwargs["base_url"] = settings.effective_embedding_base_url
    embeddings = OpenAIEmbeddings(**emb_kwargs)
    return PGVector(
        embeddings=embeddings,
        collection_name=settings.COLLECTION_NAME,
        connection=get_db_engine(),
        use_jsonb=True,
        async_mode=True,
    )


@lru_cache
def get_llm() -> ChatOpenAI:
    return _build_chat_llm(get_settings().LLM_MODEL)


@lru_cache
def get_rewrite_llm() -> ChatOpenAI:
    """Dedicated lightweight/cheaper model used for query rewriting and summarization."""
    return _build_chat_llm(get_settings().REWRITE_MODEL)


@lru_cache
def get_file_loader() -> FileLoaderInterface:
    return FileLoader(ocr_lang=get_settings().OCR_LANG)

@lru_cache
def get_chunker() -> ChunkerInterface:
    return Chunker(get_settings())


@lru_cache
def get_chunk_repository() -> ChunkRepositoryInterface:
    return ChunkRepository(get_db_engine(), get_settings().COLLECTION_NAME)


@lru_cache
def get_indexing_service() -> IndexingServiceInterface:
    return IndexingService(
        get_chunker(),
        get_vector_store(),
        get_chunk_repository(),
    )


@lru_cache
def get_chat_service() -> ChatServiceInterface:
    return ChatService(
        get_settings(),
        get_vector_store(),
        get_llm(),
        get_rewrite_llm(),
    )


@lru_cache
def get_training_service() -> TrainingServiceInterface:
    return TrainingService(get_file_loader(), get_indexing_service())


@lru_cache
def get_knowledge_service() -> KnowledgeServiceInterface:
    return KnowledgeService(get_chunk_repository())
