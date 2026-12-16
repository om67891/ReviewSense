# Manual Vercel CLI Deployment Guide (Zero GitHub)

This guide covers manual deployment from your local Windows workspace (`c:\Users\spyte\Desktop\ReviewSense`) directly via Vercel CLI using **Vercel Services** (`vercel.json`) — **without** connecting GitHub or committing code.

---

## 1. Architecture & Budget Verification
- **Deployment Root:** `c:\Users\spyte\Desktop\ReviewSense` (`vercel.json` defines `frontend/` Next.js and `backend/` FastAPI `main:app`).
- **Exclusions (`.vercelignore`):** Automatically excludes `.git/`, `.github/`, `.env`, `legacy/`, `docs/`, `scripts/`, `backend/.venv/`, `backend/tests/`, `backend/*.db*`, `backend/requirements-dev.txt`, `frontend/node_modules/`, and `frontend/.next/`.
- **Python Bundle Size (`backend/requirements.txt`):** `~124.5 MB` site-packages (dev packages `scipy`, `numpy`, `pandas`, `scikit-learn`, `playwright`, `langgraph*` totaling `407.9 MB` are isolated in `requirements-dev.txt`), staying well below Vercel's `500 MB` Hobby limit.
- **Estimated Plan Cost:** Vercel **Hobby ($0/month)** + Supabase **Free Tier ($0/month)** PostgreSQL with `pgvector` extension enabled.

---

## 2. Required & Optional Environment Variables

| Variable | Required? | Purpose |
| --- | :---: | --- |
| `DATABASE_URL` | **Yes (Production)** | PostgreSQL connection string (`postgresql+psycopg2://...` from Supabase) so runs & batches persist across cold starts. *(If omitted on Vercel, backend safely falls back to ephemeral `/tmp/reviewsense_ephemeral.db`.)* |
| `JWT_SECRET_KEY` | **Yes** | Random `>= 32`-char secret for JWT tokens. |
| `CORS_ORIGINS` | **Recommended** | Your Vercel domain(s), e.g. `https://your-project.vercel.app`. |
| `EMBEDDED_WORKER` | Auto (`false` on Vercel) | Automatically defaults to `false` when `VERCEL` env var is present; frontend drives durable batches via `POST /api/v1/analyses/{id}/step`. |
| `ENRICHEDNOW_API_KEY` / `SCRAPPA_API_KEY` | Optional | Unlocks cloud paginated Amazon India reviews. |
| `UPSCRAPE_API_KEY` / `APIFY_API_TOKEN` | Optional | Unlocks licensed live Meesho / Apify Myntra fallback. |
| `LLM_API_KEY` | Optional | Enables optional OpenAI/Gemini synthesis (not required; deterministic summaries + hybrid search work offline). |

---

## 3. Windows PowerShell Copy-Ready Vercel CLI Workflow

Run from `c:\Users\spyte\Desktop\ReviewSense`:

```powershell
# 1. Log in to Vercel CLI locally (opens browser OAuth; does NOT connect GitHub)
npx --yes vercel login

# 2. Link or create the Vercel project (choose Link -> No -> enter "reviewsense" -> root ".")
npx --yes vercel link

# 3. Set required environment variables in Preview & Production
npx --yes vercel env add DATABASE_URL production
npx --yes vercel env add JWT_SECRET_KEY production
npx --yes vercel env add DATABASE_URL preview
npx --yes vercel env add JWT_SECRET_KEY preview

# 4. Run database migrations against your production Supabase PostgreSQL once
Push-Location backend
$env:DATABASE_URL="postgresql+psycopg2://USER:PASS@HOST:5432/postgres?sslmode=require"
.\.venv\Scripts\alembic.exe upgrade head
Pop-Location

# 5. Deploy PREVIEW first (pre-production gate)
npx --yes vercel deploy
```

### Hosted Preview Smoke Checklist (Run Before `--prod`)
Once Preview outputs a URL (e.g. `https://reviewsense-xxxx.vercel.app`), verify:
```powershell
$BASE = "https://reviewsense-xxxx.vercel.app"
Invoke-RestMethod "$BASE/health"
Invoke-RestMethod "$BASE/ready"
(Invoke-RestMethod "$BASE/api/v1/sources/health").sources | Select-Object marketplace, status, live_capable
```
In browser on desktop + mobile:
1. Open `$BASE/` — confirm crisp white theme, `Shop smarter. Buy with confidence.`, and `ReviewSense` branding (no `2.0`).
2. Open `"View sample product report →"` — verify `30` demo reviews, sentiment donut, feature bars, CSV/PDF download.
3. Paste a live Flipkart or Myntra URL (`10` or `50` reviews) and confirm `/step` batch progress completes cleanly and persists across page refresh.

### 6. Promote to Production & Rollback
```powershell
# Deploy to production ONLY after preview smoke tests pass:
npx --yes vercel --prod

# Emergency rollback to previous working deployment:
npx --yes vercel rollback
```

### Common Troubleshooting
- **Cold-start SQLite Read-Only Warning:** Verify `DATABASE_URL` points to PostgreSQL in both Preview and Production (`vercel env ls`), then redeploy.
- **Alembic `pgvector` Error:** Enable `CREATE EXTENSION IF NOT EXISTS vector;` once in Supabase SQL Editor before running `alembic upgrade head`.
- **Amazon / Meesho `blocked` on Vercel:** Expected behavior without optional paid provider keys (`ENRICHEDNOW_API_KEY`, `UPSCRAPE_API_KEY`); Flipkart & Myntra run directly on Vercel without keys.
