# ReviewSense 2.0 — Local & Manual Deployment Guide (T10)

> **Important:** Per strict local-only development rules, no GitHub integration or public deployment was created. Hosted validation remains **BLOCKED** until you explicitly authorize a public deployment.

## 1. Local Docker Compose Stack (PostgreSQL + pgvector + Backend + Worker + Frontend)
**Prerequisites:** Docker Desktop running with Compose v2+. Note: `docker compose config -q` validated `docker-compose.yml` cleanly; live `docker compose up` runtime was not executed because the local Docker Desktop daemon was stopped during validation.

```powershell
# 1. Copy environment template and set a strong JWT_SECRET_KEY
copy .env.example .env

# 2. Build and launch all 4 services (postgres, backend, worker, frontend)
docker compose up --build -d

# 3. Verify health & readiness
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
```
- Migrations (`alembic upgrade head`) and anonymized demo seeding run automatically in `backend` startup.
- Stop stack cleanly (preserving `pgdata` volume): `docker compose down`.

## 2. Local Non-Docker Quickstart (Verified Running Locally)
```powershell
# Terminal 1 — Backend API + embedded worker
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Next.js Frontend
cd frontend
npm run start -- --port 3000
```

## 3. Manual Public Deployment Architecture (No GitHub Required)
If deploying manually via direct container/CLI upload without connecting GitHub:
1. **Database (Supabase PostgreSQL + pgvector):** Create a Supabase project, enable the `vector` extension, and copy the session/transaction pooler `DATABASE_URL` (`postgresql+psycopg2://...`).
2. **Backend + Worker (Render / Railway / Fly.io via direct Dockerfile/CLI upload):**
   - Deploy `backend/Dockerfile` as two processes: Web (`alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`) with `EMBEDDED_WORKER=false`, and Worker (`python -m app.jobs.worker`).
   - **Hosting Constraint Note:** Direct Amazon India (`/dp/`) Playwright rendering requires a Chromium binary and ~512MB–1GB RAM in the worker container, and cloud datacenter IPs may encounter Amazon anti-bot interstitials. Configure `ENRICHEDNOW_API_KEY` (and optionally `SCRAPPA_API_KEY`) for reliable hosted Amazon/Flipkart ingestion.
3. **Frontend (Vercel CLI direct upload):**
   - Run `vercel deploy --prod` from `frontend/` (do not link GitHub unless desired). Set `INTERNAL_API_URL` to your deployed backend HTTPS URL.

## 4. Environment Variable Checklist
| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL (`postgresql+psycopg2://...`) or SQLite URL |
| `JWT_SECRET_KEY` | Yes (prod) | Strong 32+ byte random signing secret |
| `CORS_ORIGINS` | Yes | Comma-separated allowed frontend origins |
| `ENRICHEDNOW_API_KEY` | Recommended (prod) | Unlocks 30+ paginated Amazon India reviews |
| `SCRAPPA_API_KEY` | Optional | Backup Flipkart reviews provider |
| `LLM_API_KEY` | Optional | Gemini/OpenAI-compatible key for Copilot phrasing (falls back to deterministic synthesizer if unset) |

## 5. Rollback, Recovery & Monitoring
- **DB Rollback:** `alembic downgrade -1` from `backend/`.
- **Stale Worker Recovery:** `recover_stale_jobs()` automatically re-queues jobs stuck >300s (`max_attempts=3`).
- **Monitoring:** Poll `GET /ready`, `GET /api/v1/sources/health`, and structured logs containing `request_id` (secrets redacted).
