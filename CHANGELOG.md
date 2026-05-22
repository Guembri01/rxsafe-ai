# Changelog

All notable changes to RxSafe AI are documented here. Format adapted from
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **AI activity strip** (`AIPulseStrip`) on Dashboard and Analytics — surfaces live
  Whisper / GPT-4o counters and median AI confidence.
- **`AIBadge` component** (gradient sparkle chip) wired into Dashboard, Interactions DB
  and the Patient-Detail voice card.
- **Voice consultation seeding** in `/api/v1/seed-demo`: 7 realistic Whisper-style
  transcripts auto-created across 6 patients (medication reconciliation, OTC review,
  refill counseling, discharge counseling).
- **Voice consultation selector**: paste-UUID input on the Patient-Detail audit card
  replaced with a dropdown of transcribed consultations.
- Tailwind design tokens: `surface.0-4`, `ai.50-900`, `severity.*`, `risk.*`,
  `bg-gradient-ai`, `boxShadow.glow-ai`, `animate-pulse-glow`.
- Top-level `LICENSE` file (MIT).

### Changed
- Documentation realigned to reality:
  - All routes now correctly documented as `/api/v1/*` (was `/api/*`).
  - Removed false claims of Alembic, Celery and Redis from `backend/README.md`
    (these are roadmap items, not current dependencies).
  - Fixed broken `Base.metadata.create_all(engine)` instruction in `QUICKSTART.md`
    (the async engine creates tables automatically via the FastAPI lifespan).
- Analytics charts repainted to match the dark surface (removed the white-card
  Recharts panels that broke the dark-mode aesthetic).
- `ai_service.py`: replaced five `except Exception: pass` blocks with structured
  warnings logged through `logging`.

### Fixed
- `frontend/package.json` `dev` script (was pinned to an unintended port `5177`).
- `backend/.env`: removed cross-contaminated "VeriDictum AI" branding leaked from
  an unrelated project.

### Removed
- Duplicate migration file `001_initial_schema.sql` (kept the Flyway-versioned
  `V001__init_schema.sql`).
- `__pycache__/`, `.pytest_cache/`, `frontend/.frontend-dev.log` and root-level
  `.env.example` (already covered by `backend/.env.example`).
- 8 redundant audit screenshots and 2 duplicate patient subfolders.

### Security
- `backend/requirements.txt` pins `bcrypt<5` (passlib 1.7.4 introspection breaks
  on bcrypt 5.x).

## [1.0.0] — 2026-05-17

### Added
- Real-time drug-drug interaction (DDI) screening, severity-graded
  (contraindicated · major · moderate · minor).
- Patient medication history (CRUD + EHR-imported flag + OCR confidence).
- Polypharmacy risk scoring (Drug Burden Index, Anticholinergic Risk Score, risk
  band).
- Pharmacist override workflow with immutable `OverrideAudit` records and a
  global `AuditLog`.
- AI mechanism explanations + alternative-drug recommendations + management
  plans (OpenAI GPT-4o-mini, graceful deterministic fallback).
- Voice consultation pipeline (Whisper Large v3) — upload audio →
  transcript → medication safety cross-validation.
- Consultation Brief PDF export (ReportLab).
- React 18 + TypeScript + Vite + Tailwind dashboard with Recharts analytics.
- Demo data seeder: 11 patients, 35 FDA-sourced interactions, 18 alerts.
- OpenAPI interactive docs at `/docs` and ReDoc at `/redoc`.

### Security
- bcrypt password hashing (passlib).
- JWT HS256 session tokens with configurable expiry.
- CORS origin allow-list.
- Request-ID middleware + structured access log line per request.
- slowapi rate limiting (60 req/min/IP global default).
- Security headers (`X-Content-Type-Options`, `X-Frame-Options`, HSTS,
  `Referrer-Policy`, `Permissions-Policy`).
