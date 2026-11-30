# SANDESH AI Infrastructure & Service Guide (Milestone 2, Phase 1)

This document provides a comprehensive operational and architectural reference for the SANDESH **AI Service** (`ai-service`), introduced in **Milestone 2, Day 1 — Phase 1: AI Infrastructure**.

## Audience personalization

`POST /v1/personalize` accepts the existing internal `X-Service-Token` or service bearer token. Django supplies a campaign `category`, the shared `texts` map from the saved English draft, and one to ten ordered `audiences`. Each profile contains only an allowlisted `group` and a `basis` of `segment_filter`, `aggregate`, or `general`. `method` defaults to `local`.

- `texts` includes `campaign_title`, `subject`, `content`, and any existing channel fields such as `SMS.content` or `EMAIL.subject`. Titles and subjects allow up to 200 characters each. Bodies allow up to 10,000 characters each. The full map allows up to 62,000 characters.
- Django derives groups from unambiguous occupation or broad age filters. For other segments it counts occupations among active, consented members who match the rules and have not globally opted out. An aggregate group needs at least ten matching members and at least 80% of the eligible segment. Other segments use the general profile. Raw filters, segment names, IDs, exact counts, and recipient records stay in Django.
- Local rules use category-specific wording and audience-specific reading prompts, with plain-language substitutions for selected groups. They retain the source's factual details, links, placeholders, and instructions. Emergency copy is preserved verbatim. SMS and push changes fit within 160 and 100 characters respectively, with an allowance to preserve existing legacy copy.
- HTTP 200 returns `method`, `rules_version`, and ordered `results` with a one-based `target` index and a complete `texts` map for each profile. Errors use 401 for authentication and 422 for invalid input. The endpoint runs inside FastAPI without external provider calls or Gemini quota usage.

See the [campaign API and setup](api/campaigns.md#draft-personalizations) for storage, version history, and permissions.

## Sentiment and tone optimization

### Set up and try the Studio

1. From the repository root, rebuild the services and apply the migrations through `0008_content_tone_optimization`.

   ```bash
   docker compose up -d --build backend ai-service
   docker compose exec backend python manage.py migrate
   ```

2. Provision the pinned local sentiment checkpoint once, then verify it offline. The checkpoint is public and stored in the existing shared model volume. Keep `AI_SENTIMENT_USE_MODEL=true` in the shared `.env` to prefer it.

   ```bash
   docker compose run --rm --no-deps -e HF_HUB_OFFLINE=0 ai-service python -m app.sentiment_setup download
   docker compose run --rm --no-deps ai-service python -m app.sentiment_setup verify
   ```

3. Start the frontend using the normal project setup. Open **AI Content Studio → Personalization** in a draft campaign with saved English copy. Select the source, generate variations for active segments, or select an existing translation. Select **Analyze copy** to see sentiment, tone cues and suggestions. An English message beginning with `Please utilize …` exercises a local vocabulary edit.
4. Select **Apply local style edits**, compare before and after, then select **Edit copy** to save a manual revision. Use **Optimization version** to select an earlier result. Campaign approval remains an explicit action in the campaign workflow.
5. For a fallback-only deployment, set `AI_SENTIMENT_USE_MODEL=false` and recreate `backend` and `ai-service`. English analysis uses deterministic rules. Hindi, Malayalam, Bengali and Marathi use the same rules after local English translation when the real IndicTrans2 reverse checkpoint is available. Without a usable translation, sentiment is reported as `undetermined` while native-language tone cues remain available. Use the [IndicTrans2 provisioning steps](#local-translation-backend) for the translation fallback.

### Model evaluation and limitations

The selected checkpoint is the Apache-2.0 **CBX Indic Sentiment Classifier 36M**, pinned to `f93ae7ff24e19fbb3866549c36c712f2fb31db6b`. It has about 36.5 million parameters and a 146 MB safetensors file. The adapter runs on CPU with the existing PyTorch 2.8 and Transformers 4.51 dependencies. It reads the pinned tokenizer and weights locally without loading repository code. [Publisher model card and evaluation](https://huggingface.co/CobuildX-AI/cbx-indic-sentiment-classifier-36M)

| Language | Publisher real-text macro F1 | Local CPU smoke result |
| --- | ---: | --- |
| English | 0.68 | Positive |
| Hindi | 0.68 | Neutral |
| Malayalam | 0.72 | Positive |
| Bengali | 0.86 | Negative |
| Marathi | 0.70 | Neutral |

The local check used one illustrative sample per language, with the pinned file checksum matching the publisher manifest. Observed single-sample inference was about 68–138 ms after load on the Windows test machine. The publisher’s real-text benchmark uses LLM-assigned labels on general web, social and review text. Its results and SANDESH’s smoke checks establish coverage and runtime behavior. Campaign-domain accuracy, calibration, and suitability still require human evaluation.

- The model reads at most 256 tokens. The report identifies truncation and presents the top score as uncalibrated. Sarcasm, mixed sentiment, code mixing and institutional context can shift results.
- English rules match a small lexicon with basic negation and provide no numeric confidence. The Indic fallback translates a sample of up to 1,200 characters and can lose tone in translation. Mock translations do not feed the fallback.
- Native tone rules measure language-specific text cues and sentence length. Low cue counts can reflect wording, dialect, or code mixing. The five findings are independent and carry category-specific guidance. Neither their levels nor sentiment establish factual accuracy, safety, compliance, or suitability for approval.
- Automated local edits affect the primary subject and body. They include narrow English wording substitutions and spacing cleanup. Emergency copy goes through human editing so its instructions stay exact. Indic-language automatic edits are limited to spacing. Manual edits can revise either primary field in all five languages.

### Internal API and quota

The service-token-protected `POST /v1/sentiment` and `POST /v1/optimize` use `{"category":"PUBLIC_AWARENESS","language":"en","copy":{"subject":"Notice","content":"…"}}`. Analysis returns separate sentiment, tone, suggestion and limitation objects. Optimization returns rewritten `copy`, applied rule IDs, and before/after tone. Django handles report caching and storage.

Local mode uses zero Gemini quota. With `AI_PROVIDER=gemini` and a configured key, `method: "gemini"` sends the category, language, and a bounded catalogue of eligible edit IDs and descriptions in one call. Campaign text, placeholders and audience details stay local. Gemini chooses from these IDs and FastAPI applies the fixed edits. The call uses the shared rolling 2 RPM limit, a 15-second provider deadline, and one SDK attempt. An unavailable or invalid provider result returns an error. See the [Django API](api/campaigns.md#copy-analysis-and-optimization) for permissions and error codes.

### Verification

Django passed 449 tests, with one PostgreSQL row-lock test skipped under SQLite. FastAPI passed 83 tests, including model and fallback contracts across all five languages, category-aware diagnostics, and the shared Gemini quota. The frontend passed 98 tests, including variation generation, analysis, before/after comparison, manual editing, version selection and reader permissions.

## Local translation backend

Day 3 Phase 1 uses the [En→Indic distilled 200M model](https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M) and the [Indic→En distilled 200M model](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M) on CPU. The FastAPI endpoint accepts English (`en`), Hindi (`hi`), Malayalam (`ml`), Bengali (`bn`), and Marathi (`mr`). For different Indic source and target languages it translates through English. Same-language requests return the original text.

### Docker setup and verification

1. Build with `docker compose build ai-service`. The image installs pinned CPU dependencies from `ai-service/requirements-translation.txt`. Only the provisioning command downloads model files.
2. Sign in to Hugging Face, accept the access terms on both model pages, and export a read-capable `HF_TOKEN` to your shell. Run the one-off provisioning command below. It prints the resolved snapshot paths, whose final components are the revision SHAs.
3. Optionally set `AI_TRANSLATION_EN_INDIC_REVISION` and `AI_TRANSLATION_INDIC_EN_REVISION` to those SHAs in `.env`. By default, the service uses the locally cached `main` references and reports the resolved revisions.
4. Set `AI_TRANSLATION_PROVIDER=indictrans2` in `.env` and run the offline verification command. Apply migrations with `docker compose exec backend python manage.py migrate` once the backend is running. Recreate the AI and backend containers after changing their environment.

```sh
docker compose run --rm --no-deps -e HF_TOKEN -e HF_HUB_OFFLINE=0 ai-service python -m app.translation_setup download
docker compose run --rm --no-deps ai-service python -m app.translation_setup verify
docker compose run --rm --no-deps ai-service python -m pytest -q
```

The Compose volume `translation_models` persists the checkpoints across container rebuilds. Provision only trusted AI4Bharat snapshots because the Hugging Face models ship custom model and tokenizer code. Runtime model loading is cache-only, including outside Docker. The first request for a direction loads its model into RAM. Use a Linux container for the IndicTransToolkit runtime. The persistent AI service runs one Uvicorn process and allows only one inference request at a time. Saturated requests return HTTP 503 with `Retry-After: 5`.

For development without checkpoints, set `AI_TRANSLATION_PROVIDER=mock` in the shared `.env` and recreate both services. The mock tags translatable phrases with the target model language code. Tests select the mock independently of the generation provider and require no model weights. Campaigns persist mock results with their provider and model identified in the response. Switching providers uses a separate set of cached translations.

### Service contract and limitations

Call `POST /v1/translate` with the internal `X-Service-Token` or Bearer token.

```json
{
  "source_language": "en",
  "target_languages": ["hi", "ml", "bn", "mr"],
  "texts": {
    "subject": "Public notice",
    "content": "Hello {{recipient_name}}. Visit https://example.org for details."
  }
}
```

- The service returns HTTP 200 with `source_language` and ordered `results`. Each successful result has `language`, `status: "ok"`, `texts`, `provider`, and `models` containing model IDs and resolved revisions. Errors have `status: "error"` and a code of `model_unavailable`, `text_too_long`, or `translation_failed`. Authentication and request validation use HTTP 401 and 422 respectively.
- Supply up to 13 plain-text fields, each up to 10,000 characters, with up to 62,000 characters in total. The service requires a source language and validates Unicode, including rejecting malformed code points and bidi override controls. A model input span over 256 tokens or a translation that reaches the generation limit fails that language. Shorten long sentences to retry.
- Sentence batches preserve line breaks, template placeholders, HTTP(S) and `www.` links, email addresses, common numeric literals and identifiers, and basic markup tokens. Literal spans go around the model, which can reduce grammatical context. Markup token preservation provides no rich-text parsing or sanitization.
- Human review should check names, meaning, punctuation, channel lengths, and language quality, especially for pivot translations. Django reviews translated drafts independently of the existing campaign approval workflow. A translated draft is not yet an active message template or a delivery instruction.

## Translation Studio setup and sample review

Use Docker Desktop with Linux containers, Node.js, and npm. Run the commands below from the repository root in PowerShell unless otherwise noted.

### 1. Configure the environment

Keep your existing root `.env`. If it does not exist, create it.

```powershell
Copy-Item .env.example .env
```

Set the following values in the root `.env`. Keep your existing internal service token if you already configured one.

```dotenv
AI_PROVIDER=mock
AI_SERVICE_URL=http://ai-service:8001
AI_SERVICE_TOKEN=sandesh-ai-service-token-dev-secret
AI_TRANSLATION_PROVIDER=indictrans2
AI_TRANSLATION_CONCURRENCY=1
AI_TRANSLATION_LANGUAGE_TIMEOUT_SECONDS=300
```

`AI_PROVIDER=mock` lets you generate the English test draft without an external API. It is independent of the translation provider. To test the Studio without Hugging Face access, set `AI_TRANSLATION_PROVIDER=mock` instead and skip model provisioning. The Studio labels those results **Mock translation**.

### 2. Provision IndicTrans2 for the real-model test

Sign in to Hugging Face and request access to both [English→Indic 200M](https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M) and [Indic→English 200M](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M). Once access is granted, create a token with read access to both gated repositories. [Hugging Face token settings](https://huggingface.co/settings/tokens)

```powershell
docker compose build ai-service
$env:HF_TOKEN = ([pscredential]::new('hf', (Read-Host 'Hugging Face read token' -AsSecureString))).GetNetworkCredential().Password
docker compose run --rm --no-deps -e HF_TOKEN -e HF_HUB_OFFLINE=0 ai-service python -m app.translation_setup download
Remove-Item Env:HF_TOKEN
docker compose run --rm --no-deps ai-service python -m app.translation_setup verify
```

The checkpoints persist in the `translation_models` volume. The offline check prints results for all supported languages. An HTTP 401 or 403 during provisioning means the token lacks access to at least one repository. A `model_unavailable` result in the offline check means the local checkpoint could not be loaded. The frontend does not need a Hugging Face token.

### 3. Start the services and migrate

```powershell
docker compose up -d --build --wait
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py showmigrations campaigns
```

Confirm that campaign migrations `0004`, `0005`, and `0006_translation_jobs` are marked `[X]`. On a fresh database, create the initial administrator. The command prompts for a password.

```powershell
docker compose exec backend python manage.py seed_masters
docker compose exec backend python manage.py create_initial_admin --email admin@example.test --full-name "Studio Administrator"
```

When you change the translation provider, recreate the services so they both read the same setting.

```powershell
docker compose up -d --force-recreate backend ai-service worker translation-worker
```

### 4. Start the frontend

Open another PowerShell window at the repository root.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

If your backend runs on another port, set `BACKEND_INTERNAL_URL` in `frontend/.env.local` before starting Next.js. The default is `http://localhost:8000`.

### 5. Test translation and review

1. Sign in at [AI Content Studio](http://localhost:3000/ai-studio) as an administrator or campaign manager. Use an existing draft campaign or create one. In **Content**, select the campaign and generate a saved English draft with the mock generation provider. You can then edit it to use the sample below.
2. Open **Translations**, select the English source version, check Hindi, Malayalam, Bengali, and Marathi, and select **Translate**. English appears in the original column. Compare the subject and message, and switch **Preview channel** to inspect channel copy.
3. For a result, enter reviewer notes and click **Needs Changes**. Click **Edit translation**, revise the subject or message while keeping the source placeholders, and click **Save revision**. The new version returns to **Pending review**. Under **Translation versions**, the earlier version retains its decision and notes.
4. Select the new version, enter any final notes, and click **Accept**. Refresh on the Translations tab. Select the same source and translation version in history if needed. Confirm **Accepted**, the notes, and the edited copy are still present.
5. In **Content**, save a new revision of the linked English draft. Return to **Translations** and select the previous English version. Its translations display a stale warning and remain readable. Select the current English version to translate it.

Example source and illustrative Hindi copy for review

| Field | English | Hindi |
| --- | --- | --- |
| Subject | Library hours update | पुस्तकालय के समय में बदलाव |
| Message | Hello {{recipient_name}}. The library opens at 10:00. Details at https://example.org/library. | नमस्कार {{recipient_name}}। पुस्तकालय 10:00 बजे खुलता है। विवरण https://example.org/library पर देखें। |

An owner with `campaigns.create` can translate and revise their own draft. A reviewer needs `campaigns.manage` to save a decision. Accepted translations stay linked to the English version they were reviewed against.

### Translation operations

The original affected four-language draft took about 454 seconds in the local benchmark. Splitting seven fields into 40 spans took about 1 ms, while loading the English→Indic checkpoint took about 11 seconds. The first language alone took about 155 seconds. A client-side timeout could therefore leave FastAPI holding its only inference slot. Translation now runs outside the browser request. The adapter translates identical spans once per language and prevents repeated four-token generation loops while retaining the output-length guard.

On the same draft, the real-model job submitted in 3.2 seconds and saved all four languages in 181.8 seconds. Bengali took 73.0 seconds including a single 24.5-second cold load. The warm Hindi, Malayalam, and Marathi steps took 31.2, 35.2, and 26.6 seconds. Batch preprocessing took 4–125 ms and inference took 3.2–21.7 seconds. Resubmitting the same language set reused all four saved records.

For an existing installation with provisioned checkpoints, keep the model volume and update the root `.env` to use `AI_TRANSLATION_LANGUAGE_TIMEOUT_SECONDS=300` in place of `AI_TRANSLATION_TIMEOUT_SECONDS`. Valid values range from 1 to 600 seconds per language. Normally keep `AI_TRANSLATION_PROVIDER=indictrans2` and `AI_TRANSLATION_CONCURRENCY=1`. Keep the same model provider and revision settings across Django, Celery, and FastAPI. Pin `AI_TRANSLATION_EN_INDIC_REVISION` to the 40-character cached snapshot SHA if jobs should be admitted while FastAPI is temporarily unavailable. With the default alias, Django resolves the SHA through the internal translation profile endpoint before admitting a new job.

```powershell
docker compose up -d --build --wait ai-service backend worker translation-worker
docker compose exec backend python manage.py showmigrations campaigns
docker compose logs -f ai-service translation-worker worker
```

- The Django POST creates or reuses a PostgreSQL job. Celery Beat in `translation-worker` schedules a small dispatcher on the existing `celery` queue every five seconds. The dispatcher places one leased language step on the `translation` queue. Start both workers and run exactly one beat scheduler. The dedicated worker uses concurrency 1 and prefetch 1. The database admits at most 50 active jobs.
- FastAPI checks the language budget during decoding and between batches. The worker allows 30 additional seconds for the HTTP response. It retries a confirmed 503 busy response at most twice (after 5 then 10 seconds). It records timeouts as failed languages, since the remote call may already have run. Expired reservations recover automatically. If a worker died after starting a language, the job records that language as interrupted and proceeds with any remaining work. Retry failed languages explicitly from the Studio to rerun them.
- Logs show model revision, checkpoint load time, span count, preprocessing, inference, postprocessing, and language duration. They omit campaign text and credentials. HTTP health checks report process availability. Model readiness can be checked with the offline verification command.
- In the Studio, select four targets and observe **Queued** and **Running**. Refresh while a language runs and confirm the same job resumes in the UI. The saved languages become available while others run. Resubmit the same language set and source to confirm reuse. To see process recovery in a disposable environment, stop the translation worker while a language is running, restart it, and allow the lease to expire. Completed languages remain saved.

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
- **Translations**, **Personalization**, and **Quality & Review** are available for saved drafts in AI Content Studio. [Complete workflow](ai-studio.md)

The campaign detail **Generate with AI** tab uses the same saved drafts,
editor, history cache, and quota countdown as the studio. A generation already
in progress for a campaign continues when you switch between the two views.
Both views load that result from saved history. The campaign tab also offers
tone and multi-channel controls, plus the existing **Shorten** and **Expand**
actions, which each create a new draft.

The running Django database needs `campaigns.0003_generation_drafts`.
Apply it with `docker compose exec backend python manage.py migrate campaigns`.

## Quality and compliance screening

`POST /v1/quality-check` accepts `X-Service-Token` or `Authorization: Bearer <service-token>`. Django supplies the saved copy and its template placeholder allowlist. The endpoint runs local rules with zero Gemini calls, Redis quota use, or model downloads. See the interactive FastAPI schema at `/docs`.

```json
{
  "language": "en",
  "category": "PUBLIC_AWARENESS",
  "campaign_title": "Library notice",
  "subject": "Saturday opening hours",
  "content": "Hello {{recipient_name}}. Visit the library this Saturday.",
  "variants": [{"channel": "SMS", "content": "Visit the library this Saturday."}]
}
```

The 200 response includes `language`, `policy_fingerprint`, `status`, and `findings`. Each finding includes `code`, `status`, `field`, `reason` and `recommendation`. The overall status is the highest finding severity. `PASS` means the configured checks found no issues. `WARNING` calls for human assessment. `BLOCKED` prevents review submission. Missing or invalid copy can produce a blocking finding. Use the documented field types and maximum input sizes to avoid a 422 request error. The response omits draft excerpts and detected identifiers.

The checks cover required copy, editing markers, placeholder syntax and names, duplicate channels, field and channel length, language scripts, long sentences, verification-sensitive claims, sensitive health or emergency instructions, and possible contact or identity data. Script checks use the 13 SANDESH language codes. They can flag mixed scripts and transliteration and cannot distinguish languages that share a script. Phrase checks use English wording cues. Sensitive categories trigger a separate finding in every language. The service does not verify claims, identify all possible personal data, or provide legal certification.

### Policy configuration

Set the same optional `AI_QUALITY_POLICY` JSON object for Django and FastAPI. Both Compose services read the root `.env`. The default is `{}`. Example `AI_QUALITY_POLICY={"possible_contact_data":"BLOCKED","sms_body_limit":140}`.

| Key | Default |
|---|---|
| `primary_body_limit`, `subject_limit` | 5,000 and 200 characters |
| `email_body_limit`, `sms_body_limit`, `whatsapp_body_limit`, `push_body_limit`, `web_body_limit` | 5,000, 160, 1,024, 100 and 5,000 characters |
| `sentence_word_limit` | 35 words |
| `unsupported_claims`, `sensitive_category`, `possible_contact_data` | `WARNING` |
| `unsafe_health_wording`, `unsafe_emergency_wording`, `possible_identity_data` | `BLOCKED` |

Risk severities accept `WARNING` or `BLOCKED`. Limits must be positive integers within platform bounds defined in `QualityPolicy`. The sentence threshold accepts 5 to 200 words. Length checks use Unicode code points. Rendered lengths can change when a template substitutes placeholder values. Recreate both services after updating the policy. Previous reports remain visible in history. The latest eligible copy needs a fresh check and review under the new policy before it can be used. [Campaign review endpoints](api/campaigns.md#quality-screening-and-content-review)

```bash
docker compose exec ai-service python -m pytest tests/test_content_analysis.py -q
docker compose exec backend python -m pytest apps/campaigns/tests/test_quality_review.py --ds=config.settings.test -q
```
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
