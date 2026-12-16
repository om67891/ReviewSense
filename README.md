# ReviewSense

<p>
  <strong>Shop smarter. Buy with confidence.</strong><br />
  Consumer-focused product review intelligence that turns scattered marketplace feedback into clear sentiment breakdowns, feature-by-feature pros and complaints, and verifiable buyer quotes.
</p>

<p>
  <img src="https://img.shields.io/badge/Next.js-15-0F172A?style=flat-square&logo=nextdotjs" alt="Next.js 15" />
  <img src="https://img.shields.io/badge/TypeScript-5.8-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/FastAPI-0.116-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Vercel-Services-145343?style=flat-square&logo=vercel" alt="Vercel Ready" />
</p>

---

## Project Introduction

Online shoppers often have to read dozens of repetitive, off-topic, or contradictory product reviews across multiple platforms before deciding whether to buy. Existing star averages hide real trade-offs—such as strong camera performance paired with rapid battery drain, or good fabric paired with inconsistent sizing.

**ReviewSense** solves this by collecting accessible public reviews from Indian e-commerce product pages (or user-uploaded CSV/text files), cleaning and deduplicating the records, running multilingual sentiment and aspect-based analysis, and presenting an honest, easy-to-scan buying summary backed directly by real customer quotes and transparent sample-size warnings.

---

## Live Demonstration

> **Deployment Status:** Pending manual production deployment to Vercel by the repository owner. Verified production-ready from the `main` branch using local full-stack, independent clone build, and 8-viewport automated browser QA. *(Live URL will be added here once Vercel deployment is completed.)*

---

## Application Screenshots

*All screenshots below were captured directly from the live ReviewSense Next.js + FastAPI build using Playwright browser automation.*

### Desktop Experience

| Homepage & Instant URL Analyzer | Live Review Collection Progress |
| :---: | :---: |
| ![ReviewSense Homepage](docs/screenshots/final/01-landing-desktop.png) | ![Live Batch Collection Progress](docs/screenshots/final/04b-collection-progress.png) |

| Product Analysis Results & Sentiment Donut | Feature-Level Analytics & Rating Breakdown |
| :---: | :---: |
| ![Product Analysis Results](docs/screenshots/final/02-results-desktop.png) | ![Expanded Feature Analytics](docs/screenshots/final/02b-feature-analytics-expanded.png) |

| Supporting Review Explorer & Search | Side-by-Side Product Comparison |
| :---: | :---: |
| ![Supporting Review Explorer](docs/screenshots/final/03-reviews-desktop.png) | ![Product Comparison](docs/screenshots/final/05-compare-desktop.png) |

### Dedicated Analyze Setup, Dark Mode & Mobile Responsive (`390px`)

| Analyze Setup | Dark Mode (`Analyze`) | Mobile Home (`390px`) | Mobile Results (`390px`) |
| :---: | :---: | :---: | :---: |
| ![Analyze Workspace](docs/screenshots/final/04-analyze-desktop.png) | ![Dark Mode](docs/screenshots/final/06-analyze-dark.png) | ![Mobile Homepage](docs/screenshots/final/07-landing-mobile-390.png) | ![Mobile Results](docs/screenshots/final/09-results-mobile-390.png) |

---

## Key Features

- **Selection-First Marketplace Analysis:** Choose a store card (**Flipkart**, **Myntra**, **Amazon India**, or **Meesho**), preview resolved product metadata/photographs safely before fetching, and detect store-link mismatches cleanly.
- **Flexible Review Volume & Durable Batch Processing:** Choose presets (`10`, `50`, `100`, `500`, `1,000`), enter any custom positive integer up to `50,000`, or collect `All available` reviews through persistent `/step` batches with **Pause**, **Resume**, and **Cancel** controls that survive page refreshes and serverless timeouts.
- **Consumer-First Sentiment & Aspect Breakdown:** Interactive donut chart (`Positive`, `Mixed`, `Neutral`, `Negative` with exact counts) paired with horizontal feature bars (`Camera`, `Battery & charging`, `Performance`, `Value for money`, `Fit & size`, `Fabric & material`, `Shade & finish`, `Build quality`, `Delivery`, `Packaging`) and clickable buyer excerpts.
- **Supporting Review Explorer & Hybrid Search:** Search by natural-language topic or keyword and filter by star rating, sentiment, verified buyer confirmation, language (`en`, `hi`, `hi-en`), or aspect.
- **Product Comparison & Exports:** Compare 2–4 analyzed products across normalized aspect rates with automatic sample-imbalance and cross-marketplace disclosures, and download formula-safe **CSV** or formatted **PDF** reports for any active filter scope.
- **Honest Data Quality & Sample Transparency:** Quarantines malformed/empty entries and fractional aggregate rating leaks, excludes duplicates via content hashes, distinguishes valid reviews from confirmed verified buyers, and displays prominent warnings when sample sizes are small (`1–9` or `10–49` reviews).

### Marketplace Connector Availability

| Marketplace | Direct Acquisition Method | Current Live Status | Notes |
| --- | --- | --- | --- |
| **Flipkart** (`flipkart.com`) | SSR `__INITIAL_STATE__` + DOM container fallback (`httpx`) | **Live Ready** | Paginated (`~10` reviews/page); Vercel compatible; retains partial results if deeper pages return transient HTTP errors. |
| **Myntra** (`myntra.com`) | SSR `__myx` session bootstrap + Gateway v1 JSON (`httpx`) | **Live Ready** | Paginated (`20` reviews/page, tested up to 500+ offsets); Vercel compatible; empty rating-only items quarantined cleanly. |
| **Amazon India** (`amazon.in`) | Local Playwright on `/dp/<ASIN>` or optional `ENRICHEDNOW_API_KEY` | **Page 1 Preview (Local)** | Page 2+ (`/product-reviews/`) is sign-in gated (`/ap/signin`); cloud fetches require an authorized provider key. |
| **Meesho** (`meesho.com`) | Direct `httpx` + optional `UPSCRAPE_API_KEY` / `APIFY_API_TOKEN` | **CSV / Paste Import** | Unauthenticated requests receive HTTP `403` from Akamai Edge WAF; UI discloses restriction honestly and routes to CSV/Text import. |

---

## How ReviewSense Works

```text
  Product URL / CSV Upload
            │
            ▼
   SSRF Check & Preview ──► Durable Batch Collector (Pause / Resume / Deduplicate)
            │
            ▼
  Quality Gate & Cleaning (Preserve negation, emojis, rating alignment; quarantine invalid rows)
            │
            ▼
  Multilingual NLP & ABSA (English / Hindi / Hinglish + TextBlob / VADER / Calibrated Hybrid)
            │
            ▼
   Consumer Results & Evidence (Sentiment Donut · Feature Bars · Filterable Quotes · CSV / PDF)
```

---

## Technology Stack

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Recharts, Lucide Icons, Inter typography
- **Backend API:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic migrations, `httpx`, BeautifulSoup4 + lxml, ReportLab
- **NLP & Analytics:** Calibrated hybrid classifier + clause-level ABSA, TextBlob & VADER baselines, deterministic TF-IDF cosine retrieval, pure-Python Pearson/Spearman/Jarque-Bera statistics
- **Database:** PostgreSQL + `pgvector` (production via Supabase) and SQLite WAL mode (local development)
- **Quality & Deployment:** Pytest (`pytest-asyncio`), Ruff, Vitest, ESLint, Playwright + Axe WCAG 2.0 AA, Vercel Services (`vercel.json`)

---

## System Architecture

```mermaid
flowchart LR
  User["Shopper Browser (Desktop / Mobile)"] --> Next["Next.js 15 Frontend (frontend/)"]
  Next -->|Same-Origin /api/v1/*| FastAPI["FastAPI Backend (backend/main.py)"]
  FastAPI --> Sources["Marketplace Adapters (Flipkart, Myntra, Amazon.in, Meesho)"]
  FastAPI --> Batch["Resumable Batch Engine (/step, /pause, /resume)"]
  Batch --> NLP["Multilingual NLP & ABSA Pipeline"]
  NLP --> DB["PostgreSQL + pgvector / SQLite"]
  FastAPI --> Exports["CSV & PDF Evidence Exports"]
```

---

## Installation and Local Setup

ReviewSense runs locally with Python 3.12 and Node.js 20+ without requiring Docker.

### 1. Clone Repository

```bash
git clone https://github.com/om67891/ReviewSense.git
cd ReviewSense
cp .env.example .env
```

### 2. Backend Setup & Startup

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn main:app --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup & Startup

```bash
cd frontend
npm ci
npm run build
npx next start --port 3000 -H 127.0.0.1
```

Open `http://localhost:3000` in your browser.

### 4. Running Tests

```bash
# Backend lint + unit & integration suite
cd backend
ruff check app tests
pytest tests -m "not live" -v

# Optional live marketplace connector probes (requires internet access)
RUN_LIVE_TESTS=1 pytest tests/test_live_t03.py -m live -v

# Frontend typecheck, lint, unit tests, and Playwright E2E + Axe accessibility
cd frontend
npm run typecheck
npm run lint
npm test
npm run test:e2e
```

---

## Project Structure

```text
ReviewSense/
├── backend/
│   ├── app/
│   │   ├── analytics/       # Pure-Python stats, sample tiers, pros/cons, comparisons
│   │   ├── api/             # FastAPI versioned routes (/api/v1/*) & auth dependencies
│   │   ├── core/            # Config, SSRF protection, rate limits, circuit breakers
│   │   ├── db/              # SQLAlchemy models, session fallback & Alembic migrations
│   │   ├── jobs/            # Durable local background worker & stale lease recovery
│   │   ├── nlp/             # Language detection, calibrated hybrid sentiment & ABSA
│   │   ├── rag/             # Hybrid retrieval & citation verification
│   │   ├── services/        # Resumable batching, demo seeder & CSV/PDF exports
│   │   └── sources/         # Flipkart, Myntra, Amazon India & Meesho adapters
│   ├── tests/               # Unit, integration, security, live connector & eval suites
│   ├── main.py              # Vercel / Uvicorn ASGI entrypoint
│   ├── requirements.txt     # Lean Vercel serverless runtime dependencies (~124.5 MB)
│   └── requirements-dev.txt # Dev, Playwright & statistical verification dependencies
├── frontend/
│   ├── src/
│   │   ├── app/             # Landing page, workspace shell, icon & redirects
│   │   ├── components/      # Brand logo, header, hero showcase & UI primitives
│   │   ├── features/        # Analyze, Results, Review Explorer, Compare panels
│   │   └── lib/             # Typed API client & marketplace detection
│   └── tests/               # Vitest unit specs & Playwright multi-viewport + Axe suite
├── docs/                    # Final release reports, evaluations & verified screenshots
├── scripts/                 # NLP evaluation, scale benchmarks & local QA runners
├── vercel.json              # Vercel Services configuration (Next.js + FastAPI)
└── .env.example             # Safe configuration template (placeholder values only)
```

---

## Testing and Performance

| Verification Suite | Scope & Dataset | Measured Outcome |
| --- | --- | --- |
| **Backend Unit & Integration** | `pytest tests -m "not live" -v` (`41` tests) | **41 passed** (Alembic migrations, 4-store health/mismatch, `/step` pause/resume, `target_mode="all"`, `2,500`-review limit, regression tests, SSRF/RAG security). |
| **NLP Benchmark** | `scripts/evaluate_nlp_models.py` (`220` reviews, `271` aspects) | Held-out (`N=160`) Calibrated Hybrid **Macro-F1 `0.7525`**, **Accuracy `0.7625`** vs TextBlob (`0.4316`) & VADER (`0.4858`); **ABSA Detection F1 `0.9021`**, **Polarity Acc `0.7929`**. |
| **Synthetic Processing Capacity** | `scripts/benchmark_local.py` (`100` to `10,000` synthetic rows) | `100` (`2.79s`, `8.5 MB`), `1,000` (`24.63s`, `31.0 MB`), `5,000` (`121.78s`, `129.6 MB`), `10,000` (`208.48s`, `247.4 MB` peak RSS, `127.63 ms` cached p50). *Note: synthetic ingest throughput tests pipeline capacity and does not imply unlimited live scraping on sign-in-gated storefronts.* |
| **Frontend Static & E2E** | `tsc`, `eslint`, `vitest`, **Edge & Chrome** Playwright + Axe | **0** TS/ESLint issues, `4/4` unit tests, **0** console/5xx errors, **0** horizontal overflow across `320`, `360`, `390`, `430`, `768`, `1024`, `1440`, `1920px`, and **0** critical/serious WCAG 2.0 AA violations. |

---

## Known Limitations

- **Amazon India:** Without `ENRICHEDNOW_API_KEY` / `SCRAPPA_API_KEY`, pagination beyond Page 1 redirects to Amazon sign-in and serverless HTTP fetches encounter anti-bot gating.
- **Meesho:** Direct requests receive `HTTP 403` from Akamai Edge WAF unless `UPSCRAPE_API_KEY` or `APIFY_API_TOKEN` is configured; CSV/Text upload remains available as a full fallback.
- **Serverless Persistence:** Persistent multi-batch jobs on Vercel require a PostgreSQL `DATABASE_URL` (e.g., Supabase); without it, serverless instances fall back safely to ephemeral `/tmp` storage.
- **Deterministic NLP Scope:** Lexicon/rule-based calibration avoids mandatory cloud LLM API costs, though subtle figurative sarcasm without negative cues remains more challenging (`mixed` held-out recall `0.5429`).

---

## Original Academic Project

ReviewSense evolved from an earlier classical NLP customer review study focused on static scraping and TextBlob polarity scoring. All original deliverables—including the Jupyter notebook, PDF report, raw CSV dataset, visualizations, and original README—are permanently preserved untouched on the [`demo` branch](https://github.com/om67891/ReviewSense/tree/demo).

---

## Author

**Om Shrigiriwar**  
GitHub: [https://github.com/om67891](https://github.com/om67891)
