# SANDESH Known Limitations & Milestone Roadmap

This document outlines intentional architectural boundaries, environment constraints, and features reserved for subsequent milestones.

---

## 1. Milestone 2 scope and verification

- **Translation coverage**: FastAPI accepts English, Hindi, Malayalam, Bengali and Marathi. Studio starts from English and saves four Indic translations. The mock adapter tags English phrases to exercise the workflow. Real IndicTrans2 requires provisioned local checkpoints.
- **Screening**: Quality findings are advisory risk signals. Script checks support all 13 configured languages. Wording checks use English cues. Human reviewers verify facts, language quality and suitability before publishing.
- **Publishing**: Reviewed copies become draft campaign templates. Email, SMS and WhatsApp variants can be used as templates alongside primary copy. Campaign approval freezes its snapshots. External delivery and provider webhooks are Milestone 3 work.
- **Verification**: The demonstration uses disposable fixtures and mock generation and translation. Live Gemini credentials and production delivery are outside the automated run. See the [Milestone 2 test report](ai-studio.md#verification-report).

### Delivery and engagement

- Mailpit provides local email receipt evidence. Brevo supports allowlisted live email with a shared daily cap. Scheduled SMS, WhatsApp and Push use mock providers. Gmail and TextBee are available through the smoke command.
- Tracked engagement uses expiring links and stored recipient responses. Mailpit and simulators do not report email opens. Brevo open and proxy-open counts depend on available provider evidence. See the [Distribution & Delivery guide](distribution-delivery.md).

---

## 2. Master Data Completeness

- **Languages**: The 13 Indian official languages (`hi`, `en`, `bn`, `te`, `mr`, `ta`, `gu`, `ur`, `kn`, `or`, `ml`, `pa`, `as`) are fully seeded.
- **States and districts**: Run `python manage.py seed_masters` for the bundled master data and `python manage.py seed_districts --file <csv>` to import a district CSV with `state_code,name,lgd_code` columns.

---

## 3. Environment & Operating System Considerations

### Windows Host & Sandbox Filesystem Race Conditions
- When running `npm run build` on Windows under high CPU load, webpack multi-worker page prerendering can encounter transient `EPERM: operation not permitted` on `.next/server/app/...` directories due to Windows file-system locking.
- **Remedy**: Clearing `.next` (`Remove-Item -Recurse -Force .next`) resolves this immediately. In CI (Linux), this condition does not occur.

### Docker on Windows
- Docker commands run from restricted non-elevated terminals may encounter named pipe permissions (`npipe:////./pipe/docker_engine`). Running terminal sessions with standard developer permissions or directly through WSL2 is recommended.

