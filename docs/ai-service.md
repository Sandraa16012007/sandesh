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
2. Purges entries with timestamp older than `now - 60s`.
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
| `GEMINI_RATE_LIMIT_ATTEMPTS` | `2` | Maximum allowed attempts within the rolling window |
| `GEMINI_RATE_LIMIT_WINDOW_SECONDS` | `60` | Duration of the rolling window in seconds |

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

## 6. Milestone 2 Phase 2: Django & Frontend Integration

### 6.1 Django Campaign API Endpoint: `POST /api/v1/campaigns/{id}/generate`
The Django campaign API integrates generative content creation into the campaign workflow under strict governance:
- **Permission & Ownership Guards**: Enforces `HasCampaignsCreate` and `CanManageCampaign` permissions.
- **Draft Status Only**: Content generation is strictly rejected with `HTTP 400` unless the campaign is in `DRAFT` status (`apps.campaigns.models.CampaignStatus.DRAFT`).
- **Zero Citizen PII Leakage**: Passes only non-personal campaign metadata:
  - Campaign `title`, `category`, and `objectives`
  - Target segment name (e.g., `"Senior Citizens"`) if a segment is linked
  - Desired `tone` (`informative`, `urgent`, `formal`, `casual`, `empathetic`)
  - Target channels (`EMAIL`, `SMS`, `WHATSAPP`)
  - Optional custom user instructions or action modifiers (`shorten`, `expand`, `regenerate`)
  - Citizen names, phone numbers, emails, addresses, and demographic identities are **never** transmitted to the AI service.
- **RFC 7807 Error Envelope & Rate Limit Propagation**:
  - The 2 RPM limit from `ai-service` is propagated directly as `HTTP 429` with `Retry-After: <seconds>` headers.
  - Upstream network failures or timeouts return standard `HTTP 502`, `HTTP 503`, or `HTTP 504` error envelopes.
- **Unsaved Draft Preview Contract**: Content generation does **not** mutate campaign status, does not create or overwrite templates, and does not schedule or dispatch messages. It returns an unsaved preview object for human review.
- **Immutable Audit Logging**: Every generation attempt is recorded in the append-only audit log ledger with action `campaign.ai_generate`.

### 6.2 Frontend "Generate with AI" Panel (`/campaigns/[id]`)
The Next.js campaign detail page includes a dedicated **Generate with AI** tab and overview banner:
- **Interactive Controls**:
  - Instructions textarea with placeholder recommendations.
  - Tone selection pills: `Informative`, `Urgent`, `Formal`, `Casual`, `Empathetic`.
  - Channel selector checkboxes: `EMAIL`, `SMS`, `WHATSAPP`.
- **Live Preview & Editing**:
  - Structured subject and body display with character counters.
  - SMS length indicators highlighting GSM vs Unicode segment calculations.
  - Detected placeholder badge list (e.g., `{{recipient_name}}`, `{{organization_name}}`).
  - Channel-specific variant tabs with dedicated copy-to-clipboard buttons.
  - **100% Inline Editable**: Campaign managers can review, edit, and fine-tune every generated message before linking it to templates.
- **Quick Action Modifiers**:
  - **Shorten**: Sends instruction to trim copy for concise delivery.
  - **Expand**: Requests comprehensive messaging with background details and steps.
  - **Regenerate**: Produces an alternative draft version.
- **Rate Limit & Loading Resilience**:
  - Disables duplicate submission while generation is in flight.
  - Surfaces active countdowns if `HTTP 429` (`Retry-After`) is encountered.
  - Unsaved preview notice reminding users to save their preferred copy to a template.
