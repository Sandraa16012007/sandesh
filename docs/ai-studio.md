# AI Content Studio

## Run the reproducible integration demo

1. Start Docker Desktop or another Docker Engine with Compose v2. From the repository root, run:

   ```bash
   python scripts/studio_demo.py --backend-regression
   ```

2. Read the `PASS` lines and the process exit code. The runner starts its own PostgreSQL, Redis, Django, FastAPI and two Celery workers. It signs in as disposable author, manager and admin accounts, exercises the real HTTP endpoints, checks the Redis quota and removes its containers and data on exit.

The runner uses loopback ports `18000` and `18001`. Use `--api-port` and `--ai-port` if they are occupied. No model downloads, Gemini credentials or repository `.env` are required. Add `--reuse-images` to use existing local `sandesh-backend:latest` and `sandesh-ai-service:latest` images with the checked-out source. The script configures the mock providers even when reusing images. [Verification results](#verification-report)

## Enable live Gemini generation

Keep one `AI_PROVIDER=gemini` entry in the root `.env` and set `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.1-flash-lite`. A repeated provider entry can override the earlier entry. Recreate the AI service after changing its environment.

```powershell
docker compose up -d --no-deps --force-recreate ai-service
Invoke-RestMethod http://localhost:8001/health
```

Health reports the configured provider and Redis connection. Generate a new draft in **Campaign → Generate with AI** to verify Gemini access. The draft preview identifies the model that generated the copy. The app shows separate errors for the local request limit, Gemini project quota, unavailable service, timeout, and API key or model access. Generation makes one upstream attempt with a 15-second SDK timeout. Set `AI_PROVIDER=mock` for deterministic local demos.

## Set up the browser app

1. Copy `.env.example` to `.env` if you are setting up the project for the first time. In the shared environment set `AI_PROVIDER=mock`, `AI_TRANSLATION_PROVIDER=mock`, `AI_SENTIMENT_USE_MODEL=false` and leave `GEMINI_API_KEY` blank. Generate a local `AI_SERVICE_TOKEN` and share it only between Django and FastAPI.
2. Start the development services and apply the migrations:

   ```bash
   docker compose up -d --build --wait backend ai-service worker translation-worker
   docker compose exec backend python manage.py migrate
   docker compose exec backend python manage.py seed_masters
   docker compose exec backend python manage.py createsuperuser
   ```

   Use an existing admin on a populated database. Invite a Communication Team author and a Campaign Manager from **Users**. Open the invitation emails in the local Mailpit UI. Set separate local passwords for the two roles.

3. From `frontend/`, set `NEXT_PUBLIC_ENABLE_MSW=false` in `.env.local`, install dependencies with `npm ci` and start with `npm run dev`. Open `http://localhost:3000/ai-studio`. The frontend uses the Django proxy. Keep service credentials out of frontend configuration.

### Use Postman

Import the [collection](api/sandesh-postman-collection.json) and [local environment](api/sandesh-local.postman_environment.json). Fill credential variables only in your local Postman environment. Use **Authentication → Login** before the Django requests. Set the campaign, draft and review IDs from the previous response when moving between workflows. Keep the AI Service Token local to direct FastAPI requests. The isolated demo is the repeatable option for testing the whole flow without managing credentials manually.

### Before pushing

- Keep real backend and AI credentials in ignored local environment files or your deployment secret store. Sample environment values are for local development. Production requires a dedicated `AI_SERVICE_TOKEN` of at least 32 characters, a separate Django secret, and production host and TLS settings.
- Inspect the staged diff and confirm local `.env`, key files, databases and generated artifacts are absent. The browser only needs the public MSW switch. Provider API keys and the internal service token belong on the servers.

## Verification report

| Deliverable | Result | Evidence |
|---|---|---|
| Generation, regeneration and version history | Pass | The HTTP demo generated with the mock provider, replayed the idempotent request and created a successor. |
| English, Hindi, Malayalam, Bengali and Marathi | Pass | FastAPI returned English identity and four mock Indic results. Django and Celery persisted all four translations. |
| Translation revision and review | Pass | Regression coverage checked saved revisions and stale sources. The HTTP demo checked role permissions and saved acceptance for all four translations. |
| Audience personalization, sentiment and optimization | Pass | The HTTP demo saved a segment variant, reused a sentiment report and saved a local optimization. FastAPI tests checked the mocked Gemini path. |
| Shared Gemini quota | Pass | The demo used two limiter instances on real Redis. The first two attempts consumed the shared allowance, and the third returned a retry window. |
| Quality screening and human decisions | Pass | The HTTP demo exercised privacy blockers, stale findings, request changes, resubmission and approval. FastAPI tests checked risk rules and service-token auth. |
| Studio navigation, reports, comments and audit history | Pass | Vitest exercised saved selection, the review workflow and persisted comments and events. The HTTP demo checked scoped audit records. |
| Template publishing and campaign approval | Pass | The HTTP demo created and linked matching templates for five campaign languages. It checked the language constraint, explicit campaign approval and frozen preview after a template edit. |
| Milestone 1 regression | Pass | 457 Django tests passed on PostgreSQL, including JWT/RBAC, campaigns, segments, templates, audit and approval transitions. |
| API docs and push preparation | Pass | Both OpenAPI exports validated. Postman examples parsed with blank secret values. Tracked and proposed files passed the environment-file and credential-pattern checks. |

The suites passed with 457 Django, 93 FastAPI and 100 frontend tests. Ruff passed for changed Python files. ESLint completed with 23 existing warnings, and TypeScript and the Next.js production build passed.

The verification used mock generation and translation, real PostgreSQL, Redis and Celery, and Vitest for UI interactions. Live Gemini, real IndicTrans2 and sentiment checkpoints, production deployment, and a browser-driven end-to-end run were outside this verification. Delivery is outside Milestone 2 scope.
