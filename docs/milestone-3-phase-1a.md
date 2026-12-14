# Milestone 3 Phase 1

Phase 1A verifies the existing path from audience and segment creation through translation review and campaign approval. Phase 1B adds a local command for one-recipient email and SMS smoke tests. The fixture ends at campaign approval. The reach, scheduling, delivery and engagement contract is proposed for Phases 2–3.

## Local setup and regression commands

From a clean checkout, use PowerShell at the repository root, Docker Desktop with Linux containers, Docker Compose with `run --env-from-file` support, Node.js (the verification used Node 26), and Python 3 for the isolated demo runner. Start Docker Desktop before running the commands. Keep existing `.env` files and volumes if reusing a workspace. The backend entrypoint runs migrations at startup.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d --build --wait
docker compose ps
curl.exe -fsS http://localhost:8000/api/v1/health/
curl.exe -fsS http://localhost:8001/health
docker compose exec -T backend python manage.py migrate --check
# Run on a fresh development database.
docker compose exec -T backend python manage.py seed_masters
docker compose exec -T backend python -m pytest -p no:cacheprovider -q apps/campaigns/tests apps/audience/tests apps/segments/tests apps/templates/tests
docker compose exec -T ai-service python -m pytest -p no:cacheprovider -q tests/test_translate.py
```

The Django tests use pytest-django's separate test database. Keep volume removal and database resets out of this workflow. The expected Compose services are `db`, `redis`, `mailpit`, `backend`, `ai-service`, `worker` and `translation-worker`. Mailpit is at port `8025`. `seed_masters` is the command for language and state data. For an interactive dashboard account, run `docker compose exec backend python manage.py create_initial_admin` and follow the prompts. The isolated demo provisions its own users. The smoke command works without a dashboard account, AI credentials, or model weights.

```powershell
Set-Location frontend
if (-not (Test-Path .env.local)) {
    @('BACKEND_INTERNAL_URL=http://localhost:8000', 'NEXT_PUBLIC_ENABLE_MSW=false') | Set-Content .env.local
}
npm ci
npm run dev
```

```powershell
npm run test -- --maxWorkers=2
npm run lint
npm run build
npx tsc --noEmit
```

Open `/dashboard` on the port shown by Next.js. Run `tsc` after the production build because the build regenerates `.next/types`.

## Phase 1B campaign delivery smoke tests

Run these from the repository root with the Compose stack healthy. The command sends a fixed, short plain-text message with no link or action requested. Without `--send` it validates the destination and, for live modes, the allowlist and required settings. A dry run makes no SMTP, HTTPS, or Redis request. The `--send` flag also lets the local Mailpit and mock transports exercise their send paths.

```powershell
docker compose exec -T -e CAMPAIGN_EMAIL_PROVIDER=mailpit backend python manage.py smoke_campaign_delivery email --to campaign-smoke@example.test
docker compose exec -T -e CAMPAIGN_EMAIL_PROVIDER=mailpit backend python manage.py smoke_campaign_delivery email --to campaign-smoke@example.test --send
docker compose exec -T -e CAMPAIGN_SMS_PROVIDER=mock backend python manage.py smoke_campaign_delivery sms --to +12025550101 --send
docker compose exec -T -e RUN_MAILPIT_SMOKE_TEST=1 backend python -m pytest -p no:cacheprovider -q apps/campaigns/tests/test_smoke_delivery.py
```

Expect `result=dry_run`, `result=accepted` and `result=simulated`, respectively. In the Mailpit inbox at `http://localhost:8025`, open **SANDESH campaign delivery smoke test**. The opt-in Mailpit test sends to a unique synthetic address and reads the received subject and body through Mailpit. The live-provider tests stub outbound requests and cap storage. With `RUN_MAILPIT_SMOKE_TEST` unset, the Mailpit receipt test is skipped.

Use exact comma-separated destinations you control in the live allowlists. Enter SMS numbers in E.164 form. The command rejects multiple recipients and the Phase 1A fixture destinations even if they appear in a live allowlist. `CAMPAIGN_EMAIL_LIVE_DAILY_CAP` and `CAMPAIGN_SMS_LIVE_DAILY_CAP` each accept `0` (disabled) or `1` (one provider attempt per UTC day in this Redis instance). Email shares its cap across Brevo and Gmail. Provider errors and timeouts consume the reserved attempt. Check the provider dashboard for an uncertain result before trying another day. The cap applies to the smoke command on this stack. Keep `EMAIL_*` and `DEFAULT_FROM_EMAIL` for account mail. `CAMPAIGN_PUBLIC_BASE_URL` is a placeholder for later phases.

### Brevo HTTPS to your own inbox

Use a Brevo Free account with unused email quota and a verified sender. The Free plan includes 300 email sends per day. Verify a sender you already control and create an API key. Brevo may rewrite the visible sender for a free or unauthenticated domain. Use Mailpit if your account cannot send without purchasing anything. [Free limits](https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan) · [Sender verification](https://help.brevo.com/hc/en-us/articles/208836149-Create-a-new-sender-From-name-and-From-email) · [Sender rewriting](https://help.brevo.com/hc/en-us/articles/14925263522578-Comply-with-Gmail-Yahoo-and-Microsoft-s-requirements-for-email-senders) · [Send API](https://developers.brevo.com/reference/send-transac-email)

Create the ignored file `.env.campaign-brevo.local` in the repository root and fill in your own values. Compose injects this file into the one-off container. Keep the API key out of command arguments and screenshots.

```dotenv
CAMPAIGN_EMAIL_PROVIDER=brevo
CAMPAIGN_BREVO_API_KEY=REPLACE_WITH_API_KEY
CAMPAIGN_BREVO_SENDER_EMAIL=REPLACE_WITH_VERIFIED_SENDER
CAMPAIGN_EMAIL_LIVE_ALLOWLIST=REPLACE_WITH_YOUR_INBOX
CAMPAIGN_EMAIL_LIVE_DAILY_CAP=1
```

```powershell
$campaignSmokeInbox = Read-Host 'Enter the same inbox you allowlisted'
docker compose run --rm --no-deps -T --env-from-file .env.campaign-brevo.local backend python manage.py smoke_campaign_delivery email --to $campaignSmokeInbox
if ($LASTEXITCODE -ne 0) { throw 'Brevo dry run failed' }
docker compose run --rm --no-deps -T --env-from-file .env.campaign-brevo.local backend python manage.py smoke_campaign_delivery email --to $campaignSmokeInbox --send
```

Record `mode=brevo result=accepted` and the `provider_message_id` after a successful command. Confirm receipt separately by opening the message in your inbox or spam folder. Keep the result and receipt time in your local verification notes.

### TextBee HTTPS to your own test number

Start a **60-minute timer** when you begin setup. Use an existing Android device with a SIM that includes an SMS allowance for the destination and a TextBee Free account. TextBee’s Free plan currently lists one active device, 50 messages per day and 300 per month. It sends through the handset's SIM, so check the allowance for the relevant SIM and recipient before submitting. Use mock SMS if you lack an eligible device or allowance. [Free plan](https://textbee.dev/pricing) · [Android setup](https://textbee.dev/docs/getting-started/setting-up-textbee) · [Send API](https://textbee.dev/docs/sending-sms/sending-sms)

Verify the TextBee account email, connect the handset, enable the gateway, grant SMS permission, and confirm the device is online. Configure the handset’s preferred SMS SIM if it has multiple SIMs. Copy that device’s ID and create an API key. Put your key, device ID and test number in the ignored `.env.campaign-textbee.local` file.

```dotenv
CAMPAIGN_SMS_PROVIDER=textbee
CAMPAIGN_TEXTBEE_API_KEY=REPLACE_WITH_API_KEY
CAMPAIGN_TEXTBEE_DEVICE_ID=REPLACE_WITH_DEVICE_ID
CAMPAIGN_SMS_LIVE_ALLOWLIST=REPLACE_WITH_YOUR_E164_NUMBER
CAMPAIGN_SMS_LIVE_DAILY_CAP=1
```

```powershell
$campaignSmokeNumber = Read-Host 'Enter the same E.164 test number you allowlisted'
docker compose run --rm --no-deps -T --env-from-file .env.campaign-textbee.local backend python manage.py smoke_campaign_delivery sms --to $campaignSmokeNumber
if ($LASTEXITCODE -ne 0) { throw 'TextBee dry run failed' }
docker compose run --rm --no-deps -T --env-from-file .env.campaign-textbee.local backend python manage.py smoke_campaign_delivery sms --to $campaignSmokeNumber --send
```

Record `mode=textbee result=accepted` and the `provider_message_id` (the TextBee batch ID) if accepted. Separately confirm that the test number actually received the SMS. **At 60 minutes**, if receipt is still unverified, end live setup and record the actual provider outcome and `receipt unverified`. Use the mock SMS command above for the demo. Keep the normal environment on `CAMPAIGN_SMS_PROVIDER=mock`.

### Gmail SMTP fallback

Consider Gmail only if you already have an account that allows app passwords, has 2-Step Verification enabled, and can reach `smtp.gmail.com:587` from Docker. The command uses Django’s existing SMTP backend with STARTTLS, via separate campaign settings. In an ignored `.env.campaign-gmail.local` file use `CAMPAIGN_EMAIL_PROVIDER=gmail`, `CAMPAIGN_GMAIL_ADDRESS`, `CAMPAIGN_GMAIL_APP_PASSWORD` (enter it without spaces), `CAMPAIGN_EMAIL_LIVE_ALLOWLIST` and `CAMPAIGN_EMAIL_LIVE_DAILY_CAP=1`. Substitute that file in the Brevo email commands. This fallback shares the daily email cap, requires `--send`, and reports SMTP acceptance without a provider ID. If app passwords or SMTP access are unavailable, use Mailpit. [Google app passwords](https://support.google.com/mail/answer/185833?hl=en) · [Gmail SMTP settings](https://support.google.com/a/answer/176600?hl=en)

### Phase 1B verification and gates

PowerShell and Docker Compose v5.6.1 reused the existing development volumes. `docker compose up -d --build --wait` exited 0 with all seven services up. The smoke suite above passed 26 tests, including real local Mailpit receipt and mocked HTTPS rejection, timeout, and acceptance. The one-off `docker compose run --rm --no-deps -T --env-from-file` workflow reached `result=dry_run` for both HTTPS modes with dummy credentials. Ruff, `npm run build` and `npx tsc --noEmit` passed. `npm run lint` exited 0 with 23 warnings. The verification reused installed frontend dependencies.

```powershell
docker compose exec -T -e RUN_MAILPIT_SMOKE_TEST=1 backend python -m pytest -p no:cacheprovider -q
docker compose exec -T backend ruff check apps/campaigns/smoke_delivery.py apps/campaigns/management apps/campaigns/tests/test_smoke_delivery.py config/settings/base.py
```

The full Django run passed 483 tests with 289 existing warnings about static files and Celery test-task collection.

| Transport | Provider acceptance | Confirmed receipt |
| --- | --- | --- |
| Mailpit | SMTP accepted locally | Confirmed by the receipt test against Mailpit's stored subject and body |
| Mock SMS | Simulated locally | No handset receipt applies |
| Brevo | Awaiting your one Free-plan submission and message ID | Awaiting your inbox or spam-folder confirmation |
| TextBee | Optional, awaiting your one Free-plan submission and batch ID | Awaiting your handset confirmation if eligible. Otherwise use mock SMS for the demo. |
| Gmail fallback | Optional, SMTP configuration tested with a stub | No live verification run |

- [x] Phase 1A approved campaign, frozen copy, and fixture outcomes verified.
- [x] Local setup, Mailpit receipt, and mock SMS demo verified.
- [x] Dry-run default, exact allowlist, single destination, cap, missing credentials, and provider error redaction covered.
- [ ] Record Brevo provider acceptance.
- [ ] Confirm Brevo receipt in your inbox.
- [ ] If eligible, record TextBee provider acceptance and confirm receipt separately within the 60-minute time box.

## Repeatable approval demo

```powershell
python scripts/studio_demo.py --milestone-3
```

The existing Studio runner gives each run its own randomly named Compose project and database. It uses mock generation and translation, seeds master data and demo users, and removes only its own temporary project resources when it exits. The normal development stack can stay up. The demo binds to loopback ports `18000` and `18001`. If those ports are occupied, pass `--api-port` and `--ai-port`. Add `--backend-regression` to run the full Django suite on the fixture project's PostgreSQL instance after the walkthrough.

The fixture uses `@example.test` contacts and fictional `+1 202-555-01xx` numbers. Keep all fixture contacts out of every live-send allowlist. The fixture uses campaign APIs and leaves the ordinary development database untouched.

1. The manager creates six Delhi recipients through `POST /api/v1/audience` and opts one out with `POST /api/v1/audience/{id}/opt-out`. All have general and email consent. One has no SMS consent and one has SMS consent with an empty phone.
2. The manager previews and saves **M3 library audience** with Delhi and languages `en`, `hi`, `ta` via `POST /api/v1/segments/preview` and `POST /api/v1/segments`. The members endpoint confirms the five eligible IDs.
3. The Communication Team author creates a draft campaign and revises generated copy to **Library hours** and “Library opens at 10 AM Saturday.” The mock translation job creates a Hindi draft. The author saves the Hindi revision **पुस्तकालय का समय** and “शनिवार को सुबह 10 बजे पुस्तकालय खुलेगा।” The manager accepts that translation. Tamil has no linked approved copy.
4. The author runs quality screening and submits both versions for review. The manager approves each exact version and publishes an `ANY` template for each through the review's `/template` endpoint. Publish English first to make it the default. These are the same copy workflows exposed through **AI Content Studio → Translations** and **Quality & Review**.
5. The author submits the campaign from `DRAFT` to `PENDING_APPROVAL`. Author approval returns `403`. The manager approves it to `APPROVED`. The response reports `audience_count_snapshot=5` and `template_snapshot_status=captured`. `POST /api/v1/campaigns/{id}/preview` confirms both frozen `ANY` templates. In the UI, campaign submission and approval are in campaign detail and preview is on **Templates**.

### Expected reach under the proposed contract

| Fixture recipient | In eligible segment | Email | SMS |
| --- | --- | --- | --- |
| English | Yes | `en` preferred | `en` preferred |
| Hindi | Yes | `hi` preferred | `hi` preferred |
| Tamil | Yes | `en` default | `en` default |
| Globally opted out | No | `GLOBAL_OPT_OUT` | `GLOBAL_OPT_OUT` |
| English, missing phone | Yes | `en` preferred | `MISSING_CONTACT` |
| English, SMS consent off | Yes | `en` preferred | `CHANNEL_CONSENT_MISSING` |

The current segment preview reports **5 eligible, email 5, SMS 4, WhatsApp 0**. Its channel counts only test consent within the eligible segment. The proposed estimate gives **email 5, SMS 3, and 5 distinct reachable recipients across both channels**. English default accounts for one recipient on each channel. The global opt-out is excluded before the campaign estimate's five-member denominator. Of those five, two are excluded on SMS. If a member opts out after run membership is saved, their pending deliveries become `SKIPPED` with `GLOBAL_OPT_OUT`.

## Phase 1A verification log

Local Windows PowerShell run on 2026-12-14. Commands in the frontend rows ran from `frontend/`.

| Command | Observed result |
| --- | --- |
| `docker compose version` | v5.6.1. |
| `docker compose up -d --build` | The sandbox denied access to `dockerDesktopLinuxEngine`. The approved retry rebuilt the application images, restarted the application services, and exited 0. The PostgreSQL and Redis containers stayed running with their existing volumes. |
| `docker compose ps` | Seven services present. Django, FastAPI, PostgreSQL and Redis healthy. Both Celery workers and Mailpit up. |
| `docker compose exec -T worker celery -A config inspect active_queues --timeout 5` | Two nodes online after the rebuild. One consumes `celery` and the other consumes `translation`. |
| `curl.exe -fsS http://localhost:8000/api/v1/health/` | `status`, `database` and `redis` all `ok`. |
| `curl.exe -fsS http://localhost:8001/health` | `healthy`, Redis `connected`, generation provider `mock`. |
| `docker compose exec -T backend python manage.py migrate --check` | Exit 0. No unapplied migrations. |
| `docker compose exec -T backend python -m pytest -p no:cacheprovider -q apps/campaigns/tests apps/audience/tests apps/segments/tests apps/templates/tests` | 263 passed, including Django translation jobs and quality review. The suite emitted 202 warnings about missing `/app/staticfiles/`. |
| `docker compose exec -T ai-service python -m pytest -p no:cacheprovider -q tests/test_translate.py` | 18 passed before and after the Compose rebuild. |
| `npm run dev` | Sandbox returned `spawn EPERM`. Retry reached Next.js 16.4.5, detected the existing same-project server on port 3000 and exited. The existing server stayed running. |
| `curl.exe -sS -o NUL -w '%{http_code}' http://localhost:3000/dashboard` | HTTP 200. |
| `curl.exe -sS -o NUL -w '%{http_code}' 'http://localhost:3000/campaigns/1?tab=templates'` | HTTP 200 for the route shell. The authenticated approval and preview checks ran through Django HTTP APIs. |
| `curl.exe -fsSL --max-redirs 4 http://localhost:3000/api/v1/health/` | Healthy Django response through Next.js. |
| `curl.exe -sS -o NUL -w '%{http_code}' http://localhost:3000/api/v1/campaigns` | HTTP 401 through Next.js for an unauthenticated campaign list request. |
| `npm run test` | Sandbox returned `spawn EPERM`. Retry outside the sandbox ran all 100 tests, with 95 passing and five exceeding the 5-second limit across Dashboard, Audience and AI Content Studio. |
| `npm run test -- --maxWorkers=2` | 100 passed across 19 files with the default test timeouts. |
| `npm run lint` | Exit 0 with 23 warnings and zero errors. |
| `npm run build` | Exit 0. Next.js compiled and generated all 26 static routes. |
| `npx tsc --noEmit` | The initial invocation overlapped the build and reported `TS6053` for regenerated `.next/types` files. The repeat after the build exited 0. |
| `python scripts/studio_demo.py --help` | Exit 0. The existing runner lists `--milestone-3`. |
| `python scripts/studio_demo.py --milestone-3 --backend-regression` | The isolated HTTP workflow approved `CMP-2026-00001`, verified all five segment IDs and both frozen `ANY` previews, and confirmed that an author cannot approve the campaign. The runner's `python -m pytest -p no:cacheprovider -q` passed 457 tests on isolated PostgreSQL with 289 warnings about static files and Celery test-task collection. |
| `git diff --check` | Exit 0. |

The run reused existing frontend dependencies and environment files. Real model inference, authenticated browser click-through and live delivery were outside this verification. The mock translation job, its human review and template publication, and campaign approval were exercised over HTTP.

## Repository findings for Phase 1B

| Area | Behavior to build on |
| --- | --- |
| Campaign state | `Campaign` references a saved segment and records `audience_count_snapshot`. `CampaignTemplate` has unique campaign/language links, `is_default`, `subject_snapshot`, `content_snapshot`, `channel_hint_snapshot`, and `snapshot_at`. Campaign revert clears approval snapshots. `SCHEDULED`, `ACTIVE` and `COMPLETED` are reserved states. `start_at` and `end_at` are campaign dates. |
| Copy and preview | Campaign approval freezes template copy. Studio-originated links are checked for exact reviewed copy, including translation acceptance. Existing manual template links may reach campaign approval without Studio reviews. Use campaign approval snapshots as the distribution input for both paths. The campaign detail serializer can expose the live template's `channel_hint`, so resolve from snapshot fields on the server. The live preview route is `POST /api/v1/campaigns/{id}/preview` with `template_id` and optional `member_id`. |
| Permissions | Campaign reads use `HasCampaignsView` (`campaigns.view`). `CanManageCampaign` and `CanSubmitCampaign` implement creator/manager checks on draft actions. Approval uses `HasCampaignsManage` and `CanApproveCampaign` (`campaigns.manage`). Apply the manager guard to schedule and run mutations. |
| Membership and consent | `apps.segments.services.apply_segment_rules` starts from `AudienceMemberQuerySet.eligible()` (`is_active`, `consent_given`, `is_unsubscribed=False`) and combines allowed filters. `segment_members_queryset` uses the same rules. `AudienceMember` has `consent_email`, `consent_sms`, `consent_whatsapp`, `consent_push`, `consent_source`, `consent_recorded_at`, and `unsubscribed_at`. Email/phone are nullable individually. The opt-out endpoint sets the global flag independently of channel flags. |
| Celery and Compose | `config.settings.base` uses JSON, Redis `/1` for broker and `/2` for results, and the Django timezone. The `worker` service consumes `celery`. `translation-worker` consumes `translation` with concurrency and prefetch of 1. That service hosts beat, which publishes `campaigns.dispatch_translation_step` every 5 seconds to the default `celery` queue. `campaigns.translate_job_step` is explicitly routed to `translation`. Distribution tasks will need a route and an active consumer before scheduling ships. |
| Campaign detail and components | `frontend/app/campaigns/[id]/page.tsx` renders `frontend/features/campaigns/pages/detail.tsx`. The existing tabs are **Overview**, **Templates** (`?tab=templates`), and **Generate with AI** (`?tab=ai`). Extend this tab navigation for Distribution. Reuse `CampaignTemplatesTab` for approved-copy preview and the Overview history section for lifecycle context. Keep `AuthGate permission="campaigns.view"` on the page and use `Can permission="campaigns.manage"` for controls. Reuse `AppShell`, `Badge`, `Button`, `InlineAlert`, `ConfirmActionDialog`, `useCampaign`, and `useCampaignHistory`. Dashboard `kpi-cards.tsx` and `audience-language-chart.tsx` provide the patterns for reach and language summaries. |

## Phase 2–3 distribution contract

### Copy, membership and send-time checks

1. Schedule an approved campaign and pin the exact approval revision. Capture immutable run-owned copy identifiers and metadata for each frozen template, including language, default flag, channel hint, subject, body and approval time. Before run start, reject an invalidated approval. Block revert while a scheduled or active run exists, or cancel the scheduled run atomically before allowing revert. Historical runs keep their original copy.
2. At run start, evaluate the saved segment's current rules once using `apply_segment_rules`. Persist the rule snapshot, resolution timestamp and deduplicated member IDs before enqueuing sends. Retries resume that membership. Use uniqueness on `(run_id, recipient_id, channel)` and enqueue only after commit. Store durable run state in PostgreSQL so a repeated scheduler tick can recover unfinished work safely.
3. For every attempt, reload the member and current run state just before calling the adapter. Check cancellation, record existence, active status, general consent, global opt-out, channel consent and a currently usable destination. Use current normalized email for `EMAIL` and phone for `SMS`. Use the current preferred language for selection. Repeat validation on retries, including after a destination change. Eligibility failure produces a terminal skip with a stable reason such as `RECIPIENT_MISSING`, `INACTIVE`, `GENERAL_CONSENT_MISSING`, `GLOBAL_OPT_OUT`, `CHANNEL_CONSENT_MISSING`, `MISSING_CONTACT`, or `INVALID_CONTACT`.
4. Choose the compatible approved preferred-language snapshot first. Compatibility requires the requested channel or `ANY`, plus a usable body and required channel fields such as an email subject. Then try the compatible approved default. If neither qualifies, skip with `NO_COMPATIBLE_APPROVED_COPY`. Render from the chosen snapshot with the existing placeholder renderer. Record `RENDER_FAILED` if required rendering fails. Use the body for SMS and apply adapter encoding and length limits. Keep one attempt identity per adapter submission and reconcile uncertain provider outcomes before retrying to avoid duplicate sends. Use mock adapters for the fixture. In live mode, an allowlist rejection skips the destination with `DESTINATION_NOT_ALLOWLISTED`.

### Minimum API fields

Paths below are proposed relative to `/api/v1`. Use the current campaign route style and error envelope. Use UTC ISO 8601 timestamps on the wire and display in the organization timezone. Phase 2 starts with `EMAIL` and `SMS`. Reject unsupported channels explicitly. Log identifiers and stable reason codes, with masked destinations for authorized troubleshooting. Keep raw contacts, rendered messages and provider secrets out of list responses and analytics.

| Operation | Request | Minimum response |
| --- | --- | --- |
| `POST /campaigns/{id}/reach-estimate` | `channels[]` | `campaign_id`, `segment_id`, `approval_revision`, `estimated_at`, `eligible_segment_count`, `unique_reachable_count`, per-channel `reachable_count`, `excluded_by_reason`, `preferred_count`, `fallback_count`, and counts by selected language. `campaigns.view`. |
| `POST /campaigns/{id}/schedule` | `channels[]`, `scheduled_at`, `Idempotency-Key` header | `run_id`, `campaign_id`, `approval_revision`, `segment_id`, `channels[]`, `status`, `scheduled_at`, `created_at`, `created_by`, `membership_resolved_at` (null until run start). `campaigns.manage`. Return the original run for equivalent replay and `409` for an incompatible replay or conflicting active run. |
| `GET /campaigns/{id}/runs/{run_id}/deliveries` | Pagination, optional `channel`, `status`, `reason`, `language` filters | Paginated rows with `delivery_id`, `run_id`, `campaign_id`, `recipient_id` (opaque or permission-scoped), `channel`, `preferred_language`, `selected_language`, `template_snapshot_id`, `selection` (`PREFERRED` or `DEFAULT`), `status`, nullable `reason_code`, `attempt_count`, `created_at`, `updated_at`, nullable `sent_at`, `delivered_at`, and `provider_message_id`. Selection fields are nullable before selection or on an early skip. `campaigns.view` with identifier and contact masking according to role. |
| Engagement ingestion, provider callback or tracking endpoint | Verified provider event ID or signed opaque tracking token referencing a delivery, `event_type` (`OPEN`, `CLICK`, `RESPONSE`, `UNSUBSCRIBE`), `occurred_at`, source/provider, deduplication identifier, and optional allowlisted metadata such as `link_id` | `event_id`, server-derived `delivery_id`, `run_id`, `campaign_id`, `channel`, selected `language`, `event_type`, `occurred_at`, `received_at`, and replay outcome for authenticated ingestion. Public tracking responses minimize exposed data. |
| `GET /campaigns/{id}/runs/{run_id}/engagement` | Time window, optional `channel`, `language`, `event_type` and pagination | Counts by event type, channel and selected language, unique engaged recipients, delivered denominator, reporting window and `as_of`. A scoped event view can expose the ingestion response fields with masking. `campaigns.view`. |

Use the same reach and send eligibility rules. An estimate uses current data and returns one reason per excluded member per channel. Persist distinct counts for estimate, resolved membership, provider acceptance and confirmed delivery. A durable run moves from `SCHEDULED` to `ACTIVE`, then `COMPLETED` when all delivery rows are terminal, with explicit failed and cancelled outcomes. Delivery rows distinguish `PENDING`, `SENDING`, `RETRYING`, `SENT`, `DELIVERED`, `FAILED`, `SKIPPED` and `CANCELLED`. `SENT` means provider acceptance. Deduplicate callbacks and engagement events, verify their origin, and handle out-of-order delivery receipts without regressing a terminal delivery state. Unsubscribe must update the audience's global opt-out so later attempts honor it. Compute rates from documented denominators and return a null rate where the denominator is zero.

For the next PRD update, record the Phase 1B local provider smoke gates in Section 17.2. Add the approval-revision and run-start membership rules, campaign detail Distribution tab, and endpoint permissions alongside the implemented Phase 2 routes.
