# SANDESH — Targeted Messaging Platform

SANDESH (संदेश) is an AI-powered, modular-monolith mass communication and targeted messaging platform designed for public communication across multiple channels (Email, SMS, WhatsApp, Web Push, Web Broadcast) and 13 Indian languages, featuring dynamic audience segmentation, privacy-by-design consent tracking, and localized message rendering.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript 5, Tailwind CSS v4, Redux Toolkit, Axios |
| **Backend API** | Python 3.13, Django 5.1, Django REST Framework, Simple JWT, `drf-spectacular` |
| **Database** | PostgreSQL 16 (with persistent Docker volume) |
| **Queue / Broker** | Redis 7 (broker, result backend, and caching) |
| **Worker** | Celery 5.7 asynchronous task worker |
| **Mail Inspector** | Mailpit (local SMTP catcher & Web UI) |
| **Containerization**| Docker & Docker Compose |

---

## Quickstart

### 1. Configure Environment
Copy `.env.example` to `.env` in the project root:
```bash
cp .env.example .env
```

### 2. Start Backend Infrastructure
Launch PostgreSQL, Redis, Mailpit, Django API, and Celery Worker:
```bash
docker compose up -d --build
```

### 3. Verify System Health
Confirm all services are operational:
```bash
curl http://localhost:8000/api/v1/health/
# Expected: {"status":"ok","database":"ok","redis":"ok","version":"1.0.0"}
```

### 4. Start Frontend Application
Install dependencies and run the Next.js dev server:
```bash
cd frontend
npm install
npm run dev
```

### 5. Access the Dashboard
Open your browser and navigate to:
```
http://localhost:3000/dashboard
```

---

## Service URLs & Ports

| Service | URL | Default Credentials / Purpose |
|---|---|---|
| **Frontend Dashboard** | [http://localhost:3000/dashboard](http://localhost:3000/dashboard) | Next.js communication workspace |
| **Django REST API** | [http://localhost:8000/api/v1/](http://localhost:8000/api/v1/) | Backend REST API root |
| **Interactive API Docs** | [http://localhost:8000/api/docs/](http://localhost:8000/api/docs/) | Swagger UI (OpenAPI 3.0 schema) |
| **ReDoc API Docs** | [http://localhost:8000/api/redoc/](http://localhost:8000/api/redoc/) | ReDoc specification view |
| **Mailpit Email Inspector** | [http://localhost:8025/](http://localhost:8025/) | Inspect sent emails locally |
| **PostgreSQL Database** | `localhost:5432` | User: `sandesh`, DB: `sandesh` |
| **Redis In-Memory Store** | `localhost:6379` | Databases: `0` (cache), `1` (broker), `2` (results) |

---

## Key Development Commands

| Action | Command |
|---|---|
| **Start all Docker services** | `docker compose up -d` |
| **Stop all Docker services** | `docker compose down` |
| **View backend logs** | `docker compose logs backend -f` |
| **View worker logs** | `docker compose logs worker -f` |
| **Apply DB migrations** | `docker compose exec backend python manage.py migrate` |
| **Django management shell** | `docker compose exec backend python manage.py shell` |
| **Frontend dev server** | `cd frontend && npm run dev` |
| **Frontend type check** | `cd frontend && npx tsc --noEmit` |
| **Frontend lint** | `cd frontend && npm run lint` |
| **Frontend production build** | `cd frontend && npm run build` |

---

## Detailed Documentation

For comprehensive guides, refer to the `docs/` directory:
- [Installation Guide](docs/installation.md) — Prerequisites, environment setup, and verification.
- [Development Setup & Operations](docs/development-setup.md) — Workflows, migrations, Celery, and troubleshooting.
- [Project Structure](docs/project-structure.md) — Annotated directory tree of the frontend and backend.
- [Product Requirements Document](docs/PRD.md) — Full product specification and architecture.
