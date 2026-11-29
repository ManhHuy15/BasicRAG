# System Architecture — Common RAG AI Service

This document describes the overall architecture, data processing pipelines, deployment model, and source layout of **Common RAG AI Service**.

---

## 1. High-Level Architecture

```mermaid
flowchart TB
    Client["Backend / Client App"] -->|"HTTP + X-API-Key"| API

    subgraph App["FastAPI Application (Common RAG AI Service)"]
        API["API Layer & Security (X-API-Key)"]

        subgraph Routers["Routers"]
            R1["/api/training"]
            R2["/api/knowledge"]
            R3["/api/chat"]
        end

        subgraph Services["Service Layer"]
            S1["TrainingService"]
            S2["IndexingService"]
            S3["KnowledgeService"]
            S4["ChatService"]
        end

        subgraph Components["Core Components"]
            C1["FileLoader (PyMuPDF4LLM + Tesseract OCR)"]
            C2["Chunker (H1-H4 + Recursive + Prefix)"]
            C3["ChunkRepository (SQLAlchemy Async)"]
        end

        API --> R1 & R2 & R3
        R1 --> S1
        R2 --> S3
        R3 --> S4

        S1 --> C1 --> C2 --> S2
        S2 --> C3
        S3 --> C3
    end

    subgraph Infra["Infrastructure & AI Providers (configured via .env)"]
        DB[("PostgreSQL + pgvector")]
        EMB["Embedding API (OpenAI-compatible)"]
        LLM["LLM API (OpenAI-compatible)"]
    end

    C3 <-->|"SQL / Delete / List"| DB
    S2 -->|"Create embeddings"| EMB
    S2 -->|"Store chunks + vectors"| DB
    S4 -->|"1. Query Rewrite / Summarize (REWRITE_MODEL)"| LLM
    S4 -->|"2. Vector Search (Top-K)"| DB
    S4 -->|"3. Generate Stream (LLM_MODEL)"| LLM
    S4 -.->|"SSE (text/event-stream)"| Client
```

### Layer Responsibilities

| Layer | Components | Responsibilities |
| --- | --- | --- |
| **API & Security** | `api/*`, `core/security.py`, `dto/*` | FastAPI endpoints, router-level `X-API-Key` authentication, Pydantic v2 validation, and unified `BaseResponse` error handling. |
| **Service Layer** | `TrainingService`, `IndexingService`, `KnowledgeService`, `ChatService` | Orchestrates document ingestion, idempotent vector indexing, knowledge administration, streaming RAG Q&A, and conversation summarization. |
| **Core Components** | `FileLoader`, `Chunker`, `ChunkRepository` | Multi-format text extraction (with OCR fallback), 3-stage context-aware chunking, and direct async SQL queries on `langchain_pg_embedding`. |
| **Dependency Injection** | `dependencies.py`, `interfaces/*` | Manages singleton/per-request instances of DB Engine, `PGVector`, `ChatOpenAI`, `OpenAIEmbeddings`, and wires services via Protocol interfaces. |

---

## 2. Detailed Processing Pipelines

### 2.1. Knowledge Ingestion Pipeline

```mermaid
flowchart LR
    F["Upload File + document_id"] --> L{"FileLoader"}
    L -->|".txt / .md"| T1["Decode plain text directly"]
    L -->|".pdf"| T2["PyMuPDF4LLM → Markdown (OCR fallback for scanned pages)"]
    L -->|".png / .jpg"| T3["Tesseract OCR (OCR_LANG)"]

    T1 & T2 & T3 --> CH1["Chunker S1: Split by Headings H1-H4"]
    CH1 --> CH2["Chunker S2: Split by CHUNK_SIZE / OVERLAP"]
    CH2 --> CH3["Chunker S3: Prepend [file > heading] prefix"]
    CH3 --> DEL["IndexingService: Delete existing chunks for document_id"]
    DEL --> EMB["Embedding Model → Vectors"]
    EMB --> PG[("PGVector (PostgreSQL)")]
```

**Step-by-step breakdown:**

1. **Extraction & Normalization (`FileLoader`)**:
   - `.txt`, `.md`: decoded directly as UTF-8 text.
   - `.pdf`: opened via `pymupdf` and inspected page by page:
     - Fully digital PDFs (sufficient text layer on every page) are converted continuously to Markdown with `pymupdf4llm.to_markdown` (preserving headings, tables, and lists).
     - Any scanned/image page (fewer than 20 text characters) is automatically rasterized at 200 DPI and processed via **Tesseract OCR** (`OCR_LANG`), then stitched seamlessly with digital pages.
   - `.png`, `.jpg`, `.jpeg`: extracted directly via Tesseract OCR.
2. **3-Stage Chunking (`Chunker`)**:
   - **Stage 1 (Structure Split)**: splits Markdown content by `#`, `##`, `###`, `####` using `MarkdownHeaderTextSplitter` (applied to both `.md` and Markdown-converted `.pdf` files).
   - **Stage 2 (Size Split)**: splits oversized sections using `RecursiveCharacterTextSplitter` with sentence-friendly separators `["\n\n", "\n", ". ", "? ", "! ", " ", ""]` respecting `CHUNK_SIZE` and `CHUNK_OVERLAP`.
   - **Stage 3 (Context Prefix)**: prepends `[filename > h1 > h2 > ...]` to each chunk and assigns sequential `chunk_index` metadata to preserve original reading order.
3. **Idempotent Indexing (`IndexingService`)**:
   - Deletes all existing chunks matching `document_id` in `PGVector` before writing new ones, ensuring re-uploads cleanly replace outdated content without duplication.

---

### 2.2. RAG Chat Pipeline

```mermaid
flowchart LR
    Q["Question + Summary + History"] --> MEM["Hybrid Memory (Summary + Sliding Window / Budget)"]
    MEM --> RW{"ENABLE_QUERY_REWRITE?"}
    RW -->|"true + has memory"| RWM["REWRITE_MODEL rewrites into standalone query"]
    RW -->|"false / no memory"| Q0["Keep original question"]

    RWM & Q0 --> EMB["Embed search query"]
    EMB --> RET[("PGVector Retriever (Top-K, capped by MAX_CONTEXT_CHARS)")]
    RET --> PRM["Build Prompt: System + Context + Hybrid Memory + Question"]
    PRM --> LLM["LLM_MODEL Streaming"]
    LLM --> SSE["SSE Stream: token / done / error"]
```

**Step-by-step breakdown:**

1. **Hybrid Context Window Management**:
   - **Rolling Summary**: accepts an optional `summary` maintained by the calling backend via async background calls to `POST /api/chat/summarize` (powered by the lightweight `REWRITE_MODEL`), bounded by `MAX_SUMMARY_CHARS`.
   - **Sliding Window + Char Budget**: trims `history` to at most `MAX_HISTORY_MESSAGES` most recent messages and `MAX_HISTORY_CHARS` total characters (iterating from newest to oldest).
2. **Query Rewriting (optional)**: when `ENABLE_QUERY_REWRITE=true` and `history` or `summary` is present, `REWRITE_MODEL` resolves pronouns and follow-up references into a standalone search query.
3. **Vector Retrieval**: embeds the search query with `EMBEDDING_MODEL`, fetches the top `RETRIEVER_K` chunks from `COLLECTION_NAME` in `pgvector`, and caps the combined context at `MAX_CONTEXT_CHARS`.
4. **Prompt & Streaming**: combines `SYSTEM_PROMPT` (or `DEFAULT_SYSTEM_PROMPT` in `app/core/const.py`), retrieved context, Hybrid Memory, and the original user question, then streams tokens from `LLM_MODEL` over **Server-Sent Events (SSE)**.

---

## 3. Deployment Model & AI Providers

- **Dedicated instance per project**: projects share the same codebase and isolate configuration purely via `.env` (`DATABASE_URL`, `COLLECTION_NAME`, `SYSTEM_PROMPT`, `SERVICE_API_KEY`, `CORS_ORIGINS`, etc.).
- **Decoupled LLM and Embedding providers**:
  - `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` / `REWRITE_MODEL`
  - `EMBEDDING_API_KEY` / `EMBEDDING_BASE_URL` / `EMBEDDING_MODEL` (falls back to `LLM_*` when omitted).
  - Compatible with any OpenAI-compatible API (OpenAI, Cloudflare Workers AI, Google Gemini, OpenRouter, LiteLLM, Ollama, vLLM, etc.).
- **Embedding dimensions**: determined by `EMBEDDING_MODEL` (default `text-embedding-3-small` = 1536 dimensions). Switching to a model with a different dimension requires a new `COLLECTION_NAME` or database and re-indexing all documents.

---

## 4. Source Layout

```text
.
├── app/
│   ├── api/                    # FastAPI routers (chat, training, knowledge)
│   ├── chunking/               # 3-stage document chunking (Chunker)
│   ├── core/                   # config, const (prompts), db, security, sse, exceptions
│   ├── dto/                    # Request / Response schemas (Pydantic)
│   ├── interfaces/             # Protocol interfaces for services, components, repositories
│   ├── loaders/                # Multi-format file loader (TXT, MD, PDF/OCR, images)
│   ├── repositories/           # Direct async SQL queries on LangChain vector tables
│   ├── services/               # Business logic: chat, training, indexing, knowledge
│   ├── dependencies.py         # Dependency Injection (DB engine, PGVector, LLM, services)
│   └── main.py                 # FastAPI entrypoint, lifespan, CORS, exception handlers
├── docs/
│   ├── architecture.md         # System architecture & processing pipelines
│   └── api.md                  # Detailed API reference
├── .dockerignore               # Docker build context exclusions
├── .env.example                # Sample environment configuration
├── .gitignore                  # Git exclusions
├── Dockerfile                  # Multi-stage production container (non-root user)
├── rag.bat                     # Windows start/stop helper script
├── requirements.in             # Direct dependencies
├── requirements.txt            # Pinned dependency lockfile
└── setup_db.sql                # PostgreSQL + pgvector initialization script
```
