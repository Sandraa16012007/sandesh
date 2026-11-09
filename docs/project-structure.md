# SANDESH Project Structure

This document details the file and directory organization across the SANDESH modular monolith platform.

---

## High-Level Architecture

```text
sandesh/
├── .env.example              # Canonical environment template for Docker & backend
├── .gitignore                # Global ignore rules for secrets, builds, and venvs
├── docker-compose.yaml       # Multi-service orchestrator (Postgres, Redis, Mailpit, Django, Celery)
├── README.md                 # Primary project documentation & quickstart
├── docs/                     # Product requirements and technical reference docs
│   ├── PRD.md                # Product Requirements Document
│   ├── installation.md       # Installation guide
│   ├── development-setup.md  # Day-to-day developer workflows & operations
│   └── project-structure.md  # Annotated architecture tree (this document)
├── backend/                  # Django REST Framework modular monolith
└── frontend/                 # Next.js 16 (App Router) frontend application
```

---

## Backend Directory Tree (`backend/`)

```text
backend/
├── Dockerfile                # Multi-stage Python 3.13-slim non-root container
├── entrypoint.sh             # Auto-migrates on boot and executes runtime CMD
├── manage.py                 # Django management CLI
├── pytest.ini                # Pytest configuration
├── apps/                     # Modular monolith functional applications
│   ├── __init__.py
│   └── core/                 # Health checks, system status, exception envelopes, tasks
│       ├── apps.py           # Django AppConfig
│       ├── exceptions.py     # RFC 7807 compliant DRF custom exception handler
│       ├── tasks.py          # Celery background tasks
│       ├── urls.py           # Core route endpoints (/api/v1/health/)
│       ├── views.py          # HealthCheckView (probes DB and Redis connectivity)
│       └── tests/            # Automated test suite
│           ├── test_health.py # Health endpoint unit & integration tests
│           └── test_tasks.py  # Celery task execution tests
├── config/                   # Root Django configuration
│   ├── asgi.py               # ASGI application definition
│   ├── celery.py             # Celery broker & autodiscovery initialization
│   ├── urls.py               # Root URL router (/api/v1/, Swagger UI, Admin)
│   ├── wsgi.py               # WSGI application definition
│   └── settings/             # Environment-split settings
│       ├── base.py           # Shared settings (DB, apps, middleware, JWT)
│       ├── dev.py            # Local development settings (browsable API, debug mode)
│       └── prod.py           # Production hardened settings (SSL, secure cookies)
└── requirements/             # Split Python dependency files
    ├── base.txt              # Production core dependencies
    └── dev.txt               # Testing, linting, and development tools
```

---

## Frontend Directory Tree (`frontend/`)

```text
frontend/
├── .env.local                # Local environment (BACKEND_INTERNAL_URL, NEXT_PUBLIC_*)
├── next.config.ts            # Next.js configuration + API rewrites to Django backend
├── package.json              # Next.js, React 19, Redux Toolkit, Axios, Tailwind CSS
├── tsconfig.json             # TypeScript compiler settings & alias mappings (@/* -> ./*)
├── eslint.config.mjs         # ESLint 9 configuration with Next.js core web vitals
├── app/                      # Next.js App Router root
│   ├── favicon.ico
│   ├── globals.css           # Tailwind v4 theme definitions and brand color tokens
│   ├── layout.tsx            # Root HTML layout with StoreProvider & system fonts
│   ├── not-found.tsx         # Branded 404 error page matching SANDESH design
│   ├── page.tsx              # Root home page (renders dashboard)
│   └── dashboard/
│       └── page.tsx          # Main dashboard view with KPI cards, charts, recent activity
├── api/                      # Reusable API communication layer
│   ├── client.ts             # Axios instance configured with baseURL /api/v1 and credentials
│   ├── health.ts             # System health check service calling GET /api/v1/health/
│   └── index.ts              # API barrel exports
├── components/               # Shared, reusable UI components
│   ├── icons/
│   │   └── index.tsx         # 22 handcrafted SVG icon components matching design
│   ├── layout/
│   │   ├── app-shell.tsx     # Shell uniting responsive sidebar, topbar, and main content
│   │   └── index.ts
│   ├── navigation/
│   │   ├── sidebar.tsx       # Collapsible left navigation with live SystemStatus & user profile
│   │   ├── topbar.tsx        # Top navigation with ⌘K search, 13-language switcher, notification menu
│   │   └── index.ts
│   └── ui/
│       ├── badge.tsx         # Status badges (Approved, Pending, In Review, Draft, Action needed)
│       ├── button.tsx        # Primary, secondary, outline, ghost buttons with active/hover states
│       ├── card.tsx          # Crisp 1px border card containers
│       └── index.ts
├── features/                 # Domain-specific feature modules
│   └── dashboard/
│       └── components/
│           ├── audience-growth-chart.tsx     # SVG cubic bezier area curve with gradient
│           ├── audience-language-chart.tsx   # Multi-colored donut chart with center count & legend
│           ├── audience-state-chart.tsx      # Top-5 state volume distribution progress bars
│           ├── campaign-overview-chart.tsx   # Workflow status vertical bar chart
│           ├── kpi-cards.tsx                 # 5 primary KPI summary cards
│           ├── pending-approvals-card.tsx    # Interactive official approval/rejection actions
│           ├── recent-campaigns-table.tsx    # Category-badged initiatives table with CSV export
│           ├── system-status.tsx             # Live API health status widget in sidebar
│           └── index.ts
├── hooks/                    # Reusable React hooks
│   ├── useHealthStatus.ts    # Polling hook that fetches /api/v1/health/ and syncs with Redux
│   └── index.ts
├── lib/                      # Core libraries, store, and mock data
│   ├── mock-data.ts          # Realistic fallback and visualization data
│   └── store/                # Redux Toolkit store setup
│       ├── index.ts          # Root store, AppDispatch, RootState, typed hooks
│       └── slices/
│           ├── healthSlice.ts # Redux state for live system status
│           └── uiSlice.ts     # UI state (sidebar drawer toggle, toasts)
├── providers/                # Client-side context providers
│   ├── StoreProvider.tsx     # Redux Provider wrapper component
│   └── index.ts
├── public/                   # Static assets served at root
│   └── logo.png              # SANDESH official insignia
├── assets/
│   └── logo.png              # Original logo source file
└── types/                    # Shared TypeScript interfaces
    └── dashboard.ts          # Domain types for KPIs, charts, campaigns, and statuses
```

