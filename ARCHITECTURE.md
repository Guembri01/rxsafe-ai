# Architecture — RxSafe AI

## Overview

RxSafe AI is a clinical decision support platform: real-time drug-drug interaction (DDI) detection, polypharmacy risk scoring, AI-powered mechanism explanations, voice-consultation safety audit, and pharmacist override workflows with a full audit trail.

The system is a **two-tier async monolith** today (FastAPI + React SPA) with a forward-compatible schema and pluggable AI provider abstraction — designed to evolve into a microservices + queue-backed architecture without breaking the API contract.

---

## Stack diagram

```
┌─────────────────────────────┐
│  React 18 SPA  (port 5028)  │
│  TypeScript · Tailwind      │
│  Zustand · Recharts         │
└──────────────┬──────────────┘
               │ Vite proxy → /api/v1/*
               ▼
┌─────────────────────────────────────────────────────────────┐
│  FastAPI 0.115  (port 8028)   — async, single process       │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ Middleware stack                                     │   │
│  │  • CORS                                              │   │
│  │  • Security headers (HSTS, X-Frame, Permissions-P.)  │   │
│  │  • Request ID + structured access log                │   │
│  │  • slowapi rate limiter (60 req/min/IP)              │   │
│  │  • Global exception → JSON {detail, request_id}      │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│   Routers (prefix /api/v1)                                  │
│   ├─ /auth                JWT login, register, /me          │
│   ├─ /patients            CRUD + medications + voice         │
│   ├─ /interactions        DDI knowledge base + AI insights   │
│   ├─ /ddi-check           Engine: medication-pair → alerts   │
│   ├─ /alerts              Acknowledge / override / resolve   │
│   ├─ /polypharmacy        DBI + ARS risk band                │
│   ├─ /analytics           Dashboard KPIs                     │
│   └─ /seed-demo           Demo data loader (dev)             │
└──────┬───────────────────────────────────────┬──────────────┘
       │                                       │
       ▼                                       ▼
┌────────────────────────┐         ┌────────────────────────────┐
│ SQLAlchemy 2.0 async   │         │ AI orchestration layer     │
│  aiosqlite (dev)       │         │  • ai_service              │
│  asyncpg  (prod)       │         │  • whisper_service          │
│  10 tables             │         │  • medication_safety        │
│  Audit + Override logs │         │  • consultation_brief_pdf   │
└────────────────────────┘         └──────────┬─────────────────┘
                                              │
                                              ▼
                                  ┌─────────────────────────────┐
                                  │  External AI (optional)     │
                                  │  • OpenAI GPT-4o-mini       │
                                  │  • DeepInfra Whisper-v3     │
                                  │  Fall back to deterministic │
                                  │  stubs when keys are absent.│
                                  └─────────────────────────────┘
```

---

## Request lifecycle

```
Client → CORS → security headers → request-id → rate limiter → route handler
                                       │
                                       ▼
                         (writes go through OverrideAudit / AuditLog)
                                       │
                                       ▼
                 response → access log line (method/path/status/duration_ms)
```

Every response includes `X-Request-ID` for trace correlation.

---

## Data model (10 tables)

```
users ─┬─ patients ─┬─ patient_medications
       │            ├─ clinical_alerts ── drug_interactions
       │            │      └─ override_audit
       │            ├─ polypharmacy_scores (1:1)
       │            └─ voice_consultations
       └─ audit_log (global)
```

Schema lives in `backend/migrations/V001__init_schema.sql` (Flyway-style versioned SQL) and is mirrored by `app/models.py`. In dev, tables are auto-created on app startup via `init_db()`. Indexes cover the high-frequency paths: patient lookup by MRN, alert filter by status/severity/created_at, medication filter by patient + active state, audit_log by actor/action.

Full column dictionary: [`docs/data-model.md`](./docs/data-model.md) *(to be generated)*.

---

## AI orchestration

```
                    ┌───────────────────────────────────────┐
ai_service       ─▶│  explain_interaction()                │
                    │  suggest_alternatives()               │
                    │  management_plan()                    │
                    │  polypharmacy_amplifiers()            │
                    └────────────────┬──────────────────────┘
whisper_service  ─▶  transcribe_audio()  ─┐
medication_safety_analyzer.py            ─┤
consultation_brief_pdf_service.py        ─┤
                                          ▼
                       ┌───────────────────────────────┐
                       │  Provider router               │
                       │   - OPENAI_API_KEY set? → live │
                       │   - else → deterministic stub  │
                       └───────────────────────────────┘
```

This is what makes RxSafe AI demoable without any keys: every code path has a safe fallback.

---

## Module reference

### `backend/app/`

| File | Purpose |
|---|---|
| `main.py` | App, middleware, exception handlers, router registration, lifespan DB init |
| `config.py` | pydantic-settings; validates SECRET_KEY ≥ 32 chars and forbids weak defaults |
| `database.py` | Async engine + session factory + `init_db()` |
| `models.py` | 10 SQLAlchemy ORM models |
| `schemas.py` | Pydantic v2 request/response models |
| `auth.py` | bcrypt password hashing, JWT (HS256) creation/decoding |
| `routers/auth.py` | `/auth/register`, `/auth/login`, `/auth/me` |
| `routers/patients.py` | Patient CRUD, medication mgmt, voice consultation flow |
| `routers/_phase_bc_endpoints.py` | Voice transcript viewer (registered onto patients router) |
| `routers/interactions.py` | DDI knowledge base + AI insight/alternatives/management endpoints |
| `routers/ddi_check.py` | DDI engine entry-point — produces alerts |
| `routers/alerts.py` | Alert list / ack / override / resolve |
| `routers/polypharmacy.py` | Risk-band scoring (DBI + ARS) |
| `routers/analytics.py` | KPI aggregator for dashboard |
| `routers/seed_demo.py` | Loads 11 patients, 35 interactions, 18 alerts |
| `services/ai_service.py` | LLM-backed clinical reasoning helpers |
| `services/whisper_service.py` | DeepInfra/OpenAI Whisper wrapper |
| `services/medication_safety_analyzer.py` | Voice transcript ↔ active-med cross-checker |
| `services/consultation_brief_pdf_service.py` | ReportLab PDF generator |

### `frontend/src/`

| Path | Purpose |
|---|---|
| `App.tsx` | Router + protected-route HOC |
| `main.tsx` | React entry + providers |
| `api/client.ts` | Centralized Axios + auth interceptor + 401 redirect |
| `api/types.ts` | Shared TypeScript interfaces mirroring backend schemas |
| `store/authStore.ts` | Zustand auth state with `localStorage` persistence |
| `pages/` | One file per route — Login, Dashboard, Patients, PatientDetail, Alerts, Interactions, Analytics |
| `components/Layout.tsx` | App shell, sidebar, user badge |
| `components/{Severity,Status,Risk}Badge.tsx` | Reusable pill components |
| `components/Toast.tsx` | Toast provider (used alongside react-hot-toast) |
| `components/SkeletonCard.tsx` | Loading skeleton |

---

## Security architecture

| Control | Implementation |
|---|---|
| Password storage | bcrypt via `passlib` |
| Session | JWT HS256, 30-minute access token (refresh tokens on roadmap) |
| Transport | CORS allow-list, HSTS header (TLS termination handled upstream in prod) |
| Headers | X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy |
| Rate limiting | slowapi — 60 req/min/IP global, per-endpoint limits on roadmap |
| Request tracing | UUIDv4 `X-Request-ID` echoed on every response and log line |
| Secrets | `pydantic-settings` from `.env`; weak/short SECRET_KEY refused at startup |
| Audit | `OverrideAudit` (every override) + `AuditLog` (every mutation) |

Known gaps tracked for v1.1: refresh tokens, RBAC enforcement per endpoint, PHI redaction before LLM calls, HTTPS-redirect middleware, structured JSON logging.

---

## Deployment topology (current dev / target prod)

```
DEV (today)                            PROD (target)
───────────                            ───────────
[Vite dev (5028)]                      [Caddy / nginx + TLS]
     │ proxy /api → :8028                   │
     ▼                                      ▼
[uvicorn --reload]                     [gunicorn -k uvicorn.workers]
     │                                      │
     ▼                                      ▼
[SQLite file]                          [PostgreSQL 15 + pgcrypto + RLS]
                                            +
                                       [Redis] → [Celery worker pool]
                                            │
                                            ▼
                                       [OpenAI / DeepInfra]
                                       [S3 + KMS for audio + PDFs]
                                       [Sentry · OpenTelemetry → Grafana]
```

Migration milestones to reach prod posture are tracked in `CHANGELOG.md` and the roadmap.
