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

---

## Authentication & Accounts Module (PRD Section 4.5, 8.2, 9.2, 10.3, 12.1)

- **Custom User Model**: Primary identifier email (case-insensitive & unique), role-based status tracking (`PENDING`, `INVITED`, `ACTIVE`, `DEACTIVATED`), check constraints enforcing roles for active users, and `is_active` status mapping.
- **JWT Architecture**: 15-minute access token in response body, 7-day refresh token stored in an `httpOnly`, `SameSite=Lax`, `Secure` (outside debug) cookie scoped to `/api/v1/auth/`.
- **Security & Throttling**:
  - Per-account lockout after 5 consecutive failed login attempts for 15 minutes.
  - Per-IP DRF throttles: login (5/min), registration (5/hour), `NUM_PROXIES` header parsing for client IP resolution behind Next.js proxy.
  - Token rotation on refresh with immediate blacklisting of stale refresh tokens and invalidation upon logout.
- **Endpoints**:
  - `POST /api/v1/auth/register` (Public registration, creates `PENDING` account, never issues tokens)
  - `POST /api/v1/auth/login` (Email + password authentication, issues access token and sets refresh cookie)
  - `POST /api/v1/auth/refresh` (Rotates refresh cookie and returns new access token)
  - `POST /api/v1/auth/logout` (Blacklists refresh token and clears cookie)

### Frontend Authentication Experience (Hour 3)
- **Two-Panel Layout**: Responsive split design featuring SANDESH introduction, custom SVG community outreach illustration, and 3 key value proposition highlights on the left panel; clean, accessible authentication card on the right panel.
- **Routes & Pages**:
  - `/login`: Email + password authentication with show/hide password, error banners for pending, locked, deactivated, and invalid credentials states.
  - `/register`: Full name, email, optional phone, and password confirmation with real-time requirement indicators (min 10 chars, non-numeric, anti-email similarity).
  - `/pending-approval`: Confirmation state for newly registered accounts awaiting administrator approval.
  - `/forgot-password`: Anti-enumeration password reset dispatch screen with neutral feedback.
  - `/set-password`: Password reset and invitation activation screen with URL parameter validation (`uid`, `token`).
- **State Management & Routing**:
  - In-memory Redux storage for JWT access token (`features/auth/authSlice.ts`); never persisted to `localStorage` or `sessionStorage`.
  - `AuthGate`: Route protection guard ensuring unauthenticated requests to `/dashboard` redirect to `/login?next=<path>`.
  - `AuthBootstrap`: Automatic silent session restore on root layout load via `/api/v1/auth/refresh`.
  - `MSW`: Mock Service Worker handlers for seamless local simulation toggleable via `NEXT_PUBLIC_ENABLE_MSW`.

