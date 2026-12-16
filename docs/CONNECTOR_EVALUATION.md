# Marketplace Connector Evaluation — ReviewSense

## Runtime Matrix & Honest Status

| Storefront | Adapter (`backend/app/sources/`) | Status Badge | Auth / Key Required | Pagination & Volume Observed | Serverless Compatible? |
| --- | --- | --- | --- | --- | --- |
| **Flipkart** (`flipkart.com`) | `DirectFlipkartAdapter` (`flipkart.py`) | **Live ready** | None | `~10` reviews/page across 3 tested categories via `window.__INITIAL_STATE__` + DOM fallback; graceful partial retention if deeper pages return transient HTTP 500. | **Yes** (`httpx` + `bs4`/`lxml`) |
| **Myntra** (`myntra.com`) | `DirectMyntraAdapter` (`myntra.py`), optional `ApifyMyntraAdapter` | **Live ready** | None direct (`APIFY_API_TOKEN` optional) | `20` reviews/page verified up to `page=25` (`500+` offset) via SSR `window.__myx` session cookie + `/gateway/v1/reviews/product/{id}`; empty rating-only entries quarantined cleanly. | **Yes** (`httpx`) |
| **Amazon India** (`amazon.in`) | `DirectAmazonIndiaAdapter` (`amazon_india.py`), optional `EnrichedNowAdapter` / `ScrappaAdapter` | **Page 1 preview (local)** | None for local Page 1 (`/dp/<ASIN>`); `ENRICHEDNOW_API_KEY` or `SCRAPPA_API_KEY` for cloud pagination | `8–9` Page 1 reviews locally via Playwright; Page 2+ `/product-reviews/` gates behind `/ap/signin`; raw `httpx` hits bot interstitial without an authorized provider key. | **Limited without provider key** |
| **Meesho** (`meesho.com`) | `DirectMeeshoAdapter` (`meesho.py`), optional `UpscrapeMeeshoAdapter` | **CSV / Paste only (direct blocked)** | `UPSCRAPE_API_KEY` or `APIFY_API_TOKEN` for live provider | Direct HTTP & Playwright both return `HTTP 403` Akamai Edge WAF (`edgesuite.net`). Surfacing honest restriction + directing to CSV/Paste import. | **Blocked direct without provider key** |

## Safety, Normalization & Resumability Controls
- **Same-Container Alignment:** Reviews, star ratings, titles, dates, helpful votes, and verified-buyer status are extracted from the same record/container, eliminating legacy aggregate rating leaks (`4.3` header rows).
- **Verified Buyers vs Valid Reviews:** Confirmed `certifiedBuyer === true` (Flipkart), buyer-tied Gateway reviews (Myntra), and Amazon verified badges map to `verified_purchase="true"`; unknown or imported rows retain `"unknown"` instead of inflating verified-buyer claims.
- **SSRF & Image Safety:** `detect_and_canonicalize_url(..., expected_marketplace=...)` enforces store matching and HTTPS domain allowlists; `validate_public_image_url(...)` restricts product photos strictly to official marketplace CDN domains (`flixcart.com`, `myntassets.com`, `media-amazon.com`, `meesho.com`, etc.).
- **Durable Batching (`execute_batch_step`):** Persists batches of `batch_page_budget=3` pages (`20s` time ceiling), saving `current_page`, `next_cursor`, `current_batch`, `stop_reason`, and hash deduplication across `/step`, `/pause`, `/resume`, and server restarts.
