from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# core/config.py -> core/ -> app/ -> project root (nơi chứa .env)
BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # Môi trường chạy: "develop" (hoặc "development"/"dev") sẽ bật Swagger UI (/docs, /redoc, /openapi.json).
    # Mặc định "production" để tắt docs nếu quên cấu hình khi deploy.
    ENVIRONMENT: str = "production"

    # Danh sách origin cho CORS, ngăn cách bởi dấu phẩy (VD: "https://app.example.com,http://localhost:3000")
    # Mặc định "*" cho môi trường dev; production nên đặt domain cụ thể.
    CORS_ORIGINS: str = "*"

    # Cấu hình LLM (hỗ trợ OpenAI và mọi provider tương thích OpenAI qua LLM_BASE_URL:
    # Cloudflare Workers AI, Google Gemini, OpenRouter, LiteLLM, Ollama, vLLM...)
    LLM_API_KEY: str = Field(
        validation_alias=AliasChoices("LLM_API_KEY", "OPENAI_API_KEY")
    )
    LLM_BASE_URL: str | None = Field(
        default=None,
        validation_alias=AliasChoices("LLM_BASE_URL", "OPENAI_BASE_URL"),
    )
    LLM_MODEL: str = "gpt-5.4-mini"
    REWRITE_MODEL: str = "gpt-5.4-nano"
    # Để trống trong .env (LLM_TEMPERATURE=) nếu dùng model không hỗ trợ tham số temperature.
    LLM_TEMPERATURE: float | None = 0.0

    # Cấu hình Embedding (để trống EMBEDDING_API_KEY / EMBEDDING_BASE_URL sẽ tự dùng chung với LLM_*)
    EMBEDDING_API_KEY: str | None = None
    EMBEDDING_BASE_URL: str | None = None
    EMBEDDING_MODEL: str = "text-embedding-3-small"

    # Database PostgreSQL + pgvector
    DATABASE_URL: str
    COLLECTION_NAME: str = "rag_knowledge_base"

    # Khoá xác thực service-to-service (header X-API-Key).
    #
    # Mạng nội bộ mới là hàng rào CHÍNH, key này là lớp bảo hiểm cho 3 tình huống:
    #   1. Vô tình publish port ra internet mà thiếu xác thực
    #   2. Docker network không cách ly các container với nhau
    #   3. SSRF từ backend gọi từ bên trong mạng nội bộ
    #
    # BẮT BUỘC có trong .env — thiếu là app không khởi động, tránh quên bật xác thực ở production.
    SERVICE_API_KEY: str

    # Cấu hình RAG pipeline
    ENABLE_QUERY_REWRITE: bool = True
    # System prompt tuỳ biến theo từng dự án; để trống sẽ dùng prompt mặc định trong core/const.py
    SYSTEM_PROMPT: str = ""
    # Ngôn ngữ Tesseract OCR (VD: "vie+eng", "eng", "jpn+eng")
    OCR_LANG: str = "vie+eng"

    # Kích thước chunk: đủ lớn để không xé đôi bảng/đoạn văn có cấu trúc.
    # Lưu ý: đổi giá trị này cần nạp lại tài liệu — chunk cũ trong vector DB không tự cắt lại.
    CHUNK_SIZE: int = 1500
    CHUNK_OVERLAP: int = 200
    RETRIEVER_K: int = 5

    # Quản lý Context Window (Hybrid: Rolling Summary + Sliding Window / Char Budget)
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
