# Final Release Report — ReviewSense

## 1. Local Build vs Deployment Readiness Classification

- **Local Consumer Build & Functional QA (`T01`–`T09`):** **PASS** (within documented Amazon India & Meesho access boundaries and pre-patch live T03 timestamp noted below).
- **Live Cloud Hosted Deployment (`T10` / Vercel CLI):** **PENDING OWNER EXECUTION** — `.env.example`, `vercel.json`, `.vercelignore`, `backend/main.py`, lean `backend/requirements.txt` (~`124.5 MB` runtime footprint), and conditional `frontend/next.config.ts` are complete and verified locally; public deployment and live account linking are intentionally left for you to run manually via Vercel CLI.

---

## 2. Visual Prototype Selection & UI/UX Transformation

We evaluated two layout directions against your three reference mockups and Section 02 requirements:
- **Evaluated Candidates:** (A) Two-column editorial landing with sample sidebar card (`01-landing-desktop.png` from prior pass) vs (B) **Compact Product-First Search Layout** (`Shop smarter. Buy with confidence.` + studio product showcase + immediate `"Where are you shopping?"` 4-marketplace bar, URL box, review count selector, `"Analyze product →"` CTA above the fold).
- **Selected Direction:** **Compact Product-First Search Layout (B)**. Rationale: places the real shopping tool immediately above the fold without sample-card distractions, scales effortlessly into a `2x2` phone marketplace selector at `320px`–`430px`, preserves white canvas (`#FFFFFF`) and forest green/deep teal (`#145343` / `#152D28`) clarity, eliminates decorative AI gradient noise, and exposes `"What customers think"` donut + `"How does it perform?"` horizontal bars directly on `/workspace?tab=results`.
- **Navigation Structure:** Consolidated top header ([`Header.tsx`](file:///c:/Users/spyte/Desktop/ReviewSense/frontend/src/components/Header.tsx)) to `Home`, `Analyze`, `Results`, `Reviews`, `Compare`, with a header dark-mode toggle and collapsible mobile hamburger menu drawer. Stale links `/copilot` and `/settings` safely redirect to `/workspace?tab=results` and `/workspace?tab=analyze`.

---

## 3. Critical Defects & Root Causes Resolved

1. **5G Phone Model & Hang Aspect Misclassification (`backend/app/nlp/pipeline.py`):**
   - *Root cause:* Bare `"5g"` matched `"vivo T4 Lite 5G hang problem"`, mapping `"5G"` inside a product name under `connectivity` while missing `"hang problem"` phrasing.
   - *Fix:* Replaced bare `"5g"` with explicit connectivity indicators (`"5g network"`, `"5g signal"`, `"5g speed"`, `"5g connectivity"`, `"5g issue"`, `"5g drop"`, `"no 5g"`) and added `"hang problem"` under `performance`. Verified via regression test `test_5g_model_name_and_hang_classify_performance_not_connectivity`.
2. **`"Could be way better"` Mismatch & Lexicon Coverage (`backend/app/nlp/pipeline.py`):**
   - *Root cause:* Idiomatic phrasing (`"Could be way better"`) + `"blurry"` / `"drains"` were absent from domain negative lexicons, causing high-star negative reviews to score neutral/positive instead of `negative` with `rating_disagreement=True`.
   - *Fix:* Added `NEGATIVE_IDIOM_RE` and expanded negative domain cues (`blurry`, `drains`, `sluggish`, `weak`, `crushed`, etc.), lifting held-out Calibrated Hybrid Macro-F1 from `0.7365` to **`0.7525`** (dev Macro-F1 **`0.8079`**) while preserving source star ratings and flagging `rating_disagreement=True`.
3. **Verified Buyers vs Valid Reviews Count Distinction (`backend/app/analytics/metrics.py`, `frontend/src/features/workspace/ResultsPanel.tsx`):**
   - Separated `kpis.analyzed_reviews` from `kpis.verified_buyer_count` and explicitly labeled `"Based on N analyzed reviews · V confirmed verified buyers"` rather than mislabeling all valid rows as verified buyers.
4. **Partial Collection Progress Accuracy (`backend/app/services/ingestion.py`):**
   - Fixed completion handling so retrieving fewer than `requested_limit` (e.g., `30 of 100`) sets proportional `progress_pct` (`min(99, round(100 * analyzed / requested))`) and explicitly distinguishes `"target reached"` from `"processing finished: collected X of Y requested reviews"`.
5. **Product Image Extraction on Flipkart HTML (`backend/app/sources/flipkart.py`) & CompareThumbnails (`frontend/src/features/workspace/ComparePanel.tsx`):**
   - Added validated `img.DByuf4` / `og:image` fallback in `parse_flipkart_product_html` and product photo thumbnails inside `ComparePanel`.
6. **Axe WCAG 2.0 AA ARIA Role Fix (`ResultsPanel.tsx`):**
   - Added `role="img"` on `<StarRow />` (`aria-label` on `<span>`) caught during Edge Playwright Axe scan.

---

## 4. Visual Artifacts

Screenshots captured from live Next.js + FastAPI servers in `docs/screenshots/final/`:
- [`01-landing-desktop.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/01-landing-desktop.png) — Desktop `1440px` Homepage above-the-fold analyzer
- [`02-results-desktop.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/02-results-desktop.png) — Desktop `1440px` Results (`What customers think` donut + `How does it perform?` bars + complaints)
- [`03-reviews-desktop.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/03-reviews-desktop.png) — Desktop `1440px` Supporting Reviews Explorer
- [`04-analyze-desktop.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/04-analyze-desktop.png) — Desktop `1440px` Dedicated Analyze workflow
- [`05-compare-desktop.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/05-compare-desktop.png) — Desktop `1440px` Product Comparison
- [`06-analyze-dark.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/06-analyze-dark.png) — Desktop `1440px` Forest-Dark theme
- [`07-landing-mobile-390.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/07-landing-mobile-390.png) — Mobile `390px` `2x2` store cards + collapsible menu
- [`09-results-mobile-390.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/09-results-mobile-390.png) — Mobile `390px` responsive Results screen
- [`10-results-tablet-768.png`](file:///c:/Users/spyte/Desktop/ReviewSense/docs/screenshots/final/10-results-tablet-768.png) — Tablet `768px` Results screen
