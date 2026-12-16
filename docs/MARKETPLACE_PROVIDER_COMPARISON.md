# Marketplace Connector Feasibility & Architecture Comparison

## Verified Live Behavior (Tested Across Multiple Product Categories)

| Storefront | HTTP Transport / Extraction Path | Pagination Verified | Vercel Serverless Compatible? | Honest Limitations |
| --- | --- | --- | --- | --- |
| **Flipkart** (`flipkart.com`) | `httpx` SSR HTML parsing `window.__INITIAL_STATE__` + DOM fallback (`DirectFlipkartAdapter`) | Yes (`?page=N`, ~10 reviews/page across 3 categories) | **Yes** (pure `httpx` + BS4/lxml) | Occasional transient HTTP 500 on deeper pages (`page >= 4` observed once on `MOBH89EKJNVD8N2Y`), handled gracefully via partial retention (`httpx.HTTPError` catch). |
| **Myntra** (`myntra.com`) | `httpx` SSR `window.__myx` session cookie bootstrap + `/gateway/v1/reviews/product/{id}` JSON (`DirectMyntraAdapter`) | Yes (`20` reviews/page tested up to `page=25` / 500+ offset) | **Yes** (pure `httpx`) | Direct gateway call without prior storefront page cookie gets `401/403`; adapter handles session cookie bootstrap cleanly. Rating-only reviews without text (`empty_text`) are quarantined cleanly. |
| **Amazon India** (`amazon.in`) | Local ordinary Playwright on `/dp/<ASIN>` for Page 1 (`8–9` reviews); `DirectAmazonIndiaAdapter`; optional `ENRICHEDNOW_API_KEY` | No (Page 2+ `/product-reviews/` redirects to `/ap/signin`) | **Limited without key** (raw `httpx` gets anti-bot gate on Amazon without `ENRICHEDNOW_API_KEY`) | Clearly surfaced in UI as `Page 1 preview` locally / requires `ENRICHEDNOW_API_KEY` for cloud pagination. Never bypasses sign-in or CAPTCHAs. |
| **Meesho** (`meesho.com`) | `DirectMeeshoAdapter` (`httpx`); optional `UPSCRAPE_API_KEY` / `APIFY_API_TOKEN` | Blocked unauthenticated (`HTTP 403` Akamai Edge WAF) | **Requires licensed provider key** | Public `httpx` and Playwright both receive `HTTP 403` Akamai WAF (`edgesuite.net`). UI discloses limitation honestly and directs users to CSV / Paste import when unconfigured. |

## Security Controls Applied Across All 4 Connectors
- Strict HTTPS-only scheme & domain allowlists in `backend/app/core/ssrf.py`.
- Short-link hop-by-hop validation rejecting private/loopback/link-local/metadata IPs (`127.0.0.1`, `169.254.169.254`, `::1`).
- Marketplace mismatch validation (`expected_marketplace` rejects pasting one store's link while another card is selected).
- Image preview URL allowlist (`validate_public_image_url`) blocking untrusted third-party image origins from SSR payloads.
- Token-bucket per-domain rate limiting, exponential backoff retries, circuit breakers, and 15-minute TTL response caching (`backend/app/core/resilience.py`).
