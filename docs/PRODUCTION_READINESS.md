# Production & Vercel CLI Deployment Readiness

## Architecture & Budget Verification
- **Single-Origin Vercel Services (`vercel.json`):** Routes `/api/v1/*`, `/health`, and `/ready` to the FastAPI Python service (`backend/main.py`) and all UI routes to Next.js (`frontend/`).
- **Vercel Bundle Budget:** `backend/requirements.txt` excludes all heavy ML/browser dev dependencies (`scipy`, `numpy`, `pandas`, `scikit-learn`, `playwright`, `langgraph*`, `pytest`, `ruff` separated into `requirements-dev.txt`). Measured runtime `site-packages` footprint is **`~124.5 MB`** (well under Vercel's `500 MB` limit).
- **Serverless Durability:** Bounded batch endpoint `POST /api/v1/analyses/{id}/step` persists each batch of up to 3 pages (or 20s) to SQLAlchemy (`current_page`, `next_cursor`, `current_batch`, deduplicated `Review` rows), staying safely within serverless HTTP execution windows while supporting pause/resume/cancel and `1,000+` / `all` review targets.
- **No GitHub Dependency:** `.vercelignore` excludes `.git/`, `.github/`, `legacy/`, `tests/`, `.venv/`, `node_modules/`, and temporary `.db` files so deployment runs directly from local CLI without touching Git or GitHub.

## Production Checklist Before Public Go-Live
1. Authenticate Vercel CLI locally (`npx --yes vercel login`).
2. Provision PostgreSQL + pgvector (e.g., Supabase) and set `DATABASE_URL` + strong `JWT_SECRET_KEY` via `vercel env add`.
3. Optionally configure `ENRICHEDNOW_API_KEY`, `UPSCRAPE_API_KEY` / `APIFY_API_TOKEN`, and `LLM_API_KEY`.
4. Deploy directly from local workspace (`npx --yes vercel --prod`) and smoke-test `/health`, `/ready`, `/api/v1/sources/health`, demo dashboard load, CSV import, and live Flipkart/Myntra batch analysis.
