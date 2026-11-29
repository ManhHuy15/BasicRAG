# API Reference — Common RAG AI Service

Specification for all HTTP and SSE endpoints exposed by **Common RAG AI Service**.

---

## 1. Authentication & Swagger UI

- Every endpoint under `/api/*` requires the following header:
  ```http
  X-API-Key: <SERVICE_API_KEY>
  ```
- Missing or invalid keys return HTTP **401 Unauthorized**.
- When `ENVIRONMENT=develop` (or `development` / `dev`), interactive API documentation is enabled:
  - Swagger UI: `http://127.0.0.1:8000/docs` (includes an **Authorize** button to enter `X-API-Key` once for all requests)
  - ReDoc: `http://127.0.0.1:8000/redoc`
  - OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- In `production` (default), all documentation endpoints are disabled.

---

## 2. Standard Response Envelope

All JSON endpoints (including 4xx/5xx error responses) follow the `BaseResponse` envelope:

```json
{
  "status": "success | error",
  "message": "Human-readable status message",
  "data": {}
}
```

> **Exception**: `POST /api/chat/ask-stream` returns a **Server-Sent Events (`text/event-stream`)** stream using the `StreamEvent` contract so tokens can be delivered in real time.

---

## 3. Endpoint Summary

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/` | None | Service health check. |
| `POST` | `/api/training/base-knowledge` | `X-API-Key` | Ingest a document (`multipart/form-data`: `file`, `document_id`). Re-uploading the same `document_id` overwrites previous chunks. |
| `GET` | `/api/knowledge/chunks` | `X-API-Key` | List all stored chunks for a document in original order. |
| `DELETE` | `/api/knowledge/documents` | `X-API-Key` | Delete all chunks belonging to a document. |
| `DELETE` | `/api/knowledge/chunks/{chunk_id}` | `X-API-Key` | Delete a single chunk by UUID. |
| `POST` | `/api/chat/ask-stream` | `X-API-Key` | Streaming RAG Q&A over SSE (`text/event-stream`). |
| `POST` | `/api/chat/summarize` | `X-API-Key` | Generate or update a rolling conversation summary (for async backend jobs). |

---

## 4. Endpoint Details

### 4.1. Health Check

- **Endpoint**: `GET /`
- **Auth**: None

**Example `curl`:**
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

### 4.2. Ingest Document into Knowledge Base

- **Endpoint**: `POST /api/training/base-knowledge`
- **Auth**: `X-API-Key`
- **Content-Type**: `multipart/form-data`

**Form Fields:**

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `document_id` | `string` | Yes | Unique document identifier. Re-uploading with the same `document_id` deletes old chunks before indexing new ones. |
| `file` | `file` | Yes | Document file (`.txt`, `.md`, `.pdf`, `.png`, `.jpg`, `.jpeg`). |

**Example `curl`:**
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

### 4.3. List Chunks for a Document

- **Endpoint**: `GET /api/knowledge/chunks`
- **Auth**: `X-API-Key`

**Query Parameters:**

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `document_id` | `string` | Yes | Identifier of the document to inspect. |

**Example `curl`:**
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
        "content": "[sample.md > Overview]\nDocument content...",
        "metadata": {
          "document_id": "doc-001",
          "source": "sample.md",
          "file_type": "md",
          "chunk_index": 0,
          "h1": "Overview"
        }
      }
    ]
  }
}
```

---

### 4.4. Delete All Knowledge for a Document

- **Endpoint**: `DELETE /api/knowledge/documents`
- **Auth**: `X-API-Key`

**Query Parameters:**

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `document_id` | `string` | Yes | Identifier of the document to delete. |

**Example `curl`:**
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

### 4.5. Delete a Single Chunk

- **Endpoint**: `DELETE /api/knowledge/chunks/{chunk_id}`
- **Auth**: `X-API-Key`

**Path Parameters:**

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `chunk_id` | `string (UUID)` | Yes | Chunk UUID obtained from `GET /api/knowledge/chunks`. |

**Example `curl`:**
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

### 4.6. Streaming RAG Q&A (SSE)

- **Endpoint**: `POST /api/chat/ask-stream`
- **Auth**: `X-API-Key`
- **Content-Type**: `application/json`
- **Response Content-Type**: `text/event-stream` (includes `Cache-Control: no-cache` and `X-Accel-Buffering: no`)

**Request Body:**

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `question` | `string` | Yes | Current user question. |
| `history` | `list[ChatMessage]` | No | Recent conversation turns ordered **oldest → newest** (default `[]`). Automatically trimmed by `MAX_HISTORY_MESSAGES` and `MAX_HISTORY_CHARS`. Each item has `role` (`"user"` \| `"assistant"`) and `content` (`string`). |
| `summary` | `string` | No | Rolling summary of earlier turns (default `""`), stored by the calling backend via `/api/chat/summarize`. |

**Example `curl`:**
```bash
curl -N -X POST http://127.0.0.1:8000/api/chat/ask-stream \
  -H "X-API-Key: <SERVICE_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What features does Product A include?",
    "summary": "The user is an enterprise customer evaluating available plans.",
    "history": [
      {"role": "user", "content": "What products do you offer?"},
      {"role": "assistant", "content": "We offer Product A and Product B."}
    ]
  }'
```

**SSE Event Contract (`StreamEvent`):**

Each event is a JSON object containing a `type` field:

| `type` | Additional Fields | Meaning |
| --- | --- | --- |
| `"token"` | `content: string` | Next generated text chunk. |
| `"done"` | *(none)* | Generation completed successfully. |
| `"error"` | `message: string` | An error occurred mid-stream. |

**Example successful stream:**
```text
data: {"type":"token","content":"Product A "}

data: {"type":"token","content":"includes..."}

data: {"type":"done"}
```

**Example mid-stream error:**
```text
data: {"type":"error","message":"Something went wrong while generating answer"}
```

> **Client note**: always inspect `type` to distinguish a clean completion (`done`) from a mid-stream failure (`error`); do not assume connection closure means success.

---

### 4.7. Summarize Conversation History (Rolling Summary)

- **Endpoint**: `POST /api/chat/summarize`
- **Auth**: `X-API-Key`
- **Content-Type**: `application/json`

Supports the **Hybrid Context Window** pattern: the calling backend invokes this endpoint **asynchronously (background job)** every N turns to fold older messages into `existing_summary`, persists the updated summary, and passes it as `summary` to `/api/chat/ask-stream`.

**Request Body:**

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `existing_summary` | `string` | No | Prior conversation summary (default `""`). |
| `messages` | `list[ChatMessage]` | Yes (`>= 1`) | New messages to merge into the summary (oldest → newest). |

**Example `curl`:**
```bash
curl -X POST http://127.0.0.1:8000/api/chat/summarize \
  -H "X-API-Key: <SERVICE_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "existing_summary": "",
    "messages": [
      {"role": "user", "content": "I am an Enterprise plan customer based in Singapore."},
      {"role": "assistant", "content": "Welcome! How can I assist with your Enterprise plan?"}
    ]
  }'
```

**Response (`200 OK`):**
```json
{
  "status": "success",
  "message": "Conversation summarized successfully",
  "data": {
    "summary": "The user is an Enterprise plan customer based in Singapore."
  }
}
```
