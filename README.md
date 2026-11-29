# Common RAG AI Service

A reusable **RAG (Retrieval-Augmented Generation)** microservice designed to be shared across multiple projects, built with **FastAPI**, **LangChain**, and **PostgreSQL (`pgvector`)**.

Each project deploys its own dedicated instance from this shared codebase and customizes behavior (AI providers, models, system prompt, chunking, context window limits, OCR, CORS, database, etc.) purely via `.env`.

---

## Key Features

- **Multi-format Document Ingestion**: supports `.md`, `.txt`, `.pdf` (converted to Markdown preserving headings and tables via PyMuPDF4LLM, with automatic per-page Tesseract OCR fallback for scanned PDFs), and images `.png`, `.jpg`, `.jpeg` (Tesseract OCR with configurable `OCR_LANG`).
- **3-Stage Context-Preserving Chunking**:
  1. Structural split by Markdown headings (`#`, `##`, `###`, `####`) — applied to both `.md` files and Markdown-converted `.pdf` files.
  2. Size-safe splitting with sentence-friendly separators (`RecursiveCharacterTextSplitter`).
  3. Context prefix injection (`[filename > heading]`) at the start of every chunk to improve vector retrieval accuracy.
- **Idempotent Document Overwrite**: re-uploading with the same `document_id` automatically deletes existing chunks before indexing new ones, preventing duplicate data.
- **Streaming Q&A (SSE) with Hybrid Context Window Management**:
  - Supports **Query Rewriting** (turning follow-up questions into standalone queries before vector search, toggleable via env).
  - **Hybrid Memory**: combines optional **Rolling Summary** (`summary` + `POST /api/chat/summarize` for async background updates) with **Sliding Window + Character Budget** (`MAX_HISTORY_MESSAGES`, `MAX_HISTORY_CHARS`, `MAX_CONTEXT_CHARS`, `MAX_SUMMARY_CHARS`).
- **Multi-Provider OpenAI-Compatible Architecture**: decouples **LLM** and **Embedding** configs — mix and match freely across OpenAI, Cloudflare Workers AI, Google Gemini, OpenRouter (Claude, etc.), LiteLLM, Ollama, vLLM, and more.
- **Knowledge Base Administration**: inspect stored chunks in original document order, delete individual chunks, or delete entire documents.
- **Production-Ready Security & Operations**:
  - Service-to-service authentication via `X-API-Key` header (constant-time comparison using `secrets.compare_digest`).
  - Standardized `BaseResponse` envelope for all JSON responses and errors.
  - Swagger UI (`/docs`, `/redoc`, `/openapi.json`) enabled only in development environments.

---

## Tech Stack

- **Runtime**: Python 3.10+ (Docker image: `python:3.11-slim`)
- **Web Framework**: FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`
- **RAG & AI**: LangChain (`langchain-openai`, `langchain-postgres`, `langchain-text-splitters`)
- **Vector Database**: PostgreSQL + `pgvector` + SQLAlchemy Async (`psycopg`)
- **Document Processing**: `pymupdf`, `pymupdf4llm`, `pytesseract` (Tesseract OCR), `Pillow`

---

## Detailed Documentation

- **[System Architecture & Pipelines](docs/architecture.md)**: system architecture diagram, ingestion pipeline (PDF/OCR/3-stage chunking), RAG chat pipeline (Hybrid context window), decoupled AI provider setup, and source layout.
- **[API Reference](docs/api.md)**: `X-API-Key` authentication, Swagger UI, endpoint specifications, `BaseResponse` schema, SSE streaming contract, Rolling Summary endpoint, and `curl` examples.

---

## Prerequisites

- **Python 3.10+** *(on macOS, do not use Xcode's default Python 3.9 — explicitly use `python3.11` / `python3.13`)*.
- **PostgreSQL** with the **pgvector** extension installed.
- **Tesseract OCR** *(only required if ingesting PNG/JPG images or scanned PDFs)* along with the required language packs (e.g., `eng`, `vie`).

---

## Setup & Configuration

### 1. Prepare PostgreSQL + pgvector

Run the two sections in [setup_db.sql](setup_db.sql) sequentially (on two separate connections):

```sql
-- Connect to the default database (postgres)
CREATE DATABASE rag_db;

-- Connect TO the newly created rag_db database
CREATE EXTENSION IF NOT EXISTS vector;
```

<details>
<summary>Quick guide to installing PostgreSQL + pgvector on macOS (Homebrew)</summary>

```bash
brew install postgresql@17 pgvector
brew services start postgresql@17

# Check existing roles (Homebrew creates a role matching your macOS username, not `postgres`)
psql -d postgres -c '\du'

createdb rag_db
psql -d rag_db -c 'CREATE EXTENSION IF NOT EXISTS vector;'
```

Then set in `.env`:
```ini
DATABASE_URL=postgresql+psycopg://<macos-user>@localhost:5432/rag_db
```
</details>

### 2. Create `.env`

Copy `.env.example` to `.env` and fill in the values for your project:

```bash
cp .env.example .env
```

#### Environment Variables

| Group | Variable | Default | Description |
| --- | --- | --- | --- |
| **Environment** | `ENVIRONMENT` | `production` | Set to `develop` / `development` / `dev` to enable Swagger UI (`/docs`). |
| | `CORS_ORIGINS` | `*` | Comma-separated list of allowed origins. |
| **LLM** | `LLM_API_KEY` | *(required)* | API key for the LLM provider (backward-compatible with `OPENAI_API_KEY`). For self-hosted servers without auth, pass any dummy string (e.g., `ollama`). |
| | `LLM_BASE_URL` | *(empty)* | OpenAI-compatible base URL (empty = default OpenAI endpoint). |
| | `LLM_MODEL` | `gpt-5.4-mini` | Primary chat completion model. |
| | `REWRITE_MODEL` | `gpt-5.4-nano` | Lightweight model used for query rewriting and conversation summarization. |
| | `LLM_TEMPERATURE` | `0.0` | Sampling temperature. Leave empty (`LLM_TEMPERATURE=`) for reasoning/models that do not support temperature. |
| **Embedding** | `EMBEDDING_API_KEY` | *(empty)* | Dedicated API key for embeddings. Falls back to `LLM_API_KEY` if empty. |
| | `EMBEDDING_BASE_URL` | *(empty)* | Dedicated base URL for embeddings. Falls back to `LLM_BASE_URL` if empty. |
| | `EMBEDDING_MODEL` | `text-embedding-3-small` | Vector embedding model. |
| **Database** | `DATABASE_URL` | *(required)* | Async PostgreSQL URL: `postgresql+psycopg://user:pass@host:5432/db`. |
| | `COLLECTION_NAME` | `rag_knowledge_base` | Collection name in `pgvector` (use a distinct name per project). |
| **Security** | `SERVICE_API_KEY` | *(required)* | Shared secret for `X-API-Key` header. Generate with: `python -c "import secrets; print(secrets.token_urlsafe(32))"`. |
| **RAG Pipeline** | `ENABLE_QUERY_REWRITE` | `true` | Enable/disable follow-up query rewriting when conversation memory exists. |
| | `SYSTEM_PROMPT` | *(empty)* | Project-specific system prompt (defaults to `DEFAULT_SYSTEM_PROMPT` in `app/core/const.py`). |
| | `OCR_LANG` | `vie+eng` | Tesseract OCR languages joined by `+` (e.g., `eng`, `vie+eng`, `jpn+eng`). |
| | `CHUNK_SIZE` | `1500` | Maximum characters per chunk. |
| | `CHUNK_OVERLAP` | `200` | Character overlap between consecutive chunks. |
| | `RETRIEVER_K` | `5` | Number of top similar chunks retrieved per query. |
| **Context Window** | `MAX_HISTORY_MESSAGES` | `10` | Maximum number of recent history messages passed to the LLM. |
| | `MAX_HISTORY_CHARS` | `6000` | Character budget for recent history (kept from newest to oldest). |
| | `MAX_CONTEXT_CHARS` | `12000` | Character cap for total retrieved RAG context from `pgvector`. |
| | `MAX_SUMMARY_CHARS` | `2000` | Character cap for rolling conversation summary (`summary`). |

#### Example `BASE_URL` Values for Common Providers

| Provider | `LLM_BASE_URL` / `EMBEDDING_BASE_URL` |
| --- | --- |
| OpenAI (default) | *(empty)* or `https://api.openai.com/v1` |
| Cloudflare Workers AI | `https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1` |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| OpenRouter (Claude, Gemini, etc.) | `https://openrouter.ai/api/v1` |
| Self-hosted (Ollama / vLLM) | `http://localhost:11434/v1` |

> **Tip — Mixing providers**: For example, to use **Claude via OpenRouter** for chat and **OpenAI** for embeddings, set `LLM_BASE_URL=https://openrouter.ai/api/v1` and `EMBEDDING_BASE_URL=https://api.openai.com/v1` with their respective API keys.

---

## Running the Service

> **Important**: The codebase uses bare imports rooted at `app/` (`from core.db import ...`, `from api import ...`), so **`uvicorn` must be run from inside the `app/` directory** as `main:app`. Running `uvicorn app.main:app` from the project root will raise `ModuleNotFoundError`.

### Windows

```bat
:: Create and activate virtual environment (first time only)
python -m venv venv
venv\Scripts\activate

:: Install dependencies
python -m pip install -r requirements.txt

:: Start server (must be inside app/)
cd app
uvicorn main:app --reload

:: Or use the helper script from the project root
.\rag start
.\rag stop
```

### macOS / Linux

```bash
python3.11 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt

cd app
uvicorn main:app --reload
```

### Docker

```bash
docker build -t common-rag-service .
docker run --rm -p 8000:8000 --env-file .env common-rag-service
```

---

## Operations & Maintenance Notes

- **Changing `CHUNK_SIZE` or `EMBEDDING_MODEL`**: existing vectors in `pgvector` are not automatically re-chunked or resized. When switching `EMBEDDING_MODEL` to a model with a different vector dimension, use a new `COLLECTION_NAME` (or database) and re-ingest all documents.
- **Brand-new database**: the `langchain_pg_embedding` table is initialized by `PGVector` on the first write; calling `/api/knowledge/chunks` before any document has been ingested will return HTTP 500 until the first document is indexed.
- **Additional OCR languages in Docker**: `Dockerfile` installs `tesseract-ocr` (`eng`) and `tesseract-ocr-vie` by default. To include other languages for `OCR_LANG`, pass the build arg without modifying the `Dockerfile`:
  `docker build --build-arg TESSERACT_LANGS="tesseract-ocr-vie tesseract-ocr-jpn" -t common-rag-service .`
- **Dependency management**: always add direct dependencies to `requirements.in`, then regenerate the pinned `requirements.txt` inside Docker following the instructions at the top of `requirements.txt`, and commit both files.
