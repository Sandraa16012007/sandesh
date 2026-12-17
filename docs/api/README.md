# SANDESH API Documentation (Day 2)

Welcome to the API documentation for the **SANDESH** targeted messaging platform.

---

## 1. Interactive Documentation & Schema

- **Swagger UI**: [`http://localhost:8000/api/docs/`](http://localhost:8000/api/docs/)
- **ReDoc**: [`http://localhost:8000/api/redoc/`](http://localhost:8000/api/redoc/)
- **OpenAPI Schema (JSON / YAML)**: [`http://localhost:8000/api/schema/`](http://localhost:8000/api/schema/)
- **Static Schema Export**: `docs/api/openapi.yaml`
- **Postman Collection**: `docs/api/sandesh-postman-collection.json`
- **Postman Environment**: `docs/api/sandesh-local.postman_environment.json`
- **Milestone 2**: [Campaign workflow](campaigns.md), [FastAPI OpenAPI schema](ai-service.openapi.yaml), and [demo instructions](../ai-studio.md)

---

## 2. Global API Conventions

### Base URLs
- **Backend API**: `http://localhost:8000/api/v1/`
- **Frontend App**: `http://localhost:3000/`

### Authentication Model
- **Access Tokens**: Short-lived (15 minutes) JSON Web Tokens passed via `Authorization: Bearer <token>` header.
- **Refresh Tokens**: Long-lived (7 days) tokens stored in an `httpOnly`, `SameSite=Lax` cookie scoped to `/api/v1/auth/` (with fallback to request payload for non-browser clients).
- **Session Termination**: Logout and account deactivation immediately blacklist outstanding refresh tokens and reject any further request.

### Error Envelope Contract (PRD Section 10.1)
All non-2xx responses follow the standardized error structure:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable error description.",
    "details": {
      "field_name": ["Specific validation error message."]
    }
  }
}
```

---

## 3. RBAC Roles & Permission Codes

SANDESH defines three core roles with centrally enforced permissions:

| Permission Code | Description | ADMIN | CAMPAIGN_MANAGER | COMMUNICATION_TEAM |
|---|---|:---:|:---:|:---:|
| `dashboard.view` | Access executive dashboard | ✅ | ✅ | ✅ |
| `users.manage` | User management & invitations | ✅ | ❌ | ❌ |
| `org.manage` | Organization configuration | ✅ | ❌ | ❌ |
| `audit.view` | View immutable audit logs | ✅ | ❌ | ❌ |
| `audience.view` | View contacts and lists | ✅ | ✅ | ✅ (Masked) |
| `audience.write` | Create and edit audience records | ✅ | ✅ | ❌ |
| `audience.delete`| Soft-delete audience records | ✅ | ✅ | ❌ |
| `audience.import`| Bulk import contacts | ✅ | ✅ | ❌ |
| `segments.view` | View audience segments | ✅ | ✅ | ✅ (Masked) |
| `segments.write`| Create and edit segments | ✅ | ✅ | ❌ |
| `campaigns.view` | View campaigns | ✅ | ✅ | ✅ |
| `campaigns.create`| Draft new campaigns | ✅ | ✅ | ❌ |
| `campaigns.manage`| Launch and pause campaigns | ✅ | ✅ | ❌ |
| `templates.view` | View message templates | ✅ | ✅ | ✅ |
| `templates.write`| Create / edit templates | ✅ | ✅ | ❌ |
| `templates.manage`| Approve / publish templates | ✅ | ✅ | ❌ |

---

## 4. Endpoints Reference

### 4.1 Authentication (`/api/v1/auth/`)

| Method | Endpoint | Description | Auth Required | Rate Limit |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/register/` | Self-registration (creates PENDING account) | None | 5/hour per IP |
| `POST` | `/api/v1/auth/login/` | Sign in; returns access token & sets refresh cookie | None | 5/minute per IP (5 fails = 15m lock) |
| `POST` | `/api/v1/auth/refresh/` | Rotate refresh token; returns fresh access token | Refresh cookie/body | - |
| `POST` | `/api/v1/auth/logout/` | Blacklist refresh token & clear cookie | None | - |
| `GET` | `/api/v1/auth/me/` | Fetch current user profile & permissions array | Bearer | 120/min |
| `PATCH`| `/api/v1/auth/me/` | Self-service update (`full_name`, `phone`, `designation`) | Bearer | 120/min |
| `POST` | `/api/v1/auth/change-password/` | Change password (requires current password) | Bearer | 120/min |
| `POST` | `/api/v1/auth/forgot-password/` | Request reset link (uniform anti-enumeration 202) | None | 5/hour per IP |
| `POST` | `/api/v1/auth/set-password/` | Set password via one-time token (invitation or reset) | None | - |

### 4.2 User Management (`/api/v1/users/`)
*All user management endpoints require `users.manage` permission (ADMIN role only).*

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/users` | List users with server-side pagination, search (`search`), and filtering (`role`, `status`) |
| `POST` | `/api/v1/users` | Invite user with name, email, role, and optional designation/phone (sends 3-day token link) |
| `GET` | `/api/v1/users/{id}` | Retrieve comprehensive user details |
| `PATCH`| `/api/v1/users/{id}` | Update user details and role (guards against self-demotion & last-admin demotion) |
| `POST` | `/api/v1/users/{id}/approve` | Approve PENDING registration and assign role (PENDING → ACTIVE) |
| `POST` | `/api/v1/users/{id}/reject` | Reject PENDING registration (PENDING → DEACTIVATED) |
| `POST` | `/api/v1/users/{id}/deactivate` | Deactivate account and invalidate all sessions (guards self-deactivation & last-admin) |
| `POST` | `/api/v1/users/{id}/activate` | Reactivate DEACTIVATED account and assign role (DEACTIVATED → ACTIVE) |
| `POST` | `/api/v1/users/{id}/resend-invite` | Resend fresh one-time invitation link (INVITED only) |
| `POST` | `/api/v1/users/{id}/reset-password`| Trigger administrator password reset email (1-day token link) |

### 4.3 Audit Logs (`/api/v1/audit-logs/`)
*Append-only immutable security ledger. Requires `audit.view` permission (ADMIN role only).*

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/audit-logs/` | Paginated audit log entries with filters: `action`, `actor`, `entity_type`, `created_from`, `created_to` |
| `POST` / `PATCH` / `DELETE` | `/api/v1/audit-logs/` | **405 Method Not Allowed** (Append-only guarantee) |

**Tracked Event Codes:**
- `auth.login`, `auth.login_failed`, `auth.logout`, `auth.password_change`, `auth.password_reset`, `auth.set_password`
- `user.invite`, `user.approve`, `user.reject`, `user.role_change`, `user.update`, `user.deactivate`, `user.activate`, `user.resend_invite`

### 4.4 Audience (`/api/v1/audience`)
*Read endpoints require `audience.view`; writes require `audience.write`; hard
delete requires `audience.delete` and the Admin role. See
[`audience.md`](audience.md) for full payloads and filters.*

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/audience` | Paginated list with server-side search, filters, and ordering (`page_size` 10/20/50/100) |
| `POST` | `/api/v1/audience` | Create an audience member with contact, location, profession and consent details |
| `GET` | `/api/v1/audience/stats` | Total, active, inactive, opted-out, no-consent, by-language and by-state counts |
| `POST` | `/api/v1/audience/bulk-status` | Activate/deactivate up to 500 members |
| `GET` | `/api/v1/audience/{id}` | Retrieve full member details including DOB, consent metadata and engagement placeholders |
| `PATCH` / `PUT` | `/api/v1/audience/{id}` | Update a member |
| `DELETE` | `/api/v1/audience/{id}` | Permanently delete (Admin only) |
| `POST` | `/api/v1/audience/{id}/activate` | Mark active |
| `POST` | `/api/v1/audience/{id}/deactivate` | Mark inactive |
| `POST` | `/api/v1/audience/{id}/opt-out` | Global opt-out across all channels |
| `GET` | `/api/v1/meta/languages`, `/states`, `/districts?state=`, `/occupations` | Dependent master data |
| `GET` | `/api/v1/departments` | Organization departments |

### 4.5 Campaigns (`/api/v1/campaigns`)
*Read endpoints require `campaigns.view`; create/edit require
`campaigns.create` plus ownership; approve/reject/transition/template actions
require `campaigns.manage`. See [`campaigns.md`](campaigns.md) for the full
lifecycle, payloads, filters, and error codes.*

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/campaigns` | Paginated list with `status`, `category`, `created_by`, `start_from`/`start_to`, `end_from`/`end_to`, and `search` |
| `POST` | `/api/v1/campaigns` | Create a `DRAFT` with an auto-generated `CMP-YYYY-NNNNN` code |
| `GET` | `/api/v1/campaigns/{id}` | Detail with segment live count, linked templates, snapshot status, and status timeline |
| `PUT` / `PATCH` | `/api/v1/campaigns/{id}` | Draft-only update |
| `DELETE` | `/api/v1/campaigns/{id}` | Draft-only delete |
| `POST` | `/api/v1/campaigns/{id}/submit` | `DRAFT → PENDING_APPROVAL` (full submit guard) |
| `POST` | `/api/v1/campaigns/{id}/approve` | `PENDING_APPROVAL → APPROVED`, freezes audience snapshot |
| `POST` | `/api/v1/campaigns/{id}/reject` | `PENDING_APPROVAL → DRAFT`; `reason` required |
| `POST` | `/api/v1/campaigns/{id}/revert-to-draft` | `APPROVED → DRAFT`; `reason` required |
| `POST` | `/api/v1/campaigns/{id}/cancel` | `DRAFT`/`PENDING_APPROVAL`/`APPROVED → CANCELLED`; `reason` required |
| `GET` | `/api/v1/campaigns/{id}/history` | Paginated status timeline (actor/action/reason/timestamp) |
| `POST` | `/api/v1/campaigns/{id}/generate` | Generate and save a draft version |
| `GET` | `/api/v1/campaigns/{id}/generated-content` | List saved draft versions |
| `GET` / `PATCH` | `/api/v1/campaigns/{id}/generated-content/{content_id}` | Retrieve a version or save a manual successor |
| `POST` | `/api/v1/campaigns/{id}/generated-content/{content_id}/regenerate` | Generate and save an AI successor |
| `GET` / `POST` | `/api/v1/campaigns/{id}/templates` | List or link a message template (Day 5 integration point) |
| `PATCH` / `DELETE` | `/api/v1/campaigns/{id}/templates/{template_id}` | Set default or unlink (draft only) |

Invalid transitions return **409 `invalid_transition`**. Approval freezes the selected channel and language copy. The approval summary exposes copy issues, language gaps, and warnings about recipients whose messages could be skipped.

### 4.6 Dashboard and analytics

| Method | Endpoint | Permission | Data |
|---|---|---|---|
| `GET` | `/api/v1/dashboard/summary/` | `dashboard.view` | Database counts, audience chart data, six cumulative months, and recent campaigns |
| `GET` | `/api/v1/analytics` | `campaigns.view` | Delivery and engagement by UTC scheduled run cohort |
| `GET` | `/api/v1/campaigns/{id}/analytics` | `campaigns.view` | Campaign cohort with the same filters |
| `GET` | `/api/v1/campaigns/{id}/runs/{run_id}/analytics` | `campaigns.view` | Single run cohort |

The dashboard summary includes `pending_user_approval_count` and `awaiting_approval` only for users with `users.manage`. The count covers all pending registrations and the list contains up to five. See the [analytics handoff](../milestone-3-phase-1a.md#phase-4b-analytics-handoff) for filters and rate denominators.

---

## 5. Initial Administrator Bootstrap

To bootstrap the first administrator on a clean installation:

```bash
docker exec -it sandesh-backend python manage.py create_initial_admin
```

This command prompts for email, full name, and password (collected securely via `getpass`, never echoed). It is fully idempotent and exits safely if an active administrator account already exists.

