# Audience Module API (PRD Sections 8.3, 9.5, 10.7, 11, 15)

The audience module stores recipients, their normalized location/professional
references, and privacy-by-design consent state. All routes are mounted under
`/api/v1/audience` **without a trailing slash** and use the standard SANDESH
error envelope.

---

## Permissions

| Action | Required permission | Additional guard |
|---|---|---|
| List, retrieve, stats | `audience.view` | — |
| Create, update, activate, deactivate, opt-out, bulk status | `audience.write` | — |
| Hard delete | `audience.delete` | `ADMIN` role only |

`COMMUNICATION_TEAM` users have `audience.view` only: they receive masked
`email` and `phone` values and cannot mutate records.

---

## Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/audience` | Paginated audience list with filtering, search, ordering |
| `POST` | `/api/v1/audience` | Create an audience member |
| `GET` | `/api/v1/audience/stats` | Summary counts and language/state breakdowns |
| `POST` | `/api/v1/audience/bulk-status` | Activate/deactivate up to 500 members |
| `GET` | `/api/v1/audience/{id}` | Retrieve a member with DOB, consent and engagement fields |
| `PUT` / `PATCH` | `/api/v1/audience/{id}` | Update a member |
| `DELETE` | `/api/v1/audience/{id}` | Permanently delete (Admin only) |
| `POST` | `/api/v1/audience/{id}/activate` | Mark active (`deactivated_at` cleared) |
| `POST` | `/api/v1/audience/{id}/deactivate` | Mark inactive (`deactivated_at` set) |
| `POST` | `/api/v1/audience/{id}/opt-out` | Global opt-out across every channel |

### List query parameters

| Parameter | Type | Notes |
|---|---|---|
| `search` | string | Case-insensitive match on full name, email, and phone digits |
| `state` | integer or code | State PK or code (e.g. `MH`) |
| `district` | integer or name | District PK or exact name |
| `city` | string | Partial match |
| `language` | string | Preferred language code |
| `gender` | enum | `MALE`, `FEMALE`, `OTHER`, `PREFER_NOT_TO_SAY` |
| `occupation`, `department` | integer | Master/foreign key IDs |
| `age_min`, `age_max` | integer | Derived from date of birth; members without DOB are excluded |
| `is_active`, `consent_given`, `is_unsubscribed` | boolean | `true`/`false` |
| `source` | enum | `MANUAL` or `CSV_IMPORT` |
| `created_from`, `created_to` | ISO date | Inclusive creation-date range |
| `ordering` | string | `full_name`, `created_at`, `date_of_birth`, `state`, `updated_at`, `email`; prefix `-` for descending |
| `page`, `page_size` | integer | Page size must be 10, 20, 50, or 100 (default 20) |

Filters are server-side only. Invalid values return `400` with field-level
`details`.

### Stats response

```json
{
  "total": 1240,
  "active": 1180,
  "inactive": 60,
  "opted_out": 22,
  "no_consent": 85,
  "by_language": [{ "code": "hi", "name": "Hindi", "count": 720 }],
  "by_state": [{ "id": 1, "name": "Maharashtra", "count": 340 }]
}
```

The stats endpoint applies the same filters as the list when query parameters
are supplied.

---

## Create / update payload

```json
{
  "full_name": "Asha Verma",
  "email": "asha@example.org",
  "phone": "9876543210",
  "date_of_birth": "1990-04-12",
  "gender": "FEMALE",
  "preferred_language": "hi",
  "state": 1,
  "district": 3,
  "city": "Pune",
  "occupation": 2,
  "department": 4,
  "designation": "Officer",
  "organization_name": "Ministry of Health",
  "consent_given": true,
  "consent_source": "Registration form 2026",
  "consent_email": true,
  "consent_sms": false,
  "consent_whatsapp": false,
  "consent_push": false,
  "is_active": true
}
```

Validation rules:

- `full_name`, `preferred_language`, and `state` are required; at least one of
  `email` or `phone` must be present.
- Phone numbers are normalized to E.164 with India (`+91`) as the default
  region. Invalid numbers are rejected with a field-level error.
- Email uniqueness is case-insensitive; phone uniqueness uses the normalized
  value. Both create and update paths run duplicate checks in the service layer,
  and database unique indexes protect against race conditions.
- Duplicate contacts return `400` with `error.code = "duplicate"` and
  field-specific `details` (`email` or `phone`).
- Date of birth cannot be in the future. Age is computed on read and accounts
  for whether the birthday has occurred.
- `district` must belong to the supplied `state`.
- `consent_source` is required when `consent_given` is `true`, and channel
  consent flags cannot be set without overall consent.
- Inactive or opted-out members are excluded from future campaign eligibility.

Create and update responses use the detail serializer.

---

## Bulk status

`POST /api/v1/audience/bulk-status`

```json
{
  "ids": [1, 2, 3],
  "action": "activate"
}
```

- `ids` accepts between 1 and 500 members.
- `action` is `activate` or `deactivate`.
- Returns `{ "updated": 3, "action": "activate" }`.

---

## Master data endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/meta/languages` | 13 seeded languages (`code`, `name`, `native_name`, `script`, `is_rtl`) |
| `GET` | `/api/v1/meta/states` | 36 states and union territories |
| `GET` | `/api/v1/meta/districts?state={id}` | Districts for a state (empty until LGD data is imported) |
| `GET` | `/api/v1/meta/occupations` | Seeded occupation categories |
| `GET` | `/api/v1/departments` | Organization departments |

---

## Seed data and known limitations

`python manage.py seed_masters` is idempotent and seeds:

- 13 languages: Hindi, English, Bengali, Telugu, Marathi, Tamil, Urdu, Gujarati,
  Kannada, Odia, Malayalam, Punjabi, Assamese.
- 36 states/UTs with census/LGD state codes.
- 11 occupation categories.

**Districts are intentionally not invented.** The repository does not ship an
authoritative district dataset. Load them from an official LGD CSV:

```bash
docker compose exec backend python manage.py seed_districts --file /path/to/lgd-districts.csv
```

Expected columns: `state_code,name,lgd_code`. Until that import runs, the
district selector and district filter are empty, and members can still be saved
without a district.

**CSV import is not implemented in this milestone.** The audience `source`
field already supports `CSV_IMPORT`, and the UI exposes a disabled "Import CSV"
button. The `import_job` foreign key and import job tracking are deferred with
the CSV import feature.

---

## Frontend routes

| Route | Purpose |
|---|---|
| `/audience` | Listing with summary cards, filters, sorting, pagination |
| `/audience/new` | Create form (`audience.write`) |
| `/audience/[id]` | Detail view with role-aware actions |
| `/audience/[id]/edit` | Edit form (`audience.write`) |

The Communication Team sees masked contact data and no write actions. Hard
delete is hidden for everyone except Administrators and always requires a
confirmation dialog.
