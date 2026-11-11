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
| Import template, CSV upload, row errors, error CSV | `audience.import` | `ADMIN` role only |
| Import history and job status | `audience.view` | — |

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
| `GET` | `/api/v1/audience/import/template` | Download the header-only CSV template |
| `POST` | `/api/v1/audience/imports` | Upload a CSV and queue an import job |
| `GET` | `/api/v1/audience/imports` | Paginated import history (newest first) |
| `GET` | `/api/v1/audience/imports/{id}` | Import status, progress and counts |
| `GET` | `/api/v1/audience/imports/{id}/errors` | Paginated row errors (no raw cell values) |
| `GET` | `/api/v1/audience/imports/{id}/errors.csv` | Download the escaped error report |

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
  "is_active": true
}
```

- `ids` accepts between 1 and 500 member IDs; duplicates are removed.
- `is_active` is a boolean (`true` activates, `false` deactivates).
- Returns `{ "updated": 3 }`.

---

## CSV import

Import runs through a job so the browser never waits on a full file. File-level
problems reject the upload (HTTP `400`) and **no job is created**; row-level
problems become reports on a completed job.

### File rules

| Rule | Value |
|---|---|
| Extension | `.csv` only (case-insensitive) |
| Max size | 5 MB (`IMPORT_MAX_FILE_MB`) |
| Encoding | UTF-8; a leading BOM is tolerated |
| Delimiter | Comma |
| Header row | Required; names are trimmed, case-insensitive, and must be unique |
| Max data rows | 10,000 (`IMPORT_MAX_ROWS`); fully blank lines are ignored |
| Chunk size | 500 rows per insert transaction (`IMPORT_CHUNK_SIZE`) |

Required headers: `full_name`, `preferred_language`, `state`, and at least one of
`email` / `phone` (both columns must exist; a row may leave one blank). The
complete Appendix B column list, in template order, is:

```
full_name, email, phone, date_of_birth, gender, occupation, preferred_language,
state, district, city, department_code, designation, organization_name,
consent_given, consent_email, consent_sms, consent_whatsapp, consent_push
```

### Value rules

- Lookups (`preferred_language`, `state`, `district`, `occupation`,
  `department_code`) are matched case-insensitively by code **or** name.
  Unknown values report every accepted value in the error message. Districts
  must belong to the row's state.
- `gender` accepts `Male`, `Female`, `Other`, `Prefer not to say`
  (case-insensitive).
- `date_of_birth` is `YYYY-MM-DD`, not in the future, and at most 120 years old.
- Phones are normalized to E.164 (India `+91` default); invalid numbers are
  row errors.
- Booleans accept `yes/true/1/y` and `no/false/0/n`.
- A row with `consent_given = no` cannot grant channel consent. Blank consent
  cells inherit the form-level confirmation and channel consent defaults to the
  row's `consent_given`.
- Every row is validated independently. A bad row never blocks the rows after
  it.

### Duplicates

Duplicates are detected against the database and against earlier rows in the
same file, by lowercased email **or** normalized phone. The first occurrence wins
and later ones are reported with `duplicate_in_file` or `duplicate_existing`.
Duplicate rows are counted in `duplicate_count`, not `error_count`, but they are
listed by the row-errors and error-CSV endpoints for visibility.

### Upload

`POST /api/v1/audience/imports` — `multipart/form-data`, `audience.import`
(Admin).

| Field | Type | Notes |
|---|---|---|
| `file` | file | The CSV |
| `consent_confirmed` | boolean | Must be `true`; the UI label is "I confirm these recipients have consented to be contacted" |
| `consent_source` | string | Required, non-blank, max 200 chars, e.g. "Website registration, paper form, event registration". Stored as `consent_source` on consenting members |

Response: HTTP `202 Accepted`.

```json
{
  "job": {
    "id": 42,
    "file_name": "audience-march.csv",
    "status": "QUEUED",
    "status_display": "Queued",
    "consent_confirmed": true,
    "consent_source": "Website registration",
    "total_rows": 1200,
    "processed_rows": 0,
    "created_count": 0,
    "duplicate_count": 0,
    "error_count": 0,
    "progress_percent": 0,
    "failure_message": "",
    "uploaded_by": 1,
    "uploaded_by_name": "Asha Verma",
    "created_at": "2026-03-04T09:15:00Z",
    "started_at": null,
    "finished_at": null
  }
}
```

File-level failures return `400` with `error.code = "invalid_file"` (or
`validation_error` for form fields) and create no job. Common `details`:

| Code | Detail keys | Cause |
|---|---|---|
| `invalid_file` | — | Wrong extension, empty file, non-UTF-8, missing/duplicate headers |
| `invalid_file` | `missing_headers`, `required_headers` | Required headers absent |
| `invalid_file` | `size_bytes`, `max_bytes` | File exceeds 5 MB |
| `invalid_file` | `row_count`, `max_rows` | More than 10,000 data rows |
| `validation_error` | `consent_confirmed` | Confirmation not ticked |
| `validation_error` | `consent_source` | Blank or longer than 200 characters |

### Status lifecycle

`QUEUED → PROCESSING → COMPLETED | COMPLETED_WITH_ERRORS | FAILED`

| Status | Meaning |
|---|---|
| `QUEUED` | Accepted, not yet claimed by the worker |
| `PROCESSING` | Rows are being validated and inserted |
| `COMPLETED` | Every row was created or reported as a duplicate |
| `COMPLETED_WITH_ERRORS` | Finished, but at least one row was invalid |
| `FAILED` | Processing crashed or consent metadata was missing; `failure_message` explains it |

A duplicates-only import is `COMPLETED`. An unexpected crash marks the job
`FAILED`, while chunks already committed stay in the audience and remain
reported in `created_count`. Retrying the same file is therefore safe: existing
contacts come back as `duplicate_existing`. Row errors are retained across a
retry.

`processed_rows`, `created_count`, `duplicate_count`, and `error_count` are
persisted after each chunk and always satisfy
`created_count + duplicate_count + error_count = total_rows` at a terminal
state.

### Processing backend

`IMPORT_EXECUTION_MODE=celery` (default) dispatches `audience.process_import_job`
to the existing Celery worker. If the broker is unreachable,
`IMPORT_SYNC_FALLBACK=true` (default) runs the job in-process instead. Setting
`IMPORT_EXECUTION_MODE=sync` always runs synchronously, which is what the test
suite uses.

The uploaded text is held on the job only while it is queued/processing and is
cleared on **every** terminal path (success, validation failure, and crash). No
permanent copy of the file content is stored.

### History and status

`GET /api/v1/audience/imports?status=FAILED&page=1&page_size=20` — `audience.view`.
Newest first, paginated with the same 10/20/50/100 page sizes as the audience
list. An unknown `status` returns `400` with `details.status`.

`GET /api/v1/audience/imports/{id}` — the same `job` object shown above.

### Row errors

`GET /api/v1/audience/imports/{id}/errors` — `audience.import`, paginated.
Raw cell values are deliberately excluded here so read-only roles never see
unmasked contacts.

```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 7,
      "row_number": 14,
      "field": "preferred_language",
      "error_code": "unknown_lookup",
      "message": "Unknown language 'Klingon'. Accepted values: ..."
    },
    {
      "id": 8,
      "row_number": 21,
      "field": "email",
      "error_code": "duplicate_existing",
      "message": "Duplicate email address 'asha@example.org' already in the database; the first occurrence was kept."
    }
  ]
}
```

| Error code | Field | Meaning |
|---|---|---|
| `required` | field | Required value missing |
| `invalid_format` | field | Bad email, phone, date, or extra cells in the row |
| `invalid_value` | field | Out-of-range, future DOB, wrong boolean |
| `unknown_lookup` | field | Language/state/district/occupation/department not found |
| `district_state_mismatch` | `district` | District exists but belongs to another state |
| `consent_required` | `consent_given` | Channel consent without overall consent |
| `duplicate_in_file` | `email` / `phone` | Repeated earlier in the same file |
| `duplicate_existing` | `email` / `phone` | Already in the database |

### Error report CSV

`GET /api/v1/audience/imports/{id}/errors.csv` — `audience.import`.
`text/csv; charset=utf-8`, filename `sandesh-import-<id>-errors.csv`, UTF-8 BOM
so Indic text opens correctly in Excel.

Columns: `row_number, field, error_code, message` followed by the original values
of all 18 Appendix B columns. Any cell whose trimmed value starts with `=`, `+`,
`-`, or `@` is prefixed with `'` to block spreadsheet formula injection.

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

**CSV import is available.** See [CSV import](#csv-import) for the file contract,
consent capture, status lifecycle, and error reporting. Imported members use
`source = CSV_IMPORT` and are linked to the job through `import_job`.

---

## Frontend routes

| Route | Purpose |
|---|---|
| `/audience` | Listing with summary cards, filters, sorting, pagination |
| `/audience/new` | Create form (`audience.write`) |
| `/audience/[id]` | Detail view with role-aware actions |
| `/audience/[id]/edit` | Edit form (`audience.write`) |
| `/audience/import` | Four-step import wizard: template → upload → consent → progress (`audience.import`) |
| `/audience/imports` | Import history with status filter and pagination (`audience.view`) |
| `/audience/imports/[id]` | Job detail: progress, counts, row errors, error CSV download |

The wizard polls the job status until it reaches a terminal state and then shows
created / duplicate / error counts with a link to the error report. Uploading the
same file again creates a new job instead of overwriting history, and the
"Import CSV" action on `/audience` is hidden without `audience.import` while
"Import history" stays available to `audience.view`.

The Communication Team sees masked contact data and no write actions. Hard
delete is hidden for everyone except Administrators and always requires a
confirmation dialog.
