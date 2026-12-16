# ReviewSense 2.0 — Architecture & Engineering Decisions

All routine implementation decisions are documented here with rationale and trade-offs.

| ID | Date | Area | Decision | Rationale & Trade-offs |
|---|---|---|---|---|
| **DEC-001** | 2026-12-15 | Git & Workspace | Strictly read-only Git usage; track changes via `legacy/CHECKSUMS.json` and `docs/PROGRESS.md`. | Enforces the mandatory local-only contract without touching `.git/`, remotes, or CI. |
| **DEC-002** | 2026-12-15 | Legacy Preservation | Copy all original assets into `legacy/` with SHA-256 verification; keep root files intact. | Guarantees zero alteration to original academic deliverables while providing an isolated baseline. |
| **DEC-003** | 2026-12-15 | Legacy Defect Policy | Quarantine fractional individual ratings (e.g., `4.3` on integer-star platforms) rather than rounding or dropping silently. | In `redmi_note14_reviews.csv`, rows at indices `0, 10, ..., 90` captured Flipkart's `4.3` header rating, shifting all subsequent ratings on each 10-review page. Quarantining preserves auditability without fabricating integer stars. |
| **DEC-004** | 2026-12-15 | Database & Queue | Use PostgreSQL (+ `pgvector` extension) with a DB-backed durable job queue (`FOR UPDATE SKIP LOCKED` / lease + heartbeat) in a dedicated worker process. | Avoids extra Redis operational overhead for local/single-worker deployments while remaining 100% durable across restarts and Supabase-compatible. |
| **DEC-005** | 2026-12-15 | PII & Privacy | Strip reviewer display names from public demo exports, UI, and LLM prompts; store only anonymized/redacted reviewer label or omit personal identity in new ingestions. | Protects personal privacy while preserving the untouched original CSV in `legacy/`. |
| **DEC-006** | 2026-12-15 | LLM & Cost Guardrails | Design all analytics deterministically first; support configurable Gemini-compatible LLM via backend env key with strict token caps, caching, and a deterministic non-LLM fallback. | Ensures the app works reliably with zero paid API dependency and never hallucinates numeric metrics. |
| **DEC-007** | 2026-12-15 | Connector Architecture | Define `ReviewSource` ABC with pluggable `SourceAdapter` strategies (documented API/provider adapter + direct permitted HTML/Playwright adapter) behind strict SSRF/allowlist/rate-limit/circuit-breaker guards. | Decouples scraping/API transport from domain normalization, storage, and UI. |
