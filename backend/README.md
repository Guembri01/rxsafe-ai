# RxSafe AI — Backend

FastAPI async backend for clinical decision support: DDI screening, polypharmacy scoring, AI mechanism explainers, voice-consultation safety audit.

## Stack

**FastAPI 0.115** · **async SQLAlchemy 2.0** · **Pydantic v2** · SQLite (dev) / PostgreSQL-ready · python-jose (JWT) · passlib/bcrypt · slowapi · OpenAI · DeepInfra Whisper

> Alembic, Celery and Redis are on the roadmap (v1.1) but **not used today** — the current build is intentionally zero-dependency-beyond-Python.

## Prerequisites

- Python **3.11+**
- SQLite (bundled with Python) — or PostgreSQL 14+ if you want production parity

## Setup

```bash
cd backend
python -m venv venv
venv\Scripts\activate            # Windows
# source venv/bin/activate       # macOS/Linux
pip install -r requirements.txt
cp .env.example .env             # set SECRET_KEY (only required value)
uvicorn app.main:app --reload --port 8028
```

DB tables are created automatically by the FastAPI lifespan on first start (`init_db()` in `app/database.py`). No `alembic upgrade` step is required for dev.

## Key environment variables

| Variable | Required | Default | Notes |
|---|---|---|---|
| `SECRET_KEY` | ✅ | — | Min 32 chars, must not contain "password"/"changeme" |
| `DATABASE_URL` | — | `sqlite+aiosqlite:///./rxsafe.db` | Use `postgresql+asyncpg://...` for prod |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | — | `30` | JWT lifetime |
| `ALLOWED_ORIGINS` | — | localhost:5028, :3000 | JSON array of CORS origins |
| `RATE_LIMIT_PER_MINUTE` | — | `60` | slowapi global per-IP |
| `OPENAI_API_KEY` | — | — | Enables real GPT explanations; falls back to stubs when blank |
| `OPENAI_MODEL` | — | `gpt-4o-mini` | |
| `DEEPINFRA_API_KEY` | — | — | Enables real Whisper transcription |
| `WHISPER_MODEL` | — | `openai/whisper-large-v3` | |

## API docs

- Swagger UI: **http://localhost:8028/docs**
- ReDoc:     **http://localhost:8028/redoc**
- Health:    **http://localhost:8028/health**

All routes live under `/api/v1/*`. See the top-level [README](../README.md#api-surface-all-endpoints-under-apiv1) for the endpoint catalog.

## Tests

```bash
pytest -v
```

`tests/test_rxsafe.py` covers the core flows (auth, patient creation, medication add, DDI check, alert override, polypharmacy, analytics). `tests/test_voice_consultations.py` covers the Phase-A/B/C voice pipeline.

## Layout

```
backend/
├── app/
│   ├── main.py             FastAPI app, middleware, exception handlers
│   ├── config.py           pydantic-settings
│   ├── database.py         async engine + session factory + init_db
│   ├── models.py           SQLAlchemy ORM (10 tables)
│   ├── schemas.py          Pydantic v2 request/response
│   ├── auth.py             JWT + bcrypt utilities
│   ├── routers/
│   │   ├── auth.py
│   │   ├── patients.py
│   │   ├── interactions.py
│   │   ├── ddi_check.py
│   │   ├── alerts.py
│   │   ├── polypharmacy.py
│   │   ├── analytics.py
│   │   ├── seed_demo.py
│   │   └── _phase_bc_endpoints.py     ← voice transcript viewer
│   └── services/
│       ├── ai_service.py
│       ├── whisper_service.py
│       ├── medication_safety_analyzer.py
│       └── consultation_brief_pdf_service.py
├── migrations/V001__init_schema.sql    PostgreSQL schema (production ref)
├── tests/
└── requirements.txt
```

## License

MIT — see top-level [LICENSE](../LICENSE).
