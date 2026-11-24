# SANDESH AI Service

FastAPI-powered AI Content Generation & Multilingual Communication Engine (Milestone 2).

## Features
- **FastAPI + Pydantic v2**: High-performance asynchronous API with OpenAPI interactive documentation.
- **Provider Adapters**:
  - `MockProvider`: Deterministic, zero-cost generation for offline development and CI tests.
  - `GeminiProvider`: Google GenAI SDK integration (`google-genai`) with configurable `GEMINI_MODEL` (`gemini-2.5-flash`).
- **Atomic Redis Rate Limiting**: Global sliding window enforcing max 2 Gemini API attempts per rolling 60 seconds across all containers, returning HTTP 429 with `Retry-After`.
- **Internal Security**: Service-to-service authentication via `X-Service-Token` or `Bearer` tokens.
- **SANDESH Placeholders**: Native support for the 10 standard placeholders (`{{recipient_name}}`, `{{district}}`, `{{department}}`, `{{contact_info}}`, etc.).
- **Multi-Channel Variants**: Tailored variants for Email, SMS (<=160 chars), WhatsApp, Push, and Web.

## Endpoints
- `GET /health`: Health and dependency status
- `POST /v1/generate`: Secured campaign generation endpoint
- `GET /docs`: Interactive Swagger UI
- `GET /redoc`: ReDoc documentation

## Quickstart
```bash
# Start service
docker compose up -d ai-service

# Run test suite
docker compose exec ai-service pytest -v
```
