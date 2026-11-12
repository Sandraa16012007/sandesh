# Campaigns API (`/api/v1/campaigns`)

Campaign lifecycle for targeted messaging (PRD Sections 8.5, 9.8, 10.10).
Mounted **without a trailing slash**. All timestamps are stored in UTC; clients
render them in IST.

## Permissions

| Action | Permission | Notes |
|---|---|---|
| List, detail, history, linked templates | `campaigns.view` | All authenticated roles |
| Create | `campaigns.create` | ADMIN, CAMPAIGN_MANAGER |
| Update, delete | `campaigns.create` + ownership | ADMIN, or the creator (CAMPAIGN_MANAGER); draft only |
| Submit | `campaigns.create` | Creator/manager |
| Approve, reject, revert, cancel | `campaigns.manage` | ADMIN / CAMPAIGN_MANAGER approver |
| Link / set-default / unlink template | `campaigns.manage` | Draft only |

`COMMUNICATION_TEAM` is read-only.

## Status machine

```
DRAFT --submit--> PENDING_APPROVAL --approve--> APPROVED
  ^                     |                         |
  |------ reject -------|                         |
  |------------------- revert -------------------|
  |                     |                         |
  +-------- cancel -----+--------- cancel --------+--> CANCELLED
```

- `CANCELLED` and `COMPLETED` are terminal.
- Invalid transitions return **409**:

```json
{
  "error": {
    "code": "invalid_transition",
    "message": "Cannot approve a campaign in DRAFT status.",
    "details": {}
  }
}
```

- `reject`, `revert-to-draft`, and `cancel` require a non-empty `reason`.
- `approve` freezes `audience_count_snapshot` from the segment's live eligible
  count. `revert-to-draft` clears approval/snapshot fields.
- Template snapshots are a **Day 5 dependency**. `template_snapshot_status`
  reports `captured`, `deferred_day_5`, or `not_applicable` so the deferral is
  explicit.

## Endpoints

### `GET /api/v1/campaigns`

Paginated list (`page`, `page_size` up to 100).

| Query param | Description |
|---|---|
| `status` | `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `CANCELLED`, `COMPLETED` (case-insensitive) |
| `category` | PRD campaign category |
| `created_by` | Creator user id |
| `start_from`, `start_to` | ISO-8601 range on `start_at` |
| `end_from`, `end_to` | ISO-8601 range on `end_at` |
| `search` | Case-insensitive title/code search |

### `POST /api/v1/campaigns`

Creates a `DRAFT`. Codes are generated server-side as `CMP-YYYY-NNNNN` using a
locked yearly sequence row, safe under concurrent requests.

```json
{
  "title": "Monsoon health advisory",
  "description": "Weekly SMS advisory",
  "category": "HEALTH_AWARENESS",
  "objectives": "Inform registered families",
  "segment": 12,
  "start_at": "2026-07-01T04:30:00Z",
  "end_at": "2026-07-08T04:30:00Z"
}
```

`segment` must reference an **active** segment. `end_at` must be after
`start_at`. Fields may be filled incrementally; the submit guard enforces
completeness.

### `GET /api/v1/campaigns/{id}`

Detail includes `segment_live_count`, `linked_templates`,
`template_snapshot_status`, and `status_logs`.

### `PUT` / `PATCH /api/v1/campaigns/{id}`

Draft-only. `segment: null` explicitly clears the target segment; omitting the
key preserves it.

### `DELETE /api/v1/campaigns/{id}`

Draft-only. Returns `204`.

### Status transitions

| Method | Endpoint | Body |
|---|---|---|
| `POST` | `/api/v1/campaigns/{id}/submit` | — |
| `POST` | `/api/v1/campaigns/{id}/approve` | — |
| `POST` | `/api/v1/campaigns/{id}/reject` | `{"reason": "..."}` |
| `POST` | `/api/v1/campaigns/{id}/revert-to-draft` | `{"reason": "..."}` |
| `POST` | `/api/v1/campaigns/{id}/cancel` | `{"reason": "..."}` |

Submit guard: title, category, objectives, active segment, valid/future dates,
and at least one linked template. Failed checks return **400** with
`validation_error`; when no template is linked, `details` includes:

```json
{
  "error": {
    "code": "validation_error",
    "message": "One or more fields are invalid.",
    "details": {
      "template": ["At least one message template must be linked before submitting for approval."]
    }
  }
}
```

### `GET /api/v1/campaigns/{id}/history`

Paginated append-only status timeline. Each entry:

```json
{
  "id": 3,
  "from_status": "PENDING_APPROVAL",
  "to_status": "APPROVED",
  "action": "Approved",
  "actor": 2,
  "actor_name": "Priya Sharma",
  "note": "",
  "created_at": "2026-06-20T09:12:44Z"
}
```

Every transition also writes an audit log entry (`campaign.submit`,
`campaign.approve`, `campaign.reject`, `campaign.revert`, `campaign.cancel`).

### Linked templates (Day 5 integration point)

| Method | Endpoint | Body |
|---|---|---|
| `GET` | `/api/v1/campaigns/{id}/templates` | — |
| `POST` | `/api/v1/campaigns/{id}/templates` | `{"template_id": 1, "language": "hi", "is_default": true}` |
| `PATCH` | `/api/v1/campaigns/{id}/templates/{template_id}` | `{"is_default": true}` |
| `DELETE` | `/api/v1/campaigns/{id}/templates/{template_id}` | — |

`language` accepts a language code or primary key. The `template_id` FK is
wired to the Day 5 `message_templates` module; until then it validates the
integer shape and records the link with deferred snapshots.

## Frontend routes

| Route | Purpose |
|---|---|
| `/campaigns` | Filter/search/paginated list with role-aware actions |
| `/campaigns/new` | Create draft |
| `/campaigns/[id]` | Detail, timeline, transition dialogs |
| `/campaigns/[id]/edit` | Draft-only edit |
