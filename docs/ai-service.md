# SANDESH AI Infrastructure & Service Guide (Milestone 2, Phase 1)

This document provides a comprehensive operational and architectural reference for the SANDESH **AI Service** (`ai-service`), introduced in **Milestone 2, Day 1 — Phase 1: AI Infrastructure**.

---

## 1. Architectural Overview

The SANDESH AI Service is an independent, lightweight, Dockerized **FastAPI** service responsible for generative AI workflows, multi-channel campaign content creation, placeholder personalization, and Indic multilingual translation.

```mermaid
flowchart LR
    subgraph Django Core
        Django["Django API / Celery Worker"]
    end

    subgraph AI Service Boundary
        AuthGate["Service Token Auth (X-Service-Token / Bearer)"]
        Router["FastAPI Router (/v1/generate, /health)"]
        Limiter["Atomic Rate Limiter (2 attempts / rolling 60s)"]
        Factory["Provider Factory"]
        MockAdapter["Mock Provider Adapter (Deterministic)"]
        GeminiAdapter["Gemini Provider Adapter (google-genai)"]
    end

    subgraph Infrastructure
        Redis[("Redis 7 (DB 3: Rate Limiting)")]
        GoogleAI["Google Gemini API (Free Tier)"]
    end

    Django -->|HTTP POST with Service Token| AuthGate
    AuthGate --> Router
    Router --> Limiter
    Limiter <-->|Atomic Lua Script| Redis
    Router --> Factory
    Factory -->|AI_PROVIDER=mock| MockAdapter
    Factory -->|AI_PROVIDER=gemini| GeminiAdapter
    GeminiAdapter -->|Configurable GEMINI_MODEL| GoogleAI
```

### Core Responsibilities
1. **Isolated Generative Runtime**: Keeps heavy LLM libraries (`google-genai`), schemas, and asynchronous AI calls isolated from Django's synchronous web server.
2. **Deterministic Mock Capability**: Zero-cost, zero-latency local development and automated testing using `MockProvider` without requiring API keys or consuming quota.
3. **Defense-in-Depth Rate Limiting**: Redis-backed atomic sliding-window rate limiter ensuring strict adherence to Gemini free-tier limits (**2 attempts per rolling 60 seconds**).
4. **Internal Security**: Restricts access to internal consumers (Django, Celery) via internal service token (`X-Service-Token` or `Bearer <token>`).

---

## 2. API Endpoints Reference

The service exposes interactive OpenAPI documentation at `http://localhost:8001/docs` and `http://localhost:8001/redoc`.

### 2.1 Health Check
- **Endpoint**: `GET /health`
- **Authentication**: None (Public for container orchestrators and Docker health checks).
- **Status Code**: `200 OK`
- **Response Example**:
```json
{
  "status": "healthy",
  "service": "sandesh-ai-service",
  "provider": "mock",
  "model": "sandesh-mock-engine-v1",
  "redis": "connected",
  "version": "1.0.0"
}
```

### 2.2 Secured Campaign Content Generation
- **Endpoint**: `POST /v1/generate`
- **Authentication**: Required (`X-Service-Token: <token>` or `Authorization: Bearer <token>`).
- **Rate Limit**: Max 2 Gemini API attempts per rolling 60 seconds.
- **Request Body**:
```json
{
  "objective": "Notify residents of free polio vaccination camps this Sunday at all health centers",
  "category": "HEALTH_AWARENESS",
  "audience_profile": {
    "target_group": "Parents with infants under 5",
    "location": "Pune District, Maharashtra",
    "language": "en"
  },
  "channels": ["EMAIL", "SMS", "WHATSAPP"],
  "tone": "empathetic",
  "key_points": [
    "Date: Sunday, Nov 30",
    "Time: 9 AM - 4 PM",
    "Bring child's immunization card"
  ]
}
```

- **Supported Campaign Categories**:
  - `PUBLIC_AWARENESS`
  - `HEALTH_AWARENESS`
  - `EMERGENCY_ALERT`
  - `EDUCATIONAL_NOTIFICATION`
  - `ORGANIZATIONAL_ANNOUNCEMENT`

The optional `prompt_type` selects one of five versioned templates.
`PUBLIC_AWARENESS` and `HEALTH_AWARENESS` default to `awareness`.
`EMERGENCY_ALERT` defaults to `emergency_alert`, `EDUCATIONAL_NOTIFICATION`
to `educational_notice`, and `ORGANIZATIONAL_ANNOUNCEMENT` to `announcement`.
`organizational_update` is available as an explicit style. Each template
uses the supplied campaign category and guidance for the requested channels.
Omitted, null or empty `channels` selects Email, SMS and WhatsApp. The objective
accepts 5–5,000 characters, the tone up to 50 characters, and `key_points` up to
10 items of 1,100 characters each. The source language is English.

- **Response Body**:
```json
{
  "campaign_title": "Community Health Notice: Free polio vaccination",
  "subject": "Important Health Advisory for Pune District: Free polio vaccination",
  "content": "Dear {{recipient_name}},\n\nThe {{department}} is issuing an important health update...\n\nHelpline: {{contact_info}}.",
  "variants": [
    {
      "channel": "SMS",
      "subject": null,
      "content": "SANDESH Alert: Free polio vaccination camp this Sunday. Call {{contact_info}}. -{{department}}",
      "char_count": 92
    },
    {
      "channel": "WHATSAPP",
      "subject": null,
      "content": "📢 *{{organization_name}} Announcement*\n\nHello {{recipient_name}},\n\n📌 *Topic:* Free polio vaccination...",
      "char_count": 178
    },
    {
      "channel": "EMAIL",
      "subject": "Important Health Advisory for Pune District",
      "content": "Dear {{recipient_name}}, ...",
      "char_count": 480
    }
  ],
  "placeholders": [
    "contact_info",
    "department",
    "district",
    "organization_name",
    "recipient_name",
    "state"
  ],
  "category": "HEALTH_AWARENESS",
  "estimated_reading_time_seconds": 25,
  "provider": "mock",
  "model": "sandesh-mock-engine-v1",
  "prompt_type": "awareness",
  "prompt_version": "1",
  "metadata": {
    "mock": true,
    "latency_seconds": 0.0012,
    "generated_at": "2026-11-24T12:00:00Z"
  }
}
```

---

## 3. Rate Limiting Architecture

Gemini free-tier models have strict request quotas. To guarantee that external rate limits are never exceeded across concurrent workers, SANDESH implements an **atomic Redis sliding-window log**.

### Mechanism
1. Executed via a single atomic Lua script (`LUA_SLIDING_WINDOW` in `app/limiter.py`).
2. Uses Redis server time and purges entries at or before `now - 60s`.
3. Counts remaining attempts in sorted set key `sandesh:ai:ratelimit:gemini`.
4. If `count < 2`:
   - Adds current timestamp with unique attempt ID.
   - Sets key TTL to `65` seconds.
   - Request proceeds.
5. If `count >= 2`:
   - Retrieves oldest active attempt in the window.
   - Computes exact wait seconds: `retry_after = ceil(oldest_ts + 60 - now)`.
   - Rejects immediately with **HTTP 429 Too Many Requests**.
   - Emits response header `Retry-After: <retry_after>`.
   - **No automatic retries** are performed.

If Redis is unavailable, Gemini requests return **503** before any provider
call. Mock generation remains available. Gemini failures count toward the limit
once the attempt has been admitted.

---

## 4. Environment Configuration

All settings can be specified via environment variables or in `.env`:

| Variable | Default | Purpose |
|---|---|---|
| `AI_SERVICE_HOST` | `0.0.0.0` | Binding host address |
| `AI_SERVICE_PORT` | `8001` | Service listening port |
| `AI_SERVICE_TOKEN` | `sandesh-ai-service-token-dev-secret` | Internal authentication token for inter-service calls |
| `AI_PROVIDER` | `mock` | Active provider: `gemini` or `mock` |
| `GEMINI_API_KEY` | *(empty)* | Google GenAI API key (required if `AI_PROVIDER=gemini`) |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Configurable Gemini model identifier |
| `REDIS_URL` | `redis://redis:6379/3` | Redis connection URL (DB 3 reserved for AI service) |
| `GEMINI_RATE_LIMIT_ATTEMPTS` | `2` | Can be reduced to 1 |
| `GEMINI_RATE_LIMIT_WINDOW_SECONDS` | `60` | Can be increased above 60 seconds |

---

## 5. Operations & Development Commands

### Start the AI Service via Docker
```bash
# Build and start container
docker compose up -d ai-service

# Check logs
docker compose logs ai-service -f

# Check health
curl http://localhost:8001/health
```

### Run Automated Tests (Zero Quota Consumption)
```bash
# Run pytest inside the container
docker compose exec ai-service pytest -v

# Or run specific test modules
docker compose exec ai-service pytest tests/test_security.py -v
docker compose exec ai-service pytest tests/test_rate_limiter.py -v
```

### Manual Testing with cURL
```bash
# Authenticated Generation request (Mock Provider)
curl -X POST http://localhost:8001/v1/generate \
  -H "Content-Type: application/json" \
  -H "X-Service-Token: sandesh-ai-service-token-dev-secret" \
  -d '{
    "objective": "Urgent Dengue awareness campaign for city residents",
    "category": "HEALTH_AWARENESS",
    "channels": ["SMS", "WHATSAPP", "EMAIL"]
  }'
```

---

## 6. Django & Frontend Integration

### 6.1 Django Campaign API Endpoint: `POST /api/v1/campaigns/{id}/generate`
The Django campaign API integrates generative content creation into the campaign workflow under strict governance:
- **Permission & Ownership Guards**: Enforces `campaigns.manage` or `campaigns.create` with campaign ownership.
- **Draft Status Only**: Content generation is strictly rejected with `HTTP 400` unless the campaign is in `DRAFT` status (`apps.campaigns.models.CampaignStatus.DRAFT`).
- **Campaign Context**: Sends the campaign brief and generation options:
  - Campaign `title`, `category`, `description` and `objectives`
  - Target segment name (e.g., `"Senior Citizens"`) if a segment is linked
  - Desired `tone` (`informative`, `urgent`, `formal`, `casual`, `empathetic`)
  - Target channels (`EMAIL`, `SMS`, `WHATSAPP`, `PUSH`, `WEB`)
  - Optional custom user instructions or action modifiers (`shorten`, `expand`, `regenerate`)
  - Django excludes audience member records. Keep personal data out of the free-text campaign brief and instructions supplied to the provider.
- **RFC 7807 Error Envelope & Rate Limit Propagation**:
  - The 2 RPM limit from `ai-service` is propagated directly as `HTTP 429` with `Retry-After: <seconds>` headers.
  - Upstream network failures or timeouts return standard `HTTP 502`, `HTTP 503`, or `HTTP 504` error envelopes.
- **Saved Draft Versions**: Successful generation saves a request and its draft copy. The campaign API exposes history, manual revision and explicit regeneration. See the [Campaign API contract](api/campaigns.md#saved-ai-draft-versions).
- **Immutable Audit Logging**: Successful AI generations are recorded in the append-only audit log with action `campaign.ai_generate`.

### 6.2 AI Content Studio (`/ai-studio`)

Open **AI Content Studio** from the sidebar and find a campaign by title or
code. **Open AI Content Studio** on a campaign detail page uses
`/ai-studio?campaign=<id>` to preselect it. Campaign viewers can read and copy
saved versions. Draft owners with `campaigns.create` and users with
`campaigns.manage` can write while the campaign is in Draft.

- **Generate** starts a new lineage at version 1 with the selected content
  type, channel hint, and optional instructions. Default fields use the
  campaign category and the Email, SMS, and WhatsApp channel set.
- **Regenerate** appends an AI successor to the selected latest version.
  Default fields reuse its saved generation options.
- **Edit draft** lets you revise the primary title, subject, and message or a
  channel variant. **Save revision** appends a manual successor without an AI
  request. Earlier versions remain available in version history. The channel
  preview shows subject, message, character counts, and copy controls.
- The studio loads campaigns and draft history through GET requests. Only
  **Generate** and **Regenerate** spend Gemini quota. On a 429, both controls wait
  for `Retry-After`, while manual revision remains available. Retrying the same
  write after a transient failure reuses its idempotency key.
- **Translations**, **Personalization**, and **Quality & Review** are placeholders.

The campaign detail **Generate with AI** tab uses the same saved drafts,
editor, history cache, and quota countdown as the studio. A generation already
in progress for a campaign continues when you switch between the two views.
Both views load that result from saved history. The campaign tab also offers
tone and multi-channel controls, plus the existing **Shorten** and **Expand**
actions, which each create a new draft.

The running Django database needs `campaigns.0003_generation_drafts`.
Apply it with `docker compose exec backend python manage.py migrate campaigns`.
If the draft tables are missing, Django returns `503 draft_storage_unavailable`
before calling the AI service.

Open SANDESH on the address printed by its Next.js dev server. If the default
port `3000` is occupied, the server may use `3001`. Open a fresh tab after a
dev-server restart to load the updated campaign panel. The local Next.js proxy
allows 75 seconds for Django's default 60-second AI service timeout and draft
save. The browser allows 90 seconds for generation and regeneration.

For local verification, set `AI_PROVIDER=mock` on the FastAPI service and use
a draft campaign. Frontend tests stub Axios and use a [sample draft lineage](../frontend/features/ai-studio/fixtures/generated-content.json)
with generated, manually revised, and regenerated copy.

```bash
cd frontend
npm test -- features/ai-studio/studio-page.test.tsx
```
