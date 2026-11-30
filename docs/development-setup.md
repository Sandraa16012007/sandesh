# SANDESH Development Setup & Operations

This document covers day-to-day development workflows, Docker container management, running tests, database migrations, health checking, and troubleshooting.

---

## 1. Daily Development Workflow

```bash
# 1. Start all infrastructure containers
docker compose up -d

# 2. In a separate terminal, run the Next.js frontend dev server
cd frontend
npm run dev

# 3. Access local endpoints:
#    Frontend Dashboard:   http://localhost:3000/dashboard
#    Django API Root:      http://localhost:8000/api/v1/
#    Interactive API Docs: http://localhost:8000/api/docs/
#    FastAPI AI Docs:      http://localhost:8001/docs
#    AI Service Health:    http://localhost:8001/health
#    Mailpit Email UI:     http://localhost:8025/
```

---

## 2. Docker Service Management

### Common Commands

```bash
# Start all services in the background
docker compose up -d

# Stop all services gracefully
docker compose down

# Stop all services and remove named volumes (Warning: resets Postgres DB & Redis)
docker compose down -v

# View real-time logs from all services
docker compose logs -f

# View logs from a specific container
docker compose logs backend -f
docker compose logs worker -f
docker compose logs ai-service -f

# Restart a specific service (e.g. after code changes)
docker compose restart backend
docker compose restart worker
docker compose restart ai-service
```

### Running AI Service Tests
```bash
# Run all AI service tests inside the container
docker compose exec ai-service pytest -v

# Run with coverage report
docker compose exec ai-service pytest --cov=app tests/ -v
```

---

## 3. Database Migrations & Django CLI

All Django commands should be run inside the `sandesh-backend` container:

```bash
# Apply pending migrations
docker compose exec backend python manage.py migrate

# Create new migrations when modifying models
docker compose exec backend python manage.py makemigrations

# Open interactive Django Python shell
docker compose exec backend python manage.py shell

# Create a local administrative superuser
docker compose exec -it backend python manage.py createsuperuser
```

### PostgreSQL Data Persistence
PostgreSQL stores data in the named Docker volume `pgdata`. Even when containers are stopped, rebuilt, or restarted (`docker compose restart db`), database records, schemas, and migrations persist intact.

---

## 4. Background Workers & Celery Tasks

Celery tasks execute inside the `sandesh-worker` container, connected to Redis broker on database `1` and storing results on database `2`.

```bash
# Monitor Celery worker output in real-time
docker compose logs worker -f

# Test Celery task execution via Django shell
docker compose exec backend python manage.py shell -c "from apps.core.tasks import test_celery_task; res = test_celery_task.delay(10, 20); print('Task ID:', res.id, 'Result:', res.get(timeout=5))"
```

### CSV Import Jobs

Audience CSV imports run through the `audience.process_import_job` Celery task and
report progress on the `ImportJob` record. Relevant settings (`.env`, all
optional):

| Variable | Default | Purpose |
|---|---|---|
| `IMPORT_EXECUTION_MODE` | `celery` | `celery` dispatches to the worker; `sync` processes inside the request (useful for free hosting or tests) |
| `IMPORT_SYNC_FALLBACK` | `True` | When the broker is unreachable in `celery` mode, process in-process instead of failing the upload |
| `IMPORT_MAX_ROWS` | `10000` | Maximum data rows per file |
| `IMPORT_MAX_FILE_MB` | `5` | Maximum file size |
| `IMPORT_CHUNK_SIZE` | `500` | Rows per insert transaction |

```bash
# Watch import processing in the worker
docker compose logs worker -f

# Run the import test suite (includes a real 10,000-row acceptance import)
docker compose exec backend pytest apps/audience/tests/test_imports.py -q

# Show the 10,000-row acceptance timing
docker compose exec backend pytest apps/audience/tests/test_imports.py -q -s -k ten_thousand
```

---

## 5. Health Check & Monitoring

The health check view (`GET /api/v1/health/`) verifies:
1. **Django Web Application**: Returns `200 OK` when healthy.
2. **PostgreSQL**: Performs a live `SELECT 1;` query against the database.
3. **Redis**: Sends a `PING` command to the Redis server.

### Direct Backend Check
```bash
curl http://localhost:8000/api/v1/health/
# Output: {"status":"ok","database":"ok","redis":"ok","version":"1.0.0"}
```

### Frontend Proxy Check (Through Next.js Rewrite)
```bash
curl http://localhost:3000/api/v1/health/
# Proxied seamlessly through Next.js rewrite in next.config.ts
```

### Dashboard Live Widget
The sidebar contains a **SYSTEM STATUS** widget that automatically polls the health endpoint every 30 seconds and renders:
- Application: `Online` (Green dot)
- Database: `Connected` (Teal dot)
- Redis: `Healthy` (Teal dot)
- A manual retry button `↻` allows on-demand status refreshes without page reloads.

---

## 6. API Modes: Real Backend vs Mock Development

SANDESH supports two API consumption modes:

### Real Backend Mode (Default for Integration and Production)
- Next.js rewrites all client requests to `/api/v1/:path*` to `http://localhost:8000/api/v1/:path*` via `next.config.ts`.
- The frontend shares the Django session via in-memory access tokens, Authorization Bearer headers, and `httpOnly` secure refresh cookies.
- Real database records, live segment evaluations, and campaign approval snapshots are used across all pages.
- MSW is automatically disabled, and any leftover Service Worker registrations in the browser are cleanly unregistered by `MSWProvider`.

### Mock Development Mode (Explicit Option)
- To run the frontend independently without a running backend, enable MSW:
  ```bash
  # frontend/.env.local
  NEXT_PUBLIC_ENABLE_MSW=true
  ```
- Mock Service Worker will intercept browser requests to `/api/v1/*` with in-memory fixture handlers in `frontend/api/mocks/`.
- To return to real backend integration, remove or set `NEXT_PUBLIC_ENABLE_MSW=false` and refresh the browser.

---

## 7. Frontend Commands & Quality Checks

For the isolated Milestone 2 integration run, execute `python scripts/studio_demo.py --backend-regression` from the repository root. The runner starts a temporary PostgreSQL, Redis, Django, FastAPI and Celery stack with mock providers and random test credentials. See [setup and verification report](ai-studio.md).

```bash
cd frontend

# Run development server with Hot Module Replacement (Turbopack)
npm run dev

# Run type check (TypeScript compiler)
npx tsc --noEmit

# Run ESLint validation
npm run lint

# Build production bundle with Webpack
npm run build

# Start production server locally
npm run start
```

---

## 7. Troubleshooting Common Issues

### 1. `EPERM: operation not permitted` on Windows Builds
- **Cause**: Windows file-lock transient collision during Next.js cache generation.
- **Fix**: Re-run the build command or run outside isolated sandbox environments (`npm run build`).

### 2. Port Collisions (e.g., 5432 or 8000 already in use)
- **Cause**: Local PostgreSQL or Django servers already running on the host.
- **Fix**: Stop the conflicting host process or adjust the host-side port binding in `docker-compose.yaml` (e.g. `"5433:5432"`).

### 3. Backend Unreachable from Frontend
- **Check**: Verify `BACKEND_INTERNAL_URL` in `frontend/.env.local` points to `http://localhost:8000`.
- **Check**: Verify `docker compose ps` shows `sandesh-backend` is in an `Up (healthy)` state.
- **Check**: Check container logs with `docker compose logs backend --tail 50`.

### 4. Celery Worker Disconnected
- **Check**: Ensure `sandesh-redis` container is healthy (`docker compose ps`).
- **Fix**: Restart the worker container: `docker compose restart worker`.

