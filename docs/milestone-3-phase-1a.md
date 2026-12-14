# Milestone 3 Local Guide

Phase 1A verifies the approval workflow. Phase 1B adds a one-recipient provider smoke command. Phase 2A adds backend reach estimates, scheduling, dispatch, and delivery outcomes. Phase 2B adds the Distribution, Delivery, and Integrations screens. The isolated demo uses Mailpit and mock SMS.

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

Use exact comma-separated destinations you control in the live allowlists. Enter SMS numbers in E.164 form. The command rejects multiple recipients and the Phase 1A fixture destinations even if they appear in a live allowlist. `CAMPAIGN_EMAIL_LIVE_DAILY_CAP` and `CAMPAIGN_SMS_LIVE_DAILY_CAP` each accept `0` (disabled) or `1` (one provider attempt per UTC day in this Redis instance). Email shares its cap across the smoke command, administrator probe, and dispatch. Provider errors and timeouts consume the reserved attempt. Check the provider dashboard for an uncertain result before trying another day. Keep `EMAIL_*` and `DEFAULT_FROM_EMAIL` for account mail. `CAMPAIGN_PUBLIC_BASE_URL` remains reserved for a later phase.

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
| Brevo | Provider ID was not supplied in the handoff | Inbox receipt confirmed by the user |
| TextBee | Outside Phase 2A dispatch | Demo uses mock SMS |
| Gmail fallback | Optional, SMTP configuration tested with a stub | No live verification run |

- [x] Phase 1A approved campaign, frozen copy, and fixture outcomes verified.
- [x] Local setup, Mailpit receipt, and mock SMS demo verified.
- [x] Dry-run default, exact allowlist, single destination, cap, missing credentials, and provider error redaction covered.
- [ ] Record Brevo provider acceptance.
- [x] Brevo inbox receipt confirmed by the user.
- [x] Mock SMS selected for Phase 2A.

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

### Expected reach

| Fixture recipient | In eligible segment | Email | SMS |
| --- | --- | --- | --- |
| English | Yes | `en` preferred | `en` preferred |
| Hindi | Yes | `hi` preferred | `hi` preferred |
| Tamil | Yes | `en` default | `en` default |
| Globally opted out | No | `GLOBAL_OPT_OUT` | `GLOBAL_OPT_OUT` |
| English, missing phone | Yes | `en` preferred | `MISSING_CONTACT` |
| English, SMS consent off | Yes | `en` preferred | `CHANNEL_CONSENT_MISSING` |

Segment preview reports **5 eligible, email 5, SMS 4, WhatsApp 0**. Its channel counts only test consent within the eligible segment. The Phase 2A estimate gives **email 5, SMS 3, and 5 distinct reachable recipients across both channels**. English default accounts for one recipient on each channel. The global opt-out is excluded before the campaign estimate's five-member denominator. Of those five, two are excluded on SMS. If a member opts out after run membership is saved, their pending deliveries become `SKIPPED` with `GLOBAL_OPT_OUT`.

## Phase 2A setup and two-channel demo

```powershell
docker compose up -d --build --wait
docker compose exec -T backend python manage.py showmigrations campaigns
docker compose exec -T backend python manage.py migrate --check
docker compose exec -T worker celery -A config inspect registered --timeout 5
python scripts/studio_demo.py --phase-2a
```

`campaigns.0010_distribution` creates schedules, occurrences, per-recipient/channel messages, and delivery attempts. The backend entrypoint applies it. For a stack already running, use `docker compose exec -T backend python manage.py migrate` and `docker compose restart worker translation-worker` to load the task and updated Beat configuration. The existing Beat process in `translation-worker` publishes `campaigns.dispatch_due_runs` on `celery` every five seconds. `worker` consumes it. The translation queue remains dedicated to translation steps.

The demo creates a temporary Compose project, seeds the Phase 1A fixture, approves English and Hindi copy, estimates reach, submits Send now twice using the same idempotency key, and polls the worker-backed run and deliveries. It expects **5 Mailpit receipts, 3 simulated SMS, 2 SMS skips, and 10 unique delivery rows**. The isolated Mailpit and database are removed with the demo project. Add `--reuse-images` after building the regular stack to reuse its backend and AI images. The demo pins `mailpit` and `mock` even if the regular stack has provider credentials.

### API calls and permissions

All routes are relative to `/api/v1/campaigns/{id}` and use bearer authentication. `campaigns.view` covers reads and the read-only reach POST. `campaigns.manage` covers schedule and retry actions for Campaign Managers and Administrators. The provider probe also requires the administrator role. No response exposes full contacts, rendered messages, or credentials. Delivery reads omit recipient IDs, attempt references, and provider IDs for users without `campaigns.manage`.

| Method and path | Request and response |
| --- | --- |
| `POST /reach-estimate` | `channels`. Returns eligible and unique reachable counts and per-channel reach, exclusions, fallback, selected languages, and SMS segments. Provider readiness and allowlists affect this estimate. The daily remaining cap and provider availability can change before dispatch. |
| `POST /schedule` | `Idempotency-Key` plus `channels`, optional `scheduled_at`, `cadence`, and `occurrence_count`. Omit `scheduled_at` for Send now with `ONCE`. `DAILY` and `WEEKLY` require a future start and 2–12 occurrences. Returns `201` with the schedule and runs, `200` for a replay, or `409` when a key is reused with a different request or the campaign already has open work. |
| `GET /schedules`, `GET /runs`, `GET /runs/{run_id}` | Schedule and occurrence state. Lists are paginated. Run detail includes scheduled time, resolved membership count, totals for the entire run, and whether the schedule has work that can still be cancelled. |
| `POST /schedules/{schedule_id}/reschedule` | `scheduled_at` for the first remaining pending occurrence. Remaining recurrence slots retain their cadence. Started, completed, and missed occurrences stay historical. |
| `POST /schedules/{schedule_id}/cancel` | Cancels active/pending occurrences and their unsent rows. In-flight evidence and already submitted messages are retained. Campaign-level cancellation applies the same rule to outstanding distribution. |
| `GET /runs/{run_id}/deliveries` | Paginated messages with attempt history and `retry_available`. A retry still checks current eligibility on the server. Optional filters are `channel`, `status`, `reason_code`, and `selected_language`. |
| `POST /runs/{run_id}/deliveries/{message_id}/retry` | Queues one extra attempt after confirmed transient failures exhaust automatic retries, while approval and eligibility still hold. Returns `202` or `409`. |
| `GET /provider-readiness` | Reports configured modes, readiness, configured live daily caps, and whether a live allowlist is configured. It omits allowlist entries and credentials and makes no provider request. |
| `POST /provider-test-send` | Administrator only. `channel`, one `destination`, optional `send` (defaults to false). Uses fixed Phase 1B copy and its allowlist and caps. SMS uses mock. |

Example PowerShell requests against an existing approved campaign. Set `$campaignId` to its ID and `$accessToken` to the `access` value returned by `POST /api/v1/auth/login`. This sample submits one local Send now run. Keep the regular stack on `CAMPAIGN_EMAIL_PROVIDER=mailpit` and `CAMPAIGN_SMS_PROVIDER=mock` when using the synthetic demo contacts.

```powershell
$campaignUrl = "http://localhost:8000/api/v1/campaigns/$campaignId"
$campaignHeaders = @{ Authorization = "Bearer $accessToken" }
$payload = @{ channels = @('EMAIL', 'SMS') } | ConvertTo-Json -Compress
Invoke-RestMethod "$campaignUrl/reach-estimate" -Method Post -Headers $campaignHeaders -ContentType 'application/json' -Body $payload
$scheduleHeaders = $campaignHeaders.Clone()
$scheduleHeaders['Idempotency-Key'] = [guid]::NewGuid().ToString()
$series = Invoke-RestMethod "$campaignUrl/schedule" -Method Post -Headers $scheduleHeaders -ContentType 'application/json' -Body $payload
$runId = $series.occurrences[0].id
Invoke-RestMethod "$campaignUrl/runs/$runId" -Headers $campaignHeaders
Invoke-RestMethod "$campaignUrl/runs/$runId/deliveries" -Headers $campaignHeaders
```

For a future weekly series send the following JSON to `/schedule` with a fresh idempotency key, using a future UTC timestamp. For reschedule send only `scheduled_at`. Use an empty JSON object for cancel or retry.

```json
{"channels":["EMAIL","SMS"],"scheduled_at":"2027-01-18T04:30:00Z","cadence":"WEEKLY","occurrence_count":3}
```

### Run and delivery semantics

- A schedule pins the complete approved template set, including language, default marker, channel hint, subject, and body. The campaign stays `APPROVED` while its occurrences move through `SCHEDULED`, `ACTIVE`, and `COMPLETED`. Revert requires closing or cancelling outstanding runs first. `CANCELLED` stops future work. `MISSED` means the scheduled start was over one hour old when the worker resumed. Recurrence advances by 24 hours or seven days in UTC.
- At run start the worker resolves the current eligible segment once and persists recipient/channel rows in one transaction. An existing run resumes those rows after restart. Each attempt rechecks current cancellation, contact, consent, and opt-out under database locks. The approved preferred-language variant takes precedence over the approved compatible default. Rendering uses current recipient fields without preview sample values. The SMS count uses the final body, including GSM-7 escape units and UTF-16 surrogate pairs.
- `PENDING`, `SENDING` and `RETRYING` describe work in progress. `SIMULATED` records mock SMS. `ACCEPTED` means the provider accepted submission. `DELIVERED` requires positive evidence from Mailpit capture or a Brevo delivery event. `FAILED` records a confirmed rejection or a known failed delivery. `SKIPPED` includes a reason such as `GLOBAL_OPT_OUT`, `MISSING_CONTACT`, `CHANNEL_CONSENT_MISSING`, `NO_COMPATIBLE_APPROVED_COPY`, or `LIVE_CAP_REACHED`. `CANCELLED` marks unsent work stopped by cancellation.
- `UNKNOWN` means a timeout, ambiguous response, or expired attempt lease could have crossed provider handoff. The stored attempt reference is used for bounded lookup. Mailpit searches the exact Message-ID. Brevo searches by provider ID or the unique tag attached to the request. A missing result leaves the attempt unresolved and ineligible for retry. `COMPLETED` means the run has no remaining send work, even when delivery reconciliation is pending. [Mailpit search](https://mailpit.axllent.org/docs/usage/search-filters/) · [Brevo event lookup](https://developers.brevo.com/reference/get-email-event-report)
- Confirmed transient SMTP rejections or Brevo HTTP 429 responses can retry twice with 30- and 120-second minimum delays. Brevo retries also wait for the next UTC cap window. The worker processes bounded batches and keeps provider acceptance separate from receipt. TextBee and Gmail are outside dispatch. Brevo inbox receipt was confirmed for the Phase 1B smoke test. Phase 2A demo sends use Mailpit.
- The scheduler takes a PostgreSQL advisory lock per tick. It uses 500-row membership inserts, starts up to four within-window runs, and claims up to eight message attempts per tick subject to a 20-second send budget. A crashed worker's outstanding claim becomes `UNKNOWN` after its two-minute lease. This leaves PostgreSQL as the source of truth even when a broker tick is lost.

### Phase 2B browser walkthrough

From a clean checkout with Docker Desktop running, open a PowerShell window at the repository root. This command seeds the approved synthetic campaign in a fresh Compose project and keeps the project running until you press Enter. The terminal prints the campaign path, temporary credentials for each role, project name, and the loopback Mailpit URL. Keep this window open during the walkthrough.

```powershell
python scripts/studio_demo.py --phase-2b
```

In another PowerShell window at the repository root, start the frontend with the fixture backend. If Next.js is already serving this same checkout, stop that dev process before starting a second one from the same `frontend/` directory. The ports in these examples are local only.

```powershell
Set-Location frontend
npm ci
$env:BACKEND_INTERNAL_URL = 'http://127.0.0.1:18000'
$env:NEXT_PUBLIC_ENABLE_MSW = 'false'
npm run dev -- --hostname 127.0.0.1 --port 3100
```

1. Sign in at `http://127.0.0.1:3100/login` as the fixture manager. Open the printed campaign path, normally `/campaigns/1?tab=distribution`, or find **Community library hours** under **Campaigns** and open **Distribution**. Keep Email and SMS checked. Expect **5 email, 3 SMS, 5 distinct recipients** and **3 rendered SMS segments**. The SMS exclusions are missing contact and missing SMS consent. English is the approved default. Hindi has its own approved copy.
2. Under **Send or schedule**, choose **Schedule for later**. Pick a time at least a minute in the future and select the timezone used to enter it. Choose **Once**, review the schedule, and confirm. The app opens **Delivery** for the new run. It updates automatically. Expect **Scheduled → Active → Completed**. `Active` can be brief because the worker handles batches every five seconds. Daily and weekly schedules accept two through twelve occurrences.
3. In **Delivery**, wait for totals of **5 Delivered, 3 Simulated, 2 Skipped**. A short **Provider accepted** interval can precede Mailpit confirmation. Filter by SMS or status, then inspect the English **Default for Tamil** row and the Hindi preferred-language row. Open the printed Mailpit URL and check the five captured library messages. The Tamil synthetic recipient gets the approved English body. `Unknown outcome` keeps Retry unavailable. A confirmed eligible failure can expose **Retry delivery** for a manager.
4. Schedule another run several minutes in the future. Open **Delivery**, choose **Cancel schedule**, and confirm. Expect **Cancelled** and no additional Mailpit messages from that run.
5. Sign in as the fixture administrator. Open **Integrations** from the sidebar, pick the campaign, or use the campaign’s own **Integrations** tab. Expect Mailpit and Mock SMS readiness with configured live caps. Select SMS, enter `+12025550101`, choose **Dry run**, then **Review test send** and confirm. Expect **Test SMS simulated**. The administrator probe is hidden for the manager and the backend enforces that role. Provider credentials and allowlist entries stay in the backend.
6. Press Enter in the fixture terminal to remove only its temporary project. Stop the fixture frontend with Ctrl+C. Start the same two commands again for a clean approved campaign and a fresh Mailpit inbox.

### Worker troubleshooting

For the isolated fixture, use the project name printed by the runner. Look for `dispatch-campaign-runs` in the Beat log and `campaigns.dispatch_due_runs` in the worker log.

```powershell
$demoProject = Read-Host 'Fixture Compose project name'
docker ps --filter "label=com.docker.compose.project=$demoProject"
docker logs --tail 40 "${demoProject}-translation-worker-1"
docker logs --tail 40 "${demoProject}-worker-1"
```

For the regular Compose stack, verify migrations and restart the existing services after a config or task change. Keep a single Beat process.

```powershell
docker compose exec -T backend python manage.py migrate --check
docker compose restart worker translation-worker
docker compose exec -T worker celery -A config inspect active_queues --timeout 5
docker compose logs --tail 40 worker translation-worker
```

If a fixture run stays Scheduled, confirm the time entered and its displayed timezone, then check Beat and the `celery` queue. If it completes with **Provider accepted**, allow time for lookup and check the Mailpit inbox. **Unknown outcome** needs positive receipt evidence. Cancelling a schedule stops pending work and future occurrences while preserving submissions already handed to a provider.

### Phase 2B regressions

```powershell
docker compose exec -T -e RUN_MAILPIT_SMOKE_TEST=1 backend python -m pytest -p no:cacheprovider -q
Set-Location frontend
npm run test -- --maxWorkers=2
npm run lint
npm run build
npx tsc --noEmit
```

The Phase 2B run passed **496 Django tests** and **106 frontend tests**, including six focused tests for session restoration, scheduling, retry, cancellation, and the administrator probe. Ruff, the Turbopack production build, and the standalone type check passed. Frontend lint reported 23 warnings and zero errors.

An authenticated Edge session on 2026-12-14 verified **5 email, 3 SMS, and 5 distinct recipients**. For a run scheduled at 12:46 UTC, Delivery displayed Scheduled at 12:45:28, Active at 12:46:04, and Completed at 12:46:10. Mailpit confirmed five captures, including the English fallback for the Tamil recipient. The remaining rows recorded three simulated SMS and two skips. A second future run was cancelled through Delivery. The administrator completed a dry run and mock test send through Integrations. A follow-up checked all three styled screens and verified that the delivery table stays within the page at a 390px viewport. No live provider was called.

### Phase 2A verification

```powershell
docker compose exec -T backend python manage.py migrate
docker compose restart worker translation-worker
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T -e RUN_MAILPIT_SMOKE_TEST=1 backend python -m pytest -p no:cacheprovider -q
python scripts/studio_demo.py --phase-2a --reuse-images
```

Migration `0010_distribution` applied successfully. The existing Beat process published distribution ticks after restart. The full Django suite passed **496 tests**, including concurrent submissions and ticks, catch-up and recurrence, delivery eligibility, cancellation, retries, and recovery without duplicate sends. The isolated demo confirmed five Mailpit receipts and three simulated SMS messages. Ruff, Next.js build, and type check passed. Frontend lint reported 23 warnings and zero errors. Phase 2A Brevo dispatch and reconciliation used mocked provider responses in tests.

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

## Repository integration points

| Area | Behavior to build on |
| --- | --- |
| Campaign state | `Campaign` references a saved segment and records `audience_count_snapshot`. `CampaignTemplate` has unique campaign/language links, `is_default`, `subject_snapshot`, `content_snapshot`, `channel_hint_snapshot`, and `snapshot_at`. Campaign revert clears the approval snapshots. Historical schedules retain their pinned copy. The occurrence clock is independent of campaign `start_at` and `end_at`. |
| Copy and preview | Campaign approval freezes template copy. Studio-originated links are checked for exact reviewed copy, including translation acceptance. Existing manual template links may reach campaign approval without Studio reviews. Use campaign approval snapshots as the distribution input for both paths. The campaign detail serializer can expose the live template's `channel_hint`, so resolve from snapshot fields on the server. The live preview route is `POST /api/v1/campaigns/{id}/preview` with `template_id` and optional `member_id`. |
| Permissions | Campaign and distribution reads use `HasCampaignsView` (`campaigns.view`). `CanManageCampaign` and `CanSubmitCampaign` implement creator/manager checks on draft actions. Approval and distribution mutations require `campaigns.manage`. |
| Membership and consent | `apps.segments.services.apply_segment_rules` starts from `AudienceMemberQuerySet.eligible()` (`is_active`, `consent_given`, `is_unsubscribed=False`) and combines allowed filters. `segment_members_queryset` uses the same rules. `AudienceMember` has `consent_email`, `consent_sms`, `consent_whatsapp`, `consent_push`, `consent_source`, `consent_recorded_at`, and `unsubscribed_at`. Email/phone are nullable individually. The opt-out endpoint sets the global flag independently of channel flags. |
| Celery and Compose | `config.settings.base` uses JSON, Redis `/1` for broker and `/2` for results, and the Django timezone. The single Beat process in `translation-worker` publishes `campaigns.dispatch_translation_step` and `campaigns.dispatch_due_runs` to `celery`, consumed by `worker`. `campaigns.translate_job_step` routes to `translation`, consumed by `translation-worker` with concurrency and prefetch of 1. |
| Campaign detail and components | `frontend/app/campaigns/[id]/page.tsx` renders `frontend/features/campaigns/pages/detail.tsx`. The existing tabs are **Overview**, **Templates** (`?tab=templates`), and **Generate with AI** (`?tab=ai`). Extend this tab navigation for Distribution. Reuse `CampaignTemplatesTab` for approved-copy preview and the Overview history section for lifecycle context. Keep `AuthGate permission="campaigns.view"` on the page and use `Can permission="campaigns.manage"` for controls. Reuse `AppShell`, `Badge`, `Button`, `InlineAlert`, `ConfirmActionDialog`, `useCampaign`, and `useCampaignHistory`. Dashboard `kpi-cards.tsx` and `audience-language-chart.tsx` provide the patterns for reach and language summaries. |

## Later-phase engagement contract

Paths below are proposed relative to `/api/v1`.

| Operation | Request | Minimum response |
| --- | --- | --- |
| Engagement ingestion, provider callback or tracking endpoint | Verified provider event ID or signed opaque tracking token referencing a delivery, `event_type` (`OPEN`, `CLICK`, `RESPONSE`, `UNSUBSCRIBE`), `occurred_at`, source/provider, deduplication identifier, and optional allowlisted metadata such as `link_id` | `event_id`, server-derived `delivery_id`, `run_id`, `campaign_id`, `channel`, selected `language`, `event_type`, `occurred_at`, `received_at`, and replay outcome for authenticated ingestion. Public tracking responses minimize exposed data. |
| `GET /campaigns/{id}/runs/{run_id}/engagement` | Time window, optional `channel`, `language`, `event_type` and pagination | Counts by event type, channel and selected language, unique engaged recipients, delivered denominator, reporting window and `as_of`. A scoped event view can expose the ingestion response fields with masking. `campaigns.view`. |

Deduplicate callbacks and engagement events, verify their origin, and handle out-of-order receipts without regressing a terminal delivery state. Unsubscribe must update the audience's global opt-out so later attempts honor it. Compute rates from documented denominators and return a null rate where the denominator is zero.

For the next PRD update, record the local provider smoke gates and Phase 2 run-start membership rules in Section 17.2. Add the Distribution, Delivery, and Integrations screens and their endpoint permissions to the screen specification.
