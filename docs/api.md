# Tài liệu API — Common RAG AI Service

Tài liệu đặc tả các endpoint HTTP/SSE của **Common RAG AI Service**.

---

## 1. Xác thực & Swagger UI

- Tất cả các endpoint thuộc nhóm `/api/*` đều bắt buộc truyền header:
  ```http
  X-API-Key: <SERVICE_API_KEY>
  ```
- Thiếu hoặc sai API key sẽ trả về HTTP **401 Unauthorized**.
- Khi đặt `ENVIRONMENT=develop` (hoặc `development` / `dev`), service bật sẵn tài liệu tương tác:
  - Swagger UI: `http://127.0.0.1:8000/docs` (có sẵn nút **Authorize** để nhập `X-API-Key` một lần cho mọi request)
  - ReDoc: `http://127.0.0.1:8000/redoc`
  - OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- Ở môi trường `production` (mặc định), các đường dẫn tài liệu trên bị tắt hoàn toàn.

---

## 2. Định dạng Response chung

Mọi endpoint trả về JSON (kể cả khi phát sinh lỗi 4xx/5xx) đều được chuẩn hoá theo vỏ bọc `BaseResponse`:

```json
{
  "status": "success | error",
  "message": "Thông báo mô tả kết quả",
  "data": {}
}
```

> **Ngoại lệ**: endpoint streaming `POST /api/chat/ask-stream` sử dụng định dạng **Server-Sent Events (`text/event-stream`)** với hợp đồng `StreamEvent` riêng để đảm bảo phát token theo thời gian thực.

---

## 3. Danh sách Endpoint

| Method | Endpoint | Xác thực | Mô tả |
| --- | --- | --- | --- |
| `GET` | `/` | Không | Kiểm tra trạng thái service (Health check). |
| `POST` | `/api/training/base-knowledge` | `X-API-Key` | Nạp tài liệu (`multipart/form-data`: `file`, `document_id`). Gửi lại cùng `document_id` sẽ ghi đè. |
| `GET` | `/api/knowledge/chunks` | `X-API-Key` | Liệt kê toàn bộ chunk của một tài liệu theo đúng thứ tự gốc. |
| `DELETE` | `/api/knowledge/documents` | `X-API-Key` | Xoá toàn bộ chunk thuộc một tài liệu. |
| `DELETE` | `/api/knowledge/chunks/{chunk_id}` | `X-API-Key` | Xoá một chunk lẻ theo UUID. |
| `POST` | `/api/chat/ask-stream` | `X-API-Key` | Hỏi đáp RAG trả về dạng streaming SSE (`text/event-stream`). |
| `POST` | `/api/chat/summarize` | `X-API-Key` | Tóm tắt / cập nhật bản tóm tắt hội thoại (Rolling Summary cho backend chạy nền). |

---

## 4. Chi tiết từng Endpoint

### 4.1. Health Check

- **Endpoint**: `GET /`
- **Xác thực**: Không yêu cầu

**Ví dụ `curl`:**
```bash
curl http://127.0.0.1:8000/
```

**Response (`200 OK`):**
```json
{
  "status": "success",
  "message": "RAG AI Service is running",
  "data": {
    "service": "RAG AI Service",
    "version": "1.0.0"
  }
}
```

---

### 4.2. Nạp tài liệu vào kho kiến thức

- **Endpoint**: `POST /api/training/base-knowledge`
- **Xác thực**: `X-API-Key`
- **Content-Type**: `multipart/form-data`

**Tham số Form:**

| Trường | Kiểu | Bắt buộc | Mô tả |
| --- | --- | --- | --- |
| `document_id` | `string` | Có | Mã định danh tài liệu. Gửi lại cùng `document_id` sẽ tự động xoá chunk cũ và ghi đè. |
| `file` | `file` | Có | File cần nạp (`.txt`, `.md`, `.pdf`, `.png`, `.jpg`, `.jpeg`). |

**Ví dụ `curl`:**
```bash
curl -X POST http://127.0.0.1:8000/api/training/base-knowledge \
  -H "X-API-Key: <SERVICE_API_KEY>" \
  -F "document_id=doc-001" \
  -F "file=@./sample.md"
```

**Response (`200 OK`):**
```json
{
  "status": "success",
  "message": "Training completed successfully",
  "data": {
    "document_id": "doc-001",
    "chunks": 12
  }
}
```

---

### 4.3. Lấy danh sách chunk của một tài liệu

- **Endpoint**: `GET /api/knowledge/chunks`
- **Xác thực**: `X-API-Key`

**Query Parameters:**

| Tham số | Kiểu | Bắt buộc | Mô tả |
| --- | --- | --- | --- |
| `document_id` | `string` | Có | Mã định danh tài liệu cần xem chunk. |

**Ví dụ `curl`:**
```bash
curl -H "X-API-Key: <SERVICE_API_KEY>" \
  "http://127.0.0.1:8000/api/knowledge/chunks?document_id=doc-001"
```

**Response (`200 OK`):**
```json
{
  "status": "success",
  "message": "Retrieved chunks successfully",
  "data": {
    "document_id": "doc-001",
    "total": 2,
    "chunks": [
      {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "content": "[sample.md > Giới thiệu]\nNội dung đoạn văn bản...",
        "metadata": {
          "document_id": "doc-001",
          "source": "sample.md",
          "file_type": "md",
          "chunk_index": 0,
          "h1": "Giới thiệu"
        }
      }
    ]
  }
}
```

---

### 4.4. Xoá toàn bộ kiến thức của một tài liệu

- **Endpoint**: `DELETE /api/knowledge/documents`
- **Xác thực**: `X-API-Key`

**Query Parameters:**

| Tham số | Kiểu | Bắt buộc | Mô tả |
| --- | --- | --- | --- |
| `document_id` | `string` | Có | Mã định danh tài liệu cần xoá toàn bộ chunk. |

**Ví dụ `curl`:**
```bash
curl -X DELETE \
  -H "X-API-Key: <SERVICE_API_KEY>" \
  "http://127.0.0.1:8000/api/knowledge/documents?document_id=doc-001"
```

**Response (`200 OK`):**
```json
{
  "status": "success",
  "message": "Document deleted successfully",
  "data": {
    "document_id": "doc-001",
    "deleted_chunks": 12
  }
}
```

---

### 4.5. Xoá một chunk lẻ

- **Endpoint**: `DELETE /api/knowledge/chunks/{chunk_id}`
- **Xác thực**: `X-API-Key`

**Path Parameters:**

| Tham số | Kiểu | Bắt buộc | Mô tả |
| --- | --- | --- | --- |
| `chunk_id` | `string (UUID)` | Có | UUID của chunk lấy từ `GET /api/knowledge/chunks`. |

**Ví dụ `curl`:**
```bash
curl -X DELETE \
  -H "X-API-Key: <SERVICE_API_KEY>" \
  "http://127.0.0.1:8000/api/knowledge/chunks/550e8400-e29b-41d4-a716-446655440000"
```

**Response (`200 OK`):**
```json
{
  "status": "success",
  "message": "Chunk deleted successfully",
  "data": {
    "chunk_id": "550e8400-e29b-41d4-a716-446655440000"
  }
}
```

---

### 4.6. Hỏi đáp RAG Streaming (SSE)

- **Endpoint**: `POST /api/chat/ask-stream`
- **Xác thực**: `X-API-Key`
- **Content-Type**: `application/json`
- **Response Content-Type**: `text/event-stream` (kèm header `Cache-Control: no-cache`, `X-Accel-Buffering: no`)

**Request Body:**

| Trường | Kiểu | Bắt buộc | Mô tả |
| --- | --- | --- | --- |
| `question` | `string` | Có | Câu hỏi hiện tại của người dùng. |
| `history` | `list[ChatMessage]` | Không | Các lượt hội thoại gần nhất theo thứ tự **cũ → mới** (mặc định `[]`). Tự động cắt theo `MAX_HISTORY_MESSAGES` & `MAX_HISTORY_CHARS`. |
| `summary` | `string` | Không | Bản tóm tắt các lượt hội thoại cũ hơn (mặc định `""`), do backend lưu từ `/api/chat/summarize` và gửi sang. |

**Ví dụ `curl`:**
```bash
curl -N -X POST http://127.0.0.1:8000/api/chat/ask-stream \
  -H "X-API-Key: <SERVICE_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Sản phẩm A có tính năng gì?",
    "summary": "Khách hàng là doanh nghiệp đang tìm hiểu các gói sản phẩm.",
    "history": [
      {"role": "user", "content": "Hệ thống có những sản phẩm nào?"},
      {"role": "assistant", "content": "Hệ thống gồm Sản phẩm A và Sản phẩm B."}
    ]
  }'
```

**Định dạng sự kiện SSE trả về (`StreamEvent`):**

Mỗi dòng là một JSON object có trường `type`:

| `type` | Các trường đi kèm | Ý nghĩa |
| --- | --- | --- |
| `"token"` | `content: string` | Một mẩu chữ tiếp theo của câu trả lời. |
| `"done"` | *(không)* | Đã sinh xong toàn bộ câu trả lời. |
| `"error"` | `message: string` | Có lỗi xảy ra giữa chừng trong lúc stream. |

**Ví dụ luồng SSE thành công:**
```text
data: {"type":"token","content":"Sản phẩm A "}

data: {"type":"token","content":"hỗ trợ..."}

data: {"type":"done"}
```

**Ví dụ khi lỗi giữa chừng:**
```text
data: {"type":"error","message":"Something went wrong while generating answer"}
```

> **Lưu ý phía client**: luôn kiểm tra trường `type` để phân biệt kết thúc thành công (`done`) và lỗi (`error`), không chỉ dựa vào việc đóng kết nối HTTP.

---

### 4.7. Tóm tắt lịch sử hội thoại (Rolling Summary)

- **Endpoint**: `POST /api/chat/summarize`
- **Xác thực**: `X-API-Key`
- **Content-Type**: `application/json`

Dùng cho mô hình **Hybrid Context Window**: backend chính gọi endpoint này **bất đồng bộ (background job)** sau mỗi N lượt chat để gộp các tin nhắn cũ vào `existing_summary`, lưu bản tóm tắt mới vào DB rồi truyền vào trường `summary` của `/api/chat/ask-stream`.

**Request Body:**

| Trường | Kiểu | Bắt buộc | Mô tả |
| --- | --- | --- | --- |
| `existing_summary` | `string` | Không | Bản tóm tắt cũ trước đó (mặc định `""`). |
| `messages` | `list[ChatMessage]` | Có (`>= 1`) | Các tin nhắn mới cần gộp vào bản tóm tắt (thứ tự cũ → mới). |

**Ví dụ `curl`:**
```bash
curl -X POST http://127.0.0.1:8000/api/chat/summarize \
  -H "X-API-Key: <SERVICE_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "existing_summary": "",
    "messages": [
      {"role": "user", "content": "Tôi là khách doanh nghiệp gói Enterprise ở TP.HCM."},
      {"role": "assistant", "content": "Chào bạn, tôi có thể hỗ trợ gì cho gói Enterprise?"}
    ]
  }'
```

**Response (`200 OK`):**
```json
{
  "status": "success",
  "message": "Conversation summarized successfully",
  "data": {
    "summary": "Người dùng là khách hàng doanh nghiệp đang sử dụng gói Enterprise tại TP.HCM."
  }
}
```
