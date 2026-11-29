# Common RAG AI Service

Microservice **RAG (Retrieval-Augmented Generation)** dùng chung cho nhiều dự án, xây dựng bằng **FastAPI**, **LangChain** và **PostgreSQL (`pgvector`)**.

Mỗi dự án chỉ cần triển khai một instance riêng từ cùng một codebase này và tuỳ biến hành vi (provider AI, model, system prompt, chunking, OCR, CORS, database...) thông qua file `.env`.

---

## Tính năng chính

- **Nạp tài liệu đa định dạng**: hỗ trợ `.md`, `.txt`, `.pdf` (chuyển sang Markdown giữ bảng/heading bằng PyMuPDF4LLM, tự động fallback Tesseract OCR cho trang PDF scan) và ảnh `.png`, `.jpg`, `.jpeg` (Tesseract OCR, tuỳ chỉnh ngôn ngữ qua `OCR_LANG`).
- **Chunking 3 giai đoạn**:
  1. Tách theo cấu trúc heading Markdown (`#`, `##`, `###`, `####`) — áp dụng cho cả `.md` và `.pdf` đã chuyển Markdown.
  2. Cắt an toàn theo kích thước (`RecursiveCharacterTextSplitter`).
  3. Gắn tiền tố ngữ cảnh `[tên file > heading]` vào đầu mỗi chunk để tăng độ chính xác khi tìm kiếm vector.
- **Ghi đè thông minh (Idempotent)**: upload lại cùng `document_id` sẽ tự động xoá chunk cũ trước khi nạp mới, tránh nhân đôi dữ liệu.
- **Hỏi đáp Streaming (SSE)**: hỗ trợ ngữ cảnh hội thoại (`history`) và bước **Query Rewrite** (viết lại câu hỏi nối tiếp thành câu hỏi độc lập trước khi tìm kiếm, có thể bật/tắt).
- **Đa provider chuẩn OpenAI-compatible**: tách độc lập cấu hình **LLM** và **Embedding** — phối tự do giữa OpenAI, Cloudflare Workers AI, Google Gemini, OpenRouter (Claude...), LiteLLM, Ollama, vLLM...
- **Quản trị kho kiến thức**: xem danh sách chunk theo đúng thứ tự trong tài liệu gốc, xoá từng chunk lẻ hoặc xoá toàn bộ tài liệu.
- **Bảo mật & vận hành chuẩn production**:
  - Xác thực service-to-service qua header `X-API-Key` (so sánh an toàn bằng `secrets.compare_digest`).
  - Chuẩn hoá toàn bộ response & lỗi theo vỏ `BaseResponse`.
  - Chỉ bật Swagger UI (`/docs`, `/redoc`, `/openapi.json`) khi chạy ở môi trường `develop`.

---

## Công nghệ sử dụng

- **Runtime**: Python 3.10+ (Docker image: `python:3.11-slim`)
- **Web Framework**: FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`
- **RAG & AI**: LangChain (`langchain-openai`, `langchain-postgres`, `langchain-text-splitters`)
- **Vector Database**: PostgreSQL + `pgvector` + SQLAlchemy Async (`psycopg`)
- **Xử lý tài liệu**: `pymupdf`, `pymupdf4llm`, `pytesseract` (Tesseract OCR), `Pillow`

---

## Tài liệu chi tiết

- **[Kiến trúc hệ thống & Luồng xử lý](docs/architecture.md)**: sơ đồ kiến trúc tổng thể, pipeline nạp tài liệu (PDF/OCR/Chunking), pipeline hỏi đáp RAG, mô hình tách AI providers và cấu trúc mã nguồn.
- **[Tài liệu API](docs/api.md)**: xác thực `X-API-Key`, Swagger UI, đặc tả từng endpoint, schema `BaseResponse`, định dạng SSE streaming và ví dụ `curl`.

---

## Yêu cầu hệ thống

- **Python 3.10+** *(trên macOS không dùng `python3` mặc định 3.9 của Xcode — hãy chỉ định `python3.11` / `python3.13`)*.
- **PostgreSQL** có cài extension **pgvector**.
- **Tesseract OCR** *(chỉ bắt buộc nếu có nhu cầu nạp file ảnh PNG/JPG)* kèm gói ngôn ngữ tương ứng (VD: `vie`, `eng`).

---

## Cài đặt & Cấu hình

### 1. Chuẩn bị PostgreSQL + pgvector

Chạy lần lượt 2 phần trong [setup_db.sql](setup_db.sql) (trên 2 kết nối khác nhau):

```sql
-- Kết nối vào database mặc định (postgres)
CREATE DATABASE rag_db;

-- Kết nối VÀO database rag_db vừa tạo
CREATE EXTENSION IF NOT EXISTS vector;
```

<details>
<summary>Hướng dẫn nhanh cài PostgreSQL + pgvector trên macOS (Homebrew)</summary>

```bash
brew install postgresql@17 pgvector
brew services start postgresql@17

# Xem role hiện có (Homebrew dùng role trùng tên user macOS, không tạo sẵn role postgres)
psql -d postgres -c '\du'

createdb rag_db
psql -d rag_db -c 'CREATE EXTENSION IF NOT EXISTS vector;'
```

Khi đó trong `.env`:
```ini
DATABASE_URL=postgresql+psycopg://<user-macos>@localhost:5432/rag_db
```
</details>

### 2. Tạo file `.env`

Copy `.env.example` thành `.env` và điền các giá trị phù hợp cho dự án của bạn:

```bash
cp .env.example .env
```

#### Danh sách biến môi trường

| Nhóm | Biến | Mặc định | Mô tả |
| --- | --- | --- | --- |
| **Môi trường** | `ENVIRONMENT` | `production` | Đặt `develop` / `development` / `dev` để bật Swagger UI (`/docs`). |
| | `CORS_ORIGINS` | `*` | Danh sách origin được phép gọi API, ngăn cách bởi dấu phẩy. |
| **LLM** | `LLM_API_KEY` | *(bắt buộc)* | API key cho LLM (tương thích ngược `OPENAI_API_KEY`). Tự host không cần key có thể điền chuỗi bất kỳ (VD: `ollama`). |
| | `LLM_BASE_URL` | *(trống)* | Endpoint OpenAI-compatible của provider (để trống = OpenAI mặc định). |
| | `LLM_MODEL` | `gpt-5.4-mini` | Model sinh câu trả lời chính. |
| | `REWRITE_MODEL` | `gpt-5.4-nano` | Model nhẹ/rẻ dùng để viết lại câu hỏi nối tiếp. |
| | `LLM_TEMPERATURE` | `0.0` | Nhiệt độ sinh chữ. Để trống (`LLM_TEMPERATURE=`) nếu model không hỗ trợ tham số này. |
| **Embedding** | `EMBEDDING_API_KEY` | *(trống)* | API key riêng cho Embedding. Để trống sẽ tự dùng `LLM_API_KEY`. |
| | `EMBEDDING_BASE_URL` | *(trống)* | Base URL riêng cho Embedding. Để trống sẽ tự dùng `LLM_BASE_URL`. |
| | `EMBEDDING_MODEL` | `text-embedding-3-small` | Model tạo vector embedding. |
| **Database** | `DATABASE_URL` | *(bắt buộc)* | Chuỗi kết nối async dạng `postgresql+psycopg://user:pass@host:5432/db`. |
| | `COLLECTION_NAME` | `rag_knowledge_base` | Tên collection trong `pgvector` (mỗi dự án nên đặt tên riêng). |
| **Bảo mật** | `SERVICE_API_KEY` | *(bắt buộc)* | Khoá xác thực qua header `X-API-Key`. Sinh nhanh: `python -c "import secrets; print(secrets.token_urlsafe(32))"`. |
| **RAG Pipeline** | `ENABLE_QUERY_REWRITE` | `true` | Bật/tắt bước viết lại câu hỏi khi có `history`. |
| | `SYSTEM_PROMPT` | *(trống)* | System prompt riêng cho dự án (để trống sẽ dùng prompt mặc định trong `app/core/const.py`). |
| | `OCR_LANG` | `vie+eng` | Ngôn ngữ Tesseract OCR, nối nhiều ngôn ngữ bằng `+` (VD: `vie+eng+jpn`). |
| | `CHUNK_SIZE` | `1500` | Độ dài tối đa mỗi chunk (ký tự). |
| | `CHUNK_OVERLAP` | `200` | Độ gối đầu giữa các chunk liên tiếp (ký tự). |
| | `RETRIEVER_K` | `5` | Số lượng chunk tương đồng nhất lấy về cho mỗi câu hỏi. |
| **Context Window** | `MAX_HISTORY_MESSAGES` | `10` | Số tin nhắn lịch sử gần nhất tối đa gửi vào LLM. |
| | `MAX_HISTORY_CHARS` | `6000` | Ngân sách ký tự tối đa cho lịch sử gần nhất (lấy từ tin mới nhất lùi về cũ). |
| | `MAX_CONTEXT_CHARS` | `12000` | Trần ký tự tối đa cho tổng ngữ cảnh RAG truy hồi từ `pgvector`. |
| | `MAX_SUMMARY_CHARS` | `2000` | Trần ký tự tối đa cho bản tóm tắt hội thoại (`summary`). |

#### Ví dụ `BASE_URL` cho các provider phổ biến

| Provider | `LLM_BASE_URL` / `EMBEDDING_BASE_URL` |
| --- | --- |
| OpenAI (mặc định) | *(để trống)* hoặc `https://api.openai.com/v1` |
| Cloudflare Workers AI | `https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1` |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| OpenRouter (Claude, Gemini, ...) | `https://openrouter.ai/api/v1` |
| Tự host (Ollama / vLLM) | `http://localhost:11434/v1` |

> **Mẹo phối hợp provider**: Ví dụ dùng **Claude qua OpenRouter** cho LLM và **OpenAI** cho Embedding: đặt `LLM_BASE_URL=https://openrouter.ai/api/v1`, `EMBEDDING_BASE_URL=https://api.openai.com/v1` cùng 2 API key tương ứng.

---

## Chạy dự án

> **Chú ý quan trọng về lệnh chạy**: Code dùng import tương đối từ thư mục `app/` (`from core.db import ...`, `from api import ...`), nên **bắt buộc chạy `uvicorn` từ bên trong thư mục `app/`** với `main:app`. Chạy `uvicorn app.main:app` từ thư mục gốc sẽ báo `ModuleNotFoundError`.

### Windows

```bat
:: Tạo và kích hoạt venv (chỉ làm lần đầu)
python -m venv venv
venv\Scripts\activate

:: Cài thư viện
python -m pip install -r requirements.txt

:: Chạy server (phải vào trong app/)
cd app
uvicorn main:app --reload

:: Hoặc dùng script start/stop ở thư mục gốc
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

## Lưu ý vận hành & Bảo trì

- **Thay đổi `CHUNK_SIZE` hoặc `EMBEDDING_MODEL`**: dữ liệu cũ trong `pgvector` không tự động cắt lại hay đổi chiều vector. Khi đổi `EMBEDDING_MODEL` sang model có số chiều khác, cần dùng `COLLECTION_NAME` (hoặc database) mới và nạp lại toàn bộ tài liệu.
- **Database mới tinh**: bảng `langchain_pg_embedding` được `PGVector` khởi tạo ở lần ghi đầu tiên; nếu gọi `/api/knowledge/chunks` trước khi nạp bất kỳ tài liệu nào sẽ báo lỗi 500 cho đến khi train tài liệu đầu tiên.
- **Thêm ngôn ngữ OCR trong Docker**: `Dockerfile` mặc định cài `tesseract-ocr` (`eng`) và `tesseract-ocr-vie`. Khi cần thêm ngôn ngữ khác cho `OCR_LANG`, chỉ cần truyền build arg: `docker build --build-arg TESSERACT_LANGS="tesseract-ocr-vie tesseract-ocr-jpn" -t common-rag-service .` mà không cần sửa `Dockerfile`.
- **Quản lý thư viện**: luôn thêm thư viện trực tiếp vào `requirements.in`, sau đó sinh lại file khoá `requirements.txt` trong Docker theo hướng dẫn ở đầu file `requirements.txt` rồi commit cả hai file.
