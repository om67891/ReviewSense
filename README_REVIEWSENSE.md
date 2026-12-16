# ReviewSense — Smart Product Review Intelligence

ReviewSense is a consumer-first, white-first product review intelligence platform built with Next.js (`frontend/`), FastAPI (`backend/`), PostgreSQL + pgvector (`backend/app/db/`), and deterministic multi-marketplace NLP & ABSA.

> Original baseline archive assets (`README.md`, `Quantiphi_Report.pdf`, `Quantiphi_NLP_Pipeline (1).ipynb`, `redmi_note14_reviews.csv`, and `images/Image1.png`–`Image10.png`) remain preserved byte-for-byte on disk (`14/14` verified via `legacy/CHECKSUMS.json`).

---

## Supported Marketplaces (Selection-First)

| Storefront | Domains | Runtime Method | Status & Notes |
| --- | --- | --- | --- |
| **Flipkart** | `flipkart.com`, `fkrt.it` | Direct HTTP SSR (`window.__INITIAL_STATE__`) + HTML container parser | **Live ready** (Vercel compatible, paginated) |
| **Myntra** | `myntra.com` | Direct HTTP SSR (`window.__myx`) + session-cookie Gateway v1 JSON | **Live ready** (Vercel compatible, 20 reviews/page up to 500+) |
| **Amazon India** | `amazon.in`, `amzn.in`, `amzn.to` | Direct HTTP / local Playwright on `/dp/<ASIN>`; optional `ENRICHEDNOW_API_KEY` | **Page 1 preview** locally (`8–9` reviews/product; page 2+ gated behind `/ap/signin`) |
| **Meesho** | `meesho.com` | Direct HTTP (surfaces Akamai Edge `403` honestly); optional `UPSCRAPE_API_KEY` / `APIFY_API_TOKEN` | **CSV / Paste import** unless authorized provider key configured |

All storefronts also work offline via **CSV / Plain-Text Import** (`rating,title,review` or raw text lines up to `10 MB`).

---

## Review Target Counts & Durable Resumable Batching

- Preset targets: `10`, `50`, `100`, `500`, `1,000`, `Custom` (`1–50,000`), and `All available` (`target_mode="all"`).
- Bounded incremental batches (`POST /api/v1/analyses/{id}/step`) persist unique reviews, NLP sentiment, ABSA tags, embeddings, `current_page`, `next_cursor`, `current_batch`, and dedup/quarantine counts after every batch.
- Runs can be paused (`POST /api/v1/analyses/{id}/pause`), resumed (`POST /api/v1/analyses/{id}/resume`), or canceled (`POST /api/v1/analyses/{id}/cancel`), surviving browser closes and serverless invocations.

---

## Local Development

### 1. Backend API
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend UI
```powershell
cd frontend
npm run dev
```
Open `http://localhost:3000`.

---

## Zero-GitHub Vercel CLI Deployment

`vercel.json` configures Vercel Services (`frontend/` Next.js + `backend/` FastAPI `main:app` using lean `backend/requirements.txt` at ~`124.5 MB` site-packages, well under Vercel's `500 MB` limit) and `.vercelignore` excludes `legacy/`, tests, `.git/`, `.venv/`, and `node_modules/`.

```powershell
# Authenticate directly via CLI (never via GitHub integration)
npx --yes vercel login

# Set production environment variables on Vercel:
# DATABASE_URL (PostgreSQL + pgvector, e.g. Supabase)
# JWT_SECRET_KEY (random >= 32-char secret)
# Optional: ENRICHEDNOW_API_KEY, UPSCRAPE_API_KEY, APIFY_API_TOKEN, LLM_API_KEY

# Preview or Production deploy directly from local workspace:
npx --yes vercel deploy
npx --yes vercel --prod
```
