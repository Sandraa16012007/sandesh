# SANDESH Installation Guide

This document covers prerequisites, environment configuration, container orchestration, initial data seeding, and verification steps to deploy SANDESH locally.

---

## 1. Prerequisites

Ensure the following tools are installed and operational on your system:

- **Docker Desktop** (v24.0+ recommended with WSL2 backend on Windows or native Docker on Linux/macOS)
- **Node.js** (v20.0+ LTS recommended, includes `npm`)
- **Git** (v2.30+)
- **Python** (v3.13 optional for host development; container runs Python 3.13-slim)

---

## 2. Clone the Repository

```bash
git clone <repository-url> sandesh
cd sandesh
```

---

## 3. Environment Configuration

### Root / Docker Compose Configuration
Copy the provided `.env.example` template to `.env` in the repository root:

```bash
cp .env.example .env
```

Key environment variables in `.env`:

| Variable | Default Value | Description |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev` | Django settings profile |
| `DJANGO_SECRET_KEY` | `sandesh-dev-secret-key...` | Cryptographic signing secret |
| `DJANGO_DEBUG` | `True` | Debug mode switch |
| `POSTGRES_DB` | `sandesh` | PostgreSQL database name |
| `POSTGRES_USER` | `sandesh` | PostgreSQL username |
| `POSTGRES_PASSWORD` | `sandesh_dev_password` | PostgreSQL user password |
| `POSTGRES_HOST` | `db` | Docker hostname for database service |
| `POSTGRES_PORT` | `5432` | Database port |
| `REDIS_URL` | `redis://redis:6379/0` | Primary Redis connection string |
| `CELERY_BROKER_URL` | `redis://redis:6379/1` | Celery message queue broker |
| `CELERY_RESULT_BACKEND` | `redis://redis:6379/2` | Celery task result storage |
| `EMAIL_HOST` | `mailpit` | Mailpit SMTP server hostname |
| `EMAIL_PORT` | `1025` | Mailpit SMTP capture port |
| `BACKEND_INTERNAL_URL` | `http://localhost:8000` | Target URL for Next.js API rewrites |
| `NEXT_PUBLIC_APP_NAME` | `SANDESH` | Public application display name |

### Frontend Local Environment
Create or verify `frontend/.env.local`:

```bash
# Server-only (used by Next.js rewrites to proxy requests to Django)
BACKEND_INTERNAL_URL=http://localhost:8000

# Public (exposed to browser client)
NEXT_PUBLIC_APP_NAME=SANDESH
```

---

## 4. Starting Docker Services

Start the backend infrastructure (PostgreSQL, Redis, Mailpit, Django API, and Celery Worker):

```bash
docker compose up -d --build
```

Verify all containers are up and reporting healthy:

```bash
docker compose ps
```

Expected containers:
- `sandesh-db`: Up (healthy), port 5432
- `sandesh-redis`: Up (healthy), port 6379
- `sandesh-mailpit`: Up (healthy), ports 8025 (Web UI), 1025 (SMTP)
- `sandesh-backend`: Up (healthy), port 8000
- `sandesh-worker`: Up

---

## 5. Database Migrations & Initial Data

Run migrations inside the running backend container:

```bash
docker compose exec backend python manage.py migrate
```

Seed initial master data (languages, states, districts, occupations, departments):

```bash
docker compose exec backend python manage.py populate_masters
```

Create the initial administrator account:

```bash
docker compose exec backend python manage.py create_initial_admin
```

Default credentials provisioned:
- **Email**: `admin@sandesh.gov.in`
- **Password**: `SandeshAdmin2026!`
- **Role**: `ADMIN`

---

## 6. Starting the Frontend

Install dependencies and start the Next.js development server:

```bash
cd frontend
npm install
npm run dev
```

The Next.js application will start at `http://localhost:3000`.

---

## 7. Verification Checklist

1. **System Health Check**:
   ```bash
   curl http://localhost:8000/api/v1/health/
   ```
   Returns `{"status": "ok", "database": "ok", "redis": "ok", "version": "1.0.0"}`.
2. **Interactive Swagger API Docs**:
   Navigate to `http://localhost:8000/api/docs/` in your browser.
3. **Mailpit Web UI**:
   Navigate to `http://localhost:8025/` to view captured outgoing emails.
4. **SANDESH Frontend Dashboard**:
   Navigate to `http://localhost:3000/dashboard`.
   Verify the sidebar's **SYSTEM STATUS** widget shows live status dots:
   - Application: **Online** (Green)
   - Database: **Connected** (Teal)
   - Redis: **Healthy** (Teal)

---

## 8. Common Windows & WSL2 Troubleshooting

### Docker Named Pipe Permission Denied
- **Symptom**: `permission denied while trying to connect to the docker API at npipe:////./pipe/docker_engine`.
- **Fix**: Open Docker Desktop and ensure the engine has started. Run your terminal or IDE with proper user permissions or restart Docker Desktop from the system tray.

### Port Conflicts
- **5432 (Postgres)**: If a local PostgreSQL instance is running on Windows, stop it (`net stop postgresql-x64-16`) or map `5433:5432` in `docker-compose.yml`.
- **6379 (Redis)**: If a local Redis service is active, stop it or change host port mapping.
- **8000 (Backend API)**: Ensure no other dev server is using port 8000.
- **3000 (Next.js)**: If occupied, Next.js will default to port 3001.

### Next.js Build EPERM on Windows
- **Symptom**: `Error: EPERM: operation not permitted, mkdir '.next/...'`.
- **Fix**: Transient file lock by antivirus or background indexing during webpack multi-threaded prerendering. Delete `.next` folder (`Remove-Item -Recurse -Force .next`) and re-run `npm run build`.
