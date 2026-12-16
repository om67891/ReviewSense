# Manual Vercel Deployment Guide (`om67891/ReviewSense` · `main`)

This guide covers deploying ReviewSense directly from the `main` branch of `https://github.com/om67891/ReviewSense` using **Vercel Services** (`vercel.json`).

---

## 1. Vercel Project Settings
- **Repository:** `om67891/ReviewSense`
- **Production Branch:** `main`
- **Root Directory:** `.` *(repository root)*
- **Framework Preset / Build / Install Commands:** Leave on Vercel auto-detected defaults so [`vercel.json`](file:///c:/Users/spyte/Desktop/ReviewSense/vercel.json) configures both services automatically:
  - `frontend/` (`framework: "nextjs"`, installs via `npm ci`, builds via `next build`)
  - `backend/` (`entrypoint: "main:app"`, installs lean [`backend/requirements.txt`](file:///c:/Users/spyte/Desktop/ReviewSense/backend/requirements.txt) ~`124.5 MB` site-packages)
- **Plan Target:** Vercel **Hobby ($0/month)** + Supabase **Free Tier ($0/month)** PostgreSQL (`pgvector`).

---

## 2. Environment Variables (Preview & Production)

| Variable | Required? | Purpose |
| --- | :---: | --- |
| `DATABASE_URL` | **Yes** | PostgreSQL connection string (`postgresql+psycopg2://USER:PASS@HOST:5432/postgres?sslmode=require`). Enables durable persistence and multi-batch `1,000+` review resume across serverless invocations. |
| `JWT_SECRET_KEY` | **Yes** | Strong random secret (`>= 32` characters) for auth JWT tokens. |
| `CORS_ORIGINS` | **Recommended** | Your production domain, e.g. `https://reviewsense.vercel.app`. |
| `EMBEDDED_WORKER` | Auto (`false` on Vercel) | Automatically defaults to `false` when `VERCEL=1`; frontend advances bounded batches via `POST /api/v1/analyses/{id}/step`. |
| `ENRICHEDNOW_API_KEY` / `SCRAPPA_API_KEY` | Optional | Unlocks cloud paginated Amazon India reviews. |
| `UPSCRAPE_API_KEY` / `APIFY_API_TOKEN` | Optional | Unlocks licensed Meesho / Myntra API fallback. |
| `LLM_API_KEY` | Optional | Enables optional LLM synthesis (deterministic summaries & search work without it). |

---

## 3. Step-by-Step Deployment

### Step 1: Prepare Supabase PostgreSQL Database
In your Supabase SQL Editor, run:
```sql
CREATE EXTENSION IF NOT EXISTS vector;
```
Then apply schema migrations once from `backend/` locally:
```powershell
Push-Location backend
$env:DATABASE_URL="postgresql+psycopg2://USER:PASS@HOST:5432/postgres?sslmode=require"
.\.venv\Scripts\alembic.exe upgrade head
Pop-Location
```

### Step 2: Import into Vercel & Deploy
1. Open Vercel Dashboard → **Add New Project** → select **`om67891/ReviewSense`** (branch **`main`**).
2. Confirm Root Directory is **`.`**.
3. Add `DATABASE_URL`, `JWT_SECRET_KEY`, and any optional keys from Section 2.
4. Click **Deploy**.

### Step 3: Post-Deploy Hosted Smoke Checks
Run after Vercel assigns your live URL (replace `$BASE`):
```powershell
$BASE = "https://your-deployment.vercel.app"
Invoke-RestMethod "$BASE/health"
Invoke-RestMethod "$BASE/ready"
(Invoke-RestMethod "$BASE/api/v1/sources/health").sources | Select-Object marketplace, status, live_capable
```
Then test in a desktop and mobile browser:
- Open `$BASE/` and click `"View sample product report →"`.
- Run a live **Flipkart** or **Myntra** product URL (`10` or `50` reviews) and confirm progress persists across refresh.
- Upload a sample CSV and verify CSV/PDF downloads.
