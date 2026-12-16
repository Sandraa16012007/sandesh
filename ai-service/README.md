# SANDESH AI Service

FastAPI-powered AI Content Generation & Multilingual Communication Engine (Milestone 2).

Day 3 adds service-token-authenticated `POST /v1/translate` backed by offline IndicTrans2 CPU inference. See the [local translation guide](../docs/ai-service.md#local-translation-backend) for model provisioning, the mock provider, and verification.

## Features
- **FastAPI + Pydantic v2**: High-performance asynchronous API with OpenAPI interactive documentation.
- **Provider Adapters**:
  - `MockProvider`: Deterministic, zero-cost generation for offline development and CI tests.
  - `GeminiProvider` uses the Google GenAI SDK and the configured `GEMINI_MODEL`, which defaults to `gemini-3.1-flash-lite`.
- **Atomic Redis Rate Limiting**: Global sliding window enforcing max 2 Gemini API attempts per rolling 60 seconds across all containers. Exhaustion returns HTTP 429 with `Retry-After`. Redis unavailability returns HTTP 503 before Gemini is called.
- **Internal Security**: Service-to-service authentication via `X-Service-Token` or `Bearer` tokens.
- **SANDESH Placeholders**: Native support for the 10 standard placeholders (`{{recipient_name}}`, `{{district}}`, `{{department}}`, `{{contact_info}}`, etc.).
- **Multi-Channel Variants**: Tailored variants for Email, SMS (<=160 chars), WhatsApp, Push, and Web.
- **Versioned Prompts**: Awareness, announcements, emergency alerts, educational notices and organizational updates. Responses include `prompt_type` and `prompt_version`. See the [request and response examples](../docs/ai-service.md#22-secured-campaign-content-generation).

## Endpoints
- `GET /health`: Health and dependency status
- `POST /v1/generate`: Secured campaign generation endpoint
- `POST /v1/quality-check`: Secured local quality and compliance risk screening. [Request and policy configuration](../docs/ai-service.md#quality-and-compliance-screening)
- `GET /docs`: Interactive Swagger UI
- `GET /redoc`: ReDoc documentation

## Quickstart
```bash
# Start service
docker compose up -d ai-service

# Run test suite
docker compose exec ai-service pytest -v
```
