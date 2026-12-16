# ReviewSense 2.0 — Final Acceptance Matrix

**Release Status:** `LOCAL-VERIFIED / HOSTED-PENDING` (Amazon India direct pagination is `PARTIAL` due to `/ap/signin` gate without `ENRICHEDNOW_API_KEY`; live Docker Compose runtime pending Docker Desktop daemon start; hosted verification `BLOCKED` awaiting explicit deployment approval).

| Req ID | Requirement | Verification Test(s) | Status | Evidence / Notes |
|---|---|---|---|---|
| **REQ-01** | Strict local-only rule (zero Git writes, zero GitHub actions/APIs) | `git status -s`; `legacy/CHECKSUMS.json` | **PASS** | Zero commits, branches, pushes, `.git/` edits, or `.github/` files; 14 original root asset SHA-256 checksums unchanged |
| **REQ-02** | Legacy audit, baseline reproduction & preservation | `scripts/audit_legacy_baseline.py` | **PASS** | Reproduced 4.39 / 95-4-1 / 33-28-22 baseline; audited 7 defects (`86` canonical rows); anonymized fixture created |
| **REQ-03** | Live Flipkart (`flipkart.com`) review connector | `probe_c1_live.py`, `test_live_t03.py` | **PASS** | 90 distinct real reviews across 3 categories × 3 pages via SSR JSON; cache & error handling tested |
| **REQ-04** | Live Amazon India (`amazon.in`) review connector | `probe_c1_live.py`, `test_live_t03.py` | **PARTIAL** | 25 distinct real reviews across 3 categories via Playwright `/dp/`; page 2+ gated by `/ap/signin` (respected without bypass); `EnrichedNowAmazonAdapter` ready for `ENRICHEDNOW_API_KEY` |
| **REQ-05** | Canonical DB, Alembic, durable worker & `/api/v1/*` API | `test_api_integration_and_security.py` | **PASS** | Up/down migrations, idempotency, cancel, retry, stale-lock recovery, owner/guest isolation, CSV/PDF exports |
| **REQ-06** | Restrained neumorphic Next.js frontend (light/dark, WCAG AA, responsive) | `run_e2e_local.ps1`, `Neumorphic.test.tsx` | **PASS** | Passed Vitest (`4/4`), `tsc`, ESLint, `next build`, Playwright E2E + Axe at 1440/768/360px with screenshots |
| **REQ-07** | Advanced NLP, ABSA, stats, Compare & exports | `test_nlp_analytics_and_rag.py`, `evaluate_nlp_models.py` | **PASS** | Held-out `0.8115` macro-F1, `89.47%` aspect polarity accuracy, correlation n & p-values, bias-disclosed Compare |
| **REQ-08** | Evidence-grounded RAG, LangGraph routing & prompt-injection defense | `test_api_integration_and_security.py` | **PASS** | Hybrid search scoped to snapshot, citation verification strips out-of-scope IDs, deterministic fallback |
| **REQ-09** | Security, performance benchmarks & local Docker config | `benchmark_local.py`, `docker compose config -q` | **PASS (local) / PARTIAL (Docker daemon)** | Cached `p95 = 343.64 ms` on 5k rows; 0 secret hits; Docker Compose YAML valid (daemon stopped locally) |
| **REQ-10** | Hosted environment live connector & E2E verification | T10 hosted | **BLOCKED** | Requires separate explicit user deployment approval |
