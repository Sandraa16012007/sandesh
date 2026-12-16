# Campaigns API (`/api/v1/campaigns`)

Campaign lifecycle for targeted messaging (PRD Sections 8.5, 9.8, 10.10).
Mounted **without a trailing slash**. All timestamps are stored in UTC; clients
render them in IST.

## Permissions

| Action | Permission | Notes |
|---|---|---|
| List, detail, history, linked templates | `campaigns.view` | All authenticated roles |
| Create | `campaigns.create` | All active roles |
| Update, delete | `campaigns.create` + ownership or `campaigns.manage` | Draft only |
| Submit | `campaigns.create` | Creator/manager |
| Approve, reject, revert, cancel | `campaigns.manage` | ADMIN / CAMPAIGN_MANAGER approver |
| Link / set-default / unlink template | `campaigns.manage` | Draft only |

`COMMUNICATION_TEAM` can create campaigns and edit or submit its own drafts.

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

### Saved AI draft versions

All paths below are relative to `/api/v1/campaigns/{id}`.

| Method | Path | Result |
|---|---|---|
| POST | `/generate` | 200 with a saved version 1. Existing response fields and action types are supported. |
| GET | `/generated-content` | 200 with paginated versions, newest first. Supports `page` and `page_size` (maximum 100). |
| GET | `/generated-content/{content_id}` | 200 with the specified version. IDs from another campaign return 404. |
| PATCH | `/generated-content/{content_id}` | 201 with a manual successor to the latest version in that lineage. |
| POST | `/generated-content/{content_id}/regenerate` | 201 with an AI-generated successor to the latest version in that lineage. |

Read endpoints require `campaigns.view`. Writes require `campaigns.manage`
or `campaigns.create` with campaign ownership. Writes on a campaign outside
`DRAFT` return 400. A revision or regeneration against a version with an
existing successor returns 409 `stale_version`.

Each result includes the structured copy, channel variants, placeholders, provider,
and model, plus `id`, `campaign_id`, `generation_request_id`, `author_id`,
`created_at`, `status` (`DRAFT`), `operation`, `version` and `parent_id`.
FastAPI also supplies `prompt_type` and `prompt_version`. A version 1 has a
null parent. Each successor retains its parent and increases the version by one.

Generation accepts optional `instructions`, `tone`, `channels`, and
`prompt_type`. Channel choices are `EMAIL`, `SMS`, `WHATSAPP`, `PUSH` and `WEB`.
The default set is Email, SMS and WhatsApp. Prompt styles are `awareness`,
`announcement`, `emergency_alert`, `educational_notice`, and
`organizational_update`. The campaign category determines the default style.
The existing `/generate` route accepts `action_type` values `generate`,
`regenerate`, `shorten` and `expand`, and starts a new lineage for each
successful request. The explicit regenerate endpoint inherits generation
options from the parent and uses the current campaign brief. Send `{}` to
reuse those options or supply overrides.

Manual revision accepts any subset of `campaign_title`, `subject`, `content`
and `variants`, with at least one field required. Supplying `variants` replaces
the variant list. Each variant takes `channel`, `content` and optional
`subject`, which is required for Email. SMS and Push bodies allow up to 160
and 100 characters respectively. The API recalculates variant counts and
placeholders. Manual revisions use no AI quota.

For safe retries, send an `Idempotency-Key` with each write (1–128 printable
ASCII characters without spaces). Keys are scoped to the authenticated author
and campaign. A matching successful request replays the original version and
status code. Reusing the key for another payload or operation returns 409
`idempotency_conflict`. Omitting the key starts a new operation. Upstream
failures leave no saved version and the same key can be retried. Quota
exhaustion returns 429 with `Retry-After`. An unavailable quota store returns
503. Missing draft tables return 503 `draft_storage_unavailable` before a
provider call. Django propagates upstream errors without automatically retrying.

### Quality screening and content review

Routes are relative to `/api/v1/campaigns/{id}/generated-content/{content_id}` and use the existing Django JWT. The content ID identifies the exact saved draft, translation, personalization or optimization version. Check and submit require campaign ownership with `campaigns.create`, or `campaigns.manage`. Decisions and template linkage require `campaigns.manage`. Template creation also requires `templates.write`. All writes here require a `DRAFT` campaign.

| Method | Path | Request and result |
|---|---|---|
| POST | `/quality-check` | Empty body or `{}`. Screens the saved title, subject, body and all variants. Returns 201 with a new report, or 200 with the existing current review. |
| GET | `/reviews` | Requires `campaigns.view`. Paginated review history, newest first, with a `stale` flag for each report. |
| GET | `/review-audit` | Requires `campaigns.view`. Paginated events for this version, with action, review ID, actor ID, timestamp and optional template ID. |
| POST | `/reviews/{review_id}/submit` | Optional `{"comment":"..."}`. Moves a current `CHECKED` report with `PASS` or `WARNING` to `PENDING_REVIEW`. |
| POST | `/reviews/{review_id}/approve` | Optional `{"comment":"..."}`. Moves a current pending report to `APPROVED`. Reviewers should resolve or verify warnings before deciding. |
| POST | `/reviews/{review_id}/reject` | Required nonblank `{"comment":"..."}`. Moves a current pending report to `CHANGES_REQUESTED`. Save and screen a new revision to resubmit. |
| GET | `/reviews/{review_id}/template?channel_hint=ANY` | Requires `campaigns.manage`. Returns a paginated list of active templates that match the approved copy exactly. |
| POST | `/reviews/{review_id}/template` | Returns 201 and the campaign template link. Send either `{"name":"Library notice"}` to create a reusable template or `{"template_id":42}` to link an existing matching template. |

Review responses include `id`, `content_id`, `content_version`, `status`, `stale`, `checked_at`, `submitted_by`, `submitted_at`, `submission_comment`, `reviewed_by`, `reviewed_at`, `reviewer_comment`, and `report`. The report includes the language, policy fingerprint and overall `PASS`, `WARNING`, or `BLOCKED` status. Findings carry `code`, `status`, `field`, `reason` and `recommendation`. Comments allow up to 2,000 characters. Audit entries record IDs and actions and omit copy and comments.

The collection `GET /api/v1/campaigns/{id}/generated-content/review-candidates` lists drafts, translations, personalizations and optimizations. Add `/{content_id}` to open a specific version. Both require `campaigns.view`. The response includes saved copy, kind, version, language, staleness and translation acceptance metadata. The scoped review audit omits email, IP address, copy and comments. The platform audit log requires `audit.view`.

Template creation defaults to `ANY` and uses the selected primary subject and body. Set `channel_hint` to `EMAIL`, `SMS` or `WHATSAPP` to select a channel variant. Existing templates must be active and match the selected language, category, channel and normalized copy. A campaign accepts one template per channel and language, with one optional explicit default across links.

Use `GET /api/v1/campaigns/{id}/generated-content/{content_id}/template` to list matches and `POST` on that route to include the selected version before campaign approval. This works before separate translation acceptance or content review. The existing review-specific template route validates the explicitly selected report for provenance. Ordinary attachment works for reusable templates. Template reads include `language_code` for locale matching alongside the existing language ID.

Linking original Studio copy includes its saved language variants in `approval_summary.copies`, keyed by `template_id` and `language`. Use `PATCH /api/v1/campaigns/{id}/copy` in Draft or Pending Approval to save campaign-level `organization_name` and `contact_info`, or a variant override with `template_id`, `language`, `subject`, and `body`. Campaign approval freezes both copy and campaign render values. The preview accepts an optional `language` and returns unresolved placeholder names in `missing_values`.

`DELETE /api/v1/campaigns/{id}` requires campaign management permission, or create permission and ownership of a draft. It returns 204 after deleting campaign-owned delivery and engagement history. It returns `409 open_schedule` while a scheduled or active occurrence or an in-flight send remains. Templates, audience records, consent, and unsubscribe state are shared and are preserved.

IDs outside the campaign, version or review scope return **404**. Missing permissions return **403**. Superseded copy, stale explicitly selected reports, invalid review transitions, and conflicting templates return **409** on affected preparation or review writes. Bad upstream reports and policy mismatches return **502**.

Submit and approve through the campaign endpoints. Approval validates the linked template fields and freezes the exact included copy and audience count in the same transaction. Invalid copy returns **400** with its channel, language, and field in `error.details.copy`. Campaign detail includes `approval_summary` for copy previews, coverage gaps and readiness. The UI sends its `copy_revision` back on approval. A newer selection or template edit then returns **409** `approval_copy_changed`. Content screening provides risk signals for a human reviewer. [FastAPI endpoint and deployment policy](../ai-service.md#quality-and-compliance-screening)

### Draft personalizations

Base path `/api/v1/campaigns/{id}/generated-content/{content_id}/personalizations`

| Method | Behavior |
| --- | --- |
| `POST` | Create one variation per requested active segment, in request order. Requires `segments.view` and `campaigns.create` for the campaign owner or `campaigns.manage` for any campaign. The campaign must be `DRAFT` and the source must be the latest revision of its English draft chain with the current campaign category. |
| `GET` | List saved variations and their revisions for the specified source, including history for superseded sources. Requires `campaigns.view`. Uses standard campaign pagination. |

Supply one to ten unique saved segment IDs. `method` defaults to `local` and accepts `local` for this phase. The requested segments specify the audience for the copy and leave the campaign's delivery target intact.

```json
{
  "segment_ids": [12, 34],
  "method": "local"
}
```

HTTP 201 returns `{"results": [...]}` with one `GeneratedContent` representation per segment. Each item adds `personalization_source_id`, `source_version`, `source_hash`, `segment_id`, `audience_profile` (`group` and `basis`), and `method`. Its `status` is `PERSONALIZED`, its `operation` is `personalize`, and `metadata` identifies the rules version and changed fields. `version` starts at 1 for each source and segment. A subsequent successful POST adds a revision with `parent_id` pointing to the previous variation for that source and segment. Selecting a newer source starts a new history. Saved variations are available from this endpoint.

The batch is atomic. Invalid input, archived or missing segments, and non-draft campaigns return 400. Missing or out-of-scope sources return 404. A superseded draft or a source from a previous campaign category returns 409. AI service failures return 502, 503, or 504. The caller can retry a failed request explicitly.

#### Setup and first request

1. From the repository root, rebuild the services and apply the backend migrations.

   ```bash
   docker compose up -d --build backend ai-service
   docker compose exec backend python manage.py migrate
   ```

2. Use the existing `AI_SERVICE_URL` and `AI_SERVICE_TOKEN` configuration. Local mode requires no model download or API key. For an installation without occupation master data, run `docker compose exec backend python manage.py seed_masters` before creating occupation-based segment filters.
3. Save an English draft in a `DRAFT` campaign, create active segments with different filters, and collect their IDs. Use the latest draft ID as `content_id`.
4. Send the POST with an authorized user's `Authorization: Bearer <access-token>` header and `Content-Type: application/json`. Compare the returned copy and profiles, then GET the same path to verify the saved history.

For the internal contract and profile rules, see the [AI service personalization guide](../ai-service.md#audience-personalization).

### Copy analysis and optimization

Base path `/api/v1/campaigns/{id}/generated-content/{content_id}`. The Django API derives the copy, category, and language from the saved revision. The caller supplies the revision ID and any permitted editing options.

| Method and path | Behavior |
| --- | --- |
| `POST /sentiment` | Send an empty body or `{}`. Analyzes the primary subject and body of a saved draft, audience variation, translation, or optimization. Requires `campaigns.view`. |
| `GET /optimizations` | Lists paginated comparison history for the specified draft, variation, or translation. Requires `campaigns.view`. |
| `POST /optimizations` | Saves an immutable `OPTIMIZED` version. Requires a `DRAFT` campaign and an owner with `campaigns.create` or a user with `campaigns.manage`. The source and any upstream draft must be current and match the campaign category. |

Analysis returns `content_id`, `source_hash`, `language`, `rules_version`, `cached`, `sentiment`, `tone`, `suggestions`, and `limitations`. The sentiment finding identifies its method and analysis language. Only the multilingual model emits an `uncalibrated_model_score`. Tone findings give the level, detected evidence, and guidance for urgency, formality, clarity, empathy, and actionable language. Django caches reports by revision, source hash, and analyzer profile. Fallback results expire after 10 minutes so a later request can try the model again.

Send `{}` or `{"method":"local"}` to apply available local style rules. `{"method":"gemini"}` explicitly requests one provider call to select from eligible style edits. For a manual edit, send `{"method":"manual","parent_id":42,"copy":{"subject":"Updated subject","content":"Updated body"}}`. Omit `parent_id` when creating the first optimization from the original selected copy. Manual editing preserves each field’s original placeholders and enforces copy length limits. Channel variants are outside this phase’s optimization scope.

HTTP 201 returns the saved copy and a structured `comparison`, including `before_content_id`, `before`, `after`, and `changed_fields`. Automated edits also include `before_tone` and `after_tone`. Sentiment analysis of either revision is available through `/sentiment`. The source link, source hash, and source version are retained. Optimization branches carry no review decision. Use an `Idempotency-Key` for explicit write retries. A matching successful request returns the same version.

Invalid inputs, no applicable edits, or a non-draft campaign return 400. A stale source or manual parent and conflicting replay keys return 409. Explicit Gemini quota exhaustion returns 429 with `Retry-After`. Upstream failures return 502, 503, or 504. See the [model and Studio setup](../ai-service.md#sentiment-and-tone-optimization).

### Draft translations

Base path `/api/v1/campaigns/{id}/generated-content/{content_id}/translations`

| Method and path | Behavior |
| --- | --- |
| `POST` base path | Send `{"target_languages":["hi","ml","bn","mr"]}` with one to four distinct targets. The latest saved English version of a draft can be translated by its creator with `campaigns.create` or a user with `campaigns.manage`. |
| `GET` base path | List a source draft's translations, including stale versions. Requires `campaigns.view`. |
| `GET /jobs` | Return `{"job": …}` for the selected source, preferring active jobs, or `{"job":null}`. Requires `campaigns.view`. |
| `GET /jobs/{job_id}` | Poll one job scoped to the campaign and exact source. Requires `campaigns.view`. |
| `GET /{translation_id}` | Read an individual translation scoped to the campaign and source. Requires `campaigns.view`. |
| `PATCH /{translation_id}` | Set `{"review_status":"approved","review_notes":"Ready to use."}` (Accept) or `review_status: "rejected"` (Needs Changes) on the latest translation revision. Notes are optional (up to 2,000 characters). Requires a draft campaign and `campaigns.manage`. |
| `POST /{translation_id}/revisions` | Supply a changed `subject` and/or `content`, with an optional `channel` for channel copy. Creates a new pending revision with HTTP 201. Requires the same ownership and draft permissions as translation. |

POST returns HTTP 202 with the job ID, a `Location` status URL, and one progress item per target in `results`. A job is `queued`, `running`, `completed` (including partial successes), or `failed`. Each item has `language` and `status` (`queued`, `running`, `ok`, or `error`). Successes include `cached` and `translation_id`, while errors carry a controlled `code`. Use the translation detail endpoint to read saved output and review status. Posting the same set of targets in any order reuses the same job for the same source hash, provider, and resolved checkpoint. Set `retry_failed: true` to reopen only unsaved failures on a finished job.

Each saved success supplies the latest translation revision for the same language, source snapshot, and configured model profile. Set an explicit model SHA in both services when upgrading a model to create a separate set of translations. Requests retry any failed targets. Revisions retain source and model provenance, preserve the original placeholders per edited field, and link to the previous translation through `parent_id`. Previous versions retain their notes and review status. The API exposes `is_latest` for translation history and `stale` for source freshness. Stale edits or reviews and out-of-scope writes return 409 and 404 respectively. Validation errors return 400, and upstream transport failures return 502, 503, or 504.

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
