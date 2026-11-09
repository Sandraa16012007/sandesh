# SANDESH — Targeted Messaging Platform

SANDESH is a modular-monolith targeted messaging platform designed for public communication across multiple channels (Email, SMS, WhatsApp, Web Push, Web Broadcast) and 13 Indian languages, with dynamic audience segmentation, privacy-by-design consent tracking, and localized message rendering.

---

## Architecture Overview

- **Frontend**: Next.js 15 (App Router), TypeScript, Tailwind CSS, Redux Toolkit (RTK Query), Axios.
- **Backend API**: Python 3.13, Django 5.1, Django REST Framework, Simple JWT, `drf-spectacular`.
- **Database**: PostgreSQL 16.
- **Queue / Broker**: Redis 7.
- **Background Tasks**: Celery 5.7.
- **Local Email Catcher**: Mailpit (SMTP server + web inspector).

---

## Directory Structure

```text
sandesh/
├── .env.example              # Root Compose environment variables template
├── .gitignore                # Git ignore rules (secrets, venvs, build artifacts)
├── docker-compose.yaml       # Multi-service Compose orchestrator
├── README.md                 # Setup, configuration, and developer guide
├── backend/                  # Django backend service
│   ├── config/               # Project configuration
│   │   ├── settings/         # Split settings (base.py, dev.py, prod.py)
│   │   ├── asgi.py           # ASGI application
│   │   ├── celery.py         # Celery instance & autodiscovery
│   │   ├── urls.py           # Root routing (/api/v1/, Swagger UI, Admin)
│   │   └── wsgi.py           # WSGI application
│   ├── apps/                 # Modular monolith Django applications
│   │   └── core/             # Health checks, custom exceptions, tasks, audit
│   ├── requirements/         # Split Python dependencies
│   │   ├── base.txt          # Production dependencies
│   │   └── dev.txt           # Testing & linting dependencies
│   ├── Dockerfile            # Python 3.13-slim non-root container definition
│   ├── entrypoint.sh         # Startup script (auto-runs migrations for backend)
│   ├── manage.py             # Django CLI
│   ├── pytest.ini            # Pytest configuration
│   └── .env.example          # Backend-specific environment variables template
├── frontend/                 # Next.js App Router application
└── docs/                     # Project documentation & Product Requirements Document
    └── PRD.md
```

---

## Docker Services & Ports

| Service | Container Name | Image | Port Mapping | Purpose |
|---|---|---|---|---|
| `db` | `sandesh-db` | `postgres:16-alpine` | `5432:5432` | Primary relational database |
| `redis` | `sandesh-redis` | `redis:7-alpine` | `6379:6379` | Cache & Celery message broker |
| `mailpit` | `sandesh-mailpit` | `axllent/mailpit:latest` | `8025:8025` (UI)<br>`1025:1025` (SMTP) | Local email inspection UI & SMTP catcher |
| `backend` | `sandesh-backend` | Built from `./backend` | `8000:8000` | Django REST Framework API |
| `worker` | `sandesh-worker` | Built from `./backend` | Internal | Celery asynchronous task worker |

---

## Quickstart & Installation

### 1. Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (v24+ with WSL2 on Windows)
- [Node.js](https://nodejs.org/) (v20+ LTS recommended)

### 2. Environment Configuration
Copy `.env.example` to `.env` in the project root:

```bash
cp .env.example .env
```

Ensure `.env` contains the required development variables:
```env
DJANGO_SETTINGS_MODULE=config.settings.dev
DJANGO_SECRET_KEY=sandesh-dev-secret-key-replace-in-production-min-50-chars-long
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,backend,web
DJANGO_TIME_ZONE=Asia/Kolkata

POSTGRES_DB=sandesh
POSTGRES_USER=sandesh
POSTGRES_PASSWORD=sandesh_dev_password
POSTGRES_HOST=db
POSTGRES_PORT=5432

REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2

EMAIL_HOST=mailpit
EMAIL_PORT=1025
```

> **Note:** `.env` is ignored by `.gitignore` and must never be committed to source control.

### 3. Build and Start Services
Start all infrastructure containers (PostgreSQL, Redis, Mailpit, Django API, Celery Worker):

```bash
docker compose up -d --build
```

Check the health status of all running services:

```bash
docker compose ps
```

All services will show `Up` and `(healthy)`.

---

## Service Endpoints

- **Health Check API**: [http://localhost:8000/api/v1/health/](http://localhost:8000/api/v1/health/)
- **Interactive Swagger UI**: [http://localhost:8000/api/docs/](http://localhost:8000/api/docs/)
- **ReDoc Documentation**: [http://localhost:8000/api/redoc/](http://localhost:8000/api/redoc/)
- **OpenAPI 3.0 Schema**: [http://localhost:8000/api/schema/](http://localhost:8000/api/schema/)
- **Django Admin**: [http://localhost:8000/admin/](http://localhost:8000/admin/)
- **Mailpit Web UI**: [http://localhost:8025/](http://localhost:8025/)

---

## API & Health Check Verification

### Health Check Endpoint
Query the system health endpoint:

```bash
curl -i http://localhost:8000/api/v1/health/
```

Expected JSON response (HTTP `200 OK`):
```json
{
  "status": "ok",
  "database": "ok",
  "redis": "ok",
  "version": "1.0.0"
}
```

*Note: Both `/api/v1/health` and `/api/v1/health/` are supported without redirects.*

### Error Response Format
All non-2xx API errors follow the standard error envelope:
```json
{
  "error": {
    "code": "validation_error",
    "message": "One or more fields are invalid.",
    "details": {
      "field_name": ["Specific error description."]
    }
  }
}
```

---

## Testing Celery Background Worker

To trigger and verify a background task through Celery and Redis:

```bash
docker compose exec backend python manage.py shell -c "from apps.core.tasks import test_celery_task; res = test_celery_task.delay(40, 2); print('Task ID:', res.id); print('Result:', res.get(timeout=10))"
```

View the worker processing logs:

```bash
docker compose logs --tail=25 worker
```

You should see log output indicating task receipt and execution:
```text
Task apps.core.tasks.test_celery_task[...] received
Celery test task ... executed: 40 + 2 = 42
Task apps.core.tasks.test_celery_task[...] succeeded in ...s: {'task_id': '...', 'x': 40, 'y': 2, 'result': 42, 'status': 'SUCCESS'}
```

---

## Running Test Suite and Linters

Run the test suite inside the backend container:

```bash
docker compose exec backend pytest
```

Run the Ruff linter:

```bash
docker compose exec backend ruff check .
```

---

## Common Management Commands

```bash
# View live logs for backend and celery worker
docker compose logs -f backend worker

# Apply database migrations manually (entrypoint runs them automatically)
docker compose exec backend python manage.py migrate

# Create a Django superuser
docker compose exec backend python manage.py createsuperuser

# Access PostgreSQL shell
docker compose exec db psql -U sandesh -d sandesh

# Access Redis CLI
docker compose exec redis redis-cli

# Stop all services
docker compose down

# Stop and wipe persistent database & redis volumes
docker compose down -v
```

---

## Troubleshooting

1. **Port Conflicts**:
   If port 5432 or 6379 is already used by a local PostgreSQL or Redis instance on your host, you can adjust the published host port in `docker-compose.yaml` (e.g. `"5433:5432"`).
2. **Celery Worker Not Processing Tasks**:
   Verify the worker is running and connected with `docker compose ps` and `docker compose logs worker`.
3. **Line Ending Issues on Windows**:
   `entrypoint.sh` is automatically normalized using `sed -i 's/\r$//'` in the Dockerfile to prevent CRLF execution errors.
