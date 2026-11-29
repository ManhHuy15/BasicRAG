# Kiến trúc hệ thống — Common RAG AI Service

Tài liệu mô tả kiến trúc tổng thể, luồng xử lý dữ liệu và cấu trúc mã nguồn của **Common RAG AI Service**.

---

## 1. Kiến trúc tổng thể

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

    subgraph Infra["Hạ tầng & AI Providers (cấu hình qua .env)"]
        DB[("PostgreSQL + pgvector")]
        EMB["Embedding API (OpenAI-compatible)"]
        LLM["LLM API (OpenAI-compatible)"]
    end

    C3 <-->|"SQL / Delete / List"| DB
    S2 -->|"Tạo vector"| EMB
    S2 -->|"Lưu chunks + vectors"| DB
    S4 -->|"1. Query Rewrite (REWRITE_MODEL)"| LLM
    S4 -->|"2. Vector Search (Top-K)"| DB
    S4 -->|"3. Generate Stream (LLM_MODEL)"| LLM
    S4 -.->|"SSE (text/event-stream)"| Client
```

### Phân lớp thành phần

| Lớp | Thành phần | Trách nhiệm chính |
| --- | --- | --- |
| **API & Security** | `api/*`, `core/security.py`, `dto/*` | Định nghĩa endpoint FastAPI, xác thực `X-API-Key` ở cấp router, validate request/response bằng Pydantic v2, chuẩn hoá lỗi về `BaseResponse`. |
| **Service Layer** | `TrainingService`, `IndexingService`, `KnowledgeService`, `ChatService` | Điều phối nghiệp vụ nạp tài liệu, ghi đè vector, quản trị chunk và sinh câu trả lời RAG streaming. |
| **Core Components** | `FileLoader`, `Chunker`, `ChunkRepository` | Trích xuất văn bản đa định dạng (kèm OCR), chia nhỏ tài liệu giữ ngữ cảnh, và truy vấn trực tiếp bảng `langchain_pg_embedding`. |
| **Dependency Injection** | `dependencies.py`, `interfaces/*` | Khởi tạo singleton/per-request cho DB Engine, `PGVector`, `ChatOpenAI`, `OpenAIEmbeddings` và tiêm qua Protocol interfaces. |

---

## 2. Luồng xử lý chi tiết

### 2.1. Luồng nạp kiến thức (Ingestion Pipeline)

```mermaid
flowchart LR
    F["Upload File + document_id"] --> L{"FileLoader"}
    L -->|".txt / .md"| T1["Đọc văn bản trực tiếp"]
    L -->|".pdf"| T2["PyMuPDF4LLM → Markdown (fallback OCR trang scan)"]
    L -->|".png / .jpg"| T3["Tesseract OCR (OCR_LANG)"]

    T1 & T2 & T3 --> CH1["Chunker B1: Tách Heading H1-H4"]
    CH1 --> CH2["Chunker B2: Cắt theo CHUNK_SIZE / OVERLAP"]
    CH2 --> CH3["Chunker B3: Gắn prefix [file > heading]"]
    CH3 --> DEL["IndexingService: Xoá chunk cũ cùng document_id"]
    DEL --> EMB["Embedding Model → Vector"]
    EMB --> PG[("PGVector (PostgreSQL)")]
```

**Chi tiết từng bước:**

1. **Đọc & chuẩn hoá tài liệu (`FileLoader`)**:
   - `.txt`, `.md`: giải mã UTF-8 trực tiếp.
   - `.pdf`: mở bằng `pymupdf`, kiểm tra từng trang:
     - Nếu toàn bộ là PDF số (text layer đầy đủ): chuyển liền mạch sang Markdown bằng `pymupdf4llm.to_markdown` (giữ heading, bảng biểu, danh sách).
     - Nếu có trang scan/ảnh (ít hơn 20 ký tự text): tự động render trang đó ở 200 DPI và chạy **Tesseract OCR** (`OCR_LANG`), ghép liền mạch với các trang text khác.
   - `.png`, `.jpg`, `.jpeg`: nhận diện văn bản trực tiếp bằng Tesseract OCR.
2. **Chia nhỏ 3 giai đoạn (`Chunker`)**:
   - **Giai đoạn 1 (Structure Split)**: dùng `MarkdownHeaderTextSplitter` tách theo `#`, `##`, `###`, `####` cho cả `.md` và `.pdf` đã chuyển Markdown (`pdf_md`).
   - **Giai đoạn 2 (Size Split)**: dùng `RecursiveCharacterTextSplitter` với thứ tự ưu tiên `["\n\n", "\n", ". ", "? ", "! ", " ", ""]` theo `CHUNK_SIZE` và `CHUNK_OVERLAP`.
   - **Giai đoạn 3 (Context Prefix)**: gắn tiền tố `[tên file > h1 > h2 > ...]` vào đầu nội dung mỗi chunk và đánh `chunk_index` tuần tự để bảo toàn thứ tự gốc.
3. **Đánh chỉ mục Idempotent (`IndexingService`)**:
   - Xoá toàn bộ chunk cũ có cùng `document_id` trong `PGVector` trước khi ghi mới, đảm bảo upload lại cùng tài liệu không gây trùng lặp dữ liệu.

---

### 2.2. Luồng hỏi đáp RAG (Chat Pipeline)

```mermaid
flowchart LR
    Q["Question + Summary + History"] --> MEM["Hybrid Memory (Summary + Sliding Window / Budget)"]
    MEM --> RW{"ENABLE_QUERY_REWRITE?"}
    RW -->|"true + có memory"| RWM["REWRITE_MODEL viết lại câu hỏi độc lập"]
    RW -->|"false / không memory"| Q0["Giữ nguyên câu hỏi"]

    RWM & Q0 --> EMB["Embedding câu hỏi"]
    EMB --> RET[("PGVector Retriever (Top-K, trần MAX_CONTEXT_CHARS)")]
    RET --> PRM["Ghép Prompt: System + Context + Hybrid Memory + Question"]
    PRM --> LLM["LLM_MODEL Streaming"]
    LLM --> SSE["SSE Stream: token / done / error"]
```

**Chi tiết từng bước:**

1. **Quản lý Context Window theo cơ chế Hybrid**:
   - **Rolling Summary**: nhận `summary` (tuỳ chọn) do backend chính lưu và cập nhật bất đồng bộ qua `POST /api/chat/summarize` (dùng `REWRITE_MODEL` nhẹ/rẻ), cắt an toàn trong `MAX_SUMMARY_CHARS`.
   - **Sliding Window + Char Budget**: cắt `history` chỉ giữ tối đa `MAX_HISTORY_MESSAGES` tin nhắn gần nhất và không vượt quá `MAX_HISTORY_CHARS` ký tự (duyệt từ tin mới nhất lùi về cũ).
2. **Query Rewrite (tuỳ chọn)**: khi `ENABLE_QUERY_REWRITE=true` và có `history` hoặc `summary`, `REWRITE_MODEL` viết lại câu hỏi nối tiếp thành câu hỏi độc lập để truy vấn vector chính xác hơn.
3. **Vector Retrieval**: biến câu hỏi thành vector bằng `EMBEDDING_MODEL`, truy vấn `RETRIEVER_K` chunk gần nhất trong `COLLECTION_NAME` trên `pgvector` và chặn trần bằng `MAX_CONTEXT_CHARS`.
4. **Prompt & Streaming**: ghép `SYSTEM_PROMPT` (hoặc `DEFAULT_SYSTEM_PROMPT` trong `app/core/const.py`), ngữ cảnh các chunk truy hồi được, Hybrid Memory và câu hỏi hiện tại, rồi gọi `LLM_MODEL` phát từng token qua **Server-Sent Events (SSE)**.

---

## 3. Mô hình triển khai & AI Providers

- **Một instance riêng cho mỗi dự án**: dùng chung codebase, tách biệt hoàn toàn cấu hình qua `.env` (`DATABASE_URL`, `COLLECTION_NAME`, `SYSTEM_PROMPT`, `SERVICE_API_KEY`, `CORS_ORIGINS`, ...).
- **Tách độc lập LLM và Embedding**:
  - `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` / `REWRITE_MODEL`
  - `EMBEDDING_API_KEY` / `EMBEDDING_BASE_URL` / `EMBEDDING_MODEL` (nếu để trống key/URL sẽ tự động kế thừa từ `LLM_*`).
  - Hỗ trợ mọi provider chuẩn OpenAI-compatible (OpenAI, Cloudflare Workers AI, Google Gemini, OpenRouter, LiteLLM, Ollama, vLLM...).
- **Embedding Dimension**: phụ thuộc vào `EMBEDDING_MODEL` (mặc định `text-embedding-3-small` = 1536 chiều). Khi đổi sang model có số chiều khác, cần sử dụng `COLLECTION_NAME` hoặc database mới và nạp lại tài liệu.

---

## 4. Cấu trúc mã nguồn

```text
.
├── app/
│   ├── api/                    # FastAPI routers (chat, training, knowledge)
│   ├── chunking/               # Logic cắt tài liệu 3 giai đoạn (Chunker)
│   ├── core/                   # config, const (prompts), db, security, sse, exceptions
│   ├── dto/                    # Request / Response schemas (Pydantic)
│   ├── interfaces/             # Protocol interfaces cho các service/component/repository
│   ├── loaders/                # Đọc file TXT, MD, PDF (PyMuPDF4LLM + OCR), ảnh OCR
│   ├── repositories/           # Truy vấn bảng vector LangChain (ChunkRepository)
│   ├── services/               # Nghiệp vụ: chat, training, indexing, knowledge
│   ├── dependencies.py         # Dependency Injection (DB engine, PGVector, LLM, services)
│   └── main.py                 # Entrypoint FastAPI, lifespan, CORS, exception handlers
├── docs/
│   ├── architecture.md         # Tài liệu kiến trúc & luồng xử lý
│   └── api.md                  # Tài liệu chi tiết API
├── .env.example                # File biến môi trường mẫu
├── Dockerfile                  # Đóng gói container production (non-root user)
├── rag.bat                     # Script start/stop nhanh trên Windows
├── requirements.in             # Danh sách thư viện trực tiếp
├── requirements.txt            # Bản khoá (lockfile) toàn bộ thư viện
└── setup_db.sql                # Script khởi tạo database & extension pgvector
```
