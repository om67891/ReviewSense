<div align="center">
  <img src="frontend/src/app/icon.svg" width="56" height="56" alt="ReviewSense Logo" />
  <h1>ReviewSense</h1>
  <p><strong>Shop smarter. Buy with confidence.</strong></p>
  <p>
    Uncover what real shoppers love, dislike, and wish they knew before buying—through transparent sentiment analysis, feature-level breakdowns, and verifiable customer reviews.
  </p>

  <p>
    <img src="https://img.shields.io/badge/Next.js-15-0F172A?style=flat-square&logo=nextdotjs" alt="Next.js 15" />
    <img src="https://img.shields.io/badge/FastAPI-0.116-145343?style=flat-square&logo=fastapi" alt="FastAPI" />
    <img src="https://img.shields.io/badge/Python-3.12-1E3A5F?style=flat-square&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/PostgreSQL-pgvector-336791?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL" />
    <img src="https://img.shields.io/badge/Tailwind_CSS-3.4-0F766E?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
    <img src="https://img.shields.io/badge/Deploy-Vercel_Ready-111827?style=flat-square&logo=vercel" alt="Vercel Ready" />
  </p>
</div>

---

## Live Demo

> **Deployment status:** Production deployment to Vercel is pending manual repository import from the `main` branch (`vercel.json` and dual Next.js + Python Serverless routing are pre-configured; see [`docs/VERCEL_DEPLOYMENT_GUIDE.md`](docs/VERCEL_DEPLOYMENT_GUIDE.md)). No public URL is active yet.

---

## About ReviewSense

Star averages hide the truth behind thousands of mixed product reviews. A `4.3 ★` phone might have an outstanding screen and poor battery drain, while a `4.1 ★` jacket might consistently run a size small.

**ReviewSense** reads customer reviews across major Indian e-commerce stores (or your own CSV/text exports), separates repeated or low-information entries, scores genuine buyer sentiment, extracts feature-specific praise and complaints (camera, battery, fabric fit, build quality, delivery), and links every insight directly back to original verified buyer reviews. Small or incomplete review samples are always clearly disclosed so shoppers are never misled by weak evidence.

---

## Homepage Experience

Paste a product link, choose a marketplace, set your target review count, or explore the preloaded smartphone report directly from the homepage without creating an account.

![ReviewSense Desktop Homepage](docs/screenshots/homepage.png)

---

## Key Features

- **Direct URL & Marketplace Analysis** — Paste product links from Indian e-commerce platforms and pick target collection sizes (`100` to `10,000+` via resumable batches).
- **Resumable Batch Processing** — Checkpoint-driven execution pauses, resumes, retries, and persists collected reviews safely within serverless time budgets.
- **Calibrated Sentiment & Sarcasm Handling** — Hybrid scoring combining star ratings, VADER, TextBlob, domain lexicon cues, negation, and rating-text disagreement checks (`Positive`, `Mixed`, `Neutral`, `Negative`).
- **Aspect-Based Feature Analytics** — Automatically scores 14+ real buyer topics (battery & charging, camera, display, performance, sound quality, sizing & fit, fabric quality, value for money, packaging & delivery).
- **Evidence-Grounded Supporting Reviews** — Filter by star rating, sentiment, topic, language, or verified purchase status, and search reviews by natural-language questions via TF-IDF + BM25 hybrid retrieval.
- **Side-by-Side Product Comparison** — Compare 2 to 4 products across rating, sentiment share, and overlapping features with automatic warnings for cross-store differences or sample-size imbalance.
- **CSV / TXT Import & Export** — Analyze custom review files locally with flexible column mapping, and download structured CSV datasets or PDF summary reports.
- **Sample Transparency** — Prominent indicators distinguish Verified Anonymized Demo samples, live storefront captures, and partial/small samples (`< 50` reviews) instead of fabricating false confidence.

---

## Supported Marketplaces

Live e-commerce accessibility varies across Indian retail storefronts due to anti-bot controls and authenticated pagination. ReviewSense reports exact capabilities transparently per platform:

| Marketplace | Direct Product Link | Multi-Page Collection | Current Verified Status | Recommended Input |
| :--- | :---: | :---: | :--- | :--- |
| **Flipkart** | Yes | Page 1+ HTML extraction | **Working** — extracts product metadata, verified badges, and reviews where present in public HTML | Product URL or CSV upload |
| **Myntra** | Yes | JSON & API hydration | **Working** — retrieves public product details and initial buyer reviews | Product URL or CSV upload |
| **Amazon India** | Partial | Gated past Page 1 | **Restricted** — public SSR product details work; paginated reviews trigger Amazon sign-in / CAPTCHA walls | Product URL (page preview), optional licensed API key, or CSV import |
| **Meesho** | Blocked | Anti-bot protected | **Restricted (HTTP 403)** — direct server scraping blocked by Akamai bot protection | CSV upload or raw review paste |
| **CSV / TXT Upload** | Universal | Unlimited (up to `50,000` rows) | **Fully Supported** — works reliably for any marketplace or offline dataset | `.csv`, `.txt`, or pasted review text |

> Optional licensed collection keys (`ENRICHEDNOW_API_KEY`, `SCRAPPA_API_KEY`, `UPSCRAPE_API_KEY`, `APIFY_API_TOKEN`) can be configured server-side in `.env` when licensed high-volume scraping is needed.

---

## How ReviewSense Works

```
Product URL / CSV ─▶ Collection & Import ─▶ Cleaning & Deduplication ─▶ Hybrid NLP & ABSA ─▶ Insights & Evidence
```

1. **Collect or Import** — Fetches public product metadata and buyer reviews incrementally via checkpointed batches, or parses user-uploaded CSV/TXT review datasets.
2. **Clean & Validate** — Deduplicates near-identical entries, flags ultra-short or suspicious spam fragments, preserves verified-buyer flags, and tracks rejected rows separately from valid samples.
3. **Score Sentiment & Extract Features** — Computes calibrated sentiment scores, detects praise vs complaint mismatches against star ratings, and maps review clauses to product aspects with supporting text spans.
4. **Explore & Export** — Renders interactive sentiment charts, ranked buyer strengths and complaints, searchable supporting quotes, multi-product comparisons, and downloadable CSV/PDF reports.

---

## Product Analysis Results

Real-time summary view showing verified sample metadata, star distribution, sentiment donut breakdown, feature performance bars, key praises, recurring complaints, and CSV/PDF export actions.

![ReviewSense Product Analysis Results](docs/screenshots/results.png)

*More state-specific captures (full-page results, dark mode, expanded analytics, and resumable batch progress) are available in the [Screenshot Gallery](docs/SCREENSHOT_GALLERY.md).*

---

## Supporting Reviews & Product Comparison

### Supporting Review Explorer

Inspect original buyer reviews with aspect tags, verified purchase badges, rating filters, and keyword/semantic search.

![ReviewSense Supporting Review Explorer](docs/screenshots/reviews.png)

### Side-by-Side Product Comparison

Evaluate competing products across shared topics and sample sizes with built-in warnings when comparing mismatched review counts or different storefronts.

![ReviewSense Product Comparison](docs/screenshots/compare.png)

---

## Mobile Experience

Clean mobile-first interface built without horizontal overflow, featuring two-column marketplace selection, touch-friendly controls, collapsible navigation, and stacked analytics cards.

<p align="center">
  <img src="docs/screenshots/mobile-home.png" width="42%" alt="ReviewSense Mobile Homepage" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="docs/screenshots/mobile-results.png" width="42%" alt="ReviewSense Mobile Analysis Results" />
</p>

<p align="center">
  <em>Mobile homepage selector (left) and mobile sentiment &amp; feature breakdown (right) captured at 390px width.</em>
</p>

---

## System Architecture

```mermaid
flowchart LR
    UI["Next.js 15 Frontend<br/>React 19 · Tailwind CSS · Recharts"] -->|/api/v1/*| API["FastAPI Serverless API<br/>Auth · Rate Limits · SSRF Guard"]
    API --> JOBS["Checkpointed Batch Engine<br/>Step / Pause / Resume · State DB"]
    JOBS --> SRC["Source Connectors & Importer<br/>Flipkart · Myntra · Amazon.in · CSV"]
    JOBS --> NLP["Hybrid NLP & Retrieval Engine<br/>Calibrated Sentiment · 14-Topic ABSA · TF-IDF/BM25"]
    NLP --> DB[("PostgreSQL (pgvector) / SQLite<br/>Products · Runs · Reviews · Snapshots")]
    API --> EXP["Report & Comparison Services<br/>CSV Export · ReportLab PDF · Optional LLM Summary"]
    API --> DB
```

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js `15.5`, React `19.0`, TypeScript `5.8`, Tailwind CSS `3.4`, Recharts `2.15`, Lucide React |
| **Backend API** | FastAPI `0.116`, Pydantic `2.13`, Uvicorn `0.35`, SQLAlchemy `2.0`, Alembic `1.15`, ReportLab `4.3` |
| **NLP & Retrieval** | VADER Sentiment `3.3`, TextBlob `0.19`, Calibrated Domain Scorer, 14-Aspect Extractor, TF-IDF + BM25 Search |
| **Database** | PostgreSQL (`psycopg2-binary` + `pgvector`) for production; SQLite for zero-config local development |
| **Testing & QA** | Pytest, Vitest `3.2`, ESLint `9` (`--max-warnings=0`), Playwright `1.66`, Axe WCAG 2.0 AA |
| **Deployment** | Vercel (`vercel.json` routing Next.js frontend + FastAPI Python Serverless backend without mandatory Docker) |

---

## Installation & Local Setup

Docker is **not** required for local development.

### 1. Clone the Repository

```bash
git clone https://github.com/om67891/ReviewSense.git
cd ReviewSense
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

### 3. Backend Setup (FastAPI + SQLite)

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment and install dependencies:

- **macOS / Linux:** `source .venv/bin/activate`
- **Windows PowerShell:** `.\.venv\Scripts\Activate.ps1`

```bash
pip install -r requirements.txt -r requirements-dev.txt
alembic upgrade head
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The backend seeds the verified anonymized sample product on startup when `DEMO_SEED_ON_STARTUP=true` and serves OpenAPI docs at `http://127.0.0.1:8000/docs`.

### 4. Frontend Setup (Next.js)

Open a second terminal in `frontend/`:

```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:3000` in your browser. All `/api/v1/*` and `/health` requests automatically proxy to `http://127.0.0.1:8000`.

---

## Environment Variables

Copy [`.env.example`](.env.example) to `.env` for local overrides. Never commit real credentials.

| Variable | Default / Example | Purpose |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `development` | Runtime environment (`development` or `production`) |
| `DATABASE_URL` | `sqlite:///./reviewsense_local.db` | PostgreSQL connection string (`postgresql+psycopg2://...`) for production or SQLite locally |
| `JWT_SECRET_KEY` | `replace-with-strong-random-32-plus-byte-secret` | Signing key for optional account authentication |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Allowed frontend origins |
| `MAX_REVIEWS_PER_RUN` | `50000` | Upper bound for batch analysis jobs |
| `BATCH_PAGE_BUDGET` | `3` | Pages fetched per checkpoint step within serverless timeouts |
| `BATCH_TIME_BUDGET_SECONDS` | `20.0` | Per-step execution budget for resumable runs |
| `DEMO_SEED_ON_STARTUP` | `true` | Seeds the 30-review verified anonymized sample product on fresh DBs |
| `EMBEDDED_WORKER` | `true` | Enables local background run execution when running Uvicorn |
| `LLM_API_KEY` | *(empty)* | Optional OpenAI-compatible or Gemini key for grounded review summaries |
| `ENRICHEDNOW_API_KEY` / `SCRAPPA_API_KEY` / `UPSCRAPE_API_KEY` / `APIFY_API_TOKEN` | *(empty)* | Optional licensed marketplace scraping API credentials |

---

## Project Structure

```text
ReviewSense/
├── backend/
│   ├── alembic.ini                 # Database migration config
│   ├── main.py                     # FastAPI serverless entrypoint
│   ├── requirements.txt            # Lean Vercel runtime dependencies (~124.5 MB installed)
│   ├── requirements-dev.txt        # Local testing & ML evaluation dependencies
│   ├── app/
│   │   ├── api/                    # REST routes, auth, exports, rate limits
│   │   ├── core/                   # Settings, security, SSRF validation
│   │   ├── db/                     # SQLAlchemy models, migrations, demo seeder
│   │   ├── jobs/                   # Checkpointed batch runner & progress tracking
│   │   ├── nlp/                    # Hybrid sentiment scorer & 14-topic ABSA engine
│   │   ├── rag/                    # TF-IDF + BM25 evidence retrieval & grounded Q&A
│   │   └── sources/                # Flipkart, Myntra, Amazon.in, Meesho & CSV connectors
│   └── tests/                      # API, SSRF, NLP, and live marketplace test suites
├── frontend/
│   ├── src/
│   │   ├── app/                    # Next.js App Router pages (/, /workspace, /copilot, /settings)
│   │   ├── components/             # Header, Logo, ThemeProvider, design primitives
│   │   ├── features/workspace/     # Analyze, Results, ReviewExplorer, Compare panels
│   │   └── lib/                    # Typed API client & filter state utilities
│   └── tests/                      # Vitest unit tests & Playwright E2E/accessibility suite
├── docs/
│   ├── screenshots/                # Focused UI captures & gallery assets
│   └── ...                         # Architecture, NLP benchmark, deployment & limitation docs
├── scripts/                        # Reproducible NLP eval & throughput benchmarks
├── .env.example                    # Safe environment variable template
└── vercel.json                     # Next.js + Python Serverless routing configuration
```

---

## Testing & Verified Performance

ReviewSense cleanly separates **verified automated test & synthetic benchmark results** from **real-world live marketplace collection behavior**.

### Automated Verification

| Check | Scope & Outcome | Reproducible Command |
| :--- | :--- | :--- |
| **Backend Non-Live Suite** | `41 passed` (API integration, SSRF protection, CSV import, NLP, analytics, exports) | `pytest tests -m "not live"` *(in `backend/`)* |
| **Frontend Static Checks** | TypeScript `tsc --noEmit` & ESLint `--max-warnings=0`: `0 errors`, `0 warnings` | `npm run typecheck && npm run lint` *(in `frontend/`)* |
| **Frontend Unit & Build** | `4/4` Vitest unit suites passing; Next.js production build (`8/8` routes) passing | `npm test && npm run build` *(in `frontend/`)* |
| **Cross-Browser E2E & WCAG** | `0` console/5xx errors, `0px` horizontal overflow (`320px`–`1920px`), `0` critical/serious Axe WCAG 2.0 AA issues across Edge & Chromium | `npx playwright test` *(in `frontend/`)* |

### Held-Out NLP Benchmark (`N = 160` held-out of `220` reviews / `271` aspect annotations)

Measured via [`scripts/evaluate_nlp_models.py`](scripts/evaluate_nlp_models.py):

| Pipeline | Held-Out Accuracy | Held-Out Macro-F1 |
| :--- | :---: | :---: |
| **ReviewSense Calibrated Hybrid** | **76.25%** | **0.7525** |
| VADER Baseline | 57.50% | 0.4858 |
| TextBlob Baseline | 51.25% | 0.4316 |

- **Aspect-Based Sentiment Extraction:** Mention detection F1 **`0.9021`**; aspect polarity accuracy **`0.7929`**.

### Synthetic Scale Throughput Benchmark

Measured locally on SQLite via [`scripts/benchmark_local.py`](scripts/benchmark_local.py) *(synthetic dataset ingestion & NLP scoring — not live storefront scraping speed)*:

| Dataset Scale | End-to-End Ingestion & NLP Time | Process Peak RSS |
| :---: | :---: | :---: |
| `100` reviews | `2.79s` | `8.5 MB` |
| `1,000` reviews | `24.63s` | `31.0 MB` |
| `5,000` reviews | `121.78s` | `129.6 MB` |
| `10,000` reviews | `208.48s` | `247.4 MB` |

- Cached metrics endpoint latency at `10,000` reviews: **`127.63 ms` p50** / **`177.68 ms` p95**.

---

## Known Limitations

- **Amazon India & Meesho Anti-Bot Controls:** Unauthenticated scraping of paginated Amazon India reviews encounters sign-in/CAPTCHA walls beyond Page 1 preview, and Meesho blocks headless/HTTP requests (`403 Forbidden`) via Akamai Bot Manager. CSV/TXT import serves as the dependable fallback for full datasets.
- **Flipkart SSR Coverage:** Unauthenticated collection reads publicly embedded review data from product/review pages without bypassing login flows; deep multi-page collection depends on storefront markup availability.
- **Stateless Serverless Persistence:** Deploying on Vercel requires an external PostgreSQL database (`DATABASE_URL`). Local SQLite files do not persist across serverless cold starts.
- **Optional LLM Summaries:** Extractive TF-IDF + BM25 grounded summaries work fully offline without external keys; generative prose refinement activates only when `LLM_API_KEY` is configured.

For detailed operational notes, see [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md).

---

## Original Academic Project

ReviewSense evolved from an earlier academic NLP notebook comparing VADER and TextBlob review sentiment distributions on static CSV data. The original notebook, report, dataset, and charts are preserved untouched in the [`demo`](https://github.com/om67891/ReviewSense/tree/demo) branch.

---

## Author

**Om Shrigiriwar**
GitHub: [https://github.com/om67891](https://github.com/om67891)
