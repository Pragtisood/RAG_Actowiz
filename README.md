# AI Knowledge Platform

A **Retrieval-Augmented Generation (RAG)–ready** document platform built with **FastAPI**, **PostgreSQL**, and **pgvector**. Upload PDFs, markdown, text, and code files; the system extracts content, chunks it, generates embeddings, and stores them for **semantic search** with metadata filtering.

---

## Table of Contents

### Deliverables
1. [System Architecture Diagram](#1-system-architecture-diagram)
2. [API Design / Specification](#2-api-design--specification)
3. [Database Schema Design](#3-database-schema-design)
4. [Scaling Strategy](#4-scaling-strategy)
5. [Assumptions & Tradeoffs](#5-assumptions--tradeoffs)

### Detailed Documentation
- [System Architecture (Component View)](#system-architecture-component-view)
- [Core Components](#core-components)
- [Data Flow](#data-flow)
- [Semantic Search Service (Implementation)](#semantic-search-service-implementation)
- [Database Schema (Reference)](#database-schema-reference)
- [API Reference (Quick Guide)](#api-reference-quick-guide)
- [Delete Strategies](#delete-strategies)
- [Performance & Scaling (Operations)](#performance--scaling-operations)

### Reference
- [Overview](#overview)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Setup & Installation](#setup--installation)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)

---

## Overview

| Capability | Endpoint | Description |
|------------|----------|-------------|
| Document ingestion | `POST /documents` | Upload, extract, chunk, embed, store metadata (async) |
| Semantic search | `POST /query` | Natural-language query with vector similarity and metadata filters |
| Document deletion | `DELETE /documents/{id}` | Soft or hard delete with partial-failure handling |

Document lifecycle: `uploaded` → `processing` → `completed` (or `failed` / `deleted`).

---

# Deliverables

---

## 1. System Architecture Diagram

### 1.1 High-Level System Architecture

The platform follows a **layered, service-oriented** design: clients interact with REST APIs; business logic lives in services; persistence uses PostgreSQL (relational + vector) and the local filesystem for raw uploads.

```mermaid
flowchart TB
    subgraph Client["Client Layer"]
        SW[Swagger UI / ReDoc]
        APP[API Client / Frontend]
    end

    subgraph Gateway["API Gateway Layer — FastAPI"]
        R1["POST /documents"]
        R2["GET /documents/{id}"]
        R3["DELETE /documents/{id}"]
        R4["POST /query"]
        R5["GET /"]
    end

    subgraph Application["Application / Service Layer"]
        direction TB
        ING["Ingestion Pipeline<br/>document → extract → chunk → embed"]
        SRCH["Semantic Search Service<br/>embed query → filter → ANN search"]
        DEL["Delete Service<br/>soft / hard delete"]
    end

    subgraph Data["Data Layer"]
        PG[("PostgreSQL<br/>+ pgvector")]
        FS["Local Filesystem<br/>uploaded_files/"]
    end

    APP & SW --> R1 & R2 & R3 & R4 & R5
    R1 --> ING
    R2 --> ING
    R3 --> DEL
    R4 --> SRCH
    ING --> PG & FS
    SRCH --> PG
    DEL --> PG & FS
```

### 1.2 Layered Architecture

```mermaid
flowchart TB
    subgraph L1["Presentation Layer — app/api/"]
        A1[document_api.py]
        A2[query_api.py]
    end

    subgraph L2["Contract Layer — app/schemas/"]
        S1[document_schema.py]
        S2[query_schema.py]
    end

    subgraph L3["Business Layer — app/services/"]
        B1[document_service]
        B2[processing_service]
        B3[extract_service + ocr_service]
        B4[chunk_service]
        B5[embedding_service]
        B6[semantic_search_service]
        B7[delete_service]
    end

    subgraph L4["Persistence Layer"]
        M1[document_model]
        M2[chunk_model]
        D1[database.py]
        D2[migrations.py + search_indexes.py]
    end

    L1 --> L2 --> L3 --> L4
```

| Layer | Responsibility | Key modules |
|-------|----------------|-------------|
| Presentation | HTTP routing, status codes, async tasks | `document_api`, `query_api` |
| Contract | Request/response validation (Pydantic) | `document_schema`, `query_schema` |
| Business | Ingestion, search, delete logic | `processing_service`, `semantic_search_service`, `delete_service` |
| Persistence | ORM models, DB connection, indexes | `document_model`, `chunk_model`, `database.py` |

### 1.3 Document Ingestion Sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant API as Document API
    participant DS as document_service
    participant BG as Background Task
    participant PS as processing_service
    participant EX as extract_service
    participant CH as chunk_service
    participant EM as embedding_service
    participant DB as PostgreSQL

    C->>API: POST /documents (multipart file)
    API->>DS: save_document()
    DS->>DB: INSERT documents (status=uploaded)
    DS->>DS: Write file to uploaded_files/
    API-->>C: 202 Accepted + metadata
    API->>BG: process_document(document_id)
    BG->>PS: Start pipeline
    PS->>DB: UPDATE status=processing
    PS->>EX: extract_text(filepath)
    EX-->>PS: Raw text
    PS->>CH: chunk_text(text, file_type)
    CH-->>PS: List of chunks
    loop Each chunk
        PS->>EM: generate_embedding(chunk)
        EM-->>PS: 384-dim vector
        PS->>DB: INSERT chunks
    end
    PS->>DB: UPDATE status=completed, chunks_count
```

### 1.4 Semantic Search Sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant API as Query API
    participant SS as SemanticSearchService
    participant EM as embedding_service
    participant DB as PostgreSQL + HNSW

    C->>API: POST /query { query, top_k, filters }
    API->>SS: search(SearchRequest)
    SS->>EM: generate_query_embedding(query)
    EM-->>SS: Query vector
    opt Metadata filters present
        SS->>DB: SELECT document IDs matching filters
        DB-->>SS: Filtered doc IDs
    end
    SS->>DB: SET LOCAL hnsw.ef_search
    SS->>DB: Cosine ANN search + JOIN documents LIMIT top_k
    DB-->>SS: Ranked rows
    SS->>SS: Compute score, apply min_score, assign rank
    SS-->>API: Ranked results
    API-->>C: 200 OK + JSON
```

### 1.5 Component Interaction Map

```mermaid
flowchart LR
    subgraph Ingestion
        U[Upload] --> V[Validate type]
        V --> S[Store file]
        S --> E[Extract]
        E --> C[Chunk]
        C --> G[Embed]
        G --> P[Persist chunks]
    end

    subgraph Retrieval
        Q[Query] --> QE[Query embed]
        QE --> MF[Metadata filter]
        MF --> VS[Vector search]
        VS --> RK[Rank top-K]
    end

    subgraph Deletion
        D[Delete request] --> SD{permanent?}
        SD -->|No| SOFT[Mark is_deleted]
        SD -->|Yes| HARD[Delete DB + file]
    end
```

---

## 2. API Design / Specification

**Base URL:** `http://localhost:8000`  
**Content types:** `multipart/form-data` (upload), `application/json` (query)  
**Interactive docs:** `/docs` (Swagger), `/redoc` (ReDoc)

### 2.1 API Summary

| Method | Endpoint | Purpose | Success code |
|--------|----------|---------|--------------|
| `GET` | `/` | Health check | 200 |
| `POST` | `/documents` | Upload document (async processing) | 202 |
| `GET` | `/documents/{document_id}` | Get processing status & metadata | 200 |
| `DELETE` | `/documents/{document_id}` | Soft or hard delete | 200 |
| `POST` | `/query` | Semantic search with optional filters | 200 |

### 2.2 `GET /` — Health Check

**Response `200 OK`**

```json
{
  "message": "AI Knowledge Platform Running"
}
```

---

### 2.3 `POST /documents` — Upload Document

Accepts PDF, markdown, plain text, and code files. Returns immediately; processing runs in the background.

**Request**

| Part | Type | Required | Description |
|------|------|----------|-------------|
| `file` | `file` | Yes | Document file (see supported extensions) |

**Supported file types**

| Category | Extensions | `file_type` value |
|----------|------------|-------------------|
| PDF | `.pdf` | `pdf` |
| Markdown | `.md`, `.markdown` | `markdown` |
| Text | `.txt`, `.text` | `text` |
| Code | `.py`, `.js`, `.ts`, `.java`, `.go`, `.rs`, `.cpp`, `.c`, `.cs`, `.rb`, `.php`, `.sql`, `.json`, `.yaml`, `.yml`, `.xml`, `.html`, `.css`, `.sh` | `code` |

**Response `202 Accepted`** — `DocumentResponse`

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "report.pdf",
  "file_type": "pdf",
  "file_size": 102400,
  "status": "uploaded",
  "chunks_count": 0,
  "created_at": "2026-05-24T12:00:00",
  "message": "Document accepted. Processing runs asynchronously in the background."
}
```

**Errors**

| Code | Condition |
|------|-----------|
| 400 | Missing filename or unsupported extension |

---

### 2.4 `GET /documents/{document_id}` — Document Status

**Path parameters**

| Name | Type | Description |
|------|------|-------------|
| `document_id` | `string` (UUID) | Document identifier from upload response |

**Response `200 OK`** — `DocumentStatusResponse`

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "report.pdf",
  "file_type": "pdf",
  "file_size": 102400,
  "status": "completed",
  "chunks_count": 12,
  "error_message": null,
  "created_at": "2026-05-24T12:00:00",
  "updated_at": "2026-05-24T12:01:30"
}
```

**Status values:** `uploaded` | `processing` | `completed` | `failed` | `deleted`

**Errors**

| Code | Condition |
|------|-----------|
| 404 | Document not found or soft-deleted |

---

### 2.5 `POST /query` — Semantic Search

**Request body** — `QueryRequest`

| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| `query` | `string` | Yes | — | min length 1 | Natural-language search query |
| `top_k` | `integer` | No | `5` | 1–50 | Number of chunks to retrieve |
| `min_score` | `float` | No | `0.0` | 0.0–1.0 | Minimum relevance score (`1 - cosine_distance`) |
| `filters` | `object` | No | `null` | — | Metadata filters (see below) |
| `filters.document_id` | `string` | No | — | UUID | Restrict to one document |
| `filters.filename` | `string` | No | — | — | Case-insensitive partial match |
| `filters.file_type` | `string` | No | — | `pdf` \| `markdown` \| `text` \| `code` | Filter by document type |

**Example request**

```json
{
  "query": "What are the refund policies?",
  "top_k": 10,
  "min_score": 0.3,
  "filters": {
    "document_id": "550e8400-e29b-41d4-a716-446655440000",
    "filename": "policy",
    "file_type": "pdf"
  }
}
```

**Response `200 OK`** — `QueryResponse`

```json
{
  "query": "What are the refund policies?",
  "results_count": 2,
  "results": [
    {
      "rank": 1,
      "chunk_id": 42,
      "chunk_index": 3,
      "chunk_text": "Refunds are available within 30 days of purchase...",
      "document_id": "550e8400-e29b-41d4-a716-446655440000",
      "filename": "policy.pdf",
      "file_type": "pdf",
      "score": 0.82,
      "distance": 0.18
    }
  ]
}
```

**Result fields**

| Field | Description |
|-------|-------------|
| `rank` | 1-based relevance rank |
| `score` | `1 - cosine_distance` (higher = more relevant) |
| `distance` | Cosine distance from pgvector (`<=>` operator) |
| `chunk_index` | Ordinal position of chunk within source document |

**Search scope:** Only chunks from documents where `status = completed` and `is_deleted = false`.

---

### 2.6 `DELETE /documents/{document_id}` — Delete Document

**Path parameters**

| Name | Type | Description |
|------|------|-------------|
| `document_id` | `string` (UUID) | Document to delete |

**Query parameters**

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `permanent` | `boolean` | `false` | `false` = soft delete; `true` = hard delete |

**Response `200 OK`** — `DeleteDocumentResponse`

*Soft delete example:*

```json
{
  "found": true,
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "delete_type": "soft",
  "message": "Document soft-deleted successfully",
  "explanation": "Soft delete marks the document as deleted (is_deleted=true) and hides it from upload listings and semantic search. Chunks and the file on disk are retained so the document can be restored or audited later.",
  "deleted_at": "2026-05-24T14:00:00",
  "details": {
    "metadata_marked_deleted": true,
    "chunks_removed": false,
    "file_removed": false
  },
  "partial_failures": []
}
```

*Hard delete with partial failure example:*

```json
{
  "found": true,
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "delete_type": "hard",
  "message": "Document removed from database; some cleanup steps failed (see partial_failures)",
  "explanation": "Hard delete permanently removes chunk embeddings, document metadata, and the uploaded file from disk. This cannot be undone.",
  "details": {
    "metadata_deleted": true,
    "chunks_deleted": 12,
    "file_removed": false
  },
  "partial_failures": [
    {
      "step": "file_removal",
      "error": "[Errno 2] No such file or directory: 'uploaded_files/...'"
    }
  ]
}
```

**Errors**

| Code | Condition |
|------|-----------|
| 404 | Document not found |

---

## 3. Database Schema Design

### 3.1 Entity-Relationship Diagram

```mermaid
erDiagram
    DOCUMENTS ||--o{ CHUNKS : "has many"

    DOCUMENTS {
        varchar id PK "UUID string"
        varchar filename "NOT NULL"
        varchar filepath "NOT NULL, local path"
        varchar file_type "pdf | markdown | text | code"
        integer file_size "bytes"
        varchar status "uploaded | processing | completed | failed | deleted"
        integer chunks_count "default 0"
        text error_message "nullable, set on failure"
        boolean is_deleted "default false"
        timestamp deleted_at "nullable"
        timestamp created_at
        timestamp updated_at
    }

    CHUNKS {
        serial id PK
        varchar document_id FK "ON DELETE CASCADE"
        integer chunk_index "order within document"
        text chunk_text
        vector embedding "384 dimensions, pgvector"
    }
```

### 3.2 Table Definitions

#### `documents`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | `VARCHAR` | PK | UUID string |
| `filename` | `VARCHAR` | NOT NULL | Original upload name |
| `filepath` | `VARCHAR` | NOT NULL | Path under `uploaded_files/` |
| `file_type` | `VARCHAR` | NOT NULL | Normalized type: pdf, markdown, text, code |
| `file_size` | `INTEGER` | DEFAULT 0 | File size in bytes |
| `status` | `VARCHAR` | DEFAULT `uploaded` | Processing lifecycle state |
| `chunks_count` | `INTEGER` | DEFAULT 0 | Number of indexed chunks |
| `error_message` | `TEXT` | NULLABLE | Failure reason when `status=failed` |
| `is_deleted` | `BOOLEAN` | NOT NULL, DEFAULT FALSE | Soft-delete flag |
| `deleted_at` | `TIMESTAMP` | NULLABLE | Soft-delete timestamp |
| `created_at` | `TIMESTAMP` | DEFAULT now | Record creation time |
| `updated_at` | `TIMESTAMP` | DEFAULT now | Last update time |

#### `chunks`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | `SERIAL` | PK | Auto-increment chunk ID |
| `document_id` | `VARCHAR` | FK → `documents.id` ON DELETE CASCADE | Parent document |
| `chunk_index` | `INTEGER` | NOT NULL | Zero-based order in document |
| `chunk_text` | `TEXT` | | Chunk plain text |
| `embedding` | `VECTOR(384)` | | pgvector embedding (cosine index) |

### 3.3 Indexes

| Index name | Table | Type | Columns / Definition | Purpose |
|------------|-------|------|----------------------|---------|
| `ix_chunks_embedding_hnsw` | `chunks` | HNSW | `embedding vector_cosine_ops` | Approximate nearest-neighbor search |
| `ix_chunks_embedding_ivfflat` | `chunks` | IVFFlat | `embedding vector_cosine_ops` | Fallback if HNSW unavailable |
| `ix_chunks_document_id` | `chunks` | B-tree | `document_id` | Filtered search by document |
| `ix_documents_active_completed` | `documents` | Partial B-tree | `(status, is_deleted) WHERE NOT is_deleted AND status='completed'` | Fast active-document lookup |

### 3.4 Referential Integrity

- `chunks.document_id` → `documents.id` with **ON DELETE CASCADE** (hard delete removes chunks automatically).
- Soft delete does **not** remove chunk rows; search excludes via `is_deleted = false` join filter.

### 3.5 DDL Reference (PostgreSQL + pgvector)

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE documents (
    id              VARCHAR PRIMARY KEY,
    filename        VARCHAR NOT NULL,
    filepath        VARCHAR NOT NULL,
    file_type       VARCHAR NOT NULL,
    file_size       INTEGER DEFAULT 0,
    status          VARCHAR DEFAULT 'uploaded',
    chunks_count    INTEGER DEFAULT 0,
    error_message   TEXT,
    is_deleted      BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at      TIMESTAMP,
    created_at      TIMESTAMP DEFAULT NOW(),
    updated_at      TIMESTAMP DEFAULT NOW()
);

CREATE TABLE chunks (
    id              SERIAL PRIMARY KEY,
    document_id     VARCHAR NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index     INTEGER NOT NULL DEFAULT 0,
    chunk_text      TEXT,
    embedding       VECTOR(384)
);

CREATE INDEX ix_chunks_document_id ON chunks (document_id);
CREATE INDEX ix_documents_active_completed
    ON documents (status, is_deleted)
    WHERE is_deleted = FALSE AND status = 'completed';

CREATE INDEX ix_chunks_embedding_hnsw
    ON chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
```

---

## 4. Scaling Strategy

### 4.1 Current Design (Single-Node)

The implementation targets **moderate scale** (thousands of documents, up to ~1M chunks) on a single application server and PostgreSQL instance.

| Concern | Strategy | Implementation |
|---------|----------|----------------|
| **Upload latency** | Async processing | FastAPI `BackgroundTasks`; API returns `202` before embedding completes |
| **Vector search at scale** | Approximate NN index | pgvector **HNSW** index on `chunks.embedding` (cosine ops) |
| **Filtered search** | Pre-filter documents | Resolve matching `document_id`s before vector scan when metadata filters are set |
| **Active document lookup** | Partial index | `ix_documents_active_completed` limits scan to searchable rows |
| **Query recall vs speed** | Per-query tuning | `SET LOCAL hnsw.ef_search = 40` before each search |
| **Embedding consistency** | Normalized vectors | L2-normalize embeddings so cosine distance is stable |
| **Ingestion throughput** | Batched DB commits | Single commit after all chunks for a document |

### 4.2 Horizontal Scaling Path

```mermaid
flowchart TB
    subgraph Today["Current (single node)"]
        API1[FastAPI]
        PG1[(PostgreSQL + pgvector)]
        FS1[Local disk]
        API1 --> PG1 & FS1
    end

    subgraph Future["Scaled (recommended path)"]
        LB[Load Balancer]
        API2[FastAPI replicas]
        PG2[(PostgreSQL primary)]
        REP[(Read replicas)]
        Q[Task queue<br/>Celery / Redis]
        WRK[Worker pods<br/>ingestion + embed]
        OBJ[Object storage<br/>S3 / MinIO]

        LB --> API2
        API2 --> PG2 & Q
        Q --> WRK
        WRK --> PG2 & OBJ
        PG2 --> REP
        API2 --> REP
    end

    Today -.-> Future
```

| Layer | Scale-out approach |
|-------|-------------------|
| **API** | Multiple Uvicorn/Gunicorn workers behind a load balancer; stateless except model load |
| **Ingestion** | Move `process_document` to a **task queue** (Celery + Redis/RabbitMQ); scale worker count independently |
| **Embeddings** | GPU workers for `sentence-transformers`; optional dedicated embedding microservice |
| **Database** | PostgreSQL read replicas for search; connection pooling (PgBouncer); partition `chunks` by `document_id` hash at very large scale |
| **Files** | Replace local `uploaded_files/` with **S3-compatible object storage** |
| **Vector search** | At multi-million scale, evaluate **dedicated vector DB** (Qdrant, Pinecone) or pgvector partitioning |

### 4.3 Operational Recommendations

- Run `VACUUM ANALYZE` on `chunks` after bulk uploads.
- Increase `HNSW_EF_SEARCH` in `app/config/search_config.py` if recall drops at scale.
- Monitor p95 latency for `/query` and background queue depth for ingestion.
- Cap `top_k` at 50 (already enforced) to bound result payload size.

---

## 5. Assumptions & Tradeoffs

### 5.1 Assumptions

| # | Assumption |
|---|------------|
| A1 | **PostgreSQL 14+** with **pgvector** extension is available and managed by the deployer. |
| A2 | Documents are **primarily English**; `all-MiniLM-L6-v2` is optimized for English semantic similarity. |
| A3 | Upload volume fits **local disk** under `uploaded_files/` (no distributed storage in v1). |
| A4 | A **single FastAPI process** (or few workers) is sufficient; no Redis/Celery required for the assignment scope. |
| A5 | Users poll `GET /documents/{id}` to confirm processing completion (no webhook/callback). |
| A6 | **Cosine similarity** on normalized embeddings is the right relevance metric for this use case. |
| A7 | PDFs are mostly text-based; **OCR** (EasyOCR) is an expensive fallback for scanned PDFs only. |
| A8 | **No authentication/authorization** in v1 — APIs are open on the local network. |
| A9 | Chunk size (~500 chars) and overlap (100) are acceptable for all supported file types. |
| A10 | Schema evolves via **additive migrations** (`ensure_schema`) rather than Alembic revision history. |

### 5.2 Tradeoffs

| Decision | Chosen approach | Alternative considered | Rationale |
|----------|-----------------|------------------------|-----------|
| **Vector store** | pgvector in PostgreSQL | Pinecone, Qdrant, Weaviate | Simpler ops, single DB for metadata + vectors, sufficient for assignment scale |
| **ANN index** | HNSW (IVFFlat fallback) | Exact (flat) scan | HNSW gives sub-linear search; tiny accuracy loss vs exact |
| **Embedding model** | `all-MiniLM-L6-v2` (384d, local) | OpenAI `text-embedding-3-small` | No API cost/latency; runs offline; good baseline quality |
| **Async ingestion** | FastAPI `BackgroundTasks` | Celery + Redis | Lower complexity; adequate for single-server; not durable across restarts |
| **File storage** | Local filesystem | S3 / MinIO | Simplicity; not cloud-native |
| **Delete default** | Soft delete | Hard delete only | Safer default; supports audit; hard delete opt-in |
| **Search filters** | SQL pre-filter + JOIN | Post-filter in application | Pushes work to DB; smaller vector candidate set |
| **Chunking** | Fixed 500-char recursive split | Semantic / sentence-aware split | Simpler, predictable; may split mid-concept |
| **OCR** | EasyOCR on low-text PDFs | Tesseract, cloud OCR | Already in stack; slow but avoids extra services |
| **Auth** | None | JWT / API keys | Out of scope for core RAG pipeline demo |
| **LLM answer generation** | Retrieval only (no `/chat`) | Full RAG with GPT | Scope is indexing + search; generation is a future layer |

### 5.3 Known Limitations

- Background tasks are **not durable** — server restart loses in-flight processing jobs.
- **No deduplication** — uploading the same file twice creates two documents.
- **No multi-tenancy** — all documents share one logical namespace.
- Soft-deleted documents still consume **storage** (chunks + files retained).
- Very large single files may cause **long processing times** and memory pressure during OCR/embedding.

---

# Detailed System Documentation

The sections below complement the [Deliverables](#deliverables) above with implementation detail, data flows, and operational guidance.

---

## System Architecture (Component View)

### High-Level Architecture (Services)

```mermaid
flowchart TB
    subgraph Client
        UI[API Client / Swagger UI]
    end

    subgraph API["FastAPI Application"]
        DOC[Document API<br/>/documents]
        QRY[Query API<br/>/query]
        MAIN[main.py<br/>Startup & Routers]
    end

    subgraph Services["Service Layer"]
        DS[document_service]
        PS[processing_service]
        ES[extract_service]
        CS[chunk_service]
        EMB[embedding_service]
        SS[semantic_search_service]
        DEL[delete_service]
    end

    subgraph Storage
        PG[(PostgreSQL + pgvector)]
        FS[uploaded_files/]
    end

    UI --> DOC & QRY
    MAIN --> DOC & QRY
    DOC --> DS & PS & DEL
    QRY --> SS
    PS --> ES & CS & EMB
    SS --> EMB
    DS & PS & SS & DEL --> PG
    DS --> FS
    PS --> FS
```

### Layered Architecture (Horizontal)

```mermaid
flowchart LR
    subgraph Presentation
        A1[document_api.py]
        A2[query_api.py]
    end

    subgraph Validation
        S1[document_schema.py]
        S2[query_schema.py]
    end

    subgraph Business
        B1[Ingestion Pipeline]
        B2[Semantic Search]
        B3[Delete Service]
    end

    subgraph Data
        M1[document_model]
        M2[chunk_model]
        D1[database.py]
        D2[migrations.py]
        D3[search_indexes.py]
    end

    A1 --> S1 --> B1
    A2 --> S2 --> B2
    A1 --> B3
    B1 & B2 & B3 --> M1 & M2
    M1 & M2 --> D1
```

| Layer | Responsibility | Location |
|-------|----------------|----------|
| **API** | HTTP routes, request/response, status codes | `app/api/` |
| **Schemas** | Pydantic validation and OpenAPI models | `app/schemas/` |
| **Services** | Business logic (extract, chunk, embed, search, delete) | `app/services/` |
| **Models** | SQLAlchemy ORM entities | `app/models/` |
| **Database** | Connection, migrations, vector indexes | `app/db/` |
| **Config** | Search and embedding constants | `app/config/` |

---

## Core Components

### 1. Document Ingestion Pipeline

Triggered asynchronously after `POST /documents`.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Document API
    participant DS as document_service
    participant BG as Background Task
    participant PS as processing_service
    participant DB as PostgreSQL

    C->>API: POST /documents (file)
    API->>DS: save_document()
    DS->>DB: Insert document (status=uploaded)
    API-->>C: 202 + document metadata
    API->>BG: process_document(id)
    BG->>PS: Extract → Chunk → Embed
    PS->>DB: Insert chunks + embeddings
    PS->>DB: Update status=completed
```

| Step | Service | Action |
|------|---------|--------|
| 1 | `document_service` | Validate extension, save file to `uploaded_files/`, create DB record |
| 2 | `extract_service` | PDF via PyMuPDF; OCR if text &lt; 50 chars; plain text for md/txt/code |
| 3 | `chunk_service` | Split into ~500-char chunks (code-aware separators for code files) |
| 4 | `embedding_service` | `generate_embedding()` per chunk (384-dim, L2-normalized) |
| 5 | `processing_service` | Persist chunks, set `chunks_count`, `status=completed` |

### 2. Semantic Search Service (Part 2)

Central retrieval engine in `semantic_search_service.py`.

```mermaid
flowchart LR
    Q[Query string] --> E[generate_query_embedding]
    E --> F{Metadata filters?}
    F -->|Yes| P[Pre-filter document IDs]
    F -->|No| V
    P --> V[Cosine distance search<br/>pgvector + HNSW]
    V --> K[Top-K LIMIT]
    K --> R[Rank + score + metadata]
```

**Class:** `SemanticSearchService`  
**Entry point:** `semantic_search(query, db, top_k, filters...)`

| Requirement | Implementation |
|-------------|----------------|
| Query embeddings | `generate_query_embedding()` in `embedding_service.py` |
| Vector similarity | `Chunk.embedding.cosine_distance()` (cosine operator `<=>`) |
| Top-K retrieval | SQL `ORDER BY distance LIMIT top_k` |
| Metadata filtering | `MetadataFilters`: `document_id`, `filename`, `file_type` |
| Large-scale efficiency | HNSW index, document pre-filtering, partial indexes |

### 3. Delete Service

| Mode | Query param | Database | File on disk | Searchable |
|------|-------------|----------|--------------|------------|
| **Soft delete** | `permanent=false` (default) | Sets `is_deleted=true` | Kept | No |
| **Hard delete** | `permanent=true` | Deletes rows + chunks | Removed | No |

Partial failures (e.g. file already deleted) are returned in `partial_failures` without rolling back successful DB deletes.

---

## Data Flow

### Upload Flow

```
Client → POST /documents
       → save_document() → disk + documents row
       → Background: process_document()
            → extract_text()
            → chunk_text()
            → generate_embedding() × N
            → INSERT chunks
            → UPDATE documents.status = completed
```

### Query Flow

```
Client → POST /query { query, top_k, filters, min_score }
       → SemanticSearchService.search()
            → generate_query_embedding(query)
            → Optional: resolve document IDs from filters
            → JOIN chunks + documents
            → ORDER BY cosine distance
            → LIMIT top_k
       → Ranked JSON results
```

### Delete Flow

```
Client → DELETE /documents/{id}?permanent=false|true
       → delete_document()
            → Soft: mark is_deleted, status=deleted
            → Hard: DELETE chunks, DELETE document, os.remove(file)
       → Response with explanation + partial_failures
```

---

## Semantic Search Service (Implementation)

### Pipeline (detailed)

1. **Embed query** — Same model as indexing (`all-MiniLM-L6-v2`), normalized to unit length.
2. **Apply filters** — Only `completed`, non-deleted documents. Optional pre-filter by `document_id`, `filename` (ILIKE), `file_type`.
3. **Vector search** — pgvector cosine distance; uses HNSW index when available.
4. **Tune recall** — `SET LOCAL hnsw.ef_search = 40` per query.
5. **Rank results** — `score = 1 - distance`; filter by `min_score`; assign `rank` 1..K.

### Scoring

| Field | Meaning |
|-------|---------|
| `distance` | Cosine distance (0 = identical, 2 = opposite) |
| `score` | `1 - distance` (higher = more relevant) |
| `rank` | 1-based position after sorting |

### Example Request

```http
POST /query
Content-Type: application/json
```

```json
{
  "query": "What are the payment terms?",
  "top_k": 5,
  "min_score": 0.3,
  "filters": {
    "document_id": "550e8400-e29b-41d4-a716-446655440000",
    "filename": "contract",
    "file_type": "pdf"
  }
}
```

### Example Response

```json
{
  "query": "What are the payment terms?",
  "results_count": 2,
  "results": [
    {
      "rank": 1,
      "chunk_id": 42,
      "chunk_index": 3,
      "chunk_text": "Payment is due within 30 days...",
      "document_id": "550e8400-e29b-41d4-a716-446655440000",
      "filename": "contract.pdf",
      "file_type": "pdf",
      "score": 0.82,
      "distance": 0.18
    }
  ]
}
```

---

## Database Schema (Reference)

> See also [§3 Database Schema Design](#3-database-schema-design) in Deliverables for the full ER diagram, DDL, and index specification.

### Entity Relationship

```mermaid
erDiagram
    DOCUMENTS ||--o{ CHUNKS : contains
    DOCUMENTS {
        string id PK
        string filename
        string filepath
        string file_type
        int file_size
        string status
        int chunks_count
        text error_message
        boolean is_deleted
        datetime deleted_at
        datetime created_at
        datetime updated_at
    }
    CHUNKS {
        int id PK
        string document_id FK
        int chunk_index
        text chunk_text
        vector embedding
    }
```

### Indexes (created on startup)

| Index | Purpose |
|-------|---------|
| `ix_chunks_embedding_hnsw` | Fast approximate nearest-neighbor (cosine) |
| `ix_chunks_document_id` | Metadata-filtered searches |
| `ix_documents_active_completed` | Partial index for active, completed docs |

### Document Status Values

| Status | Description |
|--------|-------------|
| `uploaded` | File saved; processing not started |
| `processing` | Extraction / chunking / embedding in progress |
| `completed` | Chunks indexed and searchable |
| `failed` | Error stored in `error_message` |
| `deleted` | Soft-deleted |

---

## API Reference (Quick Guide)

> See also [§2 API Design / Specification](#2-api-design--specification) in Deliverables for the complete formal spec.

### Health Check

```http
GET /
```

```json
{ "message": "AI Knowledge Platform Running" }
```

### Upload Document

```http
POST /documents
Content-Type: multipart/form-data
```

| Field | Type | Description |
|-------|------|-------------|
| `file` | file | PDF, `.md`, `.txt`, or code file |

**Response:** `202 Accepted`

```json
{
  "id": "uuid",
  "filename": "report.pdf",
  "file_type": "pdf",
  "file_size": 102400,
  "status": "uploaded",
  "chunks_count": 0,
  "created_at": "2026-05-24T12:00:00",
  "message": "Document accepted. Processing runs asynchronously in the background."
}
```

**Supported extensions** (see `app/constants.py`): `.pdf`, `.md`, `.markdown`, `.txt`, `.py`, `.js`, `.ts`, `.java`, `.go`, `.rs`, and more.

### Get Document Status

```http
GET /documents/{document_id}
```

**Response:** `200 OK` — includes `status`, `chunks_count`, `error_message` if failed.

### Query (Semantic Search)

```http
POST /query
Content-Type: application/json
```

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `query` | string | yes | — | Natural-language search query |
| `top_k` | int | no | 5 | Results to return (1–50) |
| `min_score` | float | no | 0.0 | Minimum relevance (0–1) |
| `filters` | object | no | null | Metadata filters |
| `filters.document_id` | string | no | — | Exact document UUID |
| `filters.filename` | string | no | — | Partial filename match |
| `filters.file_type` | string | no | — | `pdf`, `markdown`, `text`, `code` |

### Delete Document

```http
DELETE /documents/{document_id}?permanent=false
```

| Parameter | Default | Description |
|-----------|---------|-------------|
| `permanent` | `false` | `false` = soft delete, `true` = hard delete |

**Soft delete response** includes `explanation` describing retained data.  
**Hard delete** may include `partial_failures` if file removal fails after DB cleanup.

---

## Delete Strategies

### Soft Delete (default)

- Sets `is_deleted = true`, `deleted_at = now()`, `status = deleted`
- **Keeps** chunk embeddings and uploaded file
- Document **hidden** from semantic search and status lookups
- Use for audit, compliance, or future restore

### Hard Delete

- Deletes all `chunks` rows for the document
- Deletes the `documents` row
- Removes file from `uploaded_files/`
- **Irreversible**
- If file deletion fails, DB changes remain; error reported in `partial_failures`

---

## Performance & Scaling (Operations)

> See also [§4 Scaling Strategy](#4-scaling-strategy) in Deliverables for the architecture roadmap.

| Technique | Where | Benefit |
|-----------|-------|---------|
| HNSW index | `search_indexes.py` | Sub-linear ANN search on large chunk tables |
| Document pre-filtering | `semantic_search_service.py` | Smaller candidate set before vector comparison |
| Partial index | `documents` | Faster filter on active/completed docs |
| Async processing | `BackgroundTasks` | Non-blocking uploads |
| Normalized embeddings | `embedding_service.py` | Stable cosine similarity |
| `ef_search` tuning | Per-query `SET LOCAL` | Balance recall and latency |

**Tips for large corpora (100k+ chunks):**

- Increase `HNSW_EF_SEARCH` in `search_config.py` for better recall
- Use metadata filters to narrow search scope
- Run `VACUUM ANALYZE` on `chunks` after bulk ingestion
- Consider dedicated embedding GPU for ingestion throughput

---

## Technology Stack

| Component | Technology |
|-----------|------------|
| Web framework | [FastAPI](https://fastapi.tiangolo.com/) |
| ASGI server | [Uvicorn](https://www.uvicorn.org/) |
| ORM | [SQLAlchemy](https://www.sqlalchemy.org/) |
| Database | PostgreSQL 14+ |
| Vector extension | [pgvector](https://github.com/pgvector/pgvector) |
| Embeddings | [sentence-transformers](https://www.sbert.net/) (`all-MiniLM-L6-v2`, 384 dims) |
| Text splitting | [LangChain Text Splitters](https://python.langchain.com/) |
| PDF extraction | [PyMuPDF](https://pymupdf.readthedocs.io/) (fitz) |
| OCR fallback | [EasyOCR](https://github.com/JaidedAI/EasyOCR) (scanned PDFs) |

---

## Project Structure

```
Actowiz_project/
├── app/
│   ├── main.py                    # FastAPI app, startup hooks
│   ├── constants.py               # Allowed file extensions
│   ├── api/
│   │   ├── document_api.py        # Upload, status, delete
│   │   └── query_api.py           # Semantic search endpoint
│   ├── config/
│   │   └── search_config.py       # TOP_K, HNSW, embedding settings
│   ├── db/
│   │   ├── database.py            # Engine, session, get_db
│   │   ├── migrations.py          # Schema migrations (additive columns)
│   │   └── search_indexes.py      # HNSW / IVFFlat vector indexes
│   ├── models/
│   │   ├── document_model.py      # Document metadata ORM
│   │   └── chunk_model.py         # Chunk + embedding ORM
│   ├── schemas/
│   │   ├── document_schema.py     # Upload/status/delete responses
│   │   └── query_schema.py        # Query request/response
│   └── services/
│       ├── document_service.py    # Save uploads, validation
│       ├── processing_service.py  # Async ingestion pipeline
│       ├── extract_service.py     # PDF / text extraction
│       ├── ocr_service.py         # OCR for image-based PDFs
│       ├── chunk_service.py       # Text splitting
│       ├── embedding_service.py   # Vector generation
│       ├── semantic_search_service.py  # Part 2 retrieval engine
│       ├── delete_service.py      # Soft / hard delete
│       └── retrieval_service.py   # Backward-compatible re-exports
├── uploaded_files/                # Stored uploads (created at runtime)
├── requirements.txt
└── README.md
```

---

## Setup & Installation

### Prerequisites

- Python 3.10+
- PostgreSQL 14+ with [pgvector](https://github.com/pgvector/pgvector) extension

### 1. Enable pgvector in PostgreSQL

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 2. Create database

```sql
CREATE DATABASE rag_db;
```

### 3. Install dependencies

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/macOS
pip install -r requirements.txt
```

### 4. Configure database URL

Edit `app/db/database.py` if needed:

```python
DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/rag_db"
```

### 5. Run the server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 6. Open API docs

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

On startup, the app automatically:

- Creates tables (`Base.metadata.create_all`)
- Runs additive migrations (`ensure_schema()`)
- Creates vector and metadata indexes (`ensure_search_indexes()`)

---

## Configuration

### Search settings (`app/config/search_config.py`)

| Setting | Default | Description |
|---------|---------|-------------|
| `DEFAULT_TOP_K` | 5 | Default number of results |
| `MAX_TOP_K` | 50 | Maximum allowed per query |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-transformer model |
| `EMBEDDING_DIMENSION` | 384 | Must match `Chunk.embedding` |
| `HNSW_M` | 16 | HNSW graph connectivity |
| `HNSW_EF_CONSTRUCTION` | 64 | Index build quality |
| `HNSW_EF_SEARCH` | 40 | Query-time recall vs speed |

### Chunking (`app/services/chunk_service.py`)

| Setting | Value |
|---------|-------|
| Chunk size | 500 characters |
| Overlap | 100 characters |
| Code files | Separate separators (`\nclass `, `\ndef `, etc.) |

---

## Troubleshooting

| Issue | Likely cause | Fix |
|-------|--------------|-----|
| Empty search results | Document still `processing` or `failed` | `GET /documents/{id}` — wait for `completed` |
| Empty search with filters | Wrong `document_id` or `file_type` | Verify filters match stored metadata |
| Upload 400 | Unsupported file extension | Check `app/constants.py` |
| pgvector / HNSW errors | Extension not installed | `CREATE EXTENSION vector;` |
| Slow first query | Model cold start | First request loads sentence-transformers |
| OCR slow on PDFs | Scanned PDF fallback | Expected for image-only PDFs |

---

## Contributing

Add contribution guidelines here.

---

## License

Add your license here.
