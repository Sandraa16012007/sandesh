# SANDESH — Product Requirements Document

**AI-Powered Multilingual Public Awareness and Mass Communication Platform**

| | |
|---|---|
| **Version** | 1.1 (Draft for build) |
| **Date** | 8 November 2026 |
| **Owner** | SANDESH project team (product owner) |
| **Scope of detailed spec** | Milestone 1 (Days 1–5) |
| **Scope of high-level spec** | Full product (Milestones 2–4) |
| **Status** | Ground truth for development once approved |

> *Sandesh (संदेश) means "message".*

---

## Document Control

### Version history

| Version | Date | Summary of changes |
|---|---|---|
| 1.0 | 6 November 2026 | First complete PRD: product, architecture, Milestone 1 requirements, data model, API, frontend, plan, testing |
| 1.1 | 8 November 2026 | Frontend changed from React + Vite to **Next.js (App Router)** with the related changes to routing, auth/proxy, i18n, structure, environment and hosting; added executive summary, product goals and milestone goals for all four milestones; added this document control section |

### How to read this document

| If you are… | Start with |
|---|---|
| The product owner or a reviewer | Executive Summary, Sections 1, 2, 18 |
| Building the frontend | Sections 4.5, 5, 6, 11, 13.3, then 8 and 10 for the data you will show |
| Building the backend | Sections 4, 8, 9, 10, 12, 13.2 |
| Designing screens (Google Stitch) | Sections 11.2, 11.4 and Appendix C |
| Testing | The acceptance criteria in Section 8, then Section 15 |
| Anyone | Section 6 (roles) and Section 7 (user flows) explain how the product behaves |

### Conventions used

- **M1–M4** mean Milestones 1–4. **Must / Should** priorities are marked **M** / **S** in Section 8 tables.
- Section 1.3 lists decisions the PRD author made that you did not explicitly answer (A1–A15).
- Where this document and any other note disagree, this document wins until it is revised.

---

## Table of Contents

- [Executive Summary](#executive-summary)

1. [Document Purpose and Decisions Log](#1-document-purpose-and-decisions-log)
2. [Product Overview](#2-product-overview)
3. [Zero-Cost Constraint](#3-zero-cost-constraint)
4. [System Architecture](#4-system-architecture)
5. [Technology Stack](#5-technology-stack)
6. [Users, Roles and Permissions](#6-users-roles-and-permissions)
7. [User Flows](#7-user-flows)
8. [Milestone 1 Functional Requirements](#8-milestone-1-functional-requirements)
9. [Data Model](#9-data-model)
10. [API Specification](#10-api-specification)
11. [Frontend Specification](#11-frontend-specification)
12. [Non-Functional Requirements](#12-non-functional-requirements)
13. [Project Structure, Environment and Docker](#13-project-structure-environment-and-docker)
14. [Implementation Plan](#14-implementation-plan)
15. [Testing Strategy](#15-testing-strategy)
16. [Documentation Deliverables](#16-documentation-deliverables)
17. [Future Milestones (High-Level)](#17-future-milestones-high-level)
18. [Risks, Assumptions and Open Items](#18-risks-assumptions-and-open-items)
19. [Appendices](#19-appendices)

---

## Executive Summary

**SANDESH** is a web platform that helps government departments, educational institutions, healthcare agencies, NGOs and large organizations send the **right message, in the right language, to the right people, on the right channel**, and then learn what worked.

**The problem.** Organizations that must reach large, diverse audiences with announcements, awareness campaigns, emergency alerts and policy updates struggle with language barriers, manual content preparation, inconsistent messaging and no way to tailor messages to different groups.

**The solution.** One platform that covers the whole communication cycle:

```
Plan campaign → Choose audience → Create content (AI) → Translate & personalize
      → Pick channels → Send → Track engagement → Review analytics
```

**How it will be delivered.** Four milestones that follow the project brief's eight-week plan:

| Milestone | Focus |
|---|---|
| **1 (this PRD, in detail)** | Foundation and planning: secure login and roles, audience database, segments, campaigns, message templates |
| 2 | AI content generation, translation into Indian languages, personalization, quality review |
| 3 | Multi-channel sending, scheduling, delivery tracking, engagement analytics |
| 4 | Integration, load and security testing, documentation, final demo |

**At a glance**

| | |
|---|---|
| **Users** | Administrators, Campaign Managers, Communication Team members of one organization |
| **Frontend** | Next.js (App Router), TypeScript, Tailwind CSS |
| **Backend** | Django + Django REST Framework, JWT authentication |
| **Data** | PostgreSQL (records), Redis + Celery (background jobs) |
| **AI (Milestone 2+)** | Separate FastAPI service: LLM, translation, sentiment, quality checks |
| **Languages** | English UI now; content for 13 Indian languages |
| **Cost** | Zero: only free tiers and open-source tools (Section 3) |
| **Compliance** | Consent tracking, opt-out and audit logging, aligned with India's DPDP Act (Section 12.2) |

---

## 1. Document Purpose and Decisions Log

### 1.1 Purpose

This PRD is the single source of truth for building SANDESH. Where this document and any other note disagree, this document wins until it is revised. Milestone 1 is specified down to fields, endpoints and acceptance criteria. Later milestones are specified at feature and entity level, and only to the extent that Milestone 1 data models must not block them.

### 1.2 Decisions confirmed by the product owner

| # | Topic | Decision |
|---|---|---|
| 1 | Tenancy | Single organization per deployment |
| 2 | Org hierarchy | `Organization` → `Department` tree; audience records get optional department, designation and organization name |
| 3 | Engagement history | Placeholder fields (`engagement_score`, `last_engaged_at`) and a placeholder filter; populated from Milestone 3 |
| 4 | AI service | Defined in this PRD only; **not implemented in Milestone 1** |
| 5 | UI language | English-only UI and copy now; structure prepared for multilingual copy and website content |
| 6 | Registration | Public registration creates a pending account with **no access** until an Administrator approves it and assigns a role. Admins can also invite users directly |
| 7 | Permissions | Proposed matrix accepted (Section 6) |
| 8 | Tokens | Simple JWT; short-lived access token in memory; refresh token in httpOnly cookie; password reset by email; no email verification |
| 9 | User deletion | Deactivate only; audit log of admin actions |
| 10 | Consent | Per-channel consent flags plus `consent_given`, `consent_source`; opted-out records excluded from segments |
| 11 | Duplicates | Duplicate if email **or** normalized phone matches an existing record |
| 12 | Phone | Stored as E.164, +91 assumed for 10-digit numbers |
| 13 | Age | Store **date of birth**; age is derived |
| 14 | Geography | Seeded State/District master (dependent dropdowns); city is free text |
| 15 | Languages | 13 languages (Appendix A) |
| 16 | Gender | Male, Female, Other, Prefer not to say |
| 17 | CSV import | Up to 10,000 rows; async via Celery + Redis; valid rows saved; downloadable error report |
| 18 | Segments | Dynamic rules saved as JSON, live match count |
| 19 | Filter logic | AND across filters, OR within multi-select values; no nested groups |
| 20 | Campaign statuses | Draft → Pending Approval → Approved → Scheduled → Active → Completed, plus Cancelled; M1 implements Draft → Approved and Cancelled |
| 21 | Campaign ↔ template | A campaign links multiple templates, one per language |
| 22 | Template content | Plain text with placeholders; optional channel hint; rich HTML deferred |
| 23 | Placeholders | Default set (Section 8.6) |
| 24 | Categories | One shared list of **five** flat categories: Public Awareness, Health Awareness, Emergency Alerts, Educational Notifications, Organizational Announcements |
| 25 | Frontend | **Next.js (App Router) + TypeScript** + Tailwind CSS, Redux Toolkit (RTK Query), Axios, React Hook Form + Zod, Lucide, Recharts, date-fns. No Material UI. *(Revised in v1.1: Next.js replaces plain React + Vite + React Router.)* |
| 26 | Backend | Django + DRF, Simple JWT, django-filter, drf-spectacular, python-decouple, PostgreSQL, Redis, Celery |
| 27 | Environment | Windows 11, Node v26, Python 3.14, first time using Docker |
| 28 | Repository | Monorepo `sandesh/` with `frontend/`, `backend/`, `docs/` |
| 29 | Testing | pytest/Django TestCase + Postman collection; Vitest/Playwright optional |
| 30 | Design | Minimal, clean, small radii, almost no shadows; colors `#8F72E8`, `#70D8FB`, `#2B366D`, black, white; custom logo; screens generated in Google Stitch then rebuilt in code |
| 31 | PRD format | `PRD.md` |
| 32 | Depth | Full endpoint tables and schemas for Milestone 1 |
| — | Cost | **Entire project must be 0-cost** (Section 3) |

### 1.3 Decisions made by the PRD author beyond your answers

These were not explicitly answered. They are specified as written below; override any you disagree with before building.

| # | Decision | Why |
|---|---|---|
| A1 | Campaign "type" and "category" are the **same field** (the five categories) | Day 4 lists both words but only one set of values |
| A2 | Occupation is a **seeded master list** (Appendix A) with an "Other" value, extensible by Django Admin | Free text would make occupation filtering unreliable |
| A3 | Approved campaigns store a **snapshot** of each linked template's subject and content | Editing a template later must not silently change an approved campaign |
| A4 | Administrators (`ADMIN`) are the sole approvers for campaigns | Separates campaign authoring/management from final approval, rejection, revert, and cancellation; every decision is audit-logged |
| A5 | Communication Team sees **masked** email and phone in audience lists and detail | Least privilege for a read-only role; one config flag disables it |
| A6 | Import form requires a **consent confirmation** and consent source | Otherwise imported members would have no consent and would be excluded from every segment |
| A7 | Backend runs in a **Python 3.13 Docker image**, not on your local 3.14 | Avoids wheel/compatibility problems with Celery, psycopg and others on a very new Python; you never need local Python for the backend |
| A8 | Import runs in `celery` mode locally and has a `sync` mode for free hosting | Free hosts rarely run background workers (Section 3) |
| A9 | Stack additions outside your list: `next-intl`, Radix UI primitives, MSW (mock API), `phonenumbers`, `django-cors-headers`, `whitenoise`, Mailpit (dev email catcher) | Each is free and open source; reasons given in Section 5 |
| A10 | Frontend is built **before** the backend, against this PRD's API contract using MSW mocks | Matches your stated order of work |
| A11 | Frontend authorization uses a `permissions` list returned by `/auth/me` | Keeps the permission matrix in one place (backend) |
| A12 | With Next.js, every **authenticated** page is a Client Component that fetches data in the browser (RTK Query). Server rendering is used only for the root layout, public pages and static shells | The access token lives in browser memory and the refresh cookie is scoped to `/api/v1/auth/`, so Next.js server code cannot call the API on the user's behalf. Django stays the only API |
| A13 | The browser calls `/api/v1/*` on the Next.js origin, and `next.config.ts` **rewrites** it to Django | Same-origin cookies in dev and prod; no CORS problems; replaces the Vite dev proxy |
| A14 | All API paths have **no trailing slash** (DRF routers use `trailing_slash=False`) | Next.js removes trailing slashes by default, which would otherwise redirect-loop against Django's default routes |
| A15 | `next-intl` is used for i18n instead of `react-i18next` | Designed for the App Router; supports locale-prefixed public pages later |

---

## 2. Product Overview

### 2.1 Problem

Government departments, educational institutions, healthcare agencies, NGOs and large organizations must send announcements, awareness campaigns, emergency alerts and policy updates to large, linguistically diverse audiences. Effectiveness suffers from language barriers, manual content preparation, inconsistent messaging and no way to personalize for different groups.

### 2.2 Vision

SANDESH lets an organization **create, translate, personalize, distribute and monitor** communication campaigns across email, SMS, WhatsApp, mobile notifications, websites and social media, with AI-assisted content in major Indian languages and engagement-based optimization.

### 2.3 Product goals, non-goals and success measures

**Product goals**

| # | Goal | What it means in practice | Delivered in |
|---|---|---|---|
| G1 | Reach people in their own language | Messages in each recipient's preferred language, across 13 Indian languages | M2 |
| G2 | Cut manual effort | AI-assisted drafting and translation instead of writing every variant by hand | M2 |
| G3 | Keep messaging consistent and controlled | Reusable templates, placeholders, a draft → approval workflow, an audit trail | **M1** |
| G4 | Target the right people | One audience database, flexible segments, personalization | **M1** (database, segments); M2 (personalization) |
| G5 | Use every channel from one place | Email, SMS, WhatsApp, push and web broadcast | M3 |
| G6 | Learn what works | Delivery tracking, engagement metrics, feedback, dashboards | M3 |
| G7 | Protect people and data | Role-based access, consent and opt-out, audit logs, secure authentication | **M1** onward |
| G8 | Stay free to build and run | Zero-cost stack (Section 3) | All |

**Non-goals (whole product)**

- A multi-tenant SaaS product. One deployment serves one organization.
- Native mobile apps. The web app is responsive.
- Billing or payments.
- Replacing an organization's HR, student or citizen-records systems. SANDESH stores recipient contact data for communication only.
- Guaranteed high-volume SMS or WhatsApp delivery on free tiers (see Section 3).

**Success measures** (proposed targets for Milestones 2–4; confirm before each milestone starts)

| Milestone | How we know it succeeded |
|---|---|
| M1 | All six criteria in Section 2.8 are met. A 10,000-row CSV imports in under 60 seconds. Every permission in Section 6.4 is covered by an automated test. The whole workflow runs locally at zero cost |
| M2 | One workflow takes a campaign objective to approved content in at least three target languages. Every message gets a quality and compliance report before approval. AI features are reachable through documented FastAPI endpoints |
| M3 | An approved campaign can be scheduled and sent to at least 1,000 recipients through at least one real channel (free-tier email) plus mock or sandbox channels, with per-message delivery status, retries and dashboards showing reach and engagement |
| M4 | The end-to-end flow passes integration tests. Load tests with thousands of recipients complete. The security checklist passes. Documentation and the final demo are complete |

### 2.4 End-to-end product flow

```
Campaign Creation
      ↓
Audience Selection & Segmentation
      ↓
AI Content Generation
      ↓
Multilingual Translation & Personalization
      ↓
Communication Channel Selection
      ↓
Automated Message Distribution
      ↓
Engagement Tracking & Feedback Collection
      ↓
Analytics & Campaign Performance Dashboard
```

### 2.5 Product modules (full project)

| Module | Contents | Milestone |
|---|---|---|
| 1. Audience Management & Campaign Planning | Auth/RBAC, audience DB, segmentation, campaigns, templates | **Milestone 1 (this PRD, detailed)** |
| 2. AI Content Generation & Multilingual Engine | LLM content, translation, personalization, sentiment-aware optimization, quality review, FastAPI services | Milestone 2 |
| 3. Multi-Channel Distribution & Engagement Analytics | Email/SMS/WhatsApp/Push/Web channels, scheduling, delivery tracking, engagement metrics, sentiment feedback, dashboards | Milestone 3 |
| 4. Integration, Testing & Finalization | End-to-end tests, load tests, security tests, UX refinement, docs, final presentation | Milestone 4 |

*Milestones 1–4 correspond to the project brief's Weeks 1–2, 3–4, 5–6 and 7–8. The milestone names are this PRD's convention.*

### 2.6 Milestone roadmap and goals

SANDESH is delivered in four milestones that follow the project brief's eight-week plan. **Milestone 1 is specified in full in this PRD.** Milestones 2–4 are specified at goal level here and in Section 17.

| Milestone | Brief's weeks | Goal in one line | Main outcome |
|---|---|---|---|
| **M1** Audience Management and Campaign Planning | Weeks 1–2 (planned as Days 1–5) | Build the secure foundation and the planning tools | Approved users can manage audiences, segments, campaigns and templates |
| **M2** AI Content Generation and Multilingual Engine | Weeks 3–4 | Create and translate content with AI help | Campaign content ready in the audience's languages, reviewed for quality |
| **M3** Multi-Channel Distribution and Engagement Analytics | Weeks 5–6 | Send messages and measure results | Campaigns delivered across channels with live analytics |
| **M4** Integration, Testing and Finalization | Weeks 7–8 | Prove the whole system works and hand it over | Tested, documented, demonstrated platform |

#### Milestone 1: Audience Management and Campaign Planning (Days 1–5)

**Goal.** Deliver a secure, role-controlled web application in which authorized staff can build an audience database, segment it, plan campaigns and prepare reusable message templates. Everything later (AI, delivery, analytics) builds on this foundation.

**Objectives**

1. Set up a working, documented development environment (Next.js frontend, Django backend, PostgreSQL, Redis) that a new developer can start from the README.
2. Let only approved users in, and give each role only the access it needs.
3. Keep recipients in one clean, consent-aware, de-duplicated audience database, including bulk CSV import.
4. Let managers define reusable audience segments with live counts.
5. Let teams plan campaigns through a Draft → Approved workflow, with linked templates and a preview before approval.
6. Prove that the modules work together, with automated tests and a demo script.

**Day-by-day goals**

| Day | Goal | Key deliverables | Done when (details) |
|---|---|---|---|
| **1** Project initialization and environment setup | Create the project skeleton and prove the layers talk to each other | Central repository with `frontend/`, `backend/`, `docs/`; Next.js and Django project structures; PostgreSQL connected; environment variables for settings and credentials; app layout, navigation and dashboard shell; API requests verified from frontend to backend; installation, structure and setup docs | The dashboard shows "Connected" with database and Redis OK (Section 8.1) |
| **2** User authentication, registration and role-based access control | Control who can enter and what each person can do | Registration (pending approval), login and logout with JWT, profile management, administrator user management, roles Administrator / Campaign Manager / Communication Team, role-based permissions and navigation, protected pages, input validation and clear error handling, user records and relationships | Each role sees and does only what the permission matrix allows; permission tests pass (Section 8.2) |
| **3** Audience management and audience database | Hold every recipient in one reliable place | Audience form and records (name, email, phone, date of birth, gender, occupation, preferred language, state, district, city), view/edit/activate/deactivate, listing with search, pagination and filters, CSV import with validation and duplicate prevention, organization by location, language, demographics, occupation and department | A 10,000-row import reports exact counts, and re-uploading it creates no duplicates (Section 8.3) |
| **4** Audience segmentation and campaign planning | Pick audiences and plan campaigns | Segment builder with combined filters and live counts, saved and managed segments, campaign creation and management (title, description, category, objectives, segment, dates), the four campaign categories, status management linked to a segment | Segment counts match an independent audience query; campaign status tests pass (Sections 8.4, 8.5) |
| **5** Communication templates, integration and testing | Make messages reusable and prove the whole workflow | Template library with categories, placeholders and preview, templates linked to campaigns, integration of all modules, testing and fixes, final documentation, demonstration | The full flow from login to campaign creation and template selection runs end to end (Sections 8.6, 15.4) |

**Exit criteria.** The six success criteria in Section 2.8 are met. What is deliberately left out is listed in Section 2.7.

#### Milestone 2: AI Content Generation and Multilingual Communication Engine (Weeks 3–4)

**Goal.** Let a campaign team go from an objective to reviewed, personalized content in the audience's languages, with AI doing the heavy lifting and people staying in control.

**Objectives**

- Generate campaign content, announcements, alerts and awareness messages with a Large Language Model API.
- Translate content into major Indian languages using translation models and Indic NLP frameworks.
- Personalize content for recipient profiles and communication objectives.
- Suggest tone and messaging improvements through sentiment-aware optimization.
- Review content quality and compliance automatically before deployment.
- Expose generation, translation and personalization as FastAPI services.

**Exit criteria (proposed).** See the success measure in Section 2.3; feature outline in Section 17.1.

#### Milestone 3: Multi-Channel Distribution and Engagement Analytics (Weeks 5–6)

**Goal.** Send approved campaigns through multiple channels on a schedule, track what happens, and show the results.

**Objectives**

- Integrate email, SMS, WhatsApp Business API, push notifications and web broadcast.
- Schedule campaigns and automate delivery.
- Track message status, failures and retries.
- Monitor engagement: open rates, click-through rates, responses and participation.
- Process feedback and sentiment to judge communication effectiveness.
- Build dashboards for campaign performance, engagement trends, reach and language-wise analytics.

**Exit criteria (proposed).** See the success measure in Section 2.3; feature outline in Section 17.2. Under the zero-cost rule, SMS and WhatsApp run through mock providers and free sandboxes (Section 3).

#### Milestone 4: System Integration, Testing and Project Finalization (Weeks 7–8)

**Goal.** Prove the whole system works together, harden it, document it and present it.

**Objectives**

- Run end-to-end integration tests across the full flow: segmentation → AI content → translation → delivery → analytics.
- Run load and stress tests with thousands of simultaneous recipients.
- Test security: authentication, communication APIs, recipient data privacy and role permissions.
- Refine the experience: campaign creation workflow, analytics visualizations, mobile responsiveness.
- Finish documentation: architecture, workflow diagrams, API documentation, deployment guide, analytics framework and known limitations.
- Prepare the final presentation (problem, solution, architecture, features, stack, outcomes, challenges, future scope) and a full demonstration.

**Exit criteria (proposed).** See the success measure in Section 2.3; feature outline in Section 17.3.

### 2.7 Out of scope for Milestone 1

AI generation/translation/sentiment; any message sending (email, SMS, WhatsApp, push, social); delivery tracking; engagement analytics with real data; campaign scheduling execution; audience export; public unsubscribe pages; rich-text/HTML emails; multi-tenancy; multilingual UI; mobile apps; production deployment.

### 2.8 Success criteria for Milestone 1

1. An Administrator can log in, invite and approve users, assign roles, and see role-correct navigation for each role.
2. An Administrator can import a valid 10,000-row CSV and receive an accurate result report, including row-level errors and skipped duplicates.
3. A Campaign Manager can build a segment from combined filters, see a live matching count, save it, and attach it to a campaign.
4. A campaign can be created, given templates in multiple languages, previewed with placeholders resolved, submitted, and approved by an authorized role.
5. Every permission in Section 6 is enforced by the backend and covered by automated tests.
6. The whole Milestone 1 workflow runs locally via Docker Compose at zero cost, with documentation sufficient for a new developer to set it up.

---

## 3. Zero-Cost Constraint

**Rule: no part of SANDESH may require payment.** Free tiers change; every figure below is approximate and must be re-verified on the provider's pricing page before relying on it.

### 3.1 Principles

1. Develop and demo everything **locally** in Docker Compose (Postgres, Redis, Mailpit, backend, worker). This is permanently free.
2. Every external provider sits behind an **adapter interface** with a free `Console/Mock` implementation, so features work end-to-end without a paid account.
3. Never put personal data into free-tier AI APIs. Free tiers often permit provider use of prompts; use synthetic or non-personal data only.
4. Do not depend on anything that expires (trials, 12-month credits). AWS EC2/S3/CloudWatch from the tech list are **excluded from the baseline** because the AWS free offer is time-limited or credit-based.

### 3.2 Service plan

| Need | Free option | Notes / limits (verify) | Milestone |
|---|---|---|---|
| Source control, CI | GitHub, GitHub Actions | Free for public repos; limited minutes for private | 1 |
| Database | Local Postgres (Docker). Hosted: Neon free or Supabase free | Hosted free tiers are small (~0.5 GB) and may pause when idle | 1 / deploy |
| Redis / queue | Local Redis (Docker) | Hosted free Redis tiers have command caps that Celery polling can exhaust; do not depend on them | 1 |
| Background jobs | Celery locally; `sync` fallback when deployed | Free hosts usually have no background workers | 1 |
| Dev email | Mailpit (Docker, catches all mail, web UI on port 8025) | Used to test invite and reset flows | 1 |
| Real email | Resend free, Brevo free, or Gmail SMTP app password | Roughly 100–500 emails/day depending on provider | 3 |
| SMS | `ConsoleSMSProvider` (logs only); Twilio trial for demo to verified numbers | MSG91/Twilio production SMS is paid; India SMS also needs DLT registration | 3 |
| WhatsApp | Meta WhatsApp Cloud API **test number** | Free only for a handful of verified test recipients; production templates are billed | 3 |
| Push | Firebase Cloud Messaging; Web Push (VAPID) | Free | 3 |
| LLM | Gemini free tier, Groq free tier, or local Ollama | Rate-limited; synthetic data only | 2 |
| Translation | AI4Bharat IndicTrans2 (open source), Bhashini (Govt. of India, free registration) | Self-hosting needs strong hardware; hosted inference has quotas | 2 |
| Sentiment/NLP | Open-source Hugging Face models run locally or in free Spaces | Small models only | 2–3 |
| Frontend hosting (Next.js) | Vercel Hobby (best Next.js support), Netlify free, or Cloudflare via the OpenNext adapter | Hobby plans are non-commercial; the Next.js `/api` rewrite needs a Node/edge runtime, so plain static-only hosting will not work | deploy |
| Backend hosting | Render free web service, or another free container host | Sleeps when idle (cold starts); ephemeral filesystem; no worker | deploy |
| Domain | Provider-supplied subdomain | No custom domain | deploy |
| Monitoring | Application logs; optional Sentry free tier | CloudWatch excluded | deploy |
| Docker | Docker Desktop (free for personal/education/small business) | Check licensing terms for your use | 1 |

### 3.3 Consequences for design

- All file storage that must survive restarts (e.g., uploaded CSV content) lives in **Postgres**, not on local disk or S3.
- `IMPORT_EXECUTION_MODE` is `celery` (local Docker) or `sync` (free hosting; request-time import, safe up to the 10,000-row limit).
- Real SMS/WhatsApp at scale is **not achievable at zero cost**. Milestone 3 demonstrates these channels through mock providers and the free sandbox tiers listed above, and the documentation states this limitation explicitly.

---

## 4. System Architecture

### 4.1 Logical architecture (full product)

```
                         ┌───────────────────────────────┐
                         │  Browser (Next.js client app) │
                         └───────────────┬───────────────┘
                                         │ HTTPS
                         ┌───────────────▼───────────────┐
                         │ Next.js server (App Router)   │
                         │ pages · assets · /api proxy   │
                         └───────────────┬───────────────┘
                                         │ /api/v1  (JSON, rewrite)
                         ┌───────────────▼───────────────┐
                         │   Django + DRF  (core API)    │
                         │  auth · RBAC · audience ·     │
                         │  segments · campaigns ·       │
                         │  templates · dashboard        │
                         └───┬───────────┬───────────┬───┘
                             │           │           │ HTTP (service token)
                  ┌──────────▼──┐  ┌─────▼─────┐  ┌──▼─────────────────────┐
                  │ PostgreSQL  │  │  Redis    │  │ FastAPI AI service     │
                  │ (system of  │  │ (Celery   │  │ (Milestone 2+: LLM,    │
                  │  record)    │  │  broker)  │  │ translate, sentiment,  │
                  └─────────────┘  └─────┬─────┘  │ personalize, quality)  │
                                         │        └────────────────────────┘
                                   ┌─────▼─────┐
                                   │  Celery   │──► Channel adapters (M3):
                                   │  workers  │    Email · SMS · WhatsApp · Push · Web
                                   └───────────┘
```

### 4.2 Milestone 1 architecture (what is actually built)

```
Next.js app ──► Django + DRF ──► PostgreSQL
(UI + /api proxy)    │
                     ├──► Redis ◄── Celery worker (CSV import)
                     └──► Mailpit (dev email: invite / password reset)
```

The FastAPI AI service, channel adapters and Nginx are **not** built in Milestone 1.

### 4.3 Architectural principles

1. **API-first.** The frontend talks only to `/api/v1/*`. The API contract in Section 10 is authoritative.
2. **Modular monolith.** One Django project, one app per domain (Section 13.2). No microservices except the future AI service.
3. **Backend enforces everything.** Permissions, validation and state transitions are enforced in the API. The frontend mirrors rules only for UX.
4. **Thin views, services for logic.** Business rules (segment evaluation, import, campaign transitions, template rendering) live in `services.py`, not in views or serializers.
5. **Adapters for external systems.** Email, SMS, WhatsApp, push, LLM and translation each get an interface with a mock implementation.
6. **Auditable.** Security-relevant and administrative actions are written to `audit_logs`.
7. **i18n-ready.** No hard-coded UI strings; UTF-8 and Indic fonts supported from day one (Section 11.8).
8. **Next.js rendering model.** Next.js provides routing, layouts, code splitting, fonts and the `/api` proxy. Authenticated screens are Client Components using RTK Query; Next.js Route Handlers and Server Actions are **not** used for business logic, so Django remains the single backend (see A12).

### 4.4 Request lifecycle

1. The browser (Next.js client code) sends the request to `/api/v1/...` on the Next.js origin with `Authorization: Bearer <access>`; Next.js rewrites it to Django.
2. DRF authenticates via Simple JWT, loads the user, rejects if the user's status is not `ACTIVE`.
3. Permission class checks the required permission code against the user's role.
4. Serializer validates input; service performs the action in a transaction; audit entry written where applicable.
5. Response returns JSON; errors use the standard envelope (Section 10.1).

### 4.5 Authentication architecture

- **Access token:** JWT, 15 minutes, held **in memory** (Redux store), never in `localStorage`.
- **Refresh token:** JWT, 7 days, **httpOnly, Secure (in non-DEBUG), SameSite=Lax** cookie scoped to path `/api/v1/auth/`. Rotated on every refresh; old token blacklisted (`rest_framework_simplejwt.token_blacklist`).
- On first load, an `AuthBootstrap` client component in the root layout calls `POST /auth/refresh` to restore the session silently, while the authenticated layout shows a splash screen.
- Axios interceptor: on 401 with code `token_not_valid`, perform a **single in-flight** refresh, retry the original request once, otherwise log out.
- In development and production, `rewrites()` in `next.config.ts` proxies `/api/v1/*` to the Django backend (`BACKEND_INTERNAL_URL`), so cookies are same-origin. If frontend and backend are ever deployed on different sites without the rewrite, use `SameSite=None; Secure` with a strict CORS allowlist and a required `X-Requested-With` header on cookie-based endpoints.
- **Route protection is client-side.** The refresh cookie is scoped to `/api/v1/auth/`, so the browser does not send it on page navigations and Next.js server code cannot read it. `app/(app)/layout.tsx` therefore renders an `<AuthGate>` that waits for bootstrap, redirects to `/login?next=<path>` when there is no session, and redirects to `/403` when the permission is missing. The backend remains the real enforcement point.
- Deactivating a user blacklists all their refresh tokens; because `is_active` is checked on each request, their access token stops working immediately.

---

## 5. Technology Stack

### 5.1 Selected stack

| Layer | Choice | Version policy |
|---|---|---|
| Frontend framework | **Next.js (App Router)** + React + TypeScript | Latest stable at project start; lockfile pinned |
| Rendering model | Server-rendered root layout and public pages; **Client Components** for all authenticated screens | See A12 |
| Styling | Tailwind CSS | Design tokens in Section 11.2 |
| Routing | Next.js App Router (file-system routes, route groups, `loading.tsx`, `error.tsx`, `not-found.tsx`) | Replaces React Router |
| State / data fetching | Redux Toolkit with **RTK Query** over an Axios base query | RTK Query ships inside Redux Toolkit; store created in a `StoreProvider` client component |
| Forms & validation | React Hook Form + Zod (`@hookform/resolvers`) | Zod schemas mirror backend rules |
| Icons / charts / dates | Lucide React / Recharts / date-fns | |
| UI primitives | Radix UI primitives, styled with Tailwind (shadcn/ui pattern) | Accessible dialogs, dropdowns, tabs, tooltips |
| Fonts / images | `next/font` (self-hosted at build time), `next/image` or inline SVG for the logo | |
| i18n | `next-intl` | English only now; see 11.8 |
| API mocking (frontend-first) | MSW (Mock Service Worker), browser worker in `public/` | Dev/test only; works because data fetching is client-side |
| Backend | Python, Django (current LTS), Django REST Framework | Backend container uses Python 3.13 |
| Auth | Simple JWT (with token blacklist app) | |
| API extras | django-filter, drf-spectacular, python-decouple, django-cors-headers | |
| Phone handling | `phonenumbers` (Google libphonenumber port) | E.164 normalization |
| Async | Celery + Redis | CSV import in Milestone 1 |
| Database | PostgreSQL 16, Redis 7 | |
| Static files (deployed) | whitenoise, gunicorn | |
| Dev email | Mailpit | Docker image |
| DevOps | Docker, Docker Compose, Git, GitHub, GitHub Actions | Nginx added only at deployment |
| Testing | pytest + pytest-django, Django TestCase, Postman; optional Vitest, React Testing Library, Playwright | |
| Linting | Ruff (Python); ESLint with the Next.js config + Prettier (frontend) | |

### 5.2 Not used (and why)

| Item | Reason |
|---|---|
| Vite + React Router | Replaced by Next.js App Router (v1.1) |
| Next.js Route Handlers, Server Actions, server-side fetching of private data | Django is the only API; tokens live in the browser (A12). Avoids a second backend layer |
| Material UI | Conflicts with the minimal custom design; Tailwind + Radix gives full control |
| AWS EC2 / S3 / CloudWatch | Not permanently free (Section 3) |
| FastAPI, LLM, Indic NLP, translation, sentiment models | Defined for Milestone 2+ only |
| Social media APIs | Milestone 3+, and subject to platform access rules |

### 5.3 Notes on your environment

- **Backend and databases run in Docker.** You do not need Python 3.14 locally for the backend. Install Python locally only if you want editor tooling.
- **Frontend runs with Node, not in Docker** (`npm run dev`, port 3000) for fast refresh. Node v26 is very new: check it falls inside the `engines` range of the Next.js release you install, and if `npm install` or `next dev` complains, switch to the current LTS (nvm-windows or Volta). Commit an `.nvmrc`/`engines` field documenting the version used.
- Docker Desktop on Windows 11 needs **WSL2** enabled. For fast bind mounts, keep the repository inside the WSL2 filesystem (e.g., `\\wsl$\Ubuntu\home\<you>\sandesh`); otherwise expect slower file watching. If the repo lives in WSL2, install Node inside WSL2 and run `npm` there (VS Code Remote-WSL), because Next.js file watching is slow across the Windows/WSL boundary. If it lives on `C:\`, run Node natively on Windows and accept slower Docker bind mounts.
- Celery does not run reliably on native Windows; running it in a Linux container removes that problem.

---

## 6. Users, Roles and Permissions

### 6.1 Roles

| Role | Code | Purpose |
|---|---|---|
| Administrator | `ADMIN` | Owns the system: users, organization settings, audience data, everything |
| Campaign Manager | `CAMPAIGN_MANAGER` | Plans campaigns; manages audience records, segments, templates, and all-channel distribution |
| Communication Team | `COMMUNICATION_TEAM` | Prepares content: drafts campaigns and templates; read-only on audience and segments |

A user has exactly one role. A user with no role cannot be `ACTIVE`.

### 6.2 User status lifecycle

| Status | Meaning | Can log in? |
|---|---|---|
| `PENDING` | Self-registered, awaiting admin approval | No |
| `INVITED` | Created by admin, has not set a password yet | No |
| `ACTIVE` | Approved/accepted, has a role | Yes |
| `DEACTIVATED` | Disabled by admin, or a rejected registration | No |

Transitions: `PENDING → ACTIVE` (approve with role) · `PENDING → DEACTIVATED` (reject) · `INVITED → ACTIVE` (invitee sets password) · `ACTIVE ↔ DEACTIVATED`.

Guards: an admin cannot deactivate or change the role of **themselves**; the **last active Administrator** cannot be deactivated or demoted.

### 6.3 Permission codes

| Code | Grants |
|---|---|
| `dashboard.view` | View dashboard |
| `users.manage` | Create/invite, view, update, approve, reject, deactivate, reactivate users; assign roles; reset passwords |
| `org.manage` | Edit organization settings and departments |
| `audit.view` | View audit log |
| `audience.view` | View audience records and import history |
| `audience.write` | Create/edit audience records; activate/deactivate; mark opted-out |
| `audience.delete` | Delete audience records |
| `audience.import` | Download import template; upload CSV; view import errors |
| `segments.view` | View segments, counts, sample members |
| `segments.write` | Create/edit/archive/delete segments |
| `campaigns.view` | View all campaigns |
| `campaigns.create` | Create campaigns; **edit, submit, link templates to, and delete own drafts** |
| `campaigns.manage` | Edit any draft, approve, reject, revert to draft, cancel, and permanently delete campaigns after scheduled work and in-flight sends stop |
| `templates.view` | View templates |
| `templates.write` | Create, edit, duplicate templates |
| `templates.manage` | Activate/deactivate and delete templates |

### 6.4 Role → permission matrix

| Permission | Administrator | Campaign Manager | Communication Team |
|---|:---:|:---:|:---:|
| `dashboard.view` | ✔ | ✔ | ✔ |
| `users.manage` | ✔ | | |
| `org.manage` | ✔ | | |
| `audit.view` | ✔ | | |
| `audience.view` | ✔ | ✔ | ✔ (masked contact data) |
| `audience.write` | ✔ | ✔ | |
| `audience.delete` | ✔ | | |
| `audience.import` | ✔ | | |
| `segments.view` | ✔ | ✔ | ✔ |
| `segments.write` | ✔ | ✔ | |
| `campaigns.view` | ✔ | ✔ | ✔ |
| `campaigns.create` | ✔ | ✔ | ✔ |
| `campaigns.manage` | ✔ | ✔ | |
| `templates.view` | ✔ | ✔ | ✔ |
| `templates.write` | ✔ | ✔ | ✔ |
| `templates.manage` | ✔ | ✔ | |

Every authenticated user may also view and edit their **own profile** and change their own password.

### 6.5 Role-specific navigation

| Menu item | Route | Admin | Campaign Manager | Communication Team |
|---|---|:---:|:---:|:---:|
| Dashboard | `/dashboard` | ✔ | ✔ | ✔ |
| Audience | `/audience` | ✔ | ✔ | ✔ (read-only) |
| Segments | `/segments` | ✔ | ✔ | ✔ (read-only) |
| Campaigns | `/campaigns` | ✔ | ✔ | ✔ |
| Templates | `/templates` | ✔ | ✔ | ✔ |
| Users | `/users` | ✔ | | |
| Settings (organization, departments) | `/settings` | ✔ | | |
| Audit Log | `/audit-logs` | ✔ | | |
| Profile (user menu) | `/profile` | ✔ | ✔ | ✔ |
| Integrations | `/integrations` | ✔ | ✔ | ✔ |
| Analytics | Dashboard and campaign Engagement tab | ✔ | ✔ | ✔ |

A menu item is hidden when the user lacks its permission. Typing a forbidden URL shows the `/403` page. The backend independently rejects the underlying API calls with 403.

---

## 7. User Flows

### 7.1 Onboarding and access

```
A) Self-registration                          B) Admin invitation
Visitor → /register                           Admin → Users → "Invite user"
  → account created: PENDING                    → enters email, name, role (+ dept)
  → "Awaiting approval" screen                  → status INVITED, invite email sent
  → Admin sees it in Users (Pending tab)        → invitee opens link → /set-password
  → Admin approves + assigns role               → sets password → status ACTIVE
  → status ACTIVE (email notification)          → logs in
  → user logs in
```

Login outcomes: success → dashboard; wrong credentials → generic "Invalid email or password"; correct credentials but `PENDING`/`INVITED` → "Your account is awaiting approval" page; `DEACTIVATED` → "Your account has been deactivated"; locked → "Too many attempts, try again later".

### 7.2 Audience building

```
Admin/Manager → Audience → Add record (form)  ─┐
Admin → Audience → Import CSV                  ─┼→ Audience list (search · filter · paginate)
        download template → upload → progress   │      → view / edit / activate / deactivate
        → result: created · duplicates · errors ┘      → (Admin) delete
        → download error report → fix → re-upload
```

### 7.3 Segmentation

```
Manager → Segments → New segment
   → pick filters (age, gender, language, state, district, city, occupation,
                   department, engagement)
   → live count updates (debounced) with language/state breakdown
   → name + description → Save
   → segment appears in list with last count; edit / archive / delete (if unused)
```

### 7.4 Campaign planning (Milestone 1 end-to-end demo path)

```
Login
 → Campaigns → New campaign
     title · description · category · objectives · start/end · segment
     → saved as DRAFT
 → Campaign detail → Templates tab
     link templates (one per language), choose default language
     → Preview: pick sample recipient from segment → placeholders resolved
 → Submit for approval              (status PENDING_APPROVAL)
 → Manager/Admin: Approve           (status APPROVED; template snapshot taken)
      or Reject/Send back with reason (status DRAFT)
 → (Later milestones) Scheduled → Active → Completed
 → Cancel at any pre-active stage with a reason (status CANCELLED)
```

---

## 8. Milestone 1 Functional Requirements

Priority: **M** = must, **S** = should (build if time permits; does not block milestone completion).

### 8.1 Day 1 — Project initialization and environment setup

| ID | Requirement | Pri |
|---|---|---|
| D1-01 | Monorepo `sandesh/` with `frontend/`, `backend/`, `docs/`, root `docker-compose.yml`, `.gitignore`, `README.md` | M |
| D1-02 | Frontend scaffolded with Next.js (App Router) + TypeScript + Tailwind; folder structure per 13.3 | M |
| D1-03 | Backend scaffolded with Django + DRF; split settings (`base`, `dev`, `prod`); apps per 13.2 | M |
| D1-04 | Postgres in Docker; Django connected; initial migration applied | M |
| D1-05 | Environment variables via `.env` files and python-decouple; `.env.example` committed, `.env` ignored | M |
| D1-06 | Redis and Celery wired (worker starts and registers a test task) | M |
| D1-07 | Mailpit in Compose; Django email backend points to it in dev | S |
| D1-08 | `GET /api/v1/health` returns app, database and Redis status | M |
| D1-09 | drf-spectacular schema at `/api/schema/` and Swagger UI at `/api/docs/` | M |
| D1-10 | Application shell: sidebar, top bar, content area, route groups, `not-found` page, responsive layout with SANDESH branding | M |
| D1-11 | Basic dashboard screen with placeholder KPI cards/charts and an **API status indicator** that calls `/health` through the Axios client and the Next.js `/api` rewrite | M |
| D1-12 | CORS and the Next.js `/api/v1` rewrite configured; frontend→backend request verified | M |
| D1-13 | Initial docs: installation, project structure, development setup, Docker usage | M |
| D1-14 | CI workflow (lint + tests + build) | S |

**Acceptance:** `docker compose up` brings up db, redis, mailpit, backend and worker healthy; `npm run dev` shows the shell; the dashboard indicator shows "Connected" with DB and Redis OK; a new developer can follow the README to the same state.

### 8.2 Day 2 — Authentication, registration and RBAC

| ID | Requirement | Pri |
|---|---|---|
| D2-01 | Custom user model (email login) with fields in 9.2 | M |
| D2-02 | Public registration → `PENDING` user, no tokens issued | M |
| D2-03 | Login issues access token (body) and refresh cookie; logout blacklists the refresh token and clears the cookie | M |
| D2-04 | Silent session restore via `/auth/refresh`; automatic refresh on expiry | M |
| D2-05 | Password rules: min 10 characters, not common, not entirely numeric, not similar to email | M |
| D2-06 | Account lockout: 5 consecutive failures → locked 15 minutes; plus per-IP login throttle | M |
| D2-07 | Forgot/reset password and invite acceptance via emailed one-time link (`/auth/set-password`) | M |
| D2-08 | Change password (requires current password); invalidates other sessions | S |
| D2-09 | Profile page: view/edit own name, phone, designation; view role, department, email (read-only) | M |
| D2-10 | Admin user management: list (search, filter by role/status, paginate), invite/create, view, edit, approve + assign role, reject, deactivate, reactivate, resend invite, trigger password reset | M |
| D2-11 | Guards: no self-deactivate/self-demote; last active admin protected | M |
| D2-12 | Permission classes enforcing 6.4 on every endpoint; `/auth/me` returns `permissions` array | M |
| D2-13 | Protected routes and role-specific navigation (6.5); `/403` page; redirect to login with return URL | M |
| D2-14 | Input validation with field-level errors; standard error envelope; friendly messages for invalid credentials, pending, deactivated, locked, unauthorized | M |
| D2-15 | Audit log entries for: login success/failure, logout, user create/approve/reject/role change/deactivate/reactivate/password reset | M |
| D2-16 | Audit log viewer for admins (filter by actor, action, date) | S |
| D2-17 | Management command `create_initial_admin` (and `createsuperuser` support) to bootstrap the first Administrator | M |
| D2-18 | Verify full login → logout → user management → permission workflow | M |

**Acceptance:**
- A pending user cannot obtain tokens (403 `account_pending`).
- After approval with a role, the user logs in and sees only the navigation permitted for that role.
- Each role is rejected (403) on every endpoint outside its permissions, proven by a parametrized test over the matrix.
- Refresh rotates tokens; a blacklisted refresh token is rejected.
- Deactivating a logged-in user makes their next API call fail immediately.

### 8.3 Day 3 — Audience management and database

| ID | Requirement | Pri |
|---|---|---|
| D3-01 | Audience record form with fields in 9.5; dependent State → District dropdowns; consent section | M |
| D3-02 | Create, view, edit audience records; activate/deactivate; mark opted-out | M |
| D3-03 | Admin-only hard delete with confirmation | M |
| D3-04 | Listing with server-side search, pagination (10/20/50/100), sorting and filters (Section 10.7) | M |
| D3-05 | Bulk activate/deactivate on selected rows (max 500) | S |
| D3-06 | Duplicate prevention on create/edit by email or normalized phone, with clear error naming the conflicting field | M |
| D3-07 | Phone normalization to E.164 (default region IN); invalid numbers rejected | M |
| D3-08 | Age derived from date of birth; shown in list/detail; filterable by range | M |
| D3-09 | CSV template download | M |
| D3-10 | CSV import: upload → file-level validation → job queued → progress → result summary | M |
| D3-11 | Row-level validation, duplicate detection (against DB and within file), partial success, stored row errors, downloadable error CSV | M |
| D3-12 | Import history list and job detail | M |
| D3-13 | Audience grouping by geography, language, demographics, occupation and department via filters and summary counts on the audience page header | M |
| D3-14 | Masked email/phone for Communication Team | S |

**CSV import rules**

- File: `.csv`, UTF-8 (BOM tolerated), comma-separated, max **5 MB** and **10,000 data rows**, header row required.
- Required headers: `full_name`, `preferred_language`, `state`, and at least one of `email` / `phone` per row. Full header list in Appendix B.
- File-level failures (wrong extension, too large, too many rows, missing required headers, not UTF-8) return **400 immediately** and no job is created.
- Row-level failures never stop the job. Each failing row is recorded with its row number, field and message. Valid rows are saved.
- Duplicate rule: a row is a duplicate if its lowercased email **or** normalized phone already exists in the database or appeared earlier in the same file. The first occurrence wins; later ones are skipped and counted as duplicates.
- Lookup values (`preferred_language`, `state`, `district`, `occupation`, `gender`, `department_code`) match case-insensitively by code or name. Unknown values are row errors that list accepted values.
- The import form requires the admin to tick **"I confirm these recipients have consented to be contacted"** and enter a **consent source**. These apply to every row that does not carry its own consent columns.
- Rows are inserted in chunks of 500 inside transactions. A crash marks the job `FAILED`; already-committed chunks remain and are reported.
- The uploaded file's text is stored in the job record and **cleared when the job finishes**.

**Acceptance:** a 10,000-row file with seeded errors yields exact counts (`created + duplicates + errors = total rows`); re-uploading the same file creates 0 new records and reports all rows as duplicates; error CSV opens in Excel with correct Indic characters.

### 8.4 Day 4 — Segmentation and campaign planning

**Segmentation**

| ID | Requirement | Pri |
|---|---|---|
| D4-01 | Segment builder with filters: age range, gender, language, state, district, city, occupation, department (optional "include sub-departments"), engagement (placeholder) | M |
| D4-02 | Filter logic: AND across filter types, OR within a multi-select | M |
| D4-03 | Live matching count (debounced 400 ms) plus breakdown by language and top states, and **reachable counts** by channel (has email + consent_email, has phone + consent_sms, has phone + consent_whatsapp) | M |
| D4-04 | Save, view, update, archive (deactivate) segments; delete only if unused by any campaign | M |
| D4-05 | Segment list with name, description, filter summary chips, last count, updated date | M |
| D4-06 | View a paginated sample of members matching a segment (respecting masking rules) | S |
| D4-07 | Duplicate a segment | S |

**Segment eligibility rule (always applied):** a member matches a segment only if `is_active = true`, `is_unsubscribed = false` and `consent_given = true`, **in addition to** the selected filters. The UI states this beneath the count ("Counts include only active, consented, non-opted-out recipients").

**Campaigns**

| ID | Requirement | Pri |
|---|---|---|
| D4-10 | Campaign form: title, description, category, objectives, segment, start date/time, end date/time | M |
| D4-11 | Auto-generated campaign code `CMP-YYYY-NNNNN` | M |
| D4-12 | Status management per 8.5; every change logged in `campaign_status_logs` | M |
| D4-13 | Campaign list with search, filters (status, category, creator, date range), pagination | M |
| D4-14 | Campaign detail page: overview, segment summary, status timeline, actions available to the user's role | M |
| D4-15 | Edit and delete only in `DRAFT` (permission rules in 6.3) | M |

### 8.5 Campaign status machine

| From | To | Action | Who | Guard |
|---|---|---|---|---|
| (new) | `DRAFT` | Create | `campaigns.create` | Title and category required |
| `DRAFT` | `PENDING_APPROVAL` | Submit | Creator, or `campaigns.manage` | Title, category, objectives, **segment (active)**, start/end set; `end_at > start_at`; `start_at` in the future; **≥ 1 linked template** |
| `PENDING_APPROVAL` | `APPROVED` | Approve | `campaigns.manage` | Takes **template snapshots** and stores `audience_count_snapshot` |
| `PENDING_APPROVAL` | `DRAFT` | Reject / send back | `campaigns.manage` | Reason required |
| `APPROVED` | `DRAFT` | Revert to draft | `campaigns.manage` | Reason required; clears snapshots |
| `DRAFT`, `PENDING_APPROVAL`, `APPROVED` | `CANCELLED` | Cancel | `campaigns.manage` | Reason required |
| `APPROVED` | `SCHEDULED` | *Reserved (Milestone 3)* | | |
| `SCHEDULED` | `ACTIVE` | *Reserved (Milestone 3)* | | |
| `ACTIVE` | `COMPLETED` | *Reserved (Milestone 3)* | | |

`CANCELLED` and `COMPLETED` are terminal. The UI never offers reserved transitions in Milestone 1. All invalid transitions return 409 `invalid_transition`.

### 8.6 Day 5 — Templates, integration and testing

| ID | Requirement | Pri |
|---|---|---|
| D5-01 | Template library: add, view, edit, duplicate (e.g., to translate), activate/deactivate, delete (when unused) | M |
| D5-02 | Template fields: name, category, language, channel hint, subject, content | M |
| D5-03 | Categories: the five shared categories | M |
| D5-04 | List with search and filters (category, language, channel hint, active) and pagination | M |
| D5-05 | Placeholder support with validation of unknown placeholders | M |
| D5-06 | **Live preview** in the template editor, resolved against sample data or a chosen audience member | M |
| D5-07 | Campaign ↔ template association: link/unlink templates, one per language, one default | M |
| D5-08 | **Campaign preview before approval**: pick linked template and a sample recipient from the campaign's segment; show resolved subject/content and warnings for missing values | M |
| D5-09 | Template snapshot at approval (A3) | M |
| D5-10 | Integrate all modules; run through the full Section 7.4 workflow | M |
| D5-11 | Fix validation errors, permission issues, integration failures and UI defects found in testing | M |
| D5-12 | Final documentation and demo script | M |

**Template rules**

- `content`: required, ≤ 5,000 characters. `subject`: ≤ 200 characters; **required when channel hint is `EMAIL`**.
- Channel hints: `ANY` (default), `EMAIL`, `SMS`, `WHATSAPP`. The editor shows a character counter; for `SMS` it also shows an approximate SMS-segment count (informational only).
- `(name, language)` is unique.
- An **inactive** template cannot be newly linked to a campaign. A template linked to any campaign cannot be deleted (409); it can be deactivated.
- A template's category is not forced to match the campaign's category; the campaign picker defaults to the campaign's category with a "show all" toggle.

**Placeholder syntax and catalog**

Syntax: `{{placeholder_name}}`, optional inner spaces allowed (`{{ city }}`). No logic, loops or filters. Unknown names are rejected on save with the list of offenders. A missing value renders as an empty string and is reported in the preview `warnings`.

| Placeholder | Resolves to |
|---|---|
| `{{recipient_name}}` | Audience member `full_name` |
| `{{email}}` | Member email |
| `{{city}}` | Member city |
| `{{district}}` | Member district name |
| `{{state}}` | Member state name |
| `{{preferred_language}}` | Member language native name |
| `{{department}}` | *(Unsupported / omitted from AI generation and campaign rendering)* |
| `{{organization_name}}` | Organization settings `name` |
| `{{campaign_title}}` | Campaign title (in a campaign preview); sample text in the standalone editor |
| `{{contact_info}}` | Organization `contact_info` (falls back to contact email/phone) |

**Sample data** for previews with no member selected: name "Asha Verma", email "asha@example.org", city "Pune", district "Pune", state "Maharashtra", language "मराठी", department "Public Health", campaign title "Sample Campaign".

### 8.7 Dashboard

- `/dashboard/summary/` supplies audience, approved campaign and template KPIs. The charts show preferred language, the five largest states, campaign counts by status, and six cumulative months of currently stored audience records by creation date in the configured time zone.
- The dashboard lists the five most recently updated campaigns. Users with `users.manage` see the full pending registration count and the five latest requests.
- Users with `campaigns.view` see confirmed recipients, tracked visits, feedback responses and confirmed participation from `/analytics` for runs scheduled in the last 30 UTC calendar days. Campaign and run analytics retain delivery and engagement breakdowns.
- The sidebar shows service health.

---

## 9. Data Model

Conventions: PostgreSQL 16; `bigint` auto-increment primary keys unless noted; all timestamps `timestamptz` (stored UTC, `TIME_ZONE = Asia/Kolkata` for display); `created_at` / `updated_at` on every table; Django ORM migrations only; names are snake_case plural tables. "FK" lists the delete rule: **PROTECT**, **SET NULL**, **CASCADE**.

### 9.1 Entity relationship overview

```
organizations 1──* departments (self-referencing parent)
departments   1──* users            (optional)
departments   1──* audience_members (optional)
languages     1──* audience_members, message_templates, campaign_templates
states        1──* districts 1──* audience_members
occupations   1──* audience_members
users         1──* audience_members (created_by), segments, campaigns, message_templates, import_jobs
import_jobs   1──* import_row_errors ; import_jobs 1──* audience_members
segments      1──* campaigns
campaigns     1──* campaign_templates *──1 message_templates
campaigns     1──* campaign_status_logs
users         1──* audit_logs (actor)
```

### 9.2 `users` (custom user, email is the login)

| Field | Type | Constraints / notes |
|---|---|---|
| id | bigint PK | |
| email | varchar(254) | unique; stored lowercase |
| password | varchar(128) | Django hash |
| full_name | varchar(150) | required |
| phone | varchar(16) | null; E.164 |
| designation | varchar(100) | blank allowed |
| department_id | FK departments | null, SET NULL |
| role | varchar(30) | null; `ADMIN` / `CAMPAIGN_MANAGER` / `COMMUNICATION_TEAM` |
| status | varchar(20) | `PENDING` / `INVITED` / `ACTIVE` / `DEACTIVATED`; default `PENDING` |
| deactivation_reason | text | blank allowed |
| failed_login_count | smallint | default 0 |
| locked_until | timestamptz | null |
| is_staff, is_superuser | boolean | for Django Admin; default false |
| last_login | timestamptz | null |
| invited_by_id, approved_by_id | FK users | null, SET NULL |
| approved_at | timestamptz | null |
| created_at, updated_at | timestamptz | |

- `is_active` is a **property**: `status == 'ACTIVE'`.
- **CHECK:** `status <> 'ACTIVE' OR role IS NOT NULL`.
- Index: `role`, `status`.

### 9.3 `organizations` (single row) and `departments`

`organizations`

| Field | Type | Notes |
|---|---|---|
| id | bigint PK | Singleton; created by a data migration/seed command |
| name | varchar(200) | |
| short_name | varchar(50) | blank allowed |
| description | text | blank allowed |
| contact_email | varchar(254) | blank allowed |
| contact_phone | varchar(16) | blank allowed |
| website | varchar(300) | blank allowed |
| address | text | blank allowed |
| contact_info | text | Text used by `{{contact_info}}`; blank → composed from email/phone |
| default_language_id | FK languages | default `en` |
| timezone | varchar(50) | default `Asia/Kolkata` |
| logo_url | varchar(500) | blank allowed |

`departments`

| Field | Type | Constraints / notes |
|---|---|---|
| id | bigint PK | |
| organization_id | FK organizations | CASCADE |
| parent_id | FK departments | null, PROTECT |
| name | varchar(150) | |
| code | varchar(30) | unique per organization |
| is_active | boolean | default true |

- **UNIQUE** `(organization_id, parent_id, name)` with `NULLS NOT DISTINCT` (so two root departments cannot share a name).
- Service rules: no cycles; maximum depth 5; cannot delete a department that has children or members (409).

### 9.4 Master data

`languages`

| Field | Type | Notes |
|---|---|---|
| code | varchar(8) **PK** | `en`, `hi`, … |
| name | varchar(60) | English name |
| native_name | varchar(60) | |
| script | varchar(40) | |
| is_rtl | boolean | true for Urdu |
| is_active | boolean | |
| sort_order | smallint | |

`states`: `id`, `code` varchar(5) unique (e.g., `MH`), `name` varchar(100) unique, `type` (`STATE` / `UT`).
`districts`: `id`, `state_id` FK (PROTECT), `name` varchar(100), `lgd_code` varchar(10) null; **UNIQUE** `(state_id, name)`.
`occupations`: `id`, `name` varchar(100) unique, `sort_order`, `is_active`.

Seed data: Appendix A. Master data is read-only through the API in Milestone 1 and editable via Django Admin.

### 9.5 `audience_members`

| Field | Type | Constraints / notes |
|---|---|---|
| id | bigint PK | |
| full_name | varchar(150) | required, 2–150 chars |
| email | varchar(254) | null; stored lowercase |
| phone | varchar(16) | null; E.164 |
| date_of_birth | date | null; not in the future; derived age ≤ 120 |
| gender | varchar(20) | blank allowed; `MALE` / `FEMALE` / `OTHER` / `PREFER_NOT_TO_SAY` |
| occupation_id | FK occupations | null, SET NULL |
| preferred_language_id | FK languages | required, PROTECT |
| state_id | FK states | required, PROTECT |
| district_id | FK districts | null, PROTECT; must belong to `state_id` (service check) |
| city | varchar(100) | blank allowed |
| department_id | FK departments | null, SET NULL |
| designation | varchar(100) | blank allowed |
| organization_name | varchar(200) | blank allowed; the member's own employer/institution |
| is_active | boolean | default true |
| deactivated_at | timestamptz | null |
| consent_given | boolean | default false |
| consent_email, consent_sms, consent_whatsapp, consent_push | boolean | default false; set true together with `consent_given` unless specified |
| consent_source | varchar(200) | blank allowed; **required when `consent_given` is true** |
| consent_recorded_at | timestamptz | null |
| is_unsubscribed | boolean | default false ("opted out") |
| unsubscribed_at | timestamptz | null |
| engagement_score | smallint | null; 0–100; **placeholder** (Milestone 3) |
| last_engaged_at | timestamptz | null; **placeholder** |
| source | varchar(20) | `MANUAL` / `CSV_IMPORT` |
| import_job_id | FK import_jobs | null, SET NULL |
| created_by_id | FK users | null, SET NULL |
| created_at, updated_at | timestamptz | |

Constraints and indexes:

- **CHECK** `email IS NOT NULL OR phone IS NOT NULL`
- **UNIQUE** `email` `WHERE email IS NOT NULL`; **UNIQUE** `phone` `WHERE phone IS NOT NULL` (partial unique indexes)
- **CHECK** `engagement_score IS NULL OR engagement_score BETWEEN 0 AND 100`
- Indexes: `(state_id, district_id)`, `preferred_language_id`, `occupation_id`, `department_id`, `is_active`, `date_of_birth`, `created_at`. Optional: `pg_trgm` GIN index on `full_name` for faster search.
- **Age** is never stored: `age = years between date_of_birth and today` (null if no DOB). Age filters translate to date-of-birth ranges: `age_min = N` → `dob ≤ today − N years`; `age_max = M` → `dob > today − (M+1) years`. Members without a date of birth are excluded when an age filter is used.
- Concurrency: duplicates are ultimately enforced by the unique indexes; services catch `IntegrityError` and return the standard `duplicate` error.

### 9.6 `import_jobs` and `import_row_errors`

`import_jobs`

| Field | Type | Notes |
|---|---|---|
| id | bigint PK | |
| file_name | varchar(255) | |
| file_content | text | Raw CSV text; **cleared when finished** |
| status | varchar(30) | `QUEUED` / `PROCESSING` / `COMPLETED` / `COMPLETED_WITH_ERRORS` / `FAILED` |
| consent_confirmed | boolean | must be true |
| consent_source | varchar(200) | |
| total_rows, processed_rows, created_count, duplicate_count, error_count | integer | default 0 |
| failure_message | text | blank allowed |
| uploaded_by_id | FK users | null, SET NULL |
| started_at, finished_at | timestamptz | null |

`import_row_errors`: `id`, `job_id` FK (CASCADE), `row_number` int (1 = first data row), `field` varchar(50) blank, `error_code` varchar(50), `message` text, `raw_data` jsonb. Index `(job_id, row_number)`. Counts: `created_count + duplicate_count + error_count = total_rows`.

### 9.7 `segments`

| Field | Type | Notes |
|---|---|---|
| id | bigint PK | |
| name | varchar(150) | unique (case-insensitive) |
| description | text | blank allowed |
| rules | jsonb | See 9.7.1 |
| rules_version | smallint | default 1 |
| is_active | boolean | `false` = archived; archived segments cannot be selected for new campaigns |
| last_count | integer | null; cached |
| last_count_at | timestamptz | null |
| created_by_id, updated_by_id | FK users | null, SET NULL |

#### 9.7.1 Segment rules schema (version 1)

```json
{
  "version": 1,
  "filters": {
    "age_min": 18,
    "age_max": 45,
    "genders": ["FEMALE", "OTHER"],
    "languages": ["hi", "mr"],
    "state_ids": [14],
    "district_ids": [201, 202],
    "cities": ["Pune"],
    "occupation_ids": [3],
    "department_ids": [5],
    "include_sub_departments": true,
    "engagement": {
      "min_score": null,
      "max_score": null,
      "engaged_within_days": null,
      "never_engaged": null
    }
  }
}
```

- Every key is optional. An absent or empty filter is ignored. **No filters** means "all eligible members".
- Within a list: OR. Across keys: AND. `cities` match case-insensitively on exact value.
- `engagement` is evaluated but yields no useful results until Milestone 3 populates the fields; the UI renders the control **disabled** with the hint "Available after campaigns have run".
- Rules are validated by a dedicated DRF serializer: unknown keys rejected, ids must exist, `age_min ≤ age_max`.
- Segments are **dynamic**: membership is computed at query time. Campaigns store `audience_count_snapshot` at approval.

### 9.8 `campaigns`, `campaign_templates`, `campaign_status_logs`

`campaigns`

| Field | Type | Notes |
|---|---|---|
| id | bigint PK | |
| code | varchar(20) | unique; `CMP-YYYY-NNNNN` (year + zero-padded id) |
| title | varchar(200) | required |
| description | text | blank allowed |
| category | varchar(40) | five values (9.10) |
| objectives | text | ≤ 2,000 chars; required to submit |
| segment_id | FK segments | null while draft; PROTECT; required to submit |
| start_at, end_at | timestamptz | null while draft; `end_at > start_at` |
| status | varchar(20) | 8.5; default `DRAFT` |
| submitted_at | timestamptz | null |
| approved_by_id, approved_at | FK users / timestamptz | null |
| status_reason | text | Last reject/revert/cancel reason |
| audience_count_snapshot | integer | null; set at approval |
| created_by_id, updated_by_id | FK users | |

Indexes: `status`, `category`, `created_by_id`, `start_at`.

`campaign_templates`

| Field | Type | Notes |
|---|---|---|
| id | bigint PK | |
| campaign_id | FK campaigns | CASCADE |
| template_id | FK message_templates | PROTECT |
| language_id | FK languages | copied from template at link time |
| is_default | boolean | exactly one `true` per campaign (the first link becomes default) |
| subject_snapshot | varchar(200) | null until approval |
| content_snapshot | text | null until approval |
| snapshot_at | timestamptz | null |

Constraints: **UNIQUE** `(campaign_id, template_id)`; **UNIQUE** `(campaign_id, language_id)`; **UNIQUE** `(campaign_id)` `WHERE is_default`. Templates can only be linked/unlinked while the campaign is `DRAFT`. Unlinking the default promotes another linked template automatically.

`campaign_status_logs`: `id`, `campaign_id` FK (CASCADE), `from_status`, `to_status`, `actor_id` FK (SET NULL), `note` text, `created_at`.

### 9.9 `message_templates`

| Field | Type | Notes |
|---|---|---|
| id | bigint PK | |
| name | varchar(150) | |
| category | varchar(40) | five values (9.10) |
| language_id | FK languages | required, PROTECT |
| channel_hint | varchar(20) | `ANY` / `EMAIL` / `SMS` / `WHATSAPP`; default `ANY` |
| subject | varchar(200) | blank allowed; required for `EMAIL` |
| content | text | ≤ 5,000 chars |
| is_active | boolean | default true |
| created_by_id, updated_by_id | FK users | |

**UNIQUE** `(name, language_id)`. Indexes: `category`, `language_id`, `is_active`.

### 9.10 Enumerations

| Enum | Values |
|---|---|
| Category | `PUBLIC_AWARENESS`, `HEALTH_AWARENESS`, `EMERGENCY_ALERT`, `EDUCATIONAL_NOTIFICATION`, `ORGANIZATIONAL_ANNOUNCEMENT` |
| Gender | `MALE`, `FEMALE`, `OTHER`, `PREFER_NOT_TO_SAY` |
| Role | `ADMIN`, `CAMPAIGN_MANAGER`, `COMMUNICATION_TEAM` |
| User status | `PENDING`, `INVITED`, `ACTIVE`, `DEACTIVATED` |
| Campaign status | `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `SCHEDULED`, `ACTIVE`, `COMPLETED`, `CANCELLED` |
| Channel hint | `ANY`, `EMAIL`, `SMS`, `WHATSAPP` |
| Audience source | `MANUAL`, `CSV_IMPORT` |
| Import status | `QUEUED`, `PROCESSING`, `COMPLETED`, `COMPLETED_WITH_ERRORS`, `FAILED` |

Display labels: Category — Public Awareness, Health Awareness, Emergency Alert, Educational Notification, Organizational Announcement.

### 9.11 `audit_logs`

| Field | Type | Notes |
|---|---|---|
| id | bigint PK | |
| actor_id | FK users | null, SET NULL (null for anonymous events such as failed login) |
| actor_email | varchar(254) | Denormalized so records survive user changes |
| action | varchar(60) | e.g., `auth.login`, `auth.login_failed`, `user.approve`, `campaign.approve` |
| entity_type | varchar(40) | blank allowed |
| entity_id | varchar(40) | blank allowed |
| changes | jsonb | Before/after of non-sensitive fields only; **never** passwords, tokens or bulk PII |
| ip_address | inet | null |
| user_agent | varchar(300) | blank allowed |
| created_at | timestamptz | indexed |

Append-only: no update or delete endpoints.

---

## 10. API Specification

### 10.1 Conventions

- Base path: `/api/v1/`. JSON in/out, `snake_case` keys, ISO-8601 timestamps with offset.
- Auth: `Authorization: Bearer <access>` on everything except those marked **Public**.
- Pagination (list endpoints): `?page=1&page_size=20` (max 100) →
  `{ "count": 0, "next": null, "previous": null, "results": [] }`.
- Search `?search=`, ordering `?ordering=field` or `-field`, filtering via query parameters (django-filter).
- Error envelope (all non-2xx):

```json
{
  "error": {
    "code": "validation_error",
    "message": "One or more fields are invalid.",
    "details": { "email": ["Enter a valid email address."] }
  }
}
```

| HTTP | Typical `code` values |
|---|---|
| 400 | `validation_error`, `invalid_file`, `duplicate` |
| 401 | `invalid_credentials`, `not_authenticated`, `token_not_valid` |
| 403 | `permission_denied`, `account_pending`, `account_deactivated`, `account_locked` |
| 404 | `not_found` |
| 409 | `invalid_transition`, `in_use`, `conflict` |
| 429 | `throttled` |
| 500 | `server_error` |

- OpenAPI schema `/api/schema/`, Swagger UI `/api/docs/`, ReDoc `/api/redoc/` (generated by drf-spectacular; this PRD stays authoritative).
- **No trailing slashes** on `/api/v1` paths. DRF routers use `trailing_slash=False`, because Next.js strips trailing slashes before rewriting and Django's default slash-terminated routes would otherwise redirect in a loop (A14).
- Requests by a user lacking the required permission return 403. In Milestone 1 every viewer can see all records they have view permission for.
- Permission column below uses codes from 6.3. "own" means the user is the record creator.

### 10.2 System

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/health` | Public | `{ "status": "ok", "database": "ok", "redis": "ok", "version": "1.0.0" }`; 503 if the database is down |
| GET | `/meta/choices` | Authenticated | Enums, labels, placeholder catalog, import column list, campaign transitions |
| GET | `/meta/languages` | Authenticated | Active languages |
| GET | `/meta/states` | Authenticated | All states/UTs |
| GET | `/meta/districts?state=<id>` | Authenticated | Districts of a state |
| GET | `/meta/occupations` | Authenticated | Active occupations |

### 10.3 Authentication and profile

| Method | Path | Permission | Description |
|---|---|---|---|
| POST | `/auth/register` | Public | `{email, full_name, phone?, password, password_confirm}` → 201 generic message; account `PENDING`. Returns the same response if the email already exists (no enumeration). Throttled |
| POST | `/auth/login` | Public | `{email, password}` → 200 `{access, user}` + refresh cookie. Errors: 401 `invalid_credentials`; 403 `account_pending` / `account_deactivated` (only revealed after the password is verified); 403 `account_locked` |
| POST | `/auth/refresh` | Cookie | Rotates refresh cookie → `{access}` |
| POST | `/auth/logout` | Authenticated | Blacklists refresh token, clears cookie → 204 |
| GET | `/auth/me` | Authenticated | `{id, email, full_name, phone, designation, role, department, status, permissions:[...]}` |
| PATCH | `/auth/me` | Authenticated | Update `full_name`, `phone`, `designation` |
| POST | `/auth/change-password` | Authenticated | `{current_password, new_password, new_password_confirm}` |
| POST | `/auth/forgot-password` | Public | `{email}` → always 202 |
| POST | `/auth/set-password` | Public | `{uid, token, password, password_confirm}`; used for **password reset and invitation**; activates an `INVITED` user |

Login response example:

```json
{
  "access": "eyJ...",
  "user": {
    "id": 1,
    "email": "admin@example.org",
    "full_name": "Admin User",
    "role": "ADMIN",
    "status": "ACTIVE",
    "permissions": ["dashboard.view", "users.manage", "audience.view"]
  }
}
```

### 10.4 Users (admin)

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/users` | `users.manage` | Filters: `role`, `status`, `department`, `search` (name/email); paginated |
| POST | `/users` | `users.manage` | Invite: `{email, full_name, role, phone?, designation?, department?}` → user `INVITED` + invite email. In DEBUG only, response includes `invite_link` |
| GET | `/users/{id}` | `users.manage` | Detail |
| PATCH | `/users/{id}` | `users.manage` | `full_name`, `phone`, `designation`, `department`, `role` (guards apply) |
| POST | `/users/{id}/approve` | `users.manage` | `{role}`; `PENDING → ACTIVE` |
| POST | `/users/{id}/reject` | `users.manage` | `{reason?}`; `PENDING → DEACTIVATED` |
| POST | `/users/{id}/deactivate` | `users.manage` | `{reason}`; blacklists refresh tokens |
| POST | `/users/{id}/activate` | `users.manage` | `DEACTIVATED → ACTIVE` (role required) |
| POST | `/users/{id}/resend-invite` | `users.manage` | Only for `INVITED` |
| POST | `/users/{id}/reset-password` | `users.manage` | Sends reset email |
| GET | `/audit-logs` | `audit.view` | Filters: `actor`, `action`, `entity_type`, `created_from`, `created_to` |

### 10.5 Organization and departments

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/organization` | Authenticated | Organization settings |
| PUT | `/organization` | `org.manage` | Update settings |
| GET | `/departments` | Authenticated | Flat list with `parent`; `?tree=true` returns nested |
| POST | `/departments` | `org.manage` | `{name, code, parent?}` |
| PATCH | `/departments/{id}` | `org.manage` | Includes `is_active` |
| DELETE | `/departments/{id}` | `org.manage` | 409 `in_use` if it has children or members |

### 10.6 Dashboard

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/dashboard/summary/` | `dashboard.view` | Database summary and charts |
| GET | `/analytics` | `campaigns.view` | Delivery and engagement totals by scheduled run cohort |

```json
{
  "audience": { "total": 1, "active": 1, "eligible": 1 },
  "campaigns": { "total": 0, "by_status": { "DRAFT": 0, "PENDING_APPROVAL": 0, "APPROVED": 0, "CANCELLED": 0 } },
  "templates": { "total": 0, "active": 0 },
  "languages_covered": 1,
  "audience_by_language": [ { "language": "Hindi", "nativeName": "हिन्दी", "count": 1, "percentage": 100 } ],
  "audience_by_state": [ { "state": "Maharashtra", "count": 1, "displayCount": "1", "percentage": 100 } ],
  "audience_growth": [ { "month": "2026-06", "count": 1, "displayValue": "1" } ],
  "recent_campaigns": [],
  "awaiting_approval": [],
  "pending_user_approval_count": 0
}
```

Eligible recipients are active, have given general consent, and have not unsubscribed. The growth series contains six buckets and the example shows one. Both pending registration fields require `users.manage`.

### 10.7 Audience

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/audience` | `audience.view` | Paginated list (see filters below) |
| POST | `/audience` | `audience.write` | Create |
| GET | `/audience/{id}` | `audience.view` | Detail |
| PATCH | `/audience/{id}` | `audience.write` | Update |
| DELETE | `/audience/{id}` | `audience.delete` | Hard delete → 204 |
| POST | `/audience/{id}/activate` | `audience.write` | |
| POST | `/audience/{id}/deactivate` | `audience.write` | |
| POST | `/audience/bulk-status` | `audience.write` | `{ids:[...≤500], is_active}` → `{updated}` |
| GET | `/audience/stats` | `audience.view` | Header counts: total, active, inactive, opted-out, no-consent, by language, by state |
| GET | `/audience/import/template` | `audience.import` | CSV template download |
| POST | `/audience/imports` | `audience.import` | `multipart/form-data`: `file`, `consent_confirmed`, `consent_source` → **202** `{job}`; 400 `invalid_file` on file-level failures |
| GET | `/audience/imports` | `audience.view` | Import history |
| GET | `/audience/imports/{id}` | `audience.view` | Status and counts (polled every 2 s until finished) |
| GET | `/audience/imports/{id}/errors` | `audience.import` | Paginated row errors |
| GET | `/audience/imports/{id}/errors.csv` | `audience.import` | Error report: `row_number, field, error_code, message` plus original row values |

List filters for `GET /audience`: `search` (name, email, phone digits), `state`, `district`, `city`, `language`, `gender`, `occupation`, `department`, `age_min`, `age_max`, `is_active`, `consent_given`, `is_unsubscribed`, `source`, `created_from`, `created_to`; `ordering` on `full_name`, `created_at`, `date_of_birth`, `state`.

Audience member request/response (`POST /audience`):

```json
{
  "full_name": "Asha Verma",
  "email": "asha@example.org",
  "phone": "9876543210",
  "date_of_birth": "1992-04-18",
  "gender": "FEMALE",
  "occupation": 3,
  "preferred_language": "hi",
  "state": 14,
  "district": 201,
  "city": "Pune",
  "department": null,
  "designation": "",
  "organization_name": "",
  "consent_given": true,
  "consent_source": "Registration form 2026",
  "consent_email": true,
  "consent_sms": true,
  "consent_whatsapp": false,
  "consent_push": false
}
```

Responses add: `id`, `age`, `phone` normalized (`+919876543210`), nested lookup objects (`{id, name}`), `is_active`, `is_unsubscribed`, `source`, timestamps. For Communication Team, `email` and `phone` are masked (e.g., `a***@example.org`, `+91 98******10`).

### 10.8 Segments

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/segments` | `segments.view` | Filters: `is_active`, `search` |
| POST | `/segments` | `segments.write` | `{name, description, rules}`; response includes fresh `last_count` |
| GET | `/segments/{id}` | `segments.view` | Detail with human-readable `rules_summary` |
| PATCH | `/segments/{id}` | `segments.write` | Update name/description/rules/`is_active` |
| DELETE | `/segments/{id}` | `segments.write` | 409 `in_use` if any campaign references it |
| POST | `/segments/{id}/duplicate` | `segments.write` | Creates "Copy of …" |
| POST | `/segments/preview` | `segments.view` | `{rules}` → count and breakdowns (below); does not save |
| POST | `/segments/{id}/recount` | `segments.view` | Recompute and cache `last_count` |
| GET | `/segments/{id}/members` | `segments.view` | Paginated sample of matching members (masking applies) |

Preview response:

```json
{
  "count": 1820,
  "by_language": [ { "code": "hi", "name": "Hindi", "count": 1200 } ],
  "by_state": [ { "id": 14, "name": "Maharashtra", "count": 900 } ],
  "reachable": { "email": 1500, "sms": 1700, "whatsapp": 1100 }
}
```

### 10.9 Templates

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/templates` | `templates.view` | Filters: `category`, `language`, `channel_hint`, `is_active`, `search` |
| POST | `/templates` | `templates.write` | Create |
| GET | `/templates/{id}` | `templates.view` | Detail, includes `placeholders_used` |
| PATCH | `/templates/{id}` | `templates.write` | Update |
| POST | `/templates/{id}/duplicate` | `templates.write` | Body optional `{language?, name?}` |
| POST | `/templates/{id}/activate` · `/deactivate` | `templates.manage` | |
| DELETE | `/templates/{id}` | `templates.manage` | 409 `in_use` if linked to any campaign |
| POST | `/templates/preview` | `templates.view` | `{subject?, content, member_id?, campaign_id?}` → `{subject, content, placeholders_used, warnings:[...]}`; works on unsaved text for the live editor |

### 10.10 Campaigns

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/campaigns` | `campaigns.view` | Filters: `status`, `category`, `created_by`, `start_from`, `start_to`, `search` |
| POST | `/campaigns` | `campaigns.create` | Create as `DRAFT` |
| GET | `/campaigns/{id}` | `campaigns.view` | Detail: segment summary, linked templates, `available_actions` for the caller |
| PATCH | `/campaigns/{id}` | `campaigns.create` (own draft) or `campaigns.manage` | Draft only |
| DELETE | `/campaigns/{id}` | `campaigns.create` (own draft) or `campaigns.manage` | Draft only |
| POST | `/campaigns/{id}/submit` | creator or `campaigns.manage` | Guards in 8.5 |
| POST | `/campaigns/{id}/approve` | `campaigns.manage` | |
| POST | `/campaigns/{id}/reject` | `campaigns.manage` | `{reason}` |
| POST | `/campaigns/{id}/revert-to-draft` | `campaigns.manage` | `{reason}` |
| POST | `/campaigns/{id}/cancel` | `campaigns.manage` | `{reason}` |
| GET | `/campaigns/{id}/history` | `campaigns.view` | Status log |
| GET | `/campaigns/{id}/templates` | `campaigns.view` | Linked templates |
| POST | `/campaigns/{id}/templates` | creator (draft) or `campaigns.manage` | `{template_id, is_default?}`; 409 if the language is already linked or template inactive |
| PATCH | `/campaigns/{id}/templates/{template_id}` | same | `{is_default: true}` |
| DELETE | `/campaigns/{id}/templates/{template_id}` | same | Unlink (draft only) |
| GET | `/campaigns/{id}/preview?template_id=&member_id=` | `campaigns.view` | Resolved subject/content. Uses snapshot if approved, else live template. If `member_id` is omitted, picks a random member from the segment, or sample data when the segment is empty |

Create/update body:

```json
{
  "title": "Dengue Awareness Drive 2026",
  "description": "Pre-monsoon prevention messaging",
  "category": "HEALTH_AWARENESS",
  "objectives": "Reach 80% of target districts before June.",
  "segment": 7,
  "start_at": "2026-12-01T09:00:00+05:30",
  "end_at": "2026-12-15T18:00:00+05:30"
}
```

---

## 11. Frontend Specification

### 11.1 Routes

| Route | Page | Access |
|---|---|---|
| `/login` | Login | Public |
| `/register` | Registration | Public |
| `/pending-approval` | Awaiting-approval notice | Public |
| `/forgot-password` | Request reset | Public |
| `/set-password?uid=&token=` | Set password (reset or invite) | Public |
| `/dashboard` | Dashboard | `dashboard.view` |
| `/audience` | Audience list | `audience.view` |
| `/audience/new`, `/audience/[id]/edit` | Audience form | `audience.write` |
| `/audience/[id]` | Audience detail | `audience.view` |
| `/audience/import` | Import wizard | `audience.import` |
| `/audience/imports`, `/audience/imports/[id]` | Import history, job detail | `audience.view` |
| `/segments` | Segment list | `segments.view` |
| `/segments/new`, `/segments/[id]/edit` | Segment builder | `segments.write` |
| `/segments/[id]` | Segment detail + sample members | `segments.view` |
| `/campaigns` | Campaign list | `campaigns.view` |
| `/campaigns/new`, `/campaigns/[id]/edit` | Campaign form | `campaigns.create` |
| `/campaigns/[id]` | Campaign detail (tabs: Overview, Templates & Preview, History) | `campaigns.view` |
| `/templates` | Template list | `templates.view` |
| `/templates/new`, `/templates/[id]/edit` | Template editor with live preview | `templates.write` |
| `/templates/[id]` | Template detail | `templates.view` |
| `/users`, `/users/new`, `/users/[id]` | User management | `users.manage` |
| `/profile` | My profile / change password | Authenticated |
| `/settings` | Organization and departments | `org.manage` |
| `/audit-logs` | Audit log | `audit.view` |
| `/403`, `*` | Forbidden, Not found | — |

Route guards: unauthenticated → `/login?next=<path>`; authenticated without permission → `/403` (see 4.5 for how the client-side `<AuthGate>` works).

**Next.js route organization** (all under `src/app/`; route groups in parentheses do not appear in the URL):

| Group / file | Contains | Rendering |
|---|---|---|
| `layout.tsx` (root) | `<html lang dir>`, fonts, `StoreProvider`, `IntlProvider`, `MockProvider`, `AuthBootstrap`, toasts | Server layout with client providers |
| `(public)/` | `login`, `register`, `pending-approval`, `forgot-password`, `set-password` | Server-rendered shell; forms are Client Components |
| `(app)/` | Every authenticated route. `layout.tsx` renders `<AuthGate>`, sidebar and top bar | Client Components |
| `(app)/403/page.tsx` | Forbidden page | Client |
| `not-found.tsx`, `error.tsx`, `global-error.tsx` | 404 and error boundaries; each route folder may add `loading.tsx` for skeletons | — |

Implementation notes: pages that call `useSearchParams` (`/login`, `/set-password`) wrap that component in `<Suspense>` so `next build` succeeds; navigation uses `next/link` and `useRouter`; the browser never calls Django on another origin.

### 11.2 Design system

**Principles:** minimal, clean, flat. Soft lavender app background, white surfaces separated by **1 px borders, not shadows**. Small radii. Dense but readable tables. Generous whitespace between sections.

**Brand colors**

| Token | Hex | Use |
|---|---|---|
| `brand-purple` | `#8F72E8` | Brand, charts, active-state tints, focus rings, large elements |
| `brand-sky` | `#70D8FB` | Secondary accent, charts, highlights |
| `brand-navy` | `#2B366D` | Headings, active nav text, dark surfaces |
| `ink` | `#0F1222` (near-black) | Body text |
| `white` | `#FFFFFF` | Surfaces |

**Derived tokens (starting values; adjust in Stitch/Tailwind, but keep contrast rules)**

| Token | Hex | Use |
|---|---|---|
| `purple-600` | `#6D4FD3` | **Primary button fill and links on white** (≈5.5:1 against white) |
| `purple-700` | `#5B3FBD` | Primary button hover |
| `purple-50` / `purple-100` | `#F4F0FD` / `#E9E2FB` | Selected row, active nav background, subtle chips |
| `sky-50` / `sky-100` | `#EAF9FE` / `#D3F2FC` | Info backgrounds |
| `bg-app` | `#F4F3FB` | Page background (matches the reference dashboard) |
| `border` | `#E3E1F1` | Card, input and table borders |
| `text-secondary` | `#5B607A` | Secondary text |
| `success` / `warning` / `danger` | `#1E9E6A` / `#C27A06` / `#D64545` | Status colors |

**Contrast rules (approximate; verify with a contrast checker):**
- White text on `#8F72E8` is only about 3.7:1, so it passes for large text and graphics but **fails** body-size text. Use `purple-600` or darker for filled buttons with normal-size text.
- `#70D8FB` on white is about 1.7:1. **Never use it for text**; use it only for fills/charts, and put `brand-navy` text on top of it (≈ 7:1).

**Shape and elevation**

- Radius: 4 px inputs, buttons, badges and chips; 6 px cards and dialogs; full radius only for avatars and status dots. No pill buttons.
- Shadows: none on cards. Only dialogs/popovers get a single faint shadow.
- Borders: 1 px `border` token; focus ring 2 px `brand-purple` with 2 px offset.
- Spacing scale: 4 px base. Page padding 24 px (16 px on mobile).

**Typography:** Self-hosted Plus Jakarta Sans for all application text. The font stack uses bundled Noto Sans for Devanagari, Bengali and Malayalam and system fallbacks for other scripts. Scale: 12 / 14 (body) / 16 / 20 / 24 / 30. Headings use `brand-navy`.

**Status badge colors (campaign):** Draft = grey; Pending Approval = amber; Approved = green; Scheduled = sky; Active = purple; Completed = navy; Cancelled = red-tinted grey. Always pair color with a text label.

**Logo:** the supplied mark (overlapping purple circle with lotus/mandala line motif and a light-blue speech bubble with three dots). Needed assets: full-colour SVG, single-colour SVG, square icon-only version for sidebar/favicon (16/32/180/512 px), and a horizontal lockup with the "SANDESH" wordmark in `brand-navy`.

**Reference UI:** the supplied dashboard (left sidebar with icons, top bar with search/notification/avatar, four KPI cards, line chart, grouped bar chart, donut chart). Keep that layout language. Deviations: smaller radii, no card shadows, SANDESH-specific KPIs and navigation.

### 11.3 Layout

- **Sidebar** (240 px; collapses to a drawer below 1024 px): logo, nav items (6.5), Settings and user block at the bottom. Active item: `purple-50` background, `brand-navy` text, 2 px left bar in `brand-purple`.
- **Top bar:** page title/breadcrumb, global search *(visual placeholder in Milestone 1; searches audience by name once wired — optional)*, notification bell *(placeholder)*, user menu (profile, logout).
- **Content area:** max width 1440 px, `bg-app`.
- **Tables:** sticky header, row hover `purple-50`, 40 px row height, horizontal scroll on narrow screens; filter panel as a collapsible bar above the table.
- **Forms:** single column on mobile, two columns on desktop; labels above inputs; inline errors under fields; submit button right-aligned; unsaved-changes warning.
- **Feedback:** toasts (top right) for success/failure; confirmation dialogs for destructive and status-changing actions; skeleton loaders; empty states with an icon, one sentence and a primary action.

### 11.4 Screen inventory (use as input for Google Stitch)

For each screen: purpose, main components, key states.

| # | Screen | Components | States to design |
|---|---|---|---|
| 1 | **Login** | Logo, email, password (show/hide), "Forgot password?", submit, link to register | Error (invalid credentials, pending, deactivated, locked), loading |
| 2 | **Register** | Name, email, phone (optional), password + confirm with strength hints, submit | Validation errors, success ("Request received, awaiting approval") |
| 3 | **Awaiting approval** | Illustration/icon, explanation, logout link | — |
| 4 | **Forgot / set password** | Email field or new password fields | Success, invalid/expired link |
| 5 | **App shell + Dashboard** | Sidebar, top bar, 4–5 KPI cards, language donut, state bar, campaign status bar, audience growth line, recent campaigns list, awaiting-approval list, API status indicator | Loading, empty (no data yet), role variants |
| 6 | **Audience list** | Header with counts, search, filter bar, data table, bulk actions, pagination, "Add" and "Import CSV" buttons | Empty, loading, no results, Communication Team (masked, no write buttons) |
| 7 | **Audience form** | Sections: Personal, Contact, Profile, Location, Language & Consent, Status | Create/edit, validation errors, duplicate error |
| 8 | **Audience detail** | Profile summary, consent panel, location, status, edit/deactivate/delete | Admin vs Manager vs Comm Team |
| 9 | **CSV import** | 3-step layout: download template → upload (drag/drop, consent checkbox + source) → progress and result | Uploading, processing with progress bar, completed, completed with errors (counts, error table, download), failed |
| 10 | **Import history / job detail** | Table of jobs; detail with counts and paginated errors | — |
| 11 | **Segment list** | Cards or table with name, filter chips, last count, updated date, actions | Empty, archived filter |
| 12 | **Segment builder** | Left: filter groups (demographics, location, language, occupation, department, engagement-disabled). Right: sticky count panel with breakdowns and reachable counts; name/description, save | No filters ("all eligible"), zero results, loading count |
| 13 | **Campaign list** | Filter bar, table with code, title, category, status badge, segment, dates, creator | Empty, filtered |
| 14 | **Campaign form** | Title, description, category selector, objectives, segment picker (with count), date-time pickers | Create/edit, validation |
| 15 | **Campaign detail** | Header with status badge and role-specific action buttons; tabs: Overview, Templates & Preview, History (timeline) | Each status; reason dialogs for reject/revert/cancel |
| 16 | **Campaign templates & preview tab** | Linked templates list (language, default marker), "Add template" picker, preview panel with recipient selector and warnings | No templates, missing placeholder warning |
| 17 | **Template list** | Filters (category, language, channel, active), table | Empty |
| 18 | **Template editor** | Form (name, category, language, channel hint, subject, content with placeholder insert menu and counter) beside a live preview panel | Unknown-placeholder error, SMS counter |
| 19 | **User management** | Tabs: All / Pending approval; table with role, status; row actions; invite dialog; approve dialog (role select) | Pending badge count |
| 20 | **Profile** | Editable details, read-only role/email, change-password card | — |
| 21 | **Settings** | Organization form; department tree with add/edit | — |
| 22 | **Audit log** | Filter bar, table, expandable change details | — |
| 23 | **403 / 404** | Message, back to dashboard | — |

### 11.5 State and data access

- **Redux Toolkit slices:** `auth` (access token, user, permissions, bootstrapping flag), `ui` (sidebar, toasts).
- **RTK Query** (Axios-based base query) owns server data with tags per entity for cache invalidation (`Audience`, `Segment`, `Campaign`, `Template`, `User`, `Meta`, `Dashboard`).
- **Store setup:** the Redux store is created inside a `StoreProvider` client component mounted in the root layout (one store per browser session, never a module-level singleton shared across server requests).
- **Axios instance:** base URL from `NEXT_PUBLIC_API_BASE_URL` (default `/api/v1`), `withCredentials: true`, request interceptor attaches the token, response interceptor handles single-flight refresh (4.5) and normalizes errors into the envelope shape.
- **Permissions in UI:** `usePermission('audience.write')` and `<Can permission="...">` read the `permissions` array from `/auth/me`.
- Master data (`/meta/*`) is fetched once and cached for the session.

### 11.6 Forms and validation

React Hook Form + Zod schemas in `src/lib/validators/`, mirroring backend rules (lengths, formats, required fields, DOB not in the future). Server-side `details` are mapped back onto fields. Phone input accepts national or international format; the backend normalizes. Debounce search and live-count inputs at 400 ms. Forms disable submit while pending to prevent double submission.

### 11.7 Frontend-first development with a mock API

Because the frontend is built before the backend:

1. Define TypeScript types from Section 10 in `src/types/`.
2. Implement MSW handlers in `src/api/mocks/` returning realistic data (including error cases and role variants) in the envelope format above. Run `npx msw init public/` once to create the browser worker.
3. Toggle with `NEXT_PUBLIC_USE_MOCKS=true`. A `MockProvider` client component starts the worker before the app renders. `NEXT_PUBLIC_*` values are inlined at build time, so restart `npm run dev` after changing them.
4. When the backend endpoint exists, switch the flag off and fix contract differences. After backend completion, generate types from the OpenAPI schema and compare against the hand-written types.

### 11.8 Internationalization readiness

- All user-visible strings come from `src/locales/en/<namespace>.json` via `next-intl` (`useTranslations('audience.form')` then `t('fullName')`; configured in `src/i18n/request.ts` and `NextIntlClientProvider` in the root layout). **No hard-coded copy in components.**
- Language switcher is **not** shown in Milestone 1; the i18n provider and `lang`/`dir` attributes on the root layout's `<html>` are wired, with a single `en` locale and no locale prefix in URLs, so adding Hindi later is a content task, not a refactor.
- Use CSS logical properties (`ms-*`, `me-*`, `ps-*`, `pe-*`, `text-start`) so right-to-left languages (Urdu) work later.
- Do not hard-code widths that break on longer Indic strings; allow text wrapping in buttons, tabs and table headers.
- Dates/numbers formatted through `Intl` and date-fns locale objects, not manual strings.
- Backend: all user-facing messages use `gettext_lazy`; machine-readable `code` values stay in English and are what the frontend keys translations on.
- "Website content" multilingual support (public pages) is a later milestone; nothing in Milestone 1 prevents it. This is where Next.js pays off: public pages can be server-rendered per language with `generateMetadata`, and locale-prefixed routes (e.g., `/hi/...`) can be added for the public site without touching the authenticated app.

### 11.9 Accessibility and responsiveness

- Target WCAG 2.1 AA: semantic landmarks, labelled inputs, visible focus, keyboard-operable dialogs/menus (Radix), `aria-live` for toasts and import progress, color never the sole signal.
- Breakpoints: 360 px mobile (sidebar becomes drawer, tables scroll horizontally), 768 px tablet, 1024 px desktop.

---

## 12. Non-Functional Requirements

### 12.1 Security

| Area | Requirement |
|---|---|
| Passwords | Django password hashing; validators per D2-05; never logged |
| Tokens | Access 15 min in memory; refresh 7 days httpOnly cookie, rotated, blacklisted on logout/deactivation |
| Brute force | Per-account lockout (5 fails / 15 min) and DRF throttles: login 5/min/IP, register 5/hour/IP, forgot-password 5/hour/IP, general 120/min/user. Because requests arrive through the Next.js proxy, configure DRF `NUM_PROXIES` and trust `X-Forwarded-For` so per-IP throttles and audit-log IPs reflect the real client, not the Next.js server |
| Authorization | Backend permission class on **every** view; deny by default; tests prove the whole matrix |
| Input | DRF serializers validate everything; ORM only (no raw SQL with user input); max sizes on all text fields |
| File upload | Extension and size checks; decode as UTF-8; row limit; content never executed; never trusted by MIME |
| CSV safety | Cells beginning with `=`, `+`, `-` or `@` are escaped (prefixed with `'`) in any future CSV **export**, including the error-report CSV |
| Transport/headers | HTTPS and secure cookies outside DEBUG; CORS allowlist; `SECURE_*` headers; `DEBUG=False` in prod; `SECRET_KEY` only from env |
| Secrets | Only in `.env` (git-ignored); `.env.example` has dummies; no secrets in the frontend |
| Enumeration | Registration and forgot-password return uniform responses |
| Privacy | PII never written to logs or audit `changes`; masking for read-only role (A5); invite/reset links expire (default Django token timeout: 3 days for invites, 1 day for resets) |

### 12.2 Data protection and consent (India)

SANDESH stores personal data of recipients. The system must support the principles of India's **Digital Personal Data Protection Act, 2023** and its Rules. Milestone 1 implements: purpose-limited fields, recorded **consent with source and timestamp**, a global **opt-out** flag that excludes recipients from all segments, and deactivation. Documentation must also record (outside code): a retention policy, a data-subject request process (access, correction, erasure — Admin hard delete exists), and a grievance contact. Seek proper legal review before production use; this PRD is not legal advice. Emergency-alert override of consent is explicitly **not** implemented; it is a Milestone 3 decision.

### 12.3 Performance targets (local Docker, 100,000 audience rows)

| Operation | Target |
|---|---|
| Audience list page (filtered) | p95 < 500 ms |
| Segment live count | p95 < 1 s |
| Dashboard summary | p95 < 1 s |
| 10,000-row CSV import | < 60 s end to end; progress updates at least every 2 s |
| Frontend first load | < 3 s on a typical broadband connection (automatic route-level code splitting by Next.js) |

Achieved through the indexes in Section 9, `select_related`, server-side pagination only, and one aggregated query per dashboard metric.

### 12.4 Reliability and operations

- Health endpoint used by Docker healthchecks.
- Import jobs are idempotent per row (unique indexes prevent duplicates on retry).
- Structured application logs to stdout; request id included; no PII.
- Database changes only through migrations; seed data through idempotent management commands (`seed_masters`, `create_initial_admin`).
- Timezone: stored UTC, displayed in `Asia/Kolkata` by default.

### 12.5 Maintainability

Ruff and ESLint/Prettier enforced in CI; type hints on services; TypeScript `strict`; conventional commits; one feature per branch; PR template with a checklist (tests, docs, migrations, permissions).

---

## 13. Project Structure, Environment and Docker

### 13.1 Repository layout

```
sandesh/
├── backend/
├── frontend/
├── docs/
│   ├── PRD.md
│   ├── installation.md
│   ├── project-structure.md
│   ├── development-setup.md
│   ├── architecture.md
│   ├── api/                 # exported OpenAPI + Postman collection
│   └── distribution-delivery.md
├── docker-compose.yml
├── .env.example             # root: compose variables
├── .gitignore
├── .editorconfig
└── README.md
```

### 13.2 Backend structure

```
backend/
├── config/
│   ├── settings/ (base.py, dev.py, prod.py)
│   ├── urls.py, asgi.py, wsgi.py, celery.py
├── apps/
│   ├── core/          # pagination, permissions, exceptions, audit, health, utils
│   ├── accounts/      # user model, auth views, user management, lockout, invites
│   ├── organizations/ # organization, departments
│   ├── masters/       # languages, states, districts, occupations, seed command
│   ├── audience/      # members, import jobs, csv service, tasks
│   ├── segments/      # segments, rule engine
│   ├── message_templates/  # templates, placeholder renderer
│   ├── campaigns/     # campaigns, status machine, template links
│   └── dashboard/     # aggregation endpoint
├── requirements/ (base.txt, dev.txt)
├── Dockerfile
├── manage.py
├── pytest.ini
└── .env.example
```

Within each app: `models.py`, `serializers.py`, `views.py`, `services.py`, `permissions.py` (if needed), `filters.py`, `urls.py`, `admin.py`, `tests/`.

### 13.3 Frontend structure

```
frontend/
├── public/                    # static files, logo SVGs, mockServiceWorker.js (MSW)
├── src/
│   ├── app/                   # Next.js App Router: routes and layouts only
│   │   ├── layout.tsx         # root layout: fonts, providers, <html lang dir>
│   │   ├── not-found.tsx, error.tsx, global-error.tsx
│   │   ├── (public)/          # login, register, pending-approval,
│   │   │                      # forgot-password, set-password
│   │   └── (app)/             # authenticated area (layout.tsx = AuthGate + shell)
│   │       ├── dashboard/  audience/  segments/  campaigns/  templates/
│   │       ├── users/  profile/  settings/  audit-logs/  403/
│   │       └── each folder: page.tsx, [id]/, new/, loading.tsx where needed
│   ├── providers/             # StoreProvider, IntlProvider, MockProvider, AuthBootstrap
│   ├── api/                   # axios client, RTK Query endpoints, mocks (MSW)
│   ├── components/            # ui (button, input, dialog…), layout, data-table, feedback
│   ├── features/              # auth, users, audience, segments, campaigns, templates,
│   │                          # dashboard, settings, audit (feature components and hooks)
│   ├── hooks/
│   ├── i18n/                  # next-intl request config
│   ├── lib/                   # utils, validators (zod), constants, permissions
│   ├── locales/en/
│   ├── styles/                # globals.css: Tailwind layers and design tokens
│   ├── types/
├── next.config.ts             # rewrites (/api/v1/* → backend), security headers
├── tsconfig.json, postcss.config.mjs, eslint.config.mjs
├── .env.example
└── package.json
```

### 13.4 Docker Compose (Milestone 1)

| Service | Image / build | Ports | Notes |
|---|---|---|---|
| `db` | `postgres:16-alpine` | 5432 | Volume `pgdata`; healthcheck `pg_isready` |
| `redis` | `redis:7-alpine` | 6379 | Healthcheck `redis-cli ping` |
| `mailpit` | `axllent/mailpit` | 8025 (UI), 1025 (SMTP) | Catches all outgoing mail |
| `backend` | build `./backend` (Python 3.13-slim, non-root) | 8000 | `runserver` in dev; bind-mounts `./backend`; waits for `db` healthy; runs migrations via entrypoint script |
| `worker` | same image as `backend` | — | `celery -A config worker -l info` |

The frontend is run with Node (`npm run dev`, port 3000), and `next.config.ts` rewrites `/api/v1/*` to `http://localhost:8000`. Nginx is introduced only for deployment (Milestone 4).

Essential commands (documented in the README):

```
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_masters
docker compose exec backend python manage.py create_initial_admin
docker compose logs -f backend worker
docker compose down            # stop; add -v to also delete data
```

### 13.5 Environment variables

`backend/.env` (all read with python-decouple; defaults shown are for local development only):

| Variable | Example / default | Purpose |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev` | |
| `DJANGO_SECRET_KEY` | `change-me` | Never reuse in prod |
| `DJANGO_DEBUG` | `True` | |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | |
| `DJANGO_TIME_ZONE` | `Asia/Kolkata` | |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `sandesh` / `sandesh` / `change-me` | |
| `POSTGRES_HOST` / `POSTGRES_PORT` | `db` / `5432` | Compose service name |
| `REDIS_URL` | `redis://redis:6379/0` | |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | `redis://redis:6379/1` / `redis://redis:6379/2` | |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000` | Needed only for direct calls (Swagger, Postman); the Next.js rewrite makes browser calls same-origin |
| `CSRF_TRUSTED_ORIGINS` | `http://localhost:3000` | |
| `JWT_ACCESS_MINUTES` / `JWT_REFRESH_DAYS` | `15` / `7` | |
| `REFRESH_COOKIE_NAME` | `sandesh_refresh` | |
| `REFRESH_COOKIE_SECURE` | `False` (dev) | `True` in prod |
| `REFRESH_COOKIE_SAMESITE` | `Lax` | |
| `LOGIN_MAX_ATTEMPTS` / `LOGIN_LOCK_MINUTES` | `5` / `15` | |
| `EMAIL_HOST` / `EMAIL_PORT` | `mailpit` / `1025` | Dev; swap to a free provider in prod |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` / `EMAIL_USE_TLS` | blank / blank / `False` | |
| `DEFAULT_FROM_EMAIL` | `SANDESH <no-reply@sandesh.local>` | |
| `FRONTEND_BASE_URL` | `http://localhost:3000` | Used to build invite/reset links |
| `IMPORT_EXECUTION_MODE` | `celery` | `celery` or `sync` |
| `IMPORT_MAX_ROWS` / `IMPORT_MAX_FILE_MB` | `10000` / `5` | |
| `DEFAULT_PHONE_REGION` | `IN` | |
| `MASK_PII_FOR_COMM_TEAM` | `True` | A5 |

`frontend/.env.local`: `NEXT_PUBLIC_API_BASE_URL=/api/v1`, `NEXT_PUBLIC_APP_NAME=SANDESH`, `NEXT_PUBLIC_USE_MOCKS=false`, `BACKEND_INTERNAL_URL=http://localhost:8000` (server-only, used by the rewrite; never prefix secrets with `NEXT_PUBLIC_`).
Root `.env`: Postgres credentials shared with Compose.

---

## 14. Implementation Plan

**Recommended order of work** (matches your plan, with one adjustment): do **all of Day 1** first (both skeletons plus Docker, since you are learning Docker and it is cheap to find problems early), then build **frontend Days 2–5 against MSW mocks**, then **backend Days 2–5**, then **integrate and test (Day 5)** by switching mocks off.

### 14.1 Day 1 — Initialization

1. Install Docker Desktop with WSL2; verify `docker run hello-world`.
2. Create the repository and folder layout; add `.gitignore`, `.editorconfig`, README skeleton; first commit.
3. Backend: Dockerfile, requirements, Django project, split settings, `core` app, `/health`, drf-spectacular, Celery app + test task, custom exception handler.
4. Compose file with `db`, `redis`, `mailpit`, `backend`, `worker`; entrypoint runs migrations.
5. Frontend: `create-next-app` (App Router, TypeScript, Tailwind); tokens from 11.2; `next/font`; logo assets; route groups and root layout; Redux `StoreProvider`; Axios client; `/api/v1` rewrite in `next.config.ts`.
6. App shell (sidebar, top bar, responsive), `not-found` page, basic dashboard with placeholder cards and API status indicator.
7. Docs: installation, project structure, development setup.

**Done when:** D1 acceptance (8.1) passes and everything is committed.

### 14.2 Day 2 — Auth and RBAC

*Frontend (against mocks):* login, register, pending, forgot/set-password, auth slice, token refresh logic, protected routes, `<Can>`, role-specific navigation, user management screens, profile page, 403 page.
*Backend:* user model + manager, auth endpoints, cookie handling, lockout, throttles, invite/reset tokens and emails, permission classes and role map, user management endpoints and guards, audit log writer, `create_initial_admin`, tests.

**Done when:** D2 acceptance (8.2) passes with real backend and the permission-matrix test is green.

### 14.3 Day 3 — Audience

*Frontend:* masters hooks, audience list (filters, pagination, bulk), audience form with dependent dropdowns and consent section, detail page, import wizard with polling, import history/detail.
*Backend:* masters models + `seed_masters` (needs the district dataset, see Risks), audience model/serializers/filters, phone normalization, duplicate handling, stats endpoint, CSV service (validate → chunked insert → row errors), Celery task and `sync` mode, error CSV, masking, tests.

**Done when:** D3 acceptance (8.3) passes, including the 10,000-row import and re-upload check.

### 14.4 Day 4 — Segments and campaigns

*Frontend:* segment builder with live count, segment list/detail, campaign form, list, detail with status actions and history timeline.
*Backend:* rule serializer and query builder, preview/recount/members endpoints, campaign model, status machine service with logs, code generation, permission rules for own drafts, tests (filter correctness with fixtures, transitions).

**Done when:** segments return correct counts for every filter and their combinations, and campaigns pass the status machine tests.

### 14.5 Day 5 — Templates, integration, testing

*Frontend:* template list/editor with live preview and placeholder menu, campaign Templates & Preview tab, dashboard wired to real data.
*Backend:* template model, placeholder parser/renderer, preview endpoints, campaign-template linking, snapshot at approval, dashboard summary, tests.
*Integration:* disable mocks; walk the full flow with all three roles; fix defects; run the regression checklist (15.4); export Postman collection and OpenAPI schema; finalize docs; rehearse the demo.

**Done when:** all Milestone 1 success criteria (2.8) are met and the demo script runs without intervention.

### 14.6 Definition of done (every feature)

Requirement implemented; permissions enforced and tested; validation errors shown correctly; empty/loading/error states present; responsive at 360 px; no hard-coded strings; migrations included; docs updated; lint and tests pass.

---

## 15. Testing Strategy

### 15.1 Backend (pytest + Django TestCase)

| Area | Must-have tests |
|---|---|
| Auth | Register creates `PENDING`; pending/invited/deactivated cannot log in; lockout after 5 failures; refresh rotation; blacklisted refresh rejected; logout; password validators; reset/invite token one-time use and expiry |
| RBAC | **Parametrized matrix test**: every endpoint × every role + anonymous returns the expected 200/201/403/401 |
| Guards | No self-deactivate/demote; last admin protected; deactivation blocks next request |
| Audience | Create/edit validation; DOB rules; district-in-state; phone normalization; duplicate by email, by phone, by case-variant email; partial unique index enforcement; masking for Communication Team |
| Import | File-level rejections; required headers; row errors per type; duplicates inside file and against DB; partial success counts add up; re-upload yields 0 created; chunking; sync and celery modes; file content cleared after finish |
| Segments | Each filter alone and in combination; OR-within / AND-across; age to DOB boundary cases (birthday today); sub-department inclusion; eligibility rule (inactive, opted-out, no-consent excluded); empty rules = all eligible; unknown keys rejected; delete blocked when in use |
| Campaigns | Every valid and invalid transition; submit guards; own-draft vs manager permissions; code generation; logs written |
| Templates | Placeholder parsing (spacing variants, unknown names); rendering with and without values; EMAIL requires subject; unique `(name, language)`; delete blocked when in use; snapshot at approval; revert clears snapshot; one template per language; default promotion |
| Dashboard | Counts match fixtures |

Coverage target: ≥ 80% on `services.py` modules. Factories (factory_boy) for fixtures.

### 15.2 Frontend (optional in Milestone 1)

Vitest + React Testing Library for: login form, permission-gated rendering, audience form validation, segment builder count call, template editor preview. Playwright (stretch): the Section 7.4 flow end to end.

### 15.3 API testing (Postman)

A collection with an environment, folders per module, pre-request scripts handling login and the refresh cookie, and assertions on status code and envelope. Exported to `docs/api/`.

### 15.4 Milestone 1 regression checklist (Day 5)

1. Admin logs in; creates (invites) a Campaign Manager and a Communication Team user; both set passwords via Mailpit links.
2. A visitor registers; sees the pending screen; cannot log in; Admin approves with a role; user can now log in.
3. Each role sees only its navigation; forbidden URLs show 403; forbidden API calls return 403.
4. Admin imports a seeded-error CSV; counts correct; error CSV downloads; re-import reports all duplicates.
5. Manager adds, edits, deactivates and reactivates audience records; Admin deletes one; Communication Team sees masked data and no write buttons.
6. Manager builds, saves, edits, archives a segment; counts equal an independent audience-list query.
7. Communication Team drafts a campaign and templates in two languages, previews, submits; Manager approves; snapshots are stored; editing a template afterwards does not change the approved campaign preview.
8. Manager rejects another campaign with a reason; it returns to draft; cancellation works with a reason.
9. Logout; session cannot be reused; deactivated user is blocked immediately.

### 15.5 CI (GitHub Actions)

On push/PR: backend (Ruff, pytest with a Postgres service container), frontend (ESLint, `tsc --noEmit`, Vitest if present, `next build`).

---

## 16. Documentation Deliverables

| Document | Contents |
|---|---|
| `README.md` | Overview, quick start, links |
| `docs/installation.md` | Prerequisites (Docker Desktop/WSL2, Node, Git), clone, env files, Compose up, migrate, seed, create admin, run frontend, URLs and ports, common Windows/Docker problems |
| `docs/project-structure.md` | Annotated trees (13.1–13.3) and conventions |
| `docs/development-setup.md` | Workflow, branching, running tests and linters, mock mode, adding migrations, debugging in containers |
| `docs/architecture.md` | Diagrams (Section 4), auth flow, import flow, status machine |
| `docs/api/` | OpenAPI export and Postman collection |
| `docs/distribution-delivery.md` | Isolated audience and approval demo, dispatch, feedback, and analytics verification |
| `docs/known-limitations.md` | Includes the zero-cost limitations (Section 3) |

---

## 17. Future Milestones (High-Level)

*Not built in Milestone 1; included so Milestone 1 choices do not block them. The goals and objectives of each milestone are in Section 2.6.*

### 17.1 Milestone 2 — AI content and multilingual engine

- **FastAPI AI service** (separate container `sandesh-ai-service`, internal network, service-token auth) called by Django/Celery. Endpoints: `POST /v1/generate` (campaign content from objectives, category, audience profile), `POST /v1/translate` (source language → target Indian languages), `POST /v1/personalize`, `POST /v1/sentiment` (tone analysis and suggestions), `POST /v1/quality-check` (compliance and quality validation), `GET /health`.
  - *Phase 1 Implemented*: FastAPI service skeleton, OpenAPI specs, `GET /health`, `POST /v1/generate`, internal service token authentication (`X-Service-Token`), atomic Redis Lua sliding window rate limiter (global limit: 2 Gemini API attempts per rolling 60 seconds, HTTP 429 with `Retry-After`, no auto retries), `MockProvider` and `GeminiProvider` (`google-genai`, configurable `GEMINI_MODEL`).
- Provider adapters: LLM (free tier or local), translation (IndicTrans2 / Bhashini), sentiment (open-source models).
- Django Day 2 Phase 1: `GenerationRequest`/`GeneratedContent` records capture author, prompt provenance and draft version lineage. Campaign-scoped APIs support listing, retrieval, manual revision and explicit regeneration with draft-only writes and optional idempotency keys. FastAPI generates English draft copy using versioned prompt styles and channel guidance.
- Django and FastAPI Day 4 Phase 1: authorized campaign editors can personalize a saved English draft for multiple active segments. Local rules use allowlisted groups derived from saved filters and eligible aggregates. Each `PERSONALIZED` version records the exact source revision, audience profile, and method. Historical versions are readable through the campaign API. [Audience personalization API](api/campaigns.md#draft-personalizations)
- Day 4 Phase 2: AI Studio Personalization supports audience variants, copy analysis in five languages, local style edits, before/after comparisons, and manual revisions. The system caches diagnostic reports for exact saved revisions and stores optimized copy independently of campaign approval. The optional Gemini-assisted action uses a single shared quota slot to select from eligible local style edits. [Sentiment and tone workflow](ai-service.md#sentiment-and-tone-optimization)
- The authenticated `/ai-studio` workspace connects campaign selection to saved draft generation, previews, manual revisions, translations, personalization, sentiment and quality review. URLs retain the selected campaign, tab and saved copy. Campaign approval continues through the campaign detail workflow.
- FastAPI screens copy locally and Django retains version-specific quality findings and human feedback. Campaign approval is the send authorization. It validates and freezes the selected channel and language versions and captures the audience count. Delivery resolves current membership and consent when dispatching. [Quality and review API](api/campaigns.md#quality-screening-and-content-review)
- Day 5 Phase 2: Quality & Review displays findings, reviewer comments and scoped audit history for every saved copy type. Managers can publish accepted translations and approved copy as matching campaign templates. The mock-provider demonstration exercises the complete workflow with five campaign languages and a separate campaign approval. [Demo and test report](ai-studio.md)
- **Hooks already present in Milestone 1:** template language and placeholders, audience language, campaign category and objectives, `engagement_score`.

### 17.2 Milestone 3 — Distribution and analytics

- Dispatch supports Mailpit Email, allowlisted Brevo Email, and mock SMS, WhatsApp and Push. Gmail and TextBee are command-line smoke providers. Web broadcast remains a planned delivery channel. Consent and approved preferred-language copy are checked per recipient and channel. Managers can opt into using approved English copy for eligible recipients who lack compatible copy. The run uses the policy saved on its schedule.
- A single campaign approval freezes copy for distribution. The approval dialog shows delivery warnings and campaign rendering omits `{{department}}`. Run occurrences have their own scheduled, active and completed states. The campaign stays `APPROVED` while runs execute.
- Email and SMS can carry a seven-day response link when engagement is enabled and a public frontend URL is configured. The public response page records visits, feedback, confirmed participation and confirmed unsubscribe. Provider evidence can supply Brevo open metrics. Feedback sentiment and recipient scores derive from stored events. Mailpit uses `campaigns@sandesh.com` by default. Brevo uses its configured, verified sender.
- Campaign and run analytics distinguish confirmed receipt, provider acceptance, simulations and measured engagement. The dashboard uses persisted API metrics. The isolated demo verifies Mailpit and simulated channels. The 1,000-recipient live delivery target remains separate milestone work. [Milestone 3 guide](distribution-delivery.md)

### 17.3 Milestone 4 — Integration, testing, finalization

End-to-end flow tests, load tests (thousands of recipients), security testing, UX refinement, deployment (free hosting + Nginx), final documentation and presentation.

---

## 18. Risks, Assumptions and Open Items

### 18.1 Risks

| Risk | Impact | Mitigation |
|---|---|---|
| First-time Docker on Windows (WSL2, bind-mount speed, port conflicts) | Day 1 slips | Do Day 1 first; keep the repo in the WSL2 filesystem; frontend runs natively; troubleshooting section in `installation.md` |
| **Districts dataset** (~780 districts, changes over time) is not bundled with Django | Blocks `seed_masters` | Source from the Local Government Directory (LGD) open data and check its terms; commit a reviewed JSON file; admin can add via Django Admin |
| Python 3.14 / Node 26 are very new | Dependency incompatibilities | Backend pinned to Python 3.13 container; commit lockfiles; use Node LTS if a frontend package breaks |
| Free-tier services change or disappear | Deployment/Milestone 3 plans break | Adapter pattern; local-first; re-verify prices at deployment time |
| Real SMS/WhatsApp cannot be free at scale | Milestone 3 demo is limited | Mock providers + sandbox tiers; documented limitation |
| Stitch-generated screens drift from this spec | Rework | Treat Section 11.4 as the contract; compare screens to field lists and states before coding |
| CSV with inconsistent lookup values (occupations, districts) | Many row errors | Template with accepted values; error report lists valid options |
| Sensitive personal data in a learning project | Privacy | Use synthetic data only in dev/demo; never commit real data |

### 18.2 Assumptions

- Single-organization deployment; the Organization record is seeded and edited, never created through the UI.
- Communication Team can see all campaigns, segments and templates (read) but edit only own campaign drafts.
- Sample recipients for previews come from existing audience data; no real messages are ever sent in Milestone 1.
- District data is optional on a record; state is required.
- Time zone is IST unless organization settings say otherwise.

### 18.3 Open items to confirm before building

1. Confirm or override the author decisions A1–A15 in Section 1.3 (A12–A15 are the Next.js-related ones).
2. Confirm the stack additions in A9 (notably `next-intl`, Radix UI, MSW, `phonenumbers`).
3. Provide or approve the source of the states/districts seed data.
4. Provide the final logo as SVG (and PNG fallback) when ready.
5. Decide where the repository will be hosted (public vs private GitHub — affects free CI minutes).

---

## 19. Appendices

### Appendix A — Seed data

**Languages (13):**

| Code | Name | Native name | Script | RTL |
|---|---|---|---|:---:|
| `en` | English | English | Latin | |
| `hi` | Hindi | हिन्दी | Devanagari | |
| `bn` | Bengali | বাংলা | Bengali | |
| `mr` | Marathi | मराठी | Devanagari | |
| `te` | Telugu | తెలుగు | Telugu | |
| `ta` | Tamil | தமிழ் | Tamil | |
| `gu` | Gujarati | ગુજરાતી | Gujarati | |
| `ur` | Urdu | اردو | Perso-Arabic | ✔ |
| `kn` | Kannada | ಕನ್ನಡ | Kannada | |
| `or` | Odia | ଓଡ଼ିଆ | Odia | |
| `ml` | Malayalam | മലയാളം | Malayalam | |
| `pa` | Punjabi | ਪੰਜਾਬੀ | Gurmukhi | |
| `as` | Assamese | অসমীয়া | Bengali-Assamese | |

**States and Union Territories (36):** 28 states — Andhra Pradesh, Arunachal Pradesh, Assam, Bihar, Chhattisgarh, Goa, Gujarat, Haryana, Himachal Pradesh, Jharkhand, Karnataka, Kerala, Madhya Pradesh, Maharashtra, Manipur, Meghalaya, Mizoram, Nagaland, Odisha, Punjab, Rajasthan, Sikkim, Tamil Nadu, Telangana, Tripura, Uttar Pradesh, Uttarakhand, West Bengal — and 8 UTs — Andaman and Nicobar Islands, Chandigarh, Dadra and Nagar Haveli and Daman and Diu, Delhi, Jammu and Kashmir, Ladakh, Lakshadweep, Puducherry. Codes follow ISO 3166-2:IN. Districts: from the LGD-derived dataset (see Risks).

**Occupations (11):** Student; Teacher / Educator; Healthcare Worker; Government Employee; Farmer; Private Sector Employee; Self-Employed / Business; Homemaker; Retired; Unemployed; Other.

**Initial data created by seed commands:** one Organization ("My Organization", editable), the first Administrator (from `create_initial_admin` prompts or env), and optionally a few demo departments in dev only.

### Appendix B — CSV import columns

| Column | Required | Format / accepted values |
|---|---|---|
| `full_name` | Yes | 2–150 characters |
| `email` | One of email/phone | Valid email |
| `phone` | One of email/phone | 10-digit Indian mobile or international format; normalized to E.164 |
| `date_of_birth` | No | `YYYY-MM-DD` |
| `gender` | No | `Male`, `Female`, `Other`, `Prefer not to say` |
| `occupation` | No | One of Appendix A occupations |
| `preferred_language` | Yes | Language code or English name |
| `state` | Yes | State name or code |
| `district` | No | District name within the given state |
| `city` | No | Free text, ≤ 100 |
| `department_code` | No | Existing department code |
| `designation` | No | ≤ 100 |
| `organization_name` | No | ≤ 200 |
| `consent_given` | No | `yes`/`no`/`true`/`false`; if blank, the form-level confirmation applies |
| `consent_email`, `consent_sms`, `consent_whatsapp`, `consent_push` | No | `yes`/`no`; if blank, default to the `consent_given` value |

Sample rows (UTF-8):

```
full_name,email,phone,date_of_birth,gender,occupation,preferred_language,state,district,city
Asha Verma,asha@example.org,9876543210,1992-04-18,Female,Teacher / Educator,Hindi,Maharashtra,Pune,Pune
Ravi Kumar,,+919811122233,1985-11-02,Male,Farmer,hi,Bihar,Patna,Patna
```

Row error codes: `required`, `invalid_format`, `invalid_value`, `unknown_lookup`, `district_state_mismatch`, `duplicate_in_file`, `duplicate_existing`, `consent_required`. (Duplicates are counted separately from errors in job totals but are also listed in the error report for visibility.)

### Appendix C — Google Stitch prompt seed

> Design a minimal, clean web dashboard for **SANDESH**, a multilingual public-awareness and mass-communication platform for government and NGO teams. Light lavender page background (#F4F3FB), white surfaces separated by 1 px borders (#E3E1F1), **no card shadows**, small corner radius (4–6 px), generous whitespace. Brand colors: purple #8F72E8 (accents, charts), sky blue #70D8FB (secondary accent, charts), navy #2B366D (headings), near-black body text, filled primary buttons in darker purple #6D4FD3 with white text. Inter typeface. Left sidebar with the SANDESH logo (purple circle with lotus pattern overlapping a light-blue speech bubble) and items: Dashboard, Audience, Segments, Campaigns, Templates, Users, Settings; "Analytics" and "Integrations" disabled with a "Coming soon" tag. Top bar: page title, search, notification bell, avatar menu. Use the layout language of a modern analytics dashboard (KPI cards row, line chart, bar chart, donut chart) but flat and restrained. Generate the screens listed in Section 11.4, including empty, loading, error and role-restricted states.

### Appendix D — Glossary

| Term | Meaning |
|---|---|
| Audience member | A recipient record (citizen, employee, student, etc.) |
| Segment | A saved set of filter rules that selects audience members dynamically |
| Eligible member | Active, consented and not opted-out |
| Campaign | A planned communication effort with category, objectives, segment, dates and linked templates |
| Template | Reusable message text with placeholders, in one language |
| Placeholder | `{{name}}` token replaced per recipient at render time |
| Snapshot | Frozen copy of template text stored on a campaign when it is approved |
| RBAC | Role-based access control |
| E.164 | International phone number format, e.g., `+919876543210` |
| DPDP | India's Digital Personal Data Protection Act, 2023 |
| MSW | Mock Service Worker, used to mock the API during frontend-first development |
| App Router | The Next.js routing system where folders under `src/app/` define URLs |
| Route group | A Next.js folder named in parentheses, e.g. `(app)`, that groups routes and layouts without changing the URL |
| Client Component | A React component that runs in the browser (marked `"use client"`); all authenticated SANDESH screens are Client Components |
| Rewrite | A Next.js rule that forwards `/api/v1/*` to the Django backend so the browser sees one origin |
