# Milestone 3 Local Guide

Phase 1A verifies campaign approval. Phase 1B adds the protected provider smoke command. Phases 2A–2B add distribution, scheduling, delivery, and integration controls. Phases 3A–3B add delivery evidence, tracked links, public response pages, and campaign engagement reporting. Phase 4A makes campaign approval the send authorization and adds analytics endpoints. The isolated demo uses Mailpit and mock SMS, WhatsApp, and Push.

## Repeatable Phase 4 verification

Run these from the repository root. The runner starts a disposable Compose project with synthetic recipients and uses loopback ports. Omit `--reuse-images` to build the images first.

```powershell
python scripts/studio_demo.py --milestone-3 --reuse-images
python scripts/studio_demo.py --phase-4-check --reuse-images
```

The first command exercises audience selection, approval permissions, and English and Hindi snapshots. The second verifies single approval, Mailpit receipt bodies, six simulated sends, four skips for missing Tamil copy, email link visit deduplication, recipient feedback, and database-backed dashboard totals. Its tracked visit rate and response rate are both one of two eligible delivered messages. The `--phase-4a` command remains available for the interactive walkthrough.

To test the response page from the regular local stack, start the frontend on port 3000 and set `CAMPAIGN_ENGAGEMENT_ENABLED=true` and `CAMPAIGN_PUBLIC_BASE_URL=http://localhost:3000` in `.env`. Recreate the `backend`, `worker` and `translation-worker` services with `docker compose up -d --force-recreate backend worker translation-worker`. Open a new campaign message in Mailpit and follow its response link. The link expires after seven days. Use the deployed frontend HTTPS origin for recipients outside the local machine. A configured `CAMPAIGN_ENGAGEMENT_DESTINATION` adds an optional onward link from the response page.

The dashboard shows confirmed recipients, tracked visits, feedback responses and confirmed participation for runs scheduled over the last 30 UTC calendar days. Campaign detail provides scoped engagement and feedback results. Mailpit verifies local delivery and responses. Brevo delivery and provider opens depend on the live configuration and provider evidence.

### Test tracking and English fallback in Mailpit

1. In `.env`, use `CAMPAIGN_EMAIL_PROVIDER=mailpit`, `CAMPAIGN_ENGAGEMENT_ENABLED=true` and `CAMPAIGN_PUBLIC_BASE_URL=http://localhost:3000`. The local default sender is `campaigns@sandesh.com`, configurable through `CAMPAIGN_MAILPIT_SENDER_EMAIL`. For live Brevo, configure a verified `CAMPAIGN_BREVO_SENDER_EMAIL` and a reachable HTTPS frontend URL.
2. Run `docker compose up -d --force-recreate backend worker translation-worker` from the repository root. This reloads settings and applies the schedule migration. In `frontend`, run `npm run dev -- --port 3000` so Mailpit links can open the frontend.
3. Approve a campaign with English email copy and a target segment that includes a consenting recipient whose preferred language has no approved email copy. Open **Distribution**, select Email, and check the language counts under **Recipients without compatible approved copy**.
4. Send once with **Send in English anyway** off and check the skipped row in **Delivery**. Send again with it on. Check the recipient’s row for **English fallback** and the other rows for their approved preferred languages. English copy must be approved for each selected channel before the option can be used.
5. In Mailpit at `http://localhost:8025`, open a newly delivered campaign email from `campaigns@sandesh.com`. Follow its response link, submit a rating or comment, then open the campaign’s **Engagement** tab and refresh the selected run. The visit and feedback response appear there. Provider test sends use fixed diagnostic copy. Use a new campaign run to test tracking.

Run `python scripts/studio_demo.py --phase-4-check --reuse-images` to verify the same behaviour with synthetic recipients in an isolated Mailpit inbox.

### Cleanup branch verification

| Suite | Before | After |
| --- | --- | --- |
| Django with Mailpit smoke enabled | 514 passed, 1 failed | 515 passed |
| FastAPI with CI mock providers and `AI_SENTIMENT_USE_MODEL=false` | 93 passed, 5 failed | 98 passed |
| Vitest | 113 passed in 21 files | 113 passed in 20 files |

The baseline Django failure expected `{{department}}` in the approved snapshot. The updated assertion checks the reviewed copy and still checks snapshot immutability and revert. The five FastAPI cases now select their mocked sentiment model explicitly. The Django analytics cases moved into the engagement suite and the frontend session helper cases moved into the AuthBootstrap suite. Shared setup was consolidated and all test cases were retained.

Both isolated demos passed. The Phase 4 run produced two Mailpit receipts, six simulated sends and four missing-language skips. The Mailpit response link recorded one unique visit and one feedback response across two eligible messages. The migration check found no changes. The Next.js production build and TypeScript checks passed. Frontend lint reported 21 existing warnings and zero errors. A dashboard test timed out while Vitest and the build ran together. The complete rerun passed with `npm test -- --maxWorkers=2` from `frontend`.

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

Use exact comma-separated destinations you control in the live allowlists. Enter SMS numbers in E.164 form. The command rejects multiple recipients and the Phase 1A fixture destinations even if they appear in a live allowlist. `CAMPAIGN_EMAIL_LIVE_DAILY_CAP` and `CAMPAIGN_SMS_LIVE_DAILY_CAP` each accept `0` (disabled) or `1` (one provider attempt per UTC day in this Redis instance). Email shares its cap across the smoke command, administrator probe, and dispatch. Provider errors and timeouts consume the reserved attempt. Check the provider dashboard for an uncertain result before trying another day. Keep `EMAIL_*` and `DEFAULT_FROM_EMAIL` for account mail.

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
5. The author submits the campaign from `DRAFT` to `PENDING_APPROVAL`. Author and manager approval return `403`. The administrator (`ADMIN`) approves it to `APPROVED`. The response reports `audience_count_snapshot=5` and `template_snapshot_status=captured`. `POST /api/v1/campaigns/{id}/preview` confirms both frozen `ANY` templates. In the UI, campaign submission and approval are in campaign detail and preview is on **Templates**.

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

The demo creates a temporary Compose project, seeds the Phase 1A fixture, approves English and Hindi copy, estimates reach, submits Send now twice using the same idempotency key, and polls the worker-backed run and deliveries. Under strict language selection it expects **4 Mailpit receipts, 2 simulated SMS, 4 skips, and 10 unique delivery rows**. The isolated Mailpit and database are removed with the demo project. Add `--reuse-images` after building the regular stack to reuse its backend and AI images. The demo pins `mailpit` and `mock` even if the regular stack has provider credentials.

### API calls and permissions

All routes are relative to `/api/v1/campaigns/{id}` and use bearer authentication. `campaigns.view` covers reads and the read-only reach POST. `campaigns.manage` covers schedule and retry actions for Campaign Managers and Administrators. The provider probe also requires the administrator role. No response exposes full contacts, rendered messages, or credentials. Delivery reads omit recipient IDs, attempt references, and provider IDs for users without `campaigns.manage`.

| Method and path | Request and response |
| --- | --- |
| `POST /reach-estimate` | `channels` and optional `fallback_to_english` (default `false`). Returns reach, language gaps, channels lacking approved English copy, exclusions, and fallback counts. Provider availability and daily caps can change before dispatch. |
| `POST /schedule` | `Idempotency-Key` plus `channels`, optional `scheduled_at`, `cadence`, `occurrence_count`, and `fallback_to_english`. Omit `scheduled_at` for Send now with `ONCE`. `DAILY` and `WEEKLY` require a future start and 2–12 occurrences. Returns `201` with the schedule and runs, `200` for a replay, or `409` when a key is reused with a different request or the campaign already has open work. |
| `GET /schedules`, `GET /runs`, `GET /runs/{run_id}` | Schedule and occurrence state. Lists are paginated. Run detail includes scheduled time, resolved membership count, totals for the entire run, and whether the schedule has work that can still be cancelled. |
| `POST /schedules/{schedule_id}/reschedule` | `scheduled_at` for the first remaining pending occurrence. Remaining recurrence slots retain their cadence. Started, completed, and missed occurrences stay historical. |
| `POST /schedules/{schedule_id}/cancel` | Cancels active/pending occurrences and their unsent rows. In-flight evidence and already submitted messages are retained. Campaign-level cancellation applies the same rule to outstanding distribution. |
| `GET /runs/{run_id}/deliveries` | Paginated messages with attempt history and `retry_available`. A retry still checks current eligibility on the server. Optional filters are `channel`, `status`, `reason_code`, and `selected_language`. |
| `POST /runs/{run_id}/deliveries/{message_id}/retry` | Queues one extra attempt after confirmed transient failures exhaust automatic retries, while approval and eligibility still hold. Returns `202` or `409`. |
| `GET /provider-readiness` | Reports configured modes, readiness, live daily caps, and availability of engagement links. It omits allowlist entries and credentials and makes no provider request. |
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
- At run start the worker resolves the current eligible segment once and persists recipient/channel rows in one transaction. An existing run resumes those rows after restart. Each attempt rechecks current cancellation, contact, consent, and opt-out under database locks. Dispatch requires a compatible approved variant in the recipient’s preferred language. Rendering uses real audience and organization inputs. The SMS count uses the final body, including GSM-7 escape units and UTF-16 surrogate pairs.
- `PENDING`, `SENDING` and `RETRYING` describe work in progress. `SIMULATED` records mock SMS. `ACCEPTED` means the provider accepted submission. `DELIVERED` requires positive evidence from Mailpit capture or a Brevo delivery event. `FAILED` records a confirmed rejection or a known failed delivery. `SKIPPED` includes a reason such as `GLOBAL_OPT_OUT`, `MISSING_CONTACT`, `CHANNEL_CONSENT_MISSING`, `NO_COMPATIBLE_APPROVED_COPY`, or `LIVE_CAP_REACHED`. `CANCELLED` marks unsent work stopped by cancellation.
- `UNKNOWN` means a timeout, ambiguous response, or expired attempt lease could have crossed provider handoff. The stored attempt reference is used for bounded lookup. Mailpit searches the exact Message-ID. Brevo searches by provider ID or the unique tag attached to the request. A missing result leaves the attempt unresolved and ineligible for retry. `COMPLETED` means the run has no remaining send work, even when delivery reconciliation is pending. [Mailpit search](https://mailpit.axllent.org/docs/usage/search-filters/) · [Brevo event lookup](https://developers.brevo.com/reference/get-email-event-report)
- Confirmed transient SMTP rejections or Brevo HTTP 429 responses can retry twice with 30- and 120-second minimum delays. Brevo retries also wait for the next UTC cap window. The worker processes bounded batches and keeps provider acceptance separate from receipt. TextBee and Gmail are outside dispatch. Brevo inbox receipt was confirmed for the Phase 1B smoke test. Phase 2A demo sends use Mailpit.
- The scheduler takes a PostgreSQL advisory lock per tick. It uses 500-row membership inserts, starts up to four within-window runs, and claims up to eight message attempts per tick subject to a 20-second send budget. A crashed worker's outstanding claim becomes `UNKNOWN` after its two-minute lease. This leaves PostgreSQL as the source of truth even when a broker tick is lost.

### Phase 2B browser walkthrough

Preferred-language delivery is the default. **Send in English anyway** opts a schedule into approved English fallback for eligible recipients without compatible copy.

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

1. Sign in at `http://127.0.0.1:3100/login` as the fixture manager. Open the printed campaign path, normally `/campaigns/1?tab=distribution`, or find **Community library hours** under **Campaigns** and open **Distribution**. Keep Email and SMS checked. Expect **4 email, 2 SMS, 4 distinct recipients** and **2 rendered SMS segments**. Tamil is missing on both channels. SMS also excludes one missing contact and one missing SMS consent.
2. Under **Send or schedule**, choose **Schedule for later**. Pick a time at least a minute in the future and select the timezone used to enter it. Choose **Once**, review the schedule, and confirm. The app opens **Delivery** for the new run. It updates automatically. Expect **Scheduled → Active → Completed**. `Active` can be brief because the worker handles batches every five seconds. Daily and weekly schedules accept two through twelve occurrences.
3. In **Delivery**, wait for totals of **4 Delivered, 2 Simulated, 4 Skipped**. A short **Provider accepted** interval can precede Mailpit confirmation. Filter by status or channel. The Tamil recipient has two missing-translation skips. Open the printed Mailpit URL and check the four captured library messages. `Unknown outcome` keeps Retry unavailable. A confirmed eligible failure can expose **Retry delivery** for a manager.
4. Schedule another run several minutes in the future. Open **Delivery**, choose **Cancel schedule**, and confirm. Expect **Cancelled** and no additional Mailpit messages from that run.
5. Sign in as the fixture administrator. Open **Integrations** from the **Administration** section in the sidebar and pick the campaign. Expect Mailpit and Mock SMS readiness with configured live caps. Select SMS, enter `+12025550101`, choose **Dry run**, then **Review test send** and confirm. Expect **Test SMS simulated**. The administrator probe is hidden for the manager and the backend enforces that role. Provider credentials and allowlist entries stay in the backend.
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

### Delivery regression and four-channel walkthrough

`CMP-2026-00005` had one frozen English `ANY` template. Its body referenced `organization_name` and `contact_info`. The two recipients had no organization name, the local database had no active organization, and the worker left `contact_info` out of the render context. The historical run retains its four `RENDER_FAILED` rows. New runs use configured `CAMPAIGN_ORGANIZATION_NAME` and `CAMPAIGN_CONTACT_INFO`, or the active organization name and website. Provide real organizational details for that campaign or revise its draft to remove the unsupported placeholders, link approved Hindi copy, and reapprove it. No historical payload was reconstructed.

```powershell
docker compose exec -T backend python manage.py migrate
docker compose restart worker translation-worker
python scripts/studio_demo.py --delivery-fix --reuse-images
```

For the interactive fixture use `python scripts/studio_demo.py --delivery-fix --phase-2b` and the Phase 2B frontend commands above. Open Distribution and check all four channels. Each has two reachable recipients and one missing approved Tamil translation, counted once across the selected channels. Queue Send now. Delivery should settle at **2 Delivered, 6 Simulated, 4 Skipped**. Use **View message** for the English and Hindi SMS, WhatsApp, and Push rows. Compare the two email subjects and bodies with the fixture Mailpit inbox printed by the runner. On the regular stack, Mailpit is `http://localhost:8025`. The isolated fixture can publish that port with `--mailpit-port 8025` when it is free. Mock WhatsApp requires a phone and channel consent. Mock Push uses the internal audience ID and Push consent. To add Tamil copy, use the manual template creation link, link the language on a draft campaign, and submit that campaign for approval.

Managers and administrators can use `GET /api/v1/campaigns/{id}/runs/{run_id}/deliveries/{message_id}/content`, or `/attempts/{number}/content` under the same delivery path, to read the saved payload for that attempt. The response includes the outcome, provider, language, subject, body and masked destination. Older attempts and skips can return `payload: null`.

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

## Phase 3A engagement

### Local setup and fixture replay

Run from the repository root. The first command builds disposable images if needed and replays authenticated callbacks with a generated fixture secret. Pass `--reuse-images` when the regular Compose images are already built.

```powershell
python scripts/studio_demo.py --phase-3a
python scripts/studio_demo.py --phase-3a --phase-2b
```

The interactive fixture prints the manager credentials and Mailpit URL. In a second PowerShell window, start a frontend for this fixture. A running frontend in the same directory has a Next.js dev lock. Use a separate checkout for that frontend if you need both servers.

```powershell
Set-Location frontend
npm ci --cache .npm --no-audit --no-fund
$env:BACKEND_INTERNAL_URL = 'http://127.0.0.1:18000'
$env:NEXT_PUBLIC_ENABLE_MSW = 'false'
npm run dev -- --port 3101
```

1. Sign in at `http://localhost:3101/login`. Open the printed campaign path, select **Distribution**, and enable Email, SMS, WhatsApp, and Push. It should show two reachable recipients on each channel and one recipient missing approved Tamil copy. Queue **Send now**.
2. In **Delivery**, wait for **2 Delivered, 6 Simulated, 4 Skipped**. Use **View message** to check the English and Hindi simulations. Open both email messages in Mailpit and compare their subjects and bodies with the saved payloads. The English subject is **Library hours** and the Hindi subject is **पुस्तकालय का समय**.
3. Open the email’s final link. For SMS, use the manager-only fixture route below to retrieve the URL from a simulated row. Both open the same **Campaign response** screen. Opening a second time counts once per message. Submit feedback and confirm participation separately. The unsubscribe button reveals a second confirmation. Only the confirmation POST changes consent.
4. Read the run summary. Expect one visit per distinct message opened. On the automated fixture, expect **2 visits, 1 feedback, 1 participation, 1 unsubscribe**, one classified comment, no Brevo opens, and one authenticated unmatched callback retained after replay. To rerun from scratch, press Enter in the fixture terminal and start it again.

For the standard local Compose stack, set the following in the ignored root `.env` file. Apply migrations `0011_saved_delivery_payload` and `0012_engagement_events` before running the worker with the new code. Use `docker compose up -d backend worker translation-worker` to apply environment changes and keep the single Beat process in `translation-worker`. Mailpit is at `http://localhost:8025`.

```dotenv
CAMPAIGN_EMAIL_PROVIDER=mailpit
CAMPAIGN_SMS_PROVIDER=mock
CAMPAIGN_ENGAGEMENT_ENABLED=true
CAMPAIGN_PUBLIC_BASE_URL=http://localhost:3000
CAMPAIGN_ENGAGEMENT_FIXTURE=false
CAMPAIGN_ENGAGEMENT_DESTINATION=
CAMPAIGN_BREVO_WEBHOOK_SECRET=
```

```powershell
docker compose exec -T backend python manage.py migrate
docker compose up -d backend worker translation-worker
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python -m pytest -p no:cacheprovider -q apps/campaigns/tests/test_distribution.py apps/campaigns/tests/test_engagement.py
docker compose logs --tail 100 worker translation-worker
```

If a receipt remains **Provider accepted**, check the worker for due-run ticks and Mailpit lookup. The same tick processes unmatched callbacks and one pending local sentiment analysis. If tracking links are missing, check `CAMPAIGN_ENGAGEMENT_ENABLED` and the frontend origin in both backend and worker. Existing sent payloads retain their original text and links. The public URL uses HTTP only on loopback and rejects the example `.invalid` placeholder.

### Phase 3B API handoff

Paths are relative to `/api/v1`. Use the authenticated campaign client and reuse the existing `campaigns.view` route guard, `campaigns.manage` controls, and Delivery status badges. The summary covers the lifetime of the selected campaign or run.

| Route | Request and permission | Response |
| --- | --- | --- |
| `GET /campaigns/{id}/engagement` | `campaigns.view` | Campaign totals with `run_id: null`. |
| `GET /campaigns/{id}/runs/{run_id}/engagement` | `campaigns.view` and run belongs to the campaign | Same schema for one run. |
| `GET /campaigns/{id}/runs/{run_id}/deliveries/{message_id}/mock-engagement-link` | `campaigns.manage`, fixture enabled, unexpired simulated SMS | `{"url":"…/engage#…"}`. Keep the response out of logs and caches. |
| `POST /campaigns/{id}/runs/{run_id}/deliveries/{message_id}/revoke-engagement-link` | `campaigns.manage`, empty body | `{"revoked": number}`. Revokes links already issued for the message and audits the mutation. |
| `POST /public/engagement/visit` | `{"token":"…"}` | `{"action":"visit","recorded":true,"destination":null}`. Duplicate valid POSTs return `recorded:false`. |
| `POST /public/engagement/status` | `{"token":"…"}` | Read-only `has_destination`, `feedback_submitted`, `participation_confirmed`, `unsubscribe_processed`, and `unsubscribed` flags. |
| `POST /public/engagement/feedback` | Token, integer `rating` from 1 to 5, optional `comment` up to 1,000 characters | Same response shape. The first submission is retained. |
| `POST /public/engagement/participate` and `/public/engagement/unsubscribe` | Token and `confirm:true` | Same response shape. Each action has its own deduplication key. |
| `POST /webhooks/brevo` | `X-Sandesh-Webhook-Secret`, JSON `event`, `message-id` or the campaign tag, `ts_event` or `ts` | HTTP 202 with `result` of `matched`, `pending`, or `ignored`. HTTP 403 for missing or incorrect authentication. |

Summaries include `campaign_id`, `run_id`, `as_of`, `delivery[]` grouped by channel, selected language, and current status, `metrics` with unique message counts per action, `by_language[]` grouped by channel, sent language, and action, `unique_engaged_recipients` deduplicated across public visits, feedback and participation, `sentiment` status counts, `sentiment_labels` for classified feedback, and `availability`. Availability gives tracking configuration, tracked message evidence, configured Brevo callbacks, Brevo attempts, observed provider open events, and channels with a receipt-capable transport. A zero with unavailable evidence should display as unavailable. For denominators, use the relevant channel’s delivery rows and name the status used. Keep `ACCEPTED`, `DELIVERED`, `SIMULATED`, and `UNKNOWN` separate.

Brevo callback authentication uses a dedicated header secret. Brevo’s `id` identifies the webhook configuration. Replay identity uses the provider message ID or campaign attempt tag, normalized event kind, and source timestamp. Early unmatched callbacks retry every minute for up to seven days. Provider lookups use the existing message ID or unique tag. A delivery confirmation can advance unknown or failed evidence. A delayed acceptance or bounce cannot downgrade a confirmed delivery. Provider opens, proxy opens, click reports, and campaign link visits are separate metrics. Brevo’s provider unsubscribe is retained as provider evidence. The SANDESH consent flag changes through the confirmed public POST or existing staff controls. SMS dispatch remains mock-only. [Brevo secure callbacks](https://developers.brevo.com/docs/secured-webhooks) · [Brevo transactional events](https://developers.brevo.com/docs/transactional-webhooks)

Links expire seven days after issue. Tokens are opaque and hashed for lookup. Their URL fragment is cleared by the landing page and excluded from HTTP request paths. The optional onward destination comes from the server’s HTTPS `CAMPAIGN_ENGAGEMENT_DESTINATION` setting pinned at send time. The public API returns a generic unavailable response for expired, revoked, or unknown tokens and rate-limits submissions in Redis to 60 per minute per directly connected address. Its operator-only saved-message view contains the exact transmitted body. Treat that body as sensitive.

Each first visit adds 1 point, feedback adds 8, and explicit participation adds 12, capped at 100. These actions update `last_engaged_at`. Provider open, proxy open, and unsubscribe add zero points. An audience member who opts out before the next run is excluded when membership is resolved. Send-time checks also block members who opt out after resolution. Feedback comments stay local. The local sentiment service supports English, Hindi, Malayalam, Bengali, and Marathi. Rating-only feedback, unsupported languages, and text the service cannot classify remain `unclassified`. The other statuses are `pending`, `classified`, and `failed`.

For the next PRD update, record preferred-language-only delivery, confirmed opt-out and the scoring rule in Section 17.2. Phase 3B can consume the scoped summary and availability fields on campaign detail. Global dashboards and deployment belong to Phase 4.

### Observed verification

- Authenticated Edge walkthrough on 2026-12-14. Distribution showed two recipients per channel and one missing Tamil translation. Delivery showed two confirmed Mailpit receipts, six simulated records, and four Tamil skips. Both Mailpit messages were opened and checked against the approved English and Hindi subjects and bodies. All six simulated payloads were opened from Delivery. The browser used the isolated fixture’s printed Mailpit port.
- The isolated replay recorded two unique visits across Mailpit and mock SMS, one rating, one participation, and one confirmed unsubscribe. The worker classified the fixture comment locally. The replay rejected an unauthenticated Brevo fixture and retained one early unmatched callback across duplicate deliveries. The browser opened the actual Mailpit link, recorded participation, and showed the separate unsubscribe confirmation.
- The normal-stack Django suite passed 503 tests with the Mailpit receipt test enabled. The existing static-files and Celery collection warnings appeared. The local sentiment service passed 29 tests. Frontend passed 107 tests. The production build, standalone TypeScript check, and Ruff on changed files passed. Frontend lint reported 23 warnings and zero errors.
- Migrations `0011` and `0012` applied to the regular local database. Rechecking `CMP-2026-00005` showed its original English approval and all four historical skips intact. Brevo verification used local fixtures. No live provider call was made.

## Phase 3B browser walkthrough

From a clean checkout with Docker Desktop open, run the isolated fixture in PowerShell. It prints the manager credentials, Compose project, Mailpit URL, campaign path, and offline Brevo run ID. Keep the terminal open. Use `--reuse-images` if the regular Compose images are already built.

```powershell
python scripts/studio_demo.py --phase-3b
```

In a second PowerShell window at the repository root, start Next.js. Use a separate checkout for this frontend if the regular frontend already holds this checkout’s Next.js dev lock.

```powershell
Set-Location frontend
npm ci --cache .npm --no-audit --no-fund
$env:BACKEND_INTERNAL_URL = 'http://127.0.0.1:18000'
$env:NEXT_PUBLIC_ENABLE_MSW = 'false'
npm run dev -- --hostname 127.0.0.1 --port 3101
```

1. Sign in at `http://127.0.0.1:3101/login` as the fixture manager. Open the printed campaign path. Select Email and SMS in **Distribution**. Schedule **Daily**, **2 occurrences**, with the first about a minute ahead. The first run should finish with **2 Delivered, 2 Simulated, 2 Skipped**. The Tamil recipient lacks approved copy.
2. In the printed Mailpit inbox, open the English message **Library hours**. Before following its link, open **Engagement** for the first run. Expect **0 tracked visits** and **Unavailable** for provider and proxy opens. Opening a Mailpit message does not report a Brevo open. Follow the email link, then choose **Open campaign information** to exercise the server-approved redirect to the isolated backend’s local health page.
3. In **Delivery** for the first run, open the English simulated SMS with **View message**, then **Reveal local SMS link** and **Open mock SMS link**. Select **Leave feedback or participate** and submit a rating of 5 with the optional comment **This notice was helpful.** Confirm participation separately. Reopen the link to check that both completed states are shown. Replayed POSTs return `recorded:false` and leave counts unchanged.
4. Reopen the SMS link and choose **Unsubscribe**. Consent remains unchanged until you choose **Confirm unsubscribe**. Reopen the confirmation page to see **You are already unsubscribed**. The first run now has **2 tracked visits, 1 feedback response, 1 participation, 1 unsubscribe**. It should show a 5-star rating and one classified comment once the worker runs. SMS opens stay **Unavailable**.
5. Move the remaining occurrence forward using the existing manager API below. It should resolve two recipients and produce **1 Delivered, 1 Simulated, 2 Skipped**. The unsubscribed English recipient is excluded before membership is saved, so Delivery has no row for that recipient. The two skip rows belong to the Tamil recipient.
6. Select the printed offline Brevo run in **Engagement**. It starts with one **Provider accepted** email and open metrics unavailable. Replay the authenticated fixtures below and refresh. Expect **1 Delivered, 1 provider open, 1 proxy open** and a **Brevo · fixture** badge. Repeating the replay preserves the totals. The Mailpit run stays separate.
7. Press Enter in the fixture terminal to remove its disposable Compose project. Restart the same script to reproduce the walkthrough from an approved campaign with an empty Mailpit inbox.

Reschedule the pending occurrence from PowerShell. Enter the fixture manager password when prompted. The command uses the login API and keeps its bearer token out of the displayed output.

```powershell
$fixtureApi = 'http://127.0.0.1:18000/api/v1'
$campaignId = Read-Host 'Campaign number from the printed browser path'
$fixtureManager = Get-Credential -UserName 'manager@example.test' -Message 'Enter the fixture manager password'
$loginBody = @{email = $fixtureManager.UserName; password = $fixtureManager.GetNetworkCredential().Password} | ConvertTo-Json
$fixtureSession = Invoke-RestMethod -Method Post -Uri "$fixtureApi/auth/login" -ContentType 'application/json' -Body $loginBody
$fixtureAuth = @{Authorization = "Bearer $($fixtureSession.access)"}
$recurring = (Invoke-RestMethod -Uri "$fixtureApi/campaigns/$campaignId/schedules" -Headers $fixtureAuth).results |
  Where-Object cadence -eq 'DAILY' | Select-Object -First 1
$soon = @{scheduled_at = [DateTimeOffset]::UtcNow.AddSeconds(15).ToString('o')} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$fixtureApi/campaigns/$campaignId/schedules/$($recurring.id)/reschedule" -Headers $fixtureAuth -ContentType 'application/json' -Body $soon
$demoProject = Read-Host 'Fixture Compose project name'
docker exec "${demoProject}-backend-1" python manage.py replay_engagement_fixture replay $campaignId
```

The public routes are `/engage`, `/engage/redirect`, `/engage/feedback`, and `/engage/unsubscribe`. They take their credential from the link fragment, then remove it from the current URL. Action pages inspect saved state without adding a visit or mutating consent. The redirect resolves its destination through the backend visit response. Invalid, expired, and revoked links use one unavailable state. The default isolated setup needs no provider keys, accounts, or tunnel. Its generated callback secret stays inside the fixture.

The Engagement tab uses `campaigns.view`. The Delivery shortcut for the local SMS link uses `campaigns.manage` and only appears when the fixture flag is enabled. The summary API adds `coverage[]` with historical providers and tracked-action availability for each channel and sent language, plus `ratings`. Measured zero requires evidence that the corresponding group is tracked. Provider and proxy opens are shown for cohorts with observed provider open evidence. Clicks in SANDESH are labeled **Tracked visits** and are counted once per message. Historical provider badges distinguish Mailpit, simulated channels, live Brevo, and the offline Brevo fixture.

```powershell
docker compose exec -T -e RUN_MAILPIT_SMOKE_TEST=1 backend python -m pytest -p no:cacheprovider -q
Set-Location frontend
npm run test -- --maxWorkers=2
npm run lint
npm run build
npx tsc --noEmit
```

The authenticated Edge run on 2026-12-15 verified the Mailpit and SMS links, the backend-approved redirect, mobile feedback and unsubscribe at 390px, duplicate POSTs, the already-completed states after reopening the link, and exclusion from the later occurrence. Before following either link, opening the Mailpit message left both provider open metrics unavailable and tracked visits at zero. The local run finished with **2 visits, 1 feedback, 1 participation, 1 unsubscribe** and one locally classified comment. The separately seeded Brevo fixture moved from **Provider accepted** to **Delivered** with **1 provider open and 1 proxy open** after authenticated replay.

Local regressions passed with **504 Django tests** including Mailpit and **111 frontend tests**. The production build, TypeScript check, changed backend Ruff checks, and migration check passed. Frontend lint reported 23 existing warnings and zero errors. Live Brevo callback registration, receipt updates, and open classification still need verification against Brevo. SMS remains simulated.

## Phase 4A single approval and analytics

Studio previously required both content approval and translation acceptance before linking a version. Campaign submission and approval also rechecked those child statuses. **Approve campaign** now validates and freezes the included copy and changes the campaign status in one transaction. Quality checks, decisions, and translation feedback remain available. The existing appearance of a pending child decision has no effect on approval or dispatch. Select and link the copy you want approved. Revising an unlinked Studio version leaves the linked template unchanged until you replace the selection.

### Local browser walkthrough

```powershell
# From the repository root
python scripts/studio_demo.py --phase-4a
```

Add `--reuse-images` when the regular Compose images are available. In a second terminal at the repository root, run the frontend workflow from Phase 3B above, with `BACKEND_INTERNAL_URL=http://127.0.0.1:18000` and port `3101`. A running Next.js instance in the same checkout holds the dev lock. Apply all campaign migrations, including `0014_multilingual_campaign_delivery`, before using the regular development stack.

```powershell
docker compose exec -T backend python manage.py migrate
docker compose exec -T backend python manage.py makemigrations --check --dry-run
```

1. Sign in with the printed fixture manager credentials at `http://127.0.0.1:3101/login`. Open the printed campaign path. The linked English and Hindi versions have pending content reviews, and the Hindi translation is pending. Tamil is present as an extra coverage-gap case.
2. In the campaign overview, choose **Approve campaign** and confirm the single campaign approval. Review the channel, language, subject, body, and Tamil coverage warning in the confirmation. The app opens **Distribution** and shows **Approved copy ready**.
3. Select Email, SMS, WhatsApp, and Push. Choose **Send now**, then **Review send now** and **Queue delivery**. Wait for **2 Delivered, 6 Simulated, 4 Skipped**. Open each **View message** record and compare the sent language and saved text with its approved copy. A language-specific channel variant takes precedence over an `ANY` template in the same language.
4. Open both receipts in the printed Mailpit inbox. The English subject is **Library hours** and the Hindi subject is **पुस्तकालय का समय**. Compare their bodies with the saved payloads. Follow exactly one email’s tracked link, then open **Engagement** for the run and refresh. Expect **1 tracked visit**.
5. Leave the fixture open to query the same run with the commands below. Press Enter in the fixture terminal when finished. That removes the disposable fixture project.

For older approved campaigns, valid frozen versions are usable even if review statuses are pending. Unusable or missing legacy variants are excluded from reach. If no usable frozen copy remains, use **Revert to draft**, fix the linked copy, submit, and use **Approve campaign** again. Update the planned campaign dates if they are past. Completed runs and saved attempt payloads remain in Delivery.

### Scheduled multilingual delivery regression

Campaign `CMP-2026-00005`, run **3**, had two Email skips. The Hindi translation was saved in Studio, but the schedule contained only the English `ANY` snapshot. The English snapshot reached the render step with empty `organization_name` and `contact_info`. Both recorded skips happened before SMTP. The existing campaign and run retain their original outcomes.

The original Studio copy and saved translations appear under the same linked template. The language selector shows the newest saved translation of the selected source. A campaign edit takes precedence over the saved Studio copy for that language. Existing separate template links continue to take precedence for their own channel and language. Legacy drafts can recover the associated source through their review link or an exact copy match. For an older approved or cancelled campaign, use **Revert to draft**, check the included copy and dates, submit, then use **Approve campaign**. Past schedules and sent payloads keep their original values.

```powershell
# From the repository root. Use --reuse-images when the normal Compose images already exist.
python scripts/studio_demo.py --multilingual-scheduled --mailpit-port 18025
```

```powershell
# Second PowerShell window, from the repository root
Set-Location frontend
npm ci
$env:BACKEND_INTERNAL_URL = 'http://127.0.0.1:18000'
npm run dev -- --port 3101
```

Use a separate frontend checkout if another server holds the Next.js dev lock. The fixture uses `http://localhost:18025` for isolated Mailpit. The regular Compose inbox is `http://localhost:8025`. Use `--mailpit-port 8025` for the fixture if that port is free. For the regular stack, apply `docker compose exec -T backend python manage.py migrate` to install migration `0014_multilingual_campaign_delivery`, and restart the backend and worker so both use the same code.

1. Sign in at `http://localhost:3101/login` as the printed fixture manager. The fixture calls the Studio generation and translation APIs with local mock providers and saves English and Hindi. Open its printed **Studio draft** URL. In **Quality review**, select **Create new template**, keep **ANY**, name the template, and choose **Create and link template**. The Hindi translation remains pending.
2. Open the campaign’s **Templates** tab. Switch **Template language** between English and Hindi, reload, then switch again. Verify that one linked template still exposes both subjects and bodies. Use **Campaign placeholder values** to save `Fixture Transit Office` and `https://library.example.test/contact`. The preview uses the same placeholder resolution as the worker. Without a selected recipient, audience fields in the preview use sample values. The test recipients both live in Delhi.
3. In **Overview**, choose **Submit for approval** and then **Approve campaign**. Check both languages in the confirmation and approve once. Distribution shows approved copy ready and the Email breakdown shows English **1** and Hindi **1**. Choose Email, SMS, WhatsApp, and Push. Choose **Schedule for later**, select UTC, set a time at least two minutes ahead, and confirm **Schedule delivery**. Leave Beat and the worker running.
4. In **Delivery**, select the scheduled occurrence. After **Completed**, expect **2 Delivered** and **6 Simulated**. Open **View message** for the English and Hindi rows of each channel. Compare both email subjects and exact bodies with the two Mailpit messages. Subjects are **Library hours** and **पुस्तकालय का समय**. Bodies start with `Library opens at 10 AM Saturday.` and `शनिवार को सुबह 10 बजे पुस्तकालय खुलेगा।`. Each continues with `Fixture Transit Office · Delhi · https://library.example.test/contact` and the tracked email link. SMS also has a tracked link. WhatsApp and Push remain simulation-only. Follow one email link and verify **1 tracked visit** for that run under **Engagement**.
5. After saving your evidence, go to **Overview → Delete campaign** and confirm. The fixture campaign disappears from the list and its old tracking link shows the unavailable state. The shared template and audience records remain. On a campaign with pending occurrences, cancel them from **Delivery** and wait for any claimed attempts to finish before retrying deletion. Press Enter in the fixture terminal to remove only the disposable project.

The browser verification used synthetic campaign and run **1** in an isolated project. Beat started the occurrence at **2026-12-15 15:06 UTC**. The worker completed with two Mailpit deliveries, six simulations, and zero skips. The two Mailpit messages matched the saved English and Hindi payloads. Engagement recorded one visit. Before deletion, the run analytics returned two confirmed recipients, a tracked-visit CTR of **1/2**, and unavailable Mailpit opens. The Hindi mock SMS filter returned one message with zero confirmed reach.

The regression suite passed **510 Django tests** and **111 frontend tests**. The browser deletion removed the fixture from the campaign list and invalidated the visited link. The deletion regression also checks that already-queued worker operations exit after the rows have been removed.

`PATCH /api/v1/campaigns/{id}/copy` accepts either `{organization_name, contact_info}` or `{template_id, language, subject, body}` in Draft or Pending Approval. `POST /api/v1/campaigns/{id}/preview` accepts `template_id` and optional `language` and `recipient_id`. `DELETE /api/v1/campaigns/{id}` returns 204 on success or 409 while a scheduled occurrence or claimed send remains. Campaign managers can delete any eligible campaign. Creators can delete their own drafts. The campaign deletion audit entry records the code and title.

### Phase 4B analytics handoff

All three GET routes require `campaigns.view`, the same permission as the Campaign and Engagement reads. A run must belong to its campaign on the scoped route. Responses contain aggregate data.

| Route | Scope |
| --- | --- |
| `/api/v1/analytics` | All visible campaign runs or filters `campaign_id` and `run_id` |
| `/api/v1/campaigns/{id}/analytics` | One campaign |
| `/api/v1/campaigns/{id}/runs/{run_id}/analytics` | One run |

Each route accepts `start_date`, `end_date`, `channel`, `sent_language`, and `provider_mode`. Date bounds use **UTC days of occurrence scheduled time**. The start is inclusive and end is exclusive. Omitted bounds are open. Engagement for included messages is current as of the report, so a late receipt or action can change an earlier cohort. Provider modes are `mailpit`, `live`, `simulated`, `fixture`, and `unavailable`.

The envelope contains `as_of`, `timezone`, `date_basis`, `filters`, `totals`, and `by_channel`, `by_sent_language`, `by_provider_mode`, `by_campaign`, and `by_run` arrays. Each breakdown row includes its grouping key and the same metrics as `totals`. Sent language uses the saved attempt copy, with the recorded selected language for older attempts. A null language indicates no recorded sent language. English fallback and earlier default-language sends are counted in `fallback_messages`.

| Metric | Definition |
| --- | --- |
| `confirmed_reach` | Distinct internal recipients with confirmed delivery across the selected channels and runs. Recipient counts from different rows can overlap. |
| `confirmed_deliveries`, `provider_accepted`, `accepted_only` | Confirmed messages, messages with explicit provider acceptance evidence, and messages still only accepted. An earlier acceptance can count for a later confirmed message. |
| `open_rate`, `proxy_open_rate` | Unique messages with the corresponding provider open evidence divided by confirmed emails with open measurement available. Explicit tracking is pinned when configured for Brevo. Historical authenticated open evidence can establish coverage for its own attempt. Proxy opens have their own rate. |
| `ctr` | Unique message visits divided by confirmed messages whose delivered attempt offered a tracked link. |
| `response_rate`, `participation_rate` | Unique feedback or participation messages divided by confirmed messages whose delivered attempt offered the action. Current campaign links offer both actions. |
| `engagement`, `sentiment` | Unique raw message actions and feedback status and label counts, including tracked simulator actions when selected. Simulated messages contribute zero confirmed reach and are excluded from confirmed-delivery rate denominators. |

A message is attributed to its confirmed attempt or, if confirmation is absent, its latest attempt with recorded send evidence. An earlier failed attempt cannot add another message to a rate or put the same message in a second provider group. The rate object has `state`, `numerator`, `denominator`, `candidate_messages`, and `value`. Values are fractions. **measured** can return zero. **no_eligible_data** returns a null rate and denominator zero. **unavailable** returns null for the rate and denominator when there are candidate messages without verified coverage.

To report live Brevo coverage based on configuration, set `CAMPAIGN_BREVO_OPEN_TRACKING=true` only after open callbacks have been configured and verified, alongside the existing webhook secret. This flag applies to newly recorded attempts. The local default stays off. The offline fixture and Mailpit need no provider keys. Live provider behavior remains outside this verification.

```powershell
$fixtureApi = 'http://127.0.0.1:18000/api/v1'
$fixtureManager = Get-Credential -UserName 'manager@example.test' -Message 'Enter the fixture manager password'
$body = @{email = $fixtureManager.UserName; password = $fixtureManager.GetNetworkCredential().Password} | ConvertTo-Json
$fixtureSession = Invoke-RestMethod -Method Post -Uri "$fixtureApi/auth/login" -ContentType 'application/json' -Body $body
$fixtureAuth = @{Authorization = "Bearer $($fixtureSession.access)"}
$report = Invoke-RestMethod -Uri "$fixtureApi/campaigns/1/runs/1/analytics" -Headers $fixtureAuth
$report.totals | ConvertTo-Json -Depth 7
Invoke-RestMethod -Uri "$fixtureApi/analytics?campaign_id=1&channel=SMS&provider_mode=simulated" -Headers $fixtureAuth
Invoke-RestMethod -Uri "$fixtureApi/campaigns/1/analytics?sent_language=hi&provider_mode=mailpit" -Headers $fixtureAuth
$start = [DateTime]::UtcNow.Date.ToString('yyyy-MM-dd')
$end = [DateTime]::UtcNow.Date.AddDays(1).ToString('yyyy-MM-dd')
Invoke-RestMethod -Uri "$fixtureApi/analytics?start_date=$start&end_date=$end" -Headers $fixtureAuth
```

The verified browser run returned **12 messages, confirmed reach 2, provider accepted 2, accepted only 0, fallback 0, CTR 1/2**, and unavailable provider and proxy open rates. The SMS simulator filter returned **2 messages and zero confirmed reach**. The approval was performed in Edge before the analytics endpoints were added, and the analytics calls used that same persisted run.

```powershell
docker compose exec -T -e RUN_MAILPIT_SMOKE_TEST=1 backend python -m pytest -p no:cacheprovider -q
Set-Location frontend
npm run test -- --maxWorkers=2
npm run lint
npm run build
npx tsc --noEmit
```

The local regression run passed **508 Django tests** and **111 frontend tests**. The changed backend files passed Ruff, and migration `0013`, the migration check, the Next.js build, and the standalone TypeScript check passed. Frontend lint reported 23 existing warnings and zero errors. The focused approval and analytics tests cover a stale copy revision, failed approval with no snapshots, notification payload preservation, duplicate events, cohort attribution, date and provider filters, and permission checks.
