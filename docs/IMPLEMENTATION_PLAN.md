# ReviewSense 2.0 — Implementation Plan

## 1. Mission & Non-Negotiable Constraints
Transform the legacy classical-NLP Redmi Note 14 Pro notebook into **ReviewSense 2.0**, a production-oriented, product-independent customer feedback intelligence platform with:
- **Strict Local-Only Rule**: Zero Git writes (`commit`, `branch`, `push`, `pull`, `tag`, `.git/` edits, GitHub Actions, or remote repo integrations). Local file inventory and SHA-256 checksums track integrity.
- **Mandatory Live Review Sources (Checkpoint 1 Hard Gate)**: Both **Amazon India (`amazon.in`)** and **Flipkart (`flipkart.com`)** must be verified with real review records before heavy frontend investment. If access is blocked or requires missing credentials/approval, record `BLOCKED` honestly without fabricating live data.
- **Preserved Legacy Assets**: Original notebook, CSV, PDF report, README, and 10 PNG charts preserved untouched in root and copied with verified SHA-256 checksums into `legacy/`.
- **Restrained Neumorphic SaaS UI**: Next.js (App Router) + TypeScript + Tailwind + shadcn/ui + Recharts + Lucide icons, light `#EEF2F6` / `#F1F4F8` and dark `#101722` / `#182230`, WCAG 2.2 AA contrast, responsive at `360px`, `768px`, `1440px`.
- **Canonical Backend & Durable Jobs**: FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic + PostgreSQL (+ `pgvector` when semantic search is added) + DB-backed durable job queue with worker execution, idempotency, rate limits, circuit breakers, and strict SSRF protections.
- **Evidence-Grounded AI & NLP**: TextBlob + VADER + pretrained transformer/multilingual comparison on an anonymized labeled evaluation set; deterministic analytics tools; hybrid keyword + vector RAG with strict review/product/snapshot scoping, prompt-injection defense, and LangGraph query routing.

## 2. Checkpoints & Execution Sequence
| Checkpoint | Scope | Gate / Exit Criteria |
|---|---|---|
| **C0** | Legacy audit & planning | Legacy assets archived in `legacy/` with SHA-256 checksums; audit table, baseline reproduction, corrected metrics report, anonymized regression fixture, and `docs/` initialized. |
| **C1** | Live Amazon India & Flipkart acquisition (HARD GATE) | `ReviewSource` interface + `AmazonIndiaSource` & `FlipkartSource` with SSRF protection, provider/direct doc evaluation, rate limits, circuit breakers; test ≥3 valid URLs across ≥2 categories per marketplace (target 30 reviews, ≥2 pages); test invalid URLs, zero reviews, duplicate pages, 403/429/5xx/timeout; mark `PASS`/`PARTIAL`/`BLOCKED` with evidence. |
| **C2** | Canonical data model, durable jobs & baseline API | PostgreSQL + Alembic migrations (`Product`, `Review`, `AnalysisSnapshot`, `AnalysisRun`, `AspectResult`, `SentimentResult`, `Embedding`, `Comparison`, `User`); DB-backed worker; all `/api/v1/*` endpoints; quality panel metrics; T02 + T04 tests. |
| **C3** | Neumorphic responsive frontend & deterministic dashboard | Landing, New Analysis, Workspace Overview, Review Explorer, Feature Analytics, Settings; light/dark theme; 360/768/1440px responsive; live vs demo badges; zero decorative buttons. |
| **C4** | Advanced NLP, aspect evaluation, comparisons & reports | TextBlob/VADER/pretrained eval on anonymized labeled set; phrase-level aspect sentiment; statistical correlation suite with p-values/sample sizes; side-by-side Compare; CSV (formula-safe) & PDF exports. |
| **C5** | Evidence-grounded RAG, LangGraph routing & auth/history | Hybrid keyword + pgvector retrieval; citation verification; prompt injection defense; non-LLM fallback; compact LangGraph router; guest demo + owner-scoped auth & Reports/History. |
| **C6** | Security, performance, browser E2E & local Docker | T01–T10 test execution; axe accessibility audit; Playwright cross-viewport screenshots; benchmark 100/1k/5k; Docker Compose local production stack (`LOCAL-VERIFIED / HOSTED-PENDING`). |
| **C7** | Documentation & portfolio proof | Complete `README.md`, architecture diagram, OpenAPI docs, licensing/cost notes, acceptance matrix, and final handoff report. |

## 3. Repository Layout
```text
ReviewSense/
├── backend/
│   ├── app/
│   │   ├── api/          # Versioned FastAPI routers (/api/v1/*, /health, /ready)
│   │   ├── core/         # Config, security, SSRF, rate limits, logging, request IDs
│   │   ├── db/           # SQLAlchemy models, session, Alembic migrations
│   │   ├── schemas/      # Pydantic request/response contracts
│   │   ├── sources/      # ReviewSource interface, AmazonIndiaSource, FlipkartSource, adapters
│   │   ├── services/     # Ingestion orchestration, quality gates, exports, auth
│   │   ├── jobs/         # Durable DB-backed job queue & worker loop
│   │   ├── nlp/          # Cleaning, lang detect, TextBlob/VADER/model, ABSA, eval
│   │   ├── analytics/    # Deterministic stats, correlations, aspect matrices, comparisons
│   │   └── rag/          # Chunking/indexing, hybrid search, citation verifier, LangGraph
│   └── tests/            # unit, contract, integration, nlp_eval, security, perf, live
├── frontend/
│   └── src/              # Next.js App Router, neumorphic components, API client, Playwright E2E
├── legacy/               # Untouched checksum-verified copies + CHECKSUMS.json
├── docs/                 # Plans, decisions, progress ledger, audit, QA plans/results/evidence
├── scripts/              # Local QA, baseline audit, seed, benchmark scripts
├── docker-compose.yml
├── .env.example
└── README.md
```
