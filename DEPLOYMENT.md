# Deployment — RxSafe AI

This guide covers running RxSafe AI in production-like environments. The current
build is a two-tier monolith (FastAPI + React SPA) intentionally kept simple; the
[Architecture doc](./ARCHITECTURE.md) describes the target topology and the
roadmap to get there.

> **Compliance note.** This document covers operational deployment only. RxSafe
> AI is not certified as a medical device and is not HIPAA-attested out of the
> box. Sending real PHI through the OpenAI / DeepInfra providers requires a
> Business Associate Agreement (BAA) — see [ARCHITECTURE.md](./ARCHITECTURE.md)
> § "Security architecture" for the current gaps.

---

## Option 1 — Docker Compose (recommended for staging)

```bash
cp backend/.env.example backend/.env
# Edit backend/.env: rotate SECRET_KEY, set ALLOWED_ORIGINS to the public host.
docker compose up --build -d
```

Services exposed:

| Service | Port | URL |
|---------|------|-----|
| Backend (FastAPI/uvicorn) | 8028 | http://<host>:8028 |
| Frontend (Vite preview) | 5028 | http://<host>:5028 |

Verify with `curl http://<host>:8028/health` — expects `{"status":"ok","service":"RxSafe AI"}`.

---

## Option 2 — Manual deployment

### Backend

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export DATABASE_URL="postgresql+asyncpg://USER:PASS@HOST:5432/rxsafe"
export ALLOWED_ORIGINS='["https://app.example.com"]'

gunicorn app.main:app \
  -w 4 \
  -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8028 \
  --access-logfile - \
  --error-logfile -
```

### Frontend

```bash
cd frontend
npm ci
npm run build         # → dist/
# Serve dist/ behind nginx, Caddy or another static host.
```

Suggested nginx snippet:

```nginx
location / {
  try_files $uri $uri/ /index.html;
}
location /api/ {
  proxy_pass         http://backend:8028;
  proxy_set_header   Host $host;
  proxy_set_header   X-Real-IP $remote_addr;
  proxy_set_header   X-Forwarded-For $proxy_add_x_forwarded_for;
  proxy_set_header   X-Forwarded-Proto $scheme;
}
```

---

## Environment variables

| Variable | Required | Default | Notes |
|----------|----------|---------|-------|
| `SECRET_KEY` | ✅ | — | Min 32 chars. App refuses to start without it. |
| `DATABASE_URL` | — | `sqlite+aiosqlite:///./rxsafe.db` | Use `postgresql+asyncpg://…` for prod. |
| `ALLOWED_ORIGINS` | — | localhost variants | JSON array. **Tighten in prod.** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | — | `30` | JWT lifetime. |
| `ALGORITHM` | — | `HS256` | JWT signing algorithm. |
| `RATE_LIMIT_PER_MINUTE` | — | `60` | slowapi per-IP global. |
| `OPENAI_API_KEY` | — | empty | Enables real GPT-4o; falls back to deterministic stub when blank. |
| `OPENAI_MODEL` | — | `gpt-4o-mini` | Override the model. |
| `DEEPINFRA_API_KEY` | — | empty | Enables real Whisper transcription. |
| `WHISPER_MODEL` | — | `openai/whisper-large-v3` | DeepInfra model id. |

`SECRET_KEY` is the only variable that **must** be set in production. Everything
else has a safe default and the AI layer falls back to deterministic stubs when
keys are absent.

---

## Production checklist

- [ ] Rotate `SECRET_KEY` from anything that appeared in dev or this repository.
- [ ] Switch `DATABASE_URL` to PostgreSQL (`postgresql+asyncpg://…`); do not run
      SQLite in production.
- [ ] Restrict `ALLOWED_ORIGINS` to the actual public host(s).
- [ ] Terminate TLS at nginx / Caddy / a managed load balancer. The app sets
      `Strict-Transport-Security` but cannot enforce HTTPS on its own.
- [ ] Mount a persistent volume for the database (and, when added,
      `voice_file_url` blob storage).
- [ ] Configure log shipping (stdout → ELK / Datadog / CloudWatch). Every line
      already carries `X-Request-ID` for correlation.
- [ ] If real PHI is being processed, sign a BAA with every AI provider and
      review the unredacted prompt content. Today the prompts include patient
      names, MRNs and full transcripts — anonymise or BAA-cover them.
- [ ] Change the default demo credentials (`admin@rxsafe.test`, `Admin123!`)
      before any external traffic.
- [ ] Schedule database backups; the audit log grows monotonically and is not
      currently purged.

---

## Health & smoke tests

```bash
curl -fsS http://<host>:8028/health
# {"status":"ok","service":"RxSafe AI"}

# End-to-end smoke (replace <token>):
TOKEN=$(curl -s -X POST http://<host>:8028/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@rxsafe.test","password":"Admin123!"}' | jq -r .access_token)

curl -fsS -H "Authorization: Bearer $TOKEN" http://<host>:8028/api/v1/analytics/overview
```

---

## Rollback

Releases are tagged in `CHANGELOG.md`. To roll back:

```bash
git checkout v1.0.0
docker compose up --build -d
```

Then redeploy the front-end build for the same tag.
