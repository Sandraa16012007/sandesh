# SANDESH Known Limitations & Milestone Roadmap

This document outlines intentional architectural boundaries, environment constraints, and features reserved for subsequent milestones.

---

## 1. Milestone 1 Scope Boundaries

The following capabilities are explicitly deferred by design to Milestone 2 and Milestone 3 per the Product Requirements Document:

### Message Delivery & Channel Gateways (Milestone 2)
- **Real Dispatch Providers**: Actual delivery through Twilio, Amazon SES, WhatsApp Business Cloud API, or Firebase Web Push is scheduled for Milestone 2.
- **Delivery Status Webhooks**: In Milestone 1, templates, preview personalisation, and campaign approval snapshots are fully operational, but message dispatch jobs do not contact external telecom/email aggregators.

### AI Generation & Drafting Assistance (Milestone 2)
- Automated translation, text summarization, and AI message drafting using LLM providers are reserved for Milestone 2.

### Engagement Scoring & Analytics (Milestone 3)
- Real-time click-tracking, message open telemetry, and calculated recipient engagement scores (0–100) are reserved for Milestone 3. In Milestone 1, engagement filters in the segment builder are displayed in an inactive/illustrative state with explicit notices.

---

## 2. Master Data Completeness

- **Languages**: The 13 Indian official languages (`hi`, `en`, `bn`, `te`, `mr`, `ta`, `gu`, `ur`, `kn`, `or`, `ml`, `pa`, `as`) are fully seeded.
- **States & Districts**: The top 5 states (Maharashtra, Karnataka, Uttar Pradesh, Tamil Nadu, Gujarat) and their prominent districts are seeded in Milestone 1. Remaining districts can be populated via the `populate_masters` management command.

---

## 3. Environment & Operating System Considerations

### Windows Host & Sandbox Filesystem Race Conditions
- When running `npm run build` on Windows under high CPU load, webpack multi-worker page prerendering can encounter transient `EPERM: operation not permitted` on `.next/server/app/...` directories due to Windows file-system locking.
- **Remedy**: Clearing `.next` (`Remove-Item -Recurse -Force .next`) resolves this immediately. In CI (Linux), this condition does not occur.

### Docker on Windows
- Docker commands run from restricted non-elevated terminals may encounter named pipe permissions (`npipe:////./pipe/docker_engine`). Running terminal sessions with standard developer permissions or directly through WSL2 is recommended.

