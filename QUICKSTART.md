# Quick Start — RxSafe AI

From clone to logged-in demo in **under 5 minutes**.

## Prerequisites

- Python **3.11+**
- Node.js **18+**
- (Windows) PowerShell or cmd

## 1 · Clone

```bash
git clone <repo-url>
cd project_28_rxsafe_ai
```

## 2 · Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate           # Windows
# source venv/bin/activate      # macOS/Linux
pip install -r requirements.txt
cp .env.example .env
```

Open `backend/.env` and set **only** `SECRET_KEY` (any 32+ char random hex). Everything else has a working default.

```bash
# generate a key (any platform)
python -c "import secrets; print(secrets.token_hex(32))"
```

Start the API:

```bash
uvicorn app.main:app --reload --port 8028
```

**Database tables are created automatically** by the FastAPI lifespan on first start. No migration command is required in dev. Interactive docs at **http://localhost:8028/docs**.

## 3 · Frontend

In a new terminal:

```bash
cd frontend
npm install
npm run dev
```

App at **http://localhost:5028**. Vite proxies `/api/*` to the backend on `:8028`.

## 4 · Seed demo data

After logging in, open the dashboard. If empty, run:

```bash
curl -X POST http://localhost:8028/api/v1/seed-demo/ \
  -H "Authorization: Bearer <token from /api/v1/auth/login>"
```

This populates **11 patients · 35 FDA-sourced drug interactions · 18 clinical alerts** including the Warfarin + Fluconazole MAJOR scenario.

## 5 · Log in

| Role | Email | Password |
|------|-------|----------|
| Admin pharmacist | `admin@rxsafe.test` | `Admin123!` |
| Reviewer | `reviewer@rxsafe.test` | `SecurePass123!` |

> The first registration call automatically creates both demo accounts.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Backend refuses to start with "SECRET_KEY appears weak" | Generate a fresh 32-byte hex key (see step 2) |
| Frontend shows blank page | Confirm backend is running at `:8028`; check browser console |
| 401 in every request | Token expired (30 min default). Log in again. |
| Database errors | Delete `backend/rxsafe.db` and restart — tables recreate on lifespan |
| Import errors | Activate the virtualenv first (`venv\Scripts\activate`) |
| `npm run dev` port conflict | Edit `frontend/vite.config.ts` → `server.port` |

## Next steps

- Read [ARCHITECTURE.md](./ARCHITECTURE.md) for the full system map.
- Read [CONTRIBUTING.md](./CONTRIBUTING.md) for code conventions.
- Read [DEPLOYMENT.md](./DEPLOYMENT.md) when going to production.
