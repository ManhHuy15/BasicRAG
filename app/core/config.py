from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# core/config.py -> core/ -> app/ -> project root (where .env lives)
BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # Runtime environment: "develop" (or "development"/"dev") enables Swagger UI (/docs, /redoc, /openapi.json).
    # Defaults to "production" so docs stay disabled if omitted in deployment.
    ENVIRONMENT: str = "production"

    # Comma-separated CORS origins (e.g., "https://app.example.com,http://localhost:3000").
    # Defaults to "*" for local development; restrict to specific domains in production.
    CORS_ORIGINS: str = "*"

    # LLM configuration (supports OpenAI and any OpenAI-compatible provider via LLM_BASE_URL:
    # Cloudflare Workers AI, Google Gemini, OpenRouter, LiteLLM, Ollama, vLLM, etc.)
    LLM_API_KEY: str = Field(
        validation_alias=AliasChoices("LLM_API_KEY", "OPENAI_API_KEY")
    )
    LLM_BASE_URL: str | None = Field(
        default=None,
        validation_alias=AliasChoices("LLM_BASE_URL", "OPENAI_BASE_URL"),
    )
    LLM_MODEL: str = "gpt-5.4-mini"
    REWRITE_MODEL: str = "gpt-5.4-nano"
    # Leave empty in .env (LLM_TEMPERATURE=) if the model does not support the temperature parameter.
    LLM_TEMPERATURE: float | None = 0.0

    # Embedding configuration (leaving EMBEDDING_API_KEY / EMBEDDING_BASE_URL empty falls back to LLM_*)
    EMBEDDING_API_KEY: str | None = None
    EMBEDDING_BASE_URL: str | None = None
    EMBEDDING_MODEL: str = "text-embedding-3-small"

    # PostgreSQL + pgvector database
    DATABASE_URL: str
    COLLECTION_NAME: str = "rag_knowledge_base"

    # Service-to-service authentication key (X-API-Key header).
    #
    # Private networking is the PRIMARY barrier; this key provides defense-in-depth against:
    #   1. Accidentally exposing the port to the public internet without auth
    #   2. Unisolated containers sharing a Docker network
    #   3. SSRF from another backend inside the internal network
    #
    # REQUIRED in .env — the app refuses to start without it to prevent unauthenticated deploys.
    SERVICE_API_KEY: str

    # RAG pipeline configuration
    ENABLE_QUERY_REWRITE: bool = True
    # Project-specific system prompt; leave empty to use DEFAULT_SYSTEM_PROMPT from core/const.py
    SYSTEM_PROMPT: str = ""
    # Tesseract OCR languages (e.g., "vie+eng", "eng", "jpn+eng")
    OCR_LANG: str = "vie+eng"

    # Chunking parameters: large enough to avoid splitting tables or structured paragraphs.
    # Note: changing these requires re-indexing documents — existing chunks in the vector DB are not re-split.
    CHUNK_SIZE: int = 1500
    CHUNK_OVERLAP: int = 200
    RETRIEVER_K: int = 5

    # Context Window Management (Hybrid: Rolling Summary + Sliding Window / Char Budget)
    MAX_HISTORY_MESSAGES: int = 10
    MAX_HISTORY_CHARS: int = 6000
    MAX_CONTEXT_CHARS: int = 12000
    MAX_SUMMARY_CHARS: int = 2000

    @field_validator(
        "LLM_BASE_URL",
        "EMBEDDING_API_KEY",
        "EMBEDDING_BASE_URL",
        "LLM_TEMPERATURE",
        mode="before",
    )
    @classmethod
    def _empty_str_to_none(cls, v: object) -> object:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @property
    def effective_embedding_api_key(self) -> str:
        return self.EMBEDDING_API_KEY or self.LLM_API_KEY

    @property
    def effective_embedding_base_url(self) -> str | None:
        return self.EMBEDDING_BASE_URL if self.EMBEDDING_BASE_URL is not None else self.LLM_BASE_URL

    @property
    def is_dev(self) -> bool:
        return self.ENVIRONMENT.strip().lower() in {"dev", "develop", "development"}

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        return origins or ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
