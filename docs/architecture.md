# SANDESH System Architecture

This document provides a comprehensive technical overview of the SANDESH modular monolith architecture, data flows, authentication lifecycle, CSV audience ingestion, and campaign approval state transitions.

---

## 1. Architectural Overview

SANDESH follows a **Modular Monolith** pattern with a decoupled Next.js single-page frontend.

```mermaid
flowchart TD
    Client["Browser / Client (Next.js 16)"]
    Proxy["Next.js Rewrite Proxy (/api/v1)"]
    API["Django REST Framework API (Python 3.13)"]
    DB[("PostgreSQL 16 Database")]
    Redis[("Redis 7 (Cache & Broker)")]
    Worker["Celery 5.7 Worker"]
    Mailpit["Mailpit Local SMTP Inspector"]
    AIService["FastAPI AI Service (Python 3.12 / Gemini)"]

    Client -->|HTTP / React 19| Proxy
    Proxy -->|REST / JWT| API
    API -->|SQL Queries| DB
    API -->|Pub/Sub & Cache| Redis
    API -->|SMTP| Mailpit
    API -->|REST / Service Token| AIService
    AIService <-->|Atomic Rate Limiter (DB 3)| Redis
    Redis -->|Tasks Queue| Worker
    Worker -->|Bulk Insert / Chunked Processing| DB
    Worker -.->|Content Jobs| AIService
```

### Core Subsystems
1. **Frontend (Next.js 16 / React 19 / TypeScript / Tailwind CSS v4)**:
   - App Router architecture with client-side state management using Redux Toolkit.
   - Centralized Axios client (`frontend/api/client.ts`) with request/response interceptors.
   - Dual authentication gating (`AuthGate` for route barriers, `Can` for granular permission rendering).
2. **Backend API (Django 5.1 / DRF)**:
   - Domain-partitioned applications in `backend/apps/`: `accounts`, `audit_logs`, `audience`, `segments`, `campaigns`, `templates`, `masters`, `organizations`, `core`.
   - RFC 7807 unified error envelopes with status codes, error codes, and field validation maps.
   - Append-only audit trail logging sensitive administrative operations.
3. **AI Service (FastAPI / Pydantic / google-genai / Redis)** *(Milestone 2)*:
   - Independent microservice handling LLM-powered campaign generation, placeholder adaptation, and channel variant creation.
   - Dual provider adapter support: deterministic `MockProvider` (offline/testing) and `GeminiProvider` (`google-genai`).
   - Atomic Redis-backed rolling rate limiter strictly enforcing 2 attempts per 60 seconds with 429 Retry-After.
   - Inter-service token authentication (`X-Service-Token` / Bearer token).
4. **Asynchronous Processing (Celery 5.7 / Redis 7)**:
   - Redis DB 0 for caching, DB 1 for task message brokering, DB 2 for Celery task results, DB 3 for AI service rate limiting.
   - Asynchronous chunked ingestion of large audience CSV files (up to 10,000 rows).

---

## 2. Authentication & Session Lifecycle

Authentication implements defense-in-depth using short-lived in-memory JWT access tokens and long-lived `httpOnly` refresh cookies.

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Browser
    participant Client as Frontend (Axios)
    participant Django as Backend API (/auth)
    participant Redis as Redis / DB

    User->>Client: Enter Email & Password
    Client->>Django: POST /api/v1/auth/login
    Django->>Django: Validate credentials & check lockout (5 attempts)
    Django->>Client: 200 OK: { access_token, user } + Set-Cookie: refresh_token (httpOnly)
    Client->>Client: Store access_token in Redux memory

    Note over Client, Django: Authenticated Request
    Client->>Django: GET /api/v1/audience (Header: Bearer <access_token>)
    Django->>Client: 200 OK: Data

    Note over Client, Django: Access Token Expires (401 token_not_valid)
    Client->>Django: GET /api/v1/campaigns
    Django-->>Client: 401 Unauthorized { code: "token_not_valid" }
    Client->>Client: Intercept 401; buffer pending requests
    Client->>Django: POST /api/v1/auth/refresh (Cookie: refresh_token)
    Django->>Django: Rotate refresh token; generate new access token
    Django->>Client: 200 OK: { access } + New Set-Cookie: refresh_token
    Client->>Client: Update in-memory token & replay failed requests
```

---

## 3. Audience CSV Import Architecture

Audience ingestion handles up to 10,000 records without blocking the web process or exhausting system memory.

```mermaid
flowchart TD
    Upload["User uploads CSV (Drag & Drop)"]
    Validate["Header & Column Mapping Validation"]
    Save["Persist ImportJob record in DB"]
    Dispatch{"IMPORT_EXECUTION_MODE"}
    CeleryJob["Dispatch Celery Task (process_import_job)"]
    SyncJob["Process Synchronously"]
    Chunk["Stream File in Chunks (default: 500 rows)"]
    Clean["Validate E.164 phone, Age bounds, Master Lookups"]
    DBInsert["Bulk Insert AudienceMember records"]
    Errors["Write Failed Rows to Error CSV Report"]
    Complete["Update ImportJob: Status, Created, Duplicates, Errors"]

    Upload --> Validate --> Save --> Dispatch
    Dispatch -->|celery| CeleryJob --> Chunk
    Dispatch -->|sync| SyncJob --> Chunk
    Chunk --> Clean --> DBInsert
    Clean -->|Invalid row| Errors
    DBInsert --> Complete
    Errors --> Complete
```

---

## 4. Campaign State Machine & Template Snapshotting

Campaigns enforce rigorous workflow transitions (PRD Section 8.5) ensuring immutable message delivery semantics.

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create Campaign
    DRAFT --> PENDING_APPROVAL: Submit for Approval
    note right of PENDING_APPROVAL
      Guard checks:
      1. Valid start/end dates (future)
      2. Active target segment selected
      3. At least 1 template linked
      4. Default language template chosen
    end note

    PENDING_APPROVAL --> DRAFT: Reject (Reason required)
    PENDING_APPROVAL --> APPROVED: Approve (Admin/Manager)
    note right of APPROVED
      Atomic Snapshot:
      1. Live audience count frozen
      2. Template content & subject frozen
      3. Subsequent template edits do not alter snapshot
    end note

    APPROVED --> DRAFT: Revert to Draft (Reason required, snapshots cleared)
    DRAFT --> CANCELLED: Cancel (Reason required)
    PENDING_APPROVAL --> CANCELLED: Cancel (Reason required)
    APPROVED --> CANCELLED: Cancel (Reason required)
```

