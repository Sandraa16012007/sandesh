# SANDESH — Targeted Messaging Platform

SANDESH (संदेश) is an AI-powered, modular-monolith mass communication and targeted messaging platform designed for public communication across multiple channels (Email, SMS, WhatsApp, Web Push, Web Broadcast) and 13 Indian languages, featuring dynamic audience segmentation, privacy-by-design consent tracking, and localized message rendering.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript 5, Tailwind CSS v4, Redux Toolkit, Axios |
| **Backend API** | Python 3.13, Django 5.1, Django REST Framework, Simple JWT, `drf-spectacular` |
| **AI Service** | Python 3.12, FastAPI, Pydantic v2, `google-genai` (Gemini), Redis sliding window rate limiter |
| **Database** | PostgreSQL 16 (with persistent Docker volume) |
| **Queue / Broker** | Redis 7 (broker, result backend, caching, and AI rate limiting) |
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
| **FastAPI AI Docs** | [http://localhost:8001/docs](http://localhost:8001/docs) | Swagger UI for AI Service |
| **FastAPI AI Health** | [http://localhost:8001/health](http://localhost:8001/health) | AI Service & Redis health status |
| **ReDoc API Docs** | [http://localhost:8000/api/redoc/](http://localhost:8000/api/redoc/) | ReDoc specification view |
| **Mailpit Email Inspector** | [http://localhost:8025/](http://localhost:8025/) | Inspect sent emails locally |
| **PostgreSQL Database** | `localhost:5432` | User: `sandesh`, DB: `sandesh` |
| **Redis In-Memory Store** | `localhost:6379` | Databases: `0` (cache), `1` (broker), `2` (results), `3` (AI rate limiter) |

---

## Key Development Commands

| Action | Command |
|---|---|
| **Start all Docker services** | `docker compose up -d` |
| **Stop all Docker services** | `docker compose down` |
| **View backend logs** | `docker compose logs backend -f` |
| **View worker logs** | `docker compose logs worker -f` |
| **View AI service logs** | `docker compose logs ai-service -f` |
| **Run AI service tests** | `docker compose exec -T -e AI_PROVIDER=mock -e AI_TRANSLATION_PROVIDER=mock -e AI_SENTIMENT_USE_MODEL=false ai-service python -m pytest -q` |
| **Apply DB migrations** | `docker compose exec backend python manage.py migrate` |
| **Django management shell** | `docker compose exec backend python manage.py shell` |
| **Frontend dev server** | `cd frontend && npm run dev` |
| **Frontend type check** | `cd frontend && npx tsc --noEmit` |
| **Frontend lint** | `cd frontend && npm run lint` |
| **Frontend production build** | `cd frontend && npm run build` |

---

## Detailed Documentation

For comprehensive guides, refer to the `docs/` directory:
- [Installation Guide](docs/installation.md) — Prerequisites, environment setup, database migrations, and verification.
- [AI Service & Gemini Guide](docs/ai-service.md) — Architecture, rate limiting, provider adapters, prompts, and operations for AI infrastructure.
- [Development Setup & Operations](docs/development-setup.md) — Workflows, real vs mock API modes, Celery, and troubleshooting.
- [System Architecture](docs/architecture.md) — Architecture diagrams, authentication lifecycle, CSV import, and campaign approval flows.
- [Project Structure](docs/project-structure.md) — Annotated directory tree of the frontend and backend applications.
- [Distribution & Delivery Guide](docs/distribution-delivery.md) — Local setup, multilingual templates, single approval, delivery, feedback links, and dashboard analytics.
- [Known Limitations](docs/known-limitations.md) — Incomplete master data, host OS considerations, and deferred features.
- [Product Requirements Document](docs/PRD.md) — Full product specification and architecture.

## Delivery and engagement

Email dispatch supports local Mailpit and allowlisted Brevo. SMS, WhatsApp and Push use simulators. The dashboard reads persisted audience, campaign and template records, and shows recent delivery and engagement metrics from the analytics API, while `/analytics` provides date-wise, campaign-wise, channel, language, and sentiment breakdowns. **Integrations** lives under **Administration** in the sidebar (alongside **Users**), and AI content generation omits the `{{department}}` placeholder. Administrators see the full pending registration count.

Local Mailpit campaign email uses `campaigns@sandesh.com` and includes a seven-day response link when engagement is enabled. The local environment example points links at the frontend on port 3000. In Distribution, **Send in English anyway** uses approved English copy for eligible recipients who lack compatible copy in their preferred language, and **Approved language previews** lets authorized dispatchers edit the final copy before delivery (syncing the linked template when editing the primary language). [Configuration and test steps](docs/distribution-delivery.md#test-tracking-and-english-fallback-in-mailpit)

---

## AI Content Generation

SANDESH integrates an isolated generative AI microservice (`ai-service`) with the core Django backend and Next.js frontend to assist campaign managers in authoring targeted public communication.

### Architecture & Capabilities
- **FastAPI Generative Service (`ai-service`)**: Independent Dockerized container communicating over internal network with service-token authentication (`X-Service-Token`).
- **Provider adapters** support live campaign drafts with Gemini 3.1 Flash-Lite and deterministic copy in explicit mock mode. [Configure and troubleshoot live generation](docs/ai-studio.md#enable-live-gemini-generation)
- **Atomic Sliding Window Rate Limiter**: Redis Lua script enforcing a global safety limit of **2 Gemini API attempts per rolling 60 seconds** (preventing free-tier exhaustion).
- **Campaign AI Endpoint (`POST /api/v1/campaigns/{id}/generate`)**:
  - Gated by `campaigns.create` / `campaigns.manage` permissions and creator ownership.
  - Allowed **strictly for `DRAFT` status campaigns** (rejects non-drafts with HTTP 400).
  - Sends the campaign brief and target segment name. Audience member records are excluded.
  - Returns structured multi-channel variants (Subject, Email, SMS, WhatsApp) with extracted placeholders (`{{recipient_name}}`, `{{district}}`, etc.).
  - Preserves immutable audit trails with action `campaign.ai_generate`.
  - Saves generated copy as a draft version with author and prompt provenance. Campaign users can list, retrieve, revise and explicitly regenerate saved versions through the [Campaign API](docs/api/campaigns.md#saved-ai-draft-versions).
  - Supports optional idempotency keys on draft writes and English prompt templates for awareness, announcements, emergencies, education and organizational updates.
  - Apply migration `campaigns.0003_generation_drafts` with `docker compose exec backend python manage.py migrate`.
- **AI Content Studio (`/ai-studio`)**:
  - Open from the sidebar or use **Open AI Content Studio** on a campaign detail page to preselect that campaign.
  - Choose a content type and channel hint, add optional instructions, and generate a saved draft. Use version history to review past drafts, edit the current version (including removing placeholders), or use **Shorten**, **Expand**, or **Regenerate**.
  - The studio loads saved drafts without spending Gemini quota. Generation pauses when Gemini returns a quota limit, and manual revision remains available for editable drafts.
  - See the [Day 2 studio guide](docs/ai-service.md#62-ai-content-studio-ai-studio) and [sample draft lineage](frontend/features/ai-studio/fixtures/generated-content.json).
- **Campaign AI panel (`/campaigns/[id]`)**:
  - The **Generate with AI** tab uses the studio's saved drafts, version history, and editor for that campaign.
  - The tab also provides tone selection, multi-channel selection, and **Shorten** and **Expand** actions.

## Local Translation

The AI service translates with AI4Bharat IndicTrans2 on CPU. The campaign API translates saved English draft titles, subjects, bodies, and channel variants into Hindi, Malayalam, Bengali, and Marathi. It stores successful results against the source version for human review, reuses those results on retry, and flags them when the draft changes. Translation runs independently of the Gemini generation provider.

Apply the campaign migrations and provision the two gated model snapshots once per Docker cache volume. For setup, offline verification, and limits, see the [AI service translation guide](docs/ai-service.md#local-translation-backend). For the API contract, see [Draft translations](docs/api/campaigns.md#draft-translations).

Day 3 Phase 2 adds the **Translations** tab to AI Content Studio. Select an English source version, translate into several languages, and compare or revise the primary and channel copy. Campaign managers can accept a revision or request changes with reviewer notes. See the [Studio setup and sample review](docs/ai-service.md#translation-studio-setup-and-sample-review) for a complete walkthrough.

Translation runs as durable background jobs through the dedicated `translation-worker` Compose service. Apply campaign migration `0006_translation_jobs` and recreate the AI service to switch off auto-reload. The Studio resumes job progress after refresh. See [translation operations](docs/ai-service.md#translation-operations).

## Audience personalization

Campaign editors can create audience-specific versions of a saved English draft for up to ten active segments in one request. The local engine adapts the tone, wording, and presentation using coarse audience groups. Each version records the exact source revision, segment, and rules used. Local personalization works with either generation provider and uses zero Gemini quota.

Rebuild Django and FastAPI, then apply campaign migration `0007_audience_personalization`. This phase is available through the campaign API. See the [setup and API example](docs/api/campaigns.md#draft-personalizations).

### Sentiment and tone optimization (Day 4 Phase 2)

Open **AI Content Studio → Personalization** to create audience variations, inspect translations, and analyze saved English, Hindi, Malayalam, Bengali, or Marathi copy. The workspace shows sentiment with its limitations, five separately explained tone signals, and suggested edits. Campaign editors can save `OPTIMIZED` versions and compare them with the copy they started from. Reports are for human review and carry no approval decision.

Apply migration `0008_content_tone_optimization`. Provision the pinned multilingual model once for native-language sentiment inference. The local rules also run without model weights. See the [setup, model evaluation and limitations](docs/ai-service.md#sentiment-and-tone-optimization) and the [API contract](docs/api/campaigns.md#copy-analysis-and-optimization).

## Quality, compliance and content approval

The campaign API screens saved AI copy locally and stores the findings against the exact version. Campaign editors submit checked copy for review (including **Submit anyway** when quality checks are blocked, recorded in audit history). Campaign managers and admins decide whether that version can be approved (including approving blocked checks with audit logging) and linked as a message template. Campaign submission and approval remain explicit steps. The frontend uses Plus Jakarta Sans throughout, with script fallbacks for multilingual copy.

1. Rebuild and start the backend and AI service with `docker compose up -d --build backend ai-service`.
2. Apply migration `0009_content_review` with `docker compose exec backend python manage.py migrate`. For a fresh database, run `docker compose exec backend python manage.py seed_masters` to populate template languages.
3. Use the [campaign quality and review API](docs/api/campaigns.md#quality-screening-and-content-review). Defaults work without an API key or model download. Optional policy settings and test commands are in the [AI service guide](docs/ai-service.md#quality-and-compliance-screening).

### Final integration and demonstration (Day 5 Phase 2)

Open **AI Content Studio → Quality & Review** to screen a saved version, submit it for human review, record a decision and link approved copy to the campaign’s templates. Apply all migrations, including `templates.0002_requires_content_review`. Run `python scripts/studio_demo.py --backend-regression` for the isolated HTTP workflow and PostgreSQL regression suite. [Setup](docs/ai-studio.md) · [Pass/fail report](docs/ai-studio.md#verification-report)

---

## Authentication & Accounts Module (PRD Section 4.5, 8.2, 9.2, 10.3, 12.1)

- **Custom User Model**: Primary identifier email (case-insensitive & unique), role-based status tracking (`PENDING`, `INVITED`, `ACTIVE`, `DEACTIVATED`), check constraints enforcing roles for active users, and `is_active` status mapping.
- **JWT Architecture**: 15-minute access token in response body, 7-day refresh token stored in an `httpOnly`, `SameSite=Lax`, `Secure` (outside debug) cookie scoped to `/api/v1/auth/`.
- **Security & Throttling**:
  - Per-account lockout after 5 consecutive failed login attempts for 15 minutes; successful login resets the counter.
  - Per-IP DRF throttles: login (5/min), registration (5/hour), forgot password (5/hour), general authenticated API (120/min/user).
  - Reverse proxy handling: `NUM_PROXIES` and `get_client_ip` extract the real client IP address from `X-Forwarded-For` behind the Next.js rewrite.
  - Password validators: minimum 10 characters, not common, not entirely numeric, and not similar to email/full name.
  - Token timeouts: 1 day for password resets, 3 days for invitations (PRD Section 12.1); strictly single-use and invalidated immediately upon password creation.
  - Token rotation on refresh with immediate blacklisting of stale refresh tokens and invalidation upon logout or deactivation.
  - Anti-enumeration: uniform 202 response for forgot-password requests regardless of email existence or status.
- **Endpoints**:
  - `POST /api/v1/auth/register` (Public registration, creates `PENDING` account, never issues tokens)
  - `POST /api/v1/auth/login` (Email + password authentication, issues access token and sets refresh cookie)
  - `POST /api/v1/auth/refresh` (Rotates refresh cookie and returns new access token)
  - `POST /api/v1/auth/logout` (Blacklists refresh token and clears cookie)
  - `GET /api/v1/auth/me` (Authenticated profile endpoint returning user profile and complete permissions array)
  - `PATCH /api/v1/auth/me` (Updates user profile: full name, phone, designation; email, role, department remain read-only)
  - `POST /api/v1/auth/change-password` (Authenticated password change requiring current password; invalidates other sessions)
  - `POST /api/v1/auth/forgot-password` (Public password reset request with uniform 202 response)
  - `POST /api/v1/auth/set-password` (Public password setup for invitations and resets; transitions `INVITED` to `ACTIVE`)

---

## Role-Based Access Control (RBAC) Module (PRD Section 6.1–6.4, 10.3, 10.6, 12.1)

- **Central Permission Definitions**: 16 PRD permission codes defined centrally in `apps.accounts.permissions.PermissionCode` (`dashboard.view`, `users.manage`, `org.manage`, `audit.view`, `audience.view`, `audience.write`, `audience.delete`, `audience.import`, `segments.view`, `segments.write`, `campaigns.view`, `campaigns.create`, `campaigns.manage`, `templates.view`, `templates.write`, `templates.manage`).
- **Exact Role-to-Permission Mapping (PRD 6.4)**:
  - `ADMIN` (16 permissions): Full platform governance, user management, audit logs, audience CRUD + import, segments, campaigns (sole role for campaign approval, rejection, revert, and cancellation), templates, and analytics.
  - `CAMPAIGN_MANAGER` (11 permissions): Audience management, segment authoring, campaign draft/template/delivery management (all channels), template management, and analytics.
  - `COMMUNICATION_TEAM` (7 permissions): Content authoring (campaign drafts & templates), Email/SMS delivery scheduling and retry on approved campaigns, read-only access to audience and segments with automated contact-data masking, and analytics (`/analytics`).
- **Reusable DRF Permission Classes**:
  - `HasPermission`: Denies by default unless user is active, authenticated, and possesses all view-declared permission codes.
  - `RequirePermission(code)`: Factory creating individual DRF permission classes (e.g. `HasUsersManage`, `HasDashboardView`, `HasAudienceWrite`).
  - Role-specific classes: `IsAdminRole`, `IsCampaignManagerRole`, `IsCommunicationTeamRole`.
- **Immediate Deactivation Rejection**: Custom `SANDESHJWTAuthentication` loads user status directly from PostgreSQL on every request. Deactivated accounts (`status = DEACTIVATED`) are rejected immediately with HTTP 403 (`account_deactivated`) on their next request even if their JWT access token is unexpired.
- **Dynamic Role Resolution**: Permissions are evaluated dynamically against the user's database role without storing stale permission claims in the JWT. Changing a user's role takes effect immediately across all requests with the existing token.
- **Contact Data Masking (PRD 6.4 & 10.7)**:
  - Implemented at the serializer (`ContactMaskingSerializerMixin`) and service (`mask_contact_data`, `mask_email`, `mask_phone`) level.
  - Automatically masks recipient email (`a***@example.org`) and phone (`+91 98******10`) for `COMMUNICATION_TEAM` users while preserving unmasked data for `ADMIN` and `CAMPAIGN_MANAGER`. Configurable via `MASK_PII_FOR_COMM_TEAM`.
- **Testing**:
  - Parametrized test suite (`apps/accounts/tests/test_permissions.py`) testing every permission code x all 3 roles, protected endpoints x roles x anonymous access, role changes, immediate deactivation, and masking (128 total backend tests passing).

---

## Administrator User Management Module (PRD Section 6.1–6.4, 7.1, 9.2, 10.4)

- **Endpoints & Operations (Guarded by `users.manage`)**:
  - `GET /api/v1/users`: Server-side pagination (`page`, `page_size` up to 100), full-text search (`search` across `full_name` and `email`), role filter (`role`), status filter (`status`), and ordering.
  - `POST /api/v1/users`: Admin invitation creating an `INVITED` user with unusable password, generating a secure one-time token, and sending an invitation email with setup link `/set-password?uid=<uid>&token=<token>`. In `DEBUG`, includes `invite_link` in response.
  - `GET /api/v1/users/{id}`: Detailed user profile including `department`, `invited_by`, `approved_by`, `approved_at`, `status`, `deactivation_reason`, and complete permissions array.
  - `PATCH /api/v1/users/{id}`: Updates `full_name`, `phone`, `designation`, `department`, and `role` subject to self-protection and last-admin guards.
  - `POST /api/v1/users/{id}/approve`: Approves a `PENDING` registration (`PENDING → ACTIVE`), assigns requested role, records approver metadata, and dispatches approval email.
  - `POST /api/v1/users/{id}/reject`: Rejects a `PENDING` registration (`PENDING → DEACTIVATED`) with optional reason.
  - `POST /api/v1/users/{id}/deactivate`: Deactivates an account (`ACTIVE/INVITED → DEACTIVATED`) with required reason, blacklists outstanding refresh sessions, and triggers immediate block on the user's next API request.
  - `POST /api/v1/users/{id}/activate`: Reactivates an account (`DEACTIVATED → ACTIVE`), clears deactivation reason and reset counters.
  - `POST /api/v1/users/{id}/resend-invite`: Resends invitation email with a fresh token (strictly for `INVITED` users).
  - `POST /api/v1/users/{id}/reset-password`: Sends an administrative password reset email with secure token.
  - `POST /api/v1/auth/set-password`: Public one-time password activation endpoint for invitations and password resets (`INVITED → ACTIVE`), with immediate token invalidation.
- **Security & Transition Guards (PRD 6.2)**:
  - **Self-Protection**: Administrators cannot deactivate themselves or change their own role.
  - **Last-Admin Protection**: Cannot deactivate or demote the last active Administrator.
  - **Single-Use Tokens**: Invitation and reset tokens expire immediately upon password creation.
  - **Immediate Session Revocation**: Deactivation blacklists refresh tokens in SimpleJWT and causes the custom `SANDESHJWTAuthentication` to reject subsequent requests with HTTP 403 `account_deactivated`.
- **Testing**:
  - Comprehensive test suite (`apps/accounts/tests/test_user_management.py`, 21 tests) covering pagination, filters, invitations, one-time token use, approval, rejection, deactivation, reactivation, guards, and RBAC denial (149 total backend tests passing).

### Frontend Authentication Experience (Hour 3)
- **Two-Panel Layout**: Responsive split design featuring SANDESH introduction, custom SVG community outreach illustration, and 3 key value proposition highlights on the left panel; clean, accessible authentication card on the right panel.
- **Routes & Pages**:
  - `/login`: Email + password authentication with show/hide password, error banners for pending, locked, deactivated, and invalid credentials states.
  - `/register`: Full name, email, optional phone, and password confirmation with real-time requirement indicators (min 10 chars, non-numeric, anti-email similarity).
  - `/pending-approval`: Confirmation state for newly registered accounts awaiting administrator approval.
  - `/forgot-password`: Anti-enumeration password reset dispatch screen with neutral feedback.
  - `/set-password`: Password reset and invitation activation screen with URL parameter validation (`uid`, `token`).
  - `/profile`: Self-service profile page — editable full name, phone, and designation; read-only email, role, and department; change-password form with current-password verification and field-level validation.
- **State Management & Routing**:
  - In-memory Redux storage for JWT access token (`features/auth/authSlice.ts`); never persisted to `localStorage` or `sessionStorage`.
  - `AuthGate`: Route protection guard ensuring unauthenticated requests to `/dashboard` redirect to `/login?next=<path>`.
  - `AuthBootstrap`: Automatic silent session restore on root layout load via `/api/v1/auth/refresh`.
  - **Session lifecycle (reload-safe)**: bootstrap is a module-level single-flight promise (`lib/auth/session-bootstrap.ts`) shared by the root provider and the Axios 401 interceptor. StrictMode double-mounts, route transitions and simultaneous 401s therefore rotate the single-use refresh cookie exactly once. Every outcome resolves to a terminal `authenticated`/`unauthenticated` state (including invalid cookies and an unreachable backend), so a reload can never strand the app on the loading screen. Refresh always uses raw `axios` (never the intercepted `apiClient`) to prevent recursive refresh. All dashboard data hooks run inside the `AuthGate` boundary so no API call can race the bootstrap.
  - `MSW`: Mock Service Worker handlers for seamless local simulation toggleable via `NEXT_PUBLIC_ENABLE_MSW`.

### Frontend User Management (Hour 5A)

- **Routes**:
  - `/users` — User listing with tabs (All Users, Pending Approval, Invited, Active, Deactivated), search by name/email, role & status filters, server-side pagination, and row actions. Guards with `users.manage`.
  - `/users/[id]` — User details/edit page showing name, email, phone, designation, department, role, status, creation date, plus account/security actions.
- **Actions** (all gated by `users.manage`): invite user, approve/reject registration requests, deactivate/reactivate, resend invitation, reset password, and role/profile edits.
- **Consistent three-dot action menu**: every tab (including Pending Approval) renders the same `UserTable` + `UserRowActions` menu. Items are derived from the user's status and the viewer: View details always; Approve/Reject for `PENDING`; Resend invitation for `INVITED`; Change role for `ACTIVE`/`INVITED`/`DEACTIVATED` (never self); password reset and Deactivate for `ACTIVE` (Deactivate also `INVITED`); Reactivate for `DEACTIVATED`. Self-deactivation and self role changes are hidden and additionally rejected by the backend.
- **Validation & guards**: Zod + React Hook Form on the client mirroring backend rules; server-side standardized error envelopes mapped to fields; confirmation dialogs for sensitive actions surface both the envelope message and field-level `details`; self-deactivation and last-admin protection enforced by the backend. Lists refresh after every successful mutation.
- **Integration**: Uses the existing Axios client (`withCredentials`, token refresh interceptor), Redux auth state/permissions, `<Can>` component, and the dashboard shell (AppShell, SANDESH logo, brand purple/navy, badge/table styling). Navigation shows the Users item only to users with `users.manage`; non-admin access redirects to `/403`.

---

## Frontend Permission-Aware Navigation & Page Protection (PRD Section 6.4, 6.5, 11.4)

- **Authentication & Permission Profile Hydration**:
  - `AuthBootstrap` chains silent token refresh (`POST /api/v1/auth/refresh`) with complete profile & permissions fetch (`GET /api/v1/auth/me`).
  - Redux authentication state stores the full `UserProfile` including effective permissions array (`permissions: PermissionCode[]`).
  - Immediate session invalidation: If `/auth/me` is rejected (e.g. deactivated account, revoked credentials), the entire auth state is purged and the user is redirected to sign-in.
- **Declarative Conditional Rendering (`<Can>` Component)**:
  - `<Can permission="...">` and `<Can anyPermission={[...]}>`: Conditionally renders child elements based on user permissions with optional `fallback` and `not` inversion props.
  - Used in dashboard buttons (e.g. `Manage Audience` gated by `audience.view`, `Create Campaign` gated by `campaigns.create`).
- **Reusable Permission Hooks (`hooks/usePermission.ts`)**:
  - `usePermission(code)`: Checks single or multiple required permissions.
  - `useAnyPermission(codes)`: Checks possession of at least one permission.
  - `useHasRole(role)`: Checks role assignment (`ADMIN`, `CAMPAIGN_MANAGER`, `COMMUNICATION_TEAM`).
  - `useIsReadOnly(domain)`: Flags read-only access for `COMMUNICATION_TEAM` on audience & segments.
  - `useCurrentUser()`: Returns user profile, permissions array, bootstrap state, and loading flags.
- **Dynamic Permission-Aware Sidebar (PRD 6.5)**:
  - Navigation items dynamically filtered based on authenticated user's permissions:
    - **All roles**: Dashboard, Audience, Segments, Campaigns, Templates, Profile.
    - **ADMIN only**: Users, Settings, Audit Log (grouped under an "Administration" header).
    - **COMMUNICATION_TEAM**: Displays a "Read-only" badge for Audience and Segments navigation items.
    - **Engagement and integrations**: The dashboard shows aggregate engagement. Campaign detail includes the Engagement tab. Campaign viewers can inspect provider readiness in Integrations, and administrators can run provider test sends.
  - Profile link always accessible from the sidebar bottom section.
  - User details & role badge dynamically populated from the active Redux profile.
- **Direct Route Protection & Unauthorized Page (`/403`)**:
  - `AuthGate` checks route permissions (`getRequiredPermissionForPath`) and custom `permission` props.
  - Unauthenticated access redirects to `/login?next=<path>`.
  - Authenticated access without required permission redirects immediately to `/403`.
  - Loading states prevent layout flash or exposure of protected content during authentication verification.
  - `/403` page includes compliant microcopy, current role indicator, "Back to dashboard", and account switch actions matching the SANDESH design system.

---

## Audit Logging Module (PRD Section 8.2 D2-15, 9.11, 12.1)

- **Immutable Append-Only Security Ledger**:
  - Implemented in dedicated `apps.audit_logs` Django application matching PRD 9.11 schema.
  - Captures actor (foreign key with nullable `SET_NULL`), `actor_email` (denormalized for persistence across user deletion), event action code, target `entity_type` and `entity_id`, structured metadata (`changes`), client IP address (resolved via `NUM_PROXIES` / trusted reverse proxies), user agent, and timestamp.
  - Explicit database indexes on `[action, created_at]`, `[entity_type, entity_id]`, and `[actor_email, created_at]`.
  - Append-only enforcement: `POST`, `PUT`, `PATCH`, `DELETE` to the audit log API return `405 Method Not Allowed`. Django admin disables add, change, and delete permissions.
- **Strict Data Sanitization (Zero PII / Zero Credential Guarantee)**:
  - Recursive sanitizer in `record_audit_event()` strips all sensitive keys: `password`, `current_password`, `new_password`, `token`, `access`, `refresh`, `secret`, `authorization`, `cookie`.
  - User invitation logs capture only the recipient's email domain and assigned role — never raw email addresses, passwords, or tokens.
- **Tracked Security & Lifecycle Events**:
  - `auth.login`, `auth.login_failed`, `auth.logout`, `auth.password_change`, `auth.password_reset`, `auth.set_password`
  - `user.invite`, `user.approve`, `user.reject`, `user.role_change`, `user.update`, `user.deactivate`, `user.activate`, `user.resend_invite`
- **Audit Logs API (`GET /api/v1/audit-logs/`)**:
  - Guarded strictly by `audit.view` permission (`ADMIN` role only).
  - Server-side pagination with ordering (`-created_at`).
  - Filtering by `action`, `actor` (user ID), `entity_type`, `created_from`, and `created_to`.

---

## Initial Administrator Bootstrap Command (PRD Section 8.2 D2-17)

To securely initialize the platform without hardcoding credentials:

```bash
docker compose exec backend python manage.py create_initial_admin
```

- Prompts for administrator email, full name, and password interactively using `getpass` (passwords are never echoed to terminal or logs).
- Validates password strength using Django's standard validators (minimum 10 characters, non-numeric, not common, anti-similarity).
- Idempotent: cleanly exits with a warning if an active administrator account already exists.

---

## Audience Management Module (PRD Sections 8.3, 9.5, 10.7, 11, 15)

- **Data model (`apps.audience`)**:
  - `AudienceMember` stores full name, email, phone, date of birth, gender,
    preferred language, state/district/city, occupation/department/designation,
    organization name, active status, consent state (given, source, timestamp,
    per-channel Email/SMS/WhatsApp/Push flags), global opt-out metadata, source,
    and engagement placeholders.
  - Normalized masters: languages (13), states/UTs (36), districts (LGD import),
    occupations (11); organizations and departments reuse the existing modules.
  - Database constraints and indexes enforce case-insensitive email uniqueness,
    normalized phone uniqueness, district-belongs-to-state integrity, and fast
    filtering/ordering. Careful `save()` normalization keeps ORM/admin writes safe.
- **Endpoints (mounted at `/api/v1/audience` without a trailing slash)**:
  - `GET /api/v1/audience` — pagination (10/20/50/100), server-side search,
    sorting, and filters for gender, age range, language, state/district, city,
    occupation, department, active status, consent, opt-out, source, and dates.
  - `POST /api/v1/audience`, `GET/PATCH/PUT/DELETE /api/v1/audience/{id}`.
  - `GET /api/v1/audience/stats` — total, active, inactive, opted-out,
    no-consent, plus by-language and by-state breakdowns.
  - `POST /api/v1/audience/{id}/activate`, `/deactivate`, `/opt-out`.
  - `POST /api/v1/audience/bulk-status` — activate/deactivate up to 500 members.
  - Dependent master endpoints: `/api/v1/meta/languages`, `/states`,
    `/districts?state=`, `/occupations`, and `/api/v1/departments`.
  - Full reference: [`docs/api/audience.md`](docs/api/audience.md).
- **CSV import (job-based)**:
  - `GET /api/v1/audience/import/template` — header-only UTF-8 CSV with the
    complete 18-column Appendix B header list.
  - `POST /api/v1/audience/imports` — multipart upload (`file`,
    `consent_confirmed`, `consent_source`). Returns `202` with the queued job.
  - `GET /api/v1/audience/imports` — paginated history, newest first, optional
    `status` filter. `GET /api/v1/audience/imports/{id}` — live progress/counts.
  - `GET /api/v1/audience/imports/{id}/errors` — paginated row errors without
    raw cell values; `.../errors.csv` — escaped, BOM-prefixed error report with
    the original row values for import-authorized roles.
  - **File rules**: `.csv` only, max 5 MB, UTF-8 with optional BOM, comma
    separated, max 10,000 data rows, required headers `full_name`,
    `preferred_language`, `state`, and `email`/`phone` columns. File-level
    failures return `400` and create no job.
  - **Row validation**: independent per row; lookups (language, state, district,
    occupation, department) resolve case-insensitively by code or name and list
    accepted values on failure; phones normalize to E.164; duplicates are
    detected by lowercased email or normalized phone against the database and
    earlier rows in the file, with the first occurrence winning.
  - **Processing**: Celery task (`IMPORT_EXECUTION_MODE=celery`, default) with a
    synchronous in-process fallback (`IMPORT_SYNC_FALLBACK=true`) when the
    broker is unavailable. Chunks of 500 are committed and progress is persisted
    after each chunk, so a crash marks the job `FAILED` while already-committed
    rows remain reported.
  - **Counts**: `created + duplicates + errors = total` at terminal states.
    Statuses: `QUEUED`, `PROCESSING`, `COMPLETED`, `COMPLETED_WITH_ERRORS`,
    `FAILED` (a duplicates-only file is `COMPLETED`).
  - **Privacy**: consent confirmation and a consent source are mandatory and are
    applied to rows with blank consent cells. Raw file content is cleared on
    every terminal path — success, validation failure and crash.
  - **Settings** (`.env`, all optional): `IMPORT_EXECUTION_MODE`,
    `IMPORT_SYNC_FALLBACK`, `IMPORT_MAX_ROWS` (10000), `IMPORT_MAX_FILE_MB` (5),
    `IMPORT_CHUNK_SIZE` (500).
- **Validation & privacy**:
  - E.164 phone normalization with India as the default region; invalid numbers
    are rejected.
  - Duplicate detection on lowercased email **or** normalized phone for both
    create and update, backed by database uniqueness for race safety and
    field-specific duplicate errors.
  - DOB cannot be future-dated; derived age respects the birthday boundary.
  - State/district consistency, at-least-one-contact-method, and consent-source
    rules are enforced in the serializer, service and client form.
  - `COMMUNICATION_TEAM` sees masked email/phone at the serializer/query layer
    and is read-only. Hard delete requires the Admin role. Inactive and
    opted-out members are excluded from campaign eligibility.
- **Frontend routes**:
  - `/audience` — summary cards, filters, sorting, pagination, and the exact
    empty state "No audience members yet. Add a recipient or import a CSV to get
    started." The header shows permission-gated "Import CSV" and "Import
    history" actions.
  - `/audience/new` and `/audience/[id]/edit` — sectioned form (Personal,
    Contact, Location, Professional, Language & Consent, Account Status) with
    "Communication Consent" and the required microcopy.
  - `/audience/[id]` — full details, derived age, consent/channel summary, and
    role-aware Edit, Activate/Deactivate, Mark opted out, and Admin-only Delete
    confirmation dialogs.
  - `/audience/import` — four-step import wizard (download template, upload file,
    confirm consent, import progress). Polling stops on terminal states and the
    finished step reports created/duplicate/error counts with links to the error
    report; progress uses `aria-live` for screen readers.
  - `/audience/imports` — import history with status filter and pagination;
    `/audience/imports/[id]` — job progress, counts, row-error table and error
    CSV download. Re-uploading a file creates a new job ("retry" status only
    re-reads the existing job, without re-uploading).
- **Seed limitations**:
  - `python manage.py seed_masters` is idempotent and seeds the 13 languages, 36
    states/UTs, and 11 occupations.
  - District data is **not invented**. Import an authoritative LGD CSV with
    `python manage.py seed_districts --file <csv>` (`state_code,name,lgd_code`).
    Until then district selectors are empty and district is optional.

---

## Audience Segmentation Module (Day 4)

- **Data model (`apps.segments`)**:
  - `Segment` stores name, description, JSON filter rules (schema version 1),
    `rules_version`, `is_active` (archived when `false`), cached `last_count`,
    `last_count_at`, creator/updater, and timestamps. Case-insensitive unique
    name. Campaign linkage is managed in the `campaigns` module.
- **Rule schema (PRD 9.7.1)** — every filter key optional, absent/empty matches
  all eligible members; OR within a list, AND across keys:
  - `age_min`/`age_max` (derived from `date_of_birth`, inclusive birthday
    boundary, leap-year safe via `shift_years`)
  - `genders`, `languages` (codes), `state_ids`, `district_ids`, `cities`
    (case-insensitive exact), `occupation_ids`, `department_ids`
  - `include_sub_departments` — includes nested sub-departments
  - `engagement` — audience filters use the score and last-engaged date populated by tracked campaign actions
- **Mandatory eligibility (PRD 8.4)**: `is_active=true`,
  `consent_given=true`, `is_unsubscribed=false` is always applied independently
  of caller rules and can never be overridden via JSON. Channel reach reported
  via `consent_email`/`consent_sms`/`consent_whatsapp`.
- **Endpoints (mounted at `/api/v1/segments` without a trailing slash)**:
  - `GET /api/v1/segments` — paginated list, filters `is_active`/`search`
  - `POST /api/v1/segments` — `{name, description, rules}`, response includes
    fresh `last_count`; duplicate case-insensitive name rejected
  - `GET/PATCH/PUT/DELETE /api/v1/segments/{id}` — detail with human-readable
    `rules_summary`; DELETE returns `409 in_use` if referenced by a campaign
  - `POST /api/v1/segments/{id}/duplicate` — `"Copy of <name>"`
  - `POST /api/v1/segments/{id}/recount` — recompute and cache `last_count`
  - `POST /api/v1/segments/preview` — `{rules}` → count, by-language,
    by-state, and reach-by-channel breakdowns without saving
  - `GET /api/v1/segments/{id}/members` — paginated sample, contact masking
    applies for `COMMUNICATION_TEAM`
- **Permissions**: `segments.view` for reads (all roles); `segments.write` for
  create/update/archive/delete/duplicate (ADMIN + CAMPAIGN_MANAGER);
  `COMMUNICATION_TEAM` is read-only and sees masked contact data.
- **Frontend routes**:
  - `/segments` — paginated segment list with name, description, last count,
    updated date, archive/delete/duplicate actions; `is_active` and `search`
    filters; empty/loading/error states.
  - `/segments/new` — segment builder: filter groups (demographics, location,
    language, occupation, department, engagement-disabled) beside a sticky live
    preview panel with count, language/state breakdowns and channel reach;
    400 ms debounced live count with stale-response cancellation; save with
    Zod + React Hook Form validation.
  - `/segments/[id]` — detail, rules summary, sample members (masked for
    Communication Team), archive/restore, delete, duplicate, recount.

---

## Campaign Management Module (Day 4, Hours 5–7; PRD Sections 8.5, 9.8, 10.10)

- **Data model (`apps.campaigns`)**:
  - `Campaign` stores an auto-generated `CMP-YYYY-NNNNN` code, title,
    description, PRD category, objectives, target `segment` (nullable, active
    segments only), `start_at`/`end_at` (UTC storage), status, submission and
    approval metadata, `audience_count_snapshot`, `status_reason`, and
    creator/updater timestamps.
  - `CampaignStatusLog` is the append-only status timeline
    (`from_status`, `to_status`, `actor`, `note`, `created_at`). The API derives
    a human-readable `action` from the transition.
  - `CampaignTemplate` links a campaign to a message template per language with
    default flag and snapshot fields. `template_id` is a plain bigint
    integration placeholder until the Day 5 template module lands; snapshots
    are therefore **explicitly deferred**, not silently skipped.
  - Code generation uses a locked `CampaignCodeSequence` row per year
    (`select_for_update` + `IntegrityError` retry), so concurrent creation cannot
    produce duplicate codes. No `count()`-based allocation is used.
- **Status machine (exact PRD lifecycle)**:

  | From | Action | To | Reason |
  |---|---|---|---|
  | `DRAFT` | submit | `PENDING_APPROVAL` | — |
  | `PENDING_APPROVAL` | approve | `APPROVED` | — |
  | `PENDING_APPROVAL` | reject | `DRAFT` | required |
  | `APPROVED` | revert-to-draft | `DRAFT` | required; clears snapshots |
  | `DRAFT` / `PENDING_APPROVAL` / `APPROVED` | cancel | `CANCELLED` | required |

  `CANCELLED` and `COMPLETED` are terminal. Invalid transitions return
  **HTTP 409** with error code `invalid_transition`.
- **Submit guard**: target segment must exist and be active; `start_at` and
  `end_at` must be valid with a future start; objectives are required; at least
  one message template must be linked. When no template is linked the API
  returns the actionable message
  “Add at least one message template before submitting this campaign for
  approval.”
- **Approval**: transitions to `APPROVED`, records approver/time, and freezes
  `audience_count_snapshot` from the segment's live eligible count. Template
  snapshots are reported as `template_snapshot_status`:
  `captured`, `deferred_day_5`, or `not_applicable`.
- **Permissions**: read actions require `campaigns.view` (all roles);
  create/edit/delete require `campaigns.create` plus ownership (ADMIN or the
  creating CAMPAIGN_MANAGER); submit requires `campaigns.create`; approve,
  reject, revert, cancel, and template linking require `campaigns.manage`
  (ADMIN/CAMPAIGN_MANAGER approvers). Communication Team is read-only.
- **Endpoints (mounted at `/api/v1/campaigns` without a trailing slash)**:
  - `GET /api/v1/campaigns` — paginated list with `status`, `category`,
    `created_by`, `start_from`/`start_to` (and `end_from`/`end_to`) filters plus
    server-side `search` on title/code; `page_size` up to 100.
  - `POST /api/v1/campaigns` — create as `DRAFT`.
  - `GET /api/v1/campaigns/{id}` — detail with segment live count, linked
    templates, snapshot status, and status timeline.
  - `PUT/PATCH /api/v1/campaigns/{id}` — draft-only edit.
  - `DELETE /api/v1/campaigns/{id}` — draft-only delete.
  - `POST /api/v1/campaigns/{id}/submit|approve|reject|revert-to-draft|cancel`
    — status transitions; reject/revert/cancel require `{reason}`.
  - `GET /api/v1/campaigns/{id}/history` — paginated status timeline.
  - `GET/POST /api/v1/campaigns/{id}/templates` and
    `PATCH/DELETE /api/v1/campaigns/{id}/templates/{template_id}` — link,
    set-default, unlink (draft only).
- **Frontend routes**:
  - `/campaigns` — filterable/paginated list with status/category/creator/date
    filters, search, and role-aware actions.
  - `/campaigns/new` — create form with segment selector, IST date/time inputs,
    validation, and success/error states.
  - `/campaigns/[id]` — detail with live segment count, linked templates,
    status timeline (actor/action/reason/timestamp), and role-aware
    submit/approve/reject/revert/cancel dialogs.
  - `/campaigns/[id]/edit` — draft-only edit form.
  - All date/time values are stored in UTC and rendered in IST; the UI follows
    the SANDESH purple/navy design system and is responsive down to 360 px.
- **Template integration**: Fully implemented in Day 5. Campaigns support linking multiple language templates (with one default), enforcing submission guards, live preview with audience data, and taking atomic immutable snapshots on approval.

---

## Communication Templates Module (Day 5, Hours 1–4; PRD Sections 1, 6, 8.5, 8.6, 12, 13, 15)

The Communication Templates module enables creating, localizing, and managing reusable communication templates across multiple channels and Indian languages, with strict placeholder validation and campaign lifecycle snapshotting.

### Architecture & Capabilities

- **MessageTemplate Model (`apps.templates.models.MessageTemplate`)**:
  - Fields: `name`, `category` (5 PRD categories), `language` (FK to `masters.Language`), `channel_hint` (`ANY`, `EMAIL`, `SMS`, `WHATSAPP`), `subject` (max 200 chars, required for `EMAIL`), `content` (max 5,000 chars, required), `is_active`, `created_by`, `updated_by`, timestamps.
  - Unique constraint: `(name, language)`.
  - Inactive templates cannot be newly linked to campaigns.
  - Templates linked to any campaign are protected against deletion (`409 Conflict`), but can be deactivated.

- **Deterministic Placeholder Engine (`apps.templates.services`)**:
  - Supported placeholders (strictly enforced): `{{recipient_name}}`, `{{email}}`, `{{city}}`, `{{district}}`, `{{state}}`, `{{preferred_language}}`, `{{department}}`, `{{organization_name}}`, `{{campaign_title}}`, `{{contact_info}}`.
  - Whitespace tolerance: supports variations like `{{ city }}` and `{{recipient_name}}`.
  - Validation: rejects unknown placeholders on save with explicit identification of invalid placeholder names.
  - Missing-value warnings: missing recipient or campaign fields render as empty strings and surface as warnings in the preview API.
  - Shared preview resolution: resolves values from sample preview data or a specific audience member, campaign, and organization settings.

- **Campaign-Template Integration (`apps.campaigns`)**:
  - `CampaignTemplate` FK linked to `templates.MessageTemplate` with `on_delete=models.PROTECT`.
  - Multiple templates per campaign; at most one template per language; exactly one default template.
  - Submission guard: campaign cannot be submitted for approval without at least one linked template and an active default template.
  - Immutable approval snapshots: on approval, atomically captures snapshots of `subject_snapshot`, `content_snapshot`, `template_name`, `channel_hint_snapshot`, `snapshot_at`, and `audience_count_snapshot`. Subsequent template edits or deactivation do not affect approved campaigns.
  - Campaign copy omits `{{department}}`. The approval dialog warns about missing placeholder values and other delivery exclusions for the current audience and the channels represented by the included copy.
  - Reverting to draft clears snapshots and resets snapshot status.
  - Campaign preview API (`POST /api/v1/campaigns/{id}/preview/`): personalized preview using campaign's eligible segment audience members.

### Template REST API Endpoints

| Method | Endpoint | Description | Permission |
|---|---|---|---|
| `GET` | `/api/v1/templates/` | List templates with search, category, language, channel, status filters & pagination | `templates.view` |
| `POST` | `/api/v1/templates/` | Create message template with placeholder and EMAIL subject validation | `templates.write` |
| `GET` | `/api/v1/templates/{id}/` | Retrieve template details | `templates.view` |
| `PUT` / `PATCH` | `/api/v1/templates/{id}/` | Update template content, metadata, or channel hint | `templates.write` |
| `DELETE` | `/api/v1/templates/{id}/` | Delete template (rejected with 409 if linked to any campaign) | `templates.manage` |
| `POST` | `/api/v1/templates/{id}/duplicate/` | Duplicate template with unique "(Copy)" naming | `templates.write` |
| `POST` | `/api/v1/templates/{id}/activate/` | Activate template | `templates.manage` |
| `POST` | `/api/v1/templates/{id}/deactivate/` | Deactivate template | `templates.manage` |
| `POST` | `/api/v1/templates/{id}/preview/` | Generate rendered preview with sample or audience member data | `templates.view` |
| `POST` | `/api/v1/campaigns/{id}/preview/` | Preview campaign message with selected template & audience sample | `campaigns.view` |

### Frontend UI Features

- **Template Library (`/templates`)**:
  - Filterable by Category, Language, Channel, and Status.
  - Live search by template name with debounce.
  - Data table with action menu: Duplicate, Edit, Activate/Deactivate, Delete with confirmation modals.
- **Template Editor (`/templates/new`, `/templates/[id]`)**:
  - Two-column layout with real-time live preview panel.
  - Click-to-insert placeholder palette with descriptions.
  - Live character counts for subject and content; SMS approximate segment counter (160 GSM / 70 Unicode chars).
  - Unknown placeholder detection warnings and missing-value indicators.
- **Campaign Detail Integration (`/campaigns/[id]` - Templates Tab)**:
  - Linked templates list with language badge, channel hint, and default template indicator.
  - "Add Template" modal with category pre-filter and "Show all" toggle.
  - Radio/switch to set default language template.
  - Unlink template confirmation.
  - Integrated Campaign Message Preview tool selecting among linked templates and testing personalization against campaign audience.

---

## API Documentation & Tools (Day 2)

- **Interactive Swagger UI**: [http://localhost:8000/api/docs/](http://localhost:8000/api/docs/)
- **ReDoc Interactive Reference**: [http://localhost:8000/api/redoc/](http://localhost:8000/api/redoc/)
- **OpenAPI 3.0 Specification**: Generated dynamically via `drf-spectacular`. The static export in [`docs/api/openapi.yaml`](docs/api/openapi.yaml) is a historical snapshot. See the [API guides](docs/api/README.md) for dashboard and analytics endpoints.
- **Postman Collection & Environment**:
  - Collection: [`docs/api/sandesh-postman-collection.json`](docs/api/sandesh-postman-collection.json) (Auth, Users, Audit Logs, Health)
  - Environment: [`docs/api/sandesh-local.postman_environment.json`](docs/api/sandesh-local.postman_environment.json)

---

## Automated Regression Test Suite Status

Comprehensive automated testing covering PRD Day 1 and Day 2 specifications:

```bash
docker compose exec backend pytest -v
```

- The verification passed 515 Django tests, 98 FastAPI tests, and 113 frontend tests (with additional frontend tests added for final preview editing, standalone Shorten/Expand, and blocked-check override). [Verification and baseline comparison](docs/distribution-delivery.md#cleanup-branch-verification)
- Detailed coverage inventory
  - `apps/accounts/tests/test_auth.py`: 17 tests (registration, login, refresh, logout, token cookies)
  - `apps/accounts/tests/test_models.py`: 9 tests (user model, constraints, role statuses)
  - `apps/accounts/tests/test_permissions.py`: 96 tests (permission codes × roles × anonymous, masking, dynamic role changes)
  - `apps/accounts/tests/test_profile_and_security.py`: 22 tests (profile update, password validators, 5-failure lockout, proxy IP, throttling, token lifecycle)
  - `apps/accounts/tests/test_user_management.py`: 21 tests (pagination, filters, invites, approvals, rejections, deactivation, reactivation, guards)
  - `apps/audit_logs/tests/test_audit_logs.py`: 19 tests (event recording, sanitization, RBAC, filters, append-only, bootstrap command)
  - `apps/audience/tests/test_audience.py`: 40 tests (model constraints, CRUD, duplicates, E.164, DOB/age boundaries, state/district, consent/opt-out, RBAC, masking, filters, sorting, pagination, admin-only delete)
  - `apps/audience/tests/test_imports.py`: 40 tests (file-level rejection, header/row validation, lookups, duplicates, consent defaults, chunking, progress, failure/cleanup, permissions, error CSV escaping, history, and a real 10,000-row acceptance run)
    - The acceptance test imports 10,000 rows (9,700 created, 100 duplicates, 200 errors) and measured **8.98s** in the local Docker stack — well under the 60s PRD target.
  - `apps/core/tests/`: 9 tests (health checks, database/redis checks, celery worker verification, dashboard summary)
  - `apps/segments/tests/test_segments.py`: 47 tests (rules validator, query builder, AND/OR semantics, empty rules, age/leap-year boundaries, sub-departments, mandatory eligibility, channel reach, preview, CRUD, archive, duplicate, roles, masking)
  - `apps/campaigns/tests/test_campaigns.py`: 49 tests (code uniqueness and concurrent-allocation strategy, CRUD, draft-only edit/delete, filters/search/pagination, active vs archived segments, date/timezone handling, every valid/invalid transition, mandatory reasons, creator vs manager permissions, approval permissions and audience snapshot, status/audit logs, template submit guard and link/default/unlink API, terminal-state protection, anonymous/all roles)
  - `apps/templates/tests/test_templates.py`: 21 tests (unique name+language constraint, category/channel validation, EMAIL subject enforcement, whitespace-tolerant placeholder parser, unknown placeholder rejection, missing value warnings, preview engine resolution, list/search/filters, CRUD permissions, duplicate with copy suffix, activate/deactivate, delete-in-use 409 protection, inactive template link rejection, single template per language, automatic/manual default template selection, immutable approval snapshots and revert clearing)
- **Frontend Quality Assurance**:
  - `npm run lint`: **0 errors**
  - `npx tsc --noEmit`: **0 type errors**
  - `npm run build`: **Compiled and prerendered successfully** (all routes, including `/audience/import`, `/audience/imports`, `/audience/imports/[id]`)
  - `npm test`: **80 tests across 18 files** — audience list microcopy/empty state, server-side search, role-aware detail actions, form schema validation, the import wizard flow, permission-aware import links, the segment builder live-preview panel, campaign form schema/role-action matrices, and the fixed segment multi-select.


