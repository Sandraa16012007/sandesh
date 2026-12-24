# SANDESH Project Structure

This document details the file and directory organization across the SANDESH modular monolith platform as of Milestone 1.

---

## High-Level Architecture

```text
sandesh/
├── .env.example              # Canonical environment template for Docker & backend
├── .gitignore                # Global ignore rules for secrets, builds, and venvs
├── docker-compose.yaml       # Multi-service orchestrator (Postgres, Redis, Mailpit, Django, Celery)
├── README.md                 # Primary project documentation & quickstart
├── .github/
│   └── workflows/
│       └── ci.yml            # CI: Backend pytest + Ruff, Frontend lint + tsc + test + build
├── docs/                     # Product requirements and technical reference docs
│   ├── PRD.md                # Product Requirements Document
│   ├── installation.md       # Installation guide & troubleshooting
│   ├── development-setup.md  # Day-to-day developer workflows & operations
│   ├── project-structure.md  # Annotated architecture tree (this document)
│   ├── architecture.md       # Architectural deep-dive & integration flows
│   ├── known-limitations.md  # Master data, external service limits, Milestone 2+ scope
│   ├── distribution-delivery.md # Demo commands, browser walkthroughs, and delivery verification
│   ├── ai-service.md         # Milestone 2 Phase 1: AI Service, Gemini & Rate Limiter guide
│   └── api/                  # OpenAPI spec, Postman collection & endpoint docs
├── ai-service/               # FastAPI AI & multilingual service (Milestone 2)
│   ├── Dockerfile            # Python 3.12-slim non-root container with curl healthcheck
│   ├── requirements.txt      # FastAPI, google-genai, Redis, Pydantic, pytest
│   ├── app/                  # Application code
│   │   ├── main.py           # FastAPI entrypoint, OpenAPI metadata, exception handling
│   │   ├── config.py         # Pydantic BaseSettings environment configuration
│   │   ├── security.py       # Inter-service token authentication (X-Service-Token / Bearer)
│   │   ├── limiter.py        # Atomic Redis Lua sliding window rate limiter (2 req / 60s)
│   │   ├── schemas/          # Pydantic request/response schemas (generation, health)
│   │   ├── prompts/          # Public-sector prompts & placeholder definitions
│   │   ├── providers/        # LLM provider adapters (MockProvider, GeminiProvider)
│   │   └── routers/          # API routers (/health, /v1/generate)
│   └── tests/                # Automated pytest suite (validation, security, rate limit, mocks)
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
│   ├── accounts/             # Authentication, User management, RBAC, profile, password reset
│   │   ├── models.py         # User, UserRole, UserStatus, PasswordHistory
│   │   ├── permissions.py    # Fine-grained permission classes & code definitions
│   │   ├── services.py       # Auth workflows, invite tokens, lockout, password validation
│   │   ├── serializers.py    # JWT, profile, invite, approval serializers
│   │   ├── views.py          # Auth endpoints & User admin ViewSet
│   │   └── tests/            # Auth, model, permission, profile & user management tests
│   ├── audit_logs/           # Append-only immutable security audit log
│   │   ├── models.py         # AuditLog model with client IP, UA, actor, JSON changes
│   │   ├── services.py       # record_audit_event() service
│   │   └── views.py          # Paginated, filterable audit log reader
│   ├── core/                 # Health checks, system status, exception envelopes, tasks
│   │   ├── exceptions.py     # RFC 7807 compliant DRF custom exception handler
│   │   ├── views.py          # HealthCheckView & live DashboardSummaryView
│   │   └── tests/            # Health, tasks, and dashboard metrics tests
│   ├── masters/              # Reference master data (13 languages, states, districts, occupations)
│   │   ├── models.py         # Language, State, District, Occupation
│   │   └── management/       # populate_masters seed command
│   ├── organizations/        # Organization and Department hierarchy
│   │   └── models.py         # Organization, Department (nested self-FK)
│   ├── audience/             # Audience members, multi-channel consent, CSV bulk import
│   │   ├── models.py         # AudienceMember, AudienceImport, ImportErrorLog
│   │   ├── services.py       # Chunked CSV processor, E.164 phone & age validators
│   │   ├── tasks.py          # Celery async CSV import worker
│   │   └── views.py          # Audience CRUD, search, filters & import wizard APIs
│   ├── segments/             # Dynamic audience segment rule engine
│   │   ├── models.py         # Segment model with JSON rules and cached last_count
│   │   ├── services.py       # Rule evaluation engine, demographic & location query builder
│   │   └── views.py          # Segment CRUD, preview, members sampling, recount
│   ├── campaigns/            # Multi-channel campaigns with approval state machine
│   │   ├── models.py         # Campaign, CampaignStatusLog, CampaignTemplate linkage
│   │   ├── services.py       # Atomic state transitions, submission guards, snapshots
│   │   └── views.py          # Campaign CRUD, submit, approve, reject, revert, template link
│   └── templates/            # Multilingual message templates & placeholder engine
│       ├── models.py         # MessageTemplate (category, language, channel hint, subject, content)
│       ├── services.py       # Deterministic placeholder parser (10 placeholders), preview resolver
│       └── views.py          # Template CRUD, duplicate, activate/deactivate, preview
├── config/                   # Root Django configuration
│   ├── asgi.py / wsgi.py     # ASGI/WSGI entrypoints
│   ├── celery.py             # Celery broker & autodiscovery
│   ├── urls.py               # Root URL router (/api/v1/, Swagger UI, Admin)
│   └── settings/             # base.py, dev.py, prod.py, local.py
└── requirements/             # base.txt, dev.txt, local.txt
```

---

## Frontend Directory Tree (`frontend/`)

```text
frontend/
├── next.config.ts            # Next.js 16 configuration with /api/v1 backend rewrites
├── package.json              # Next.js 16, React 19, Redux Toolkit, Axios, Tailwind CSS v4
├── tsconfig.json             # TypeScript configuration
├── eslint.config.mjs         # ESLint configuration
├── app/                      # App Router routes
│   ├── layout.tsx            # Root layout with StoreProvider, MSWProvider, AuthBootstrap
│   ├── page.tsx              # Root landing redirect
│   ├── login/                # Authentication login page
│   ├── register/             # User self-registration
│   ├── forgot-password/      # Password reset request
│   ├── set-password/         # Token-based password set/reset
│   ├── pending-approval/     # Awaiting admin approval holding screen
│   ├── 403/                  # Forbidden access page
│   ├── dashboard/            # Executive & operational dashboard
│   ├── users/                # User management table & invite modal (Admin only)
│   ├── audience/             # Audience directory & contact management
│   │   ├── import/           # CSV import wizard (upload, column mapping, dry run)
│   │   └── imports/          # Import history and error report download
│   ├── segments/             # Audience segment library (Active & Archived tabs)
│   │   ├── new/              # Segment builder with live preview
│   │   └── [id]/             # Segment details, recount, sample members
│   │       └── edit/         # Segment editor with rule loader
│   ├── campaigns/            # Campaigns library (Status filters & search)
│   │   ├── create/           # Multi-step campaign creation wizard
│   │   └── [id]/             # Campaign detail: Overview & Templates tabs
│   │       └── edit/         # Draft-only campaign editor
│   ├── templates/            # Multilingual message template library
│   │   ├── new/              # Two-column template creator with live preview
│   │   └── [id]/             # Template editor with placeholder insertion palette
│   └── audit-logs/           # Security audit event explorer
├── api/                      # Strongly-typed API client services
│   ├── client.ts             # Axios instance with auth headers, refresh interceptor, credentials
│   ├── auth.ts / users.ts    # Authentication & user admin APIs
│   ├── audience.ts           # Audience CRUD, masters & import APIs
│   ├── segments.ts           # Segment CRUD, preview & recount APIs
│   ├── campaigns.ts          # Campaign CRUD, transitions & template linking APIs
│   ├── templates.ts          # Message template CRUD, duplicate & preview APIs
│   └── dashboard.ts          # Dashboard summary metrics API
├── components/               # Shared design system components
│   ├── auth/                 # AuthGate (route gate) and Can (permission-based render)
│   ├── icons/                # Handcrafted SVG icons matching SANDESH design palette
│   ├── layout/               # AppShell, Topbar, Sidebar with live system health indicators
│   └── ui/                   # Button, Badge, Card, Modal, Input controls
├── features/                 # Domain-specific modules with state, hooks, and sub-components
│   ├── auth/                 # authSlice, token management, session bootstrap
│   ├── users/                # User tables, row actions, confirm dialogs
│   ├── audience/             # Audience list, filters, CSV upload stepper
│   ├── segments/             # RuleEditor, SegmentPreviewPanel, MultiSelect
│   ├── campaigns/            # CampaignForm, CampaignTemplatesTab, StatusBadge
│   └── templates/            # TemplateList, TemplateEditor, live preview panel
└── types/                    # Domain TypeScript definitions (auth, audience, segments, campaigns, templates)
```
