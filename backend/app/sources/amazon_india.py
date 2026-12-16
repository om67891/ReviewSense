"""Amazon India (amazon.in) ReviewSource connector and interchangeable adapters."""

from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import urlencode

import httpx
from bs4 import BeautifulSoup

from app.core.resilience import (
    AccessRestrictedError,
    CircuitBreaker,
    CircuitOpenError,
    QuotaExhaustedError,
    RateLimitedError,
    TokenBucketRateLimiter,
    TTLCache,
    execute_with_resilience,
)
from app.core.ssrf import (
    ALLOWED_SHORTLINK_HOSTS,
    CanonicalProductURL,
    canonicalize_amazon_in_url,
    resolve_shortlink_safely,
    validate_host_and_ip,
    validate_public_image_url,
)
from app.sources.base import (
    NormalizedReview,
    ProductMetadata,
    ReviewPageResult,
    ReviewSource,
    SourceAdapter,
    SourceHealth,
    clean_review_text_preserving_signals,
    compute_content_hash,
    detect_challenge_or_login,
    parse_integer_star_rating,
    utc_now_iso,
)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}


def parse_amazon_product_html(html_text: str, canonical: CanonicalProductURL) -> ProductMetadata:
    """Extract product metadata from an Amazon India product or reviews HTML page."""
    soup = BeautifulSoup(html_text, "lxml")

    title_el = (
        soup.select_one("#productTitle")
        or soup.select_one("a[data-hook='product-link']")
        or soup.select_one("h1.a-size-large")
    )
    title = title_el.get_text(" ", strip=True) if title_el else None

    brand_el = soup.select_one("#bylineInfo") or soup.select_one("a[data-hook='cr-product-byline']")
    brand = brand_el.get_text(" ", strip=True) if brand_el else None
    if brand:
        brand = re.sub(r"^(?:Visit the |Brand:\s*)", "", brand, flags=re.IGNORECASE).replace(" Store", "").strip()

    agg_rating: float | None = None
    rating_el = soup.select_one("span[data-hook='rating-out-of-text']") or soup.select_one("#acrPopover span.a-icon-alt")
    if rating_el:
        m = re.search(r"(\d+(?:\.\d+)?)\s+out of\s+5", rating_el.get_text(" ", strip=True))
        if m:
            agg_rating = float(m.group(1))

    agg_count: int | None = None
    count_el = soup.select_one("div[data-hook='cr-filter-info-review-rating-count']") or soup.select_one("#acrCustomerReviewText")
    if count_el:
        digits = re.sub(r"[^\d]", "", count_el.get_text(" ", strip=True).split("rating")[0])
        if digits:
            agg_count = int(digits)

    img_el = soup.select_one("#landingImage") or soup.select_one("#imgBlkFront")
    image_url = None
    if img_el:
        raw_img = img_el.get("data-old-hires") or img_el.get("src")
        if isinstance(raw_img, str):
            image_url = validate_public_image_url(raw_img)

    return ProductMetadata(
        marketplace="amazon_in",
        source_product_id=canonical.source_product_id,
        canonical_url=canonical.canonical_url,
        reviews_url=canonical.reviews_url,
        title=title,
        brand=brand,
        image_url=image_url,
        aggregate_rating=agg_rating,
        aggregate_rating_count=agg_count,
    )


def parse_amazon_reviews_html(html_text: str) -> tuple[list[dict[str, Any]], bool]:
    """Parse individual review containers from Amazon India HTML (strictly per-container)."""
    soup = BeautifulSoup(html_text, "lxml")
    containers = soup.select("div[data-hook='review'], li[data-hook='review']")
    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for node in containers:
        raw_id = node.get("id") or node.get("data-review-id")
        review_id = str(raw_id) if raw_id else None
        if review_id and review_id.startswith("carouselModal_IMAGE_"):
            review_id = review_id.removeprefix("carouselModal_IMAGE_")
        if review_id and review_id in seen_ids:
            continue
        if review_id:
            seen_ids.add(review_id)

        rating_el = (
            node.select_one("i[data-hook='review-star-rating'] span.a-icon-alt")
            or node.select_one("i[data-hook='cmps-review-star-rating'] span.a-icon-alt")
            or node.select_one("[data-hook='review-star-rating']")
        )
        rating_raw = None
        if rating_el:
            m = re.search(r"(\d+(?:\.\d+)?)\s+out of\s+5", rating_el.get_text(" ", strip=True))
            if m:
                rating_raw = m.group(1)

        title_el = (
            node.select_one("a[data-hook='review-title'] span:not(.a-icon-alt)")
            or node.select_one("span[data-hook='review-title']")
            or node.select_one("[data-hook='reviewTitle']")
        )
        title_text = title_el.get_text(" ", strip=True) if title_el else ""
        title_text = re.sub(r"^\d+(?:\.\d+)?\s+out of\s+5\s+stars\s*", "", title_text).strip()

        body_el = (
            node.select_one("[data-hook='reviewRichContentContainer']")
            or node.select_one("span[data-hook='review-body'] span")
            or node.select_one("span[data-hook='review-body']")
        )
        body_text = body_el.get_text(" ", strip=True) if body_el else ""

        date_el = node.select_one("span[data-hook='review-date'], [data-hook='review-date']")
        date_text = date_el.get_text(" ", strip=True) if date_el else None

        vp_el = node.select_one("[data-hook='avp-badge']")
        verified = "true" if vp_el else "unknown"

        helpful_el = node.select_one("[data-hook='helpful-vote-statement']")
        helpful_votes: int | None = None
        if helpful_el:
            htxt = helpful_el.get_text(" ", strip=True).lower()
            if "one person" in htxt:
                helpful_votes = 1
            else:
                hm = re.search(r"(\d[\d,]*)", htxt)
                if hm:
                    helpful_votes = int(hm.group(1).replace(",", ""))

        variant_el = node.select_one("a[data-hook='format-strip']")
        variant_text = variant_el.get_text(" ", strip=True) if variant_el else None

        if body_text or title_text:
            records.append({
                "source_review_id": review_id,
                "rating": rating_raw,
                "title": title_text,
                "text": body_text,
                "review_date": date_text,
                "verified_purchase": verified,
                "helpful_votes": helpful_votes,
                "variant": variant_text,
            })

    next_btn = soup.select_one("ul.a-pagination li.a-last:not(.a-disabled) a")
    has_more = next_btn is not None
    return records, has_more


class DirectAmazonIndiaAdapter(SourceAdapter):
    """Direct HTTP + optional ordinary Playwright adapter for public amazon.in pages."""

    name = "amazon_in_direct"

    def __init__(
        self,
        timeout_seconds: float = 15.0,
        use_playwright_fallback: bool | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        rate_limiter: TokenBucketRateLimiter | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        if use_playwright_fallback is None:
            self.use_playwright_fallback = not bool(os.getenv("VERCEL"))
        else:
            self.use_playwright_fallback = use_playwright_fallback
        self.transport = transport
        self.rate_limiter = rate_limiter or TokenBucketRateLimiter(min_interval_seconds=2.0)
        self.circuit_breaker = circuit_breaker or CircuitBreaker(failure_threshold=3, recovery_timeout_seconds=60.0)

    def _make_client(self) -> httpx.AsyncClient:
        kwargs: dict[str, Any] = {
            "timeout": httpx.Timeout(self.timeout_seconds),
            "headers": DEFAULT_HEADERS,
            "follow_redirects": True,
        }
        if self.transport is not None:
            kwargs["transport"] = self.transport
        return httpx.AsyncClient(**kwargs)

    async def _fetch_html_playwright(self, url: str) -> tuple[str, int, str]:
        from playwright.async_api import async_playwright

        await self.rate_limiter.acquire()
        self.circuit_breaker.ensure_closed()
        async with async_playwright() as p:
            browser = None
            try:
                browser = await p.chromium.launch(headless=True)
            except Exception:
                browser = await p.chromium.launch(channel="msedge", headless=True)
            try:
                context = await browser.new_context(locale="en-IN")
                pw_page = await context.new_page()
                resp = await pw_page.goto(
                    url, wait_until="domcontentloaded", timeout=int(self.timeout_seconds * 1000)
                )
                await pw_page.wait_for_timeout(1200)
                html_text = await pw_page.content()
                final_url = pw_page.url
                status_code = resp.status if resp else 200
            finally:
                if browser:
                    await browser.close()

        if status_code in (401, 403):
            self.circuit_breaker.record_failure()
            raise AccessRestrictedError("amazon_in", status_code, "HTTP access denied")
        challenge = detect_challenge_or_login(html_text, final_url)
        if challenge:
            if "sign-in gate" not in challenge.lower():
                self.circuit_breaker.record_failure()
            raise AccessRestrictedError("amazon_in", status_code, challenge)
        self.circuit_breaker.record_success()
        return html_text, status_code, final_url

    async def _fetch_html(self, url: str) -> tuple[str, int, str]:
        if self.transport is not None or not self.use_playwright_fallback:
            async with self._make_client() as client:
                resp = await execute_with_resilience(
                    "amazon_in",
                    lambda: client.get(url),
                    self.rate_limiter,
                    self.circuit_breaker,
                )
                html_text = resp.text
                final_url = str(resp.url)
                challenge = detect_challenge_or_login(html_text, final_url)
                if challenge:
                    raise AccessRestrictedError("amazon_in", resp.status_code, challenge)
                return html_text, resp.status_code, final_url
        return await self._fetch_html_playwright(url)

    async def resolve_product(self, canonical: CanonicalProductURL) -> ProductMetadata:
        html_text, _, _ = await self._fetch_html(canonical.canonical_url)
        return parse_amazon_product_html(html_text, canonical)

    async def fetch_review_page(
        self,
        product: ProductMetadata,
        page: int = 1,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], ProductMetadata | None, int | None, bool, str | None, str | None]:
        # Page 1 fetches public reviews directly on /dp/<ASIN> when using Playwright;
        # Page 2+ checks /product-reviews/<ASIN> and stops cleanly if sign-in is required.
        if page == 1 and self.transport is None and self.use_playwright_fallback:
            url = product.canonical_url
        else:
            url = f"{product.reviews_url}/?{urlencode({'ie': 'UTF8', 'reviewerType': 'all_reviews', 'pageNumber': page})}"
        html_text, status_code, _ = await self._fetch_html(url)
        records, has_more = parse_amazon_reviews_html(html_text)
        if page == 1 and self.transport is None and self.use_playwright_fallback and records:
            # /dp/<ASIN> does not expose multi-page pagination without /product-reviews/ sign-in
            has_more = True
        canonical = CanonicalProductURL(
            marketplace="amazon_in",
            source_product_id=product.source_product_id,
            item_id=None,
            canonical_url=product.canonical_url,
            reviews_url=product.reviews_url,
        )
        prod_update = parse_amazon_product_html(html_text, canonical)
        if not prod_update.title:
            prod_update = None
        return records, prod_update, status_code, has_more, None, None

    async def healthcheck(self) -> SourceHealth:
        return SourceHealth(
            marketplace="amazon_in",
            provider=self.name,
            status="degraded",
            live_capable=True,
            reason=(
                "Live /dp/ page 1 extraction verified (8-9 reviews/product via Playwright); "
                "multi-page /product-reviews/ gated by Amazon /ap/signin unless ENRICHEDNOW_API_KEY is configured."
            ),
            checked_at=utc_now_iso(),
        )


class EnrichedNowAmazonAdapter(SourceAdapter):
    """Licensed API adapter for EnrichedNow Amazon Reviews API (requires ENRICHEDNOW_API_KEY)."""

    name = "enrichednow_amazon"
    base_url = "https://api.enrichednow.com/v1/scrapers/amazon/reviews"

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float = 25.0,
        transport: httpx.AsyncBaseTransport | None = None,
        rate_limiter: TokenBucketRateLimiter | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("ENRICHEDNOW_API_KEY", "")
        self.timeout_seconds = timeout_seconds
        self.transport = transport
        self.rate_limiter = rate_limiter or TokenBucketRateLimiter(min_interval_seconds=1.0)
        self.circuit_breaker = circuit_breaker or CircuitBreaker(failure_threshold=3, recovery_timeout_seconds=60.0)

    def _ensure_key(self) -> str:
        if not self.api_key:
            raise AccessRestrictedError(
                "amazon_in",
                401,
                "ENRICHEDNOW_API_KEY is not configured; cannot invoke EnrichedNow provider",
            )
        return self.api_key

    async def resolve_product(self, canonical: CanonicalProductURL) -> ProductMetadata:
        self._ensure_key()
        return ProductMetadata(
            marketplace="amazon_in",
            source_product_id=canonical.source_product_id,
            canonical_url=canonical.canonical_url,
            reviews_url=canonical.reviews_url,
        )

    async def fetch_review_page(
        self,
        product: ProductMetadata,
        page: int = 1,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], ProductMetadata | None, int | None, bool, str | None, str | None]:
        key = self._ensure_key()
        params: dict[str, Any] = {"asin": product.source_product_id, "marketplace": "amazon.in", "page": page}
        if cursor:
            params["cursor"] = cursor
        kwargs: dict[str, Any] = {"timeout": httpx.Timeout(self.timeout_seconds)}
        if self.transport is not None:
            kwargs["transport"] = self.transport

        async with httpx.AsyncClient(**kwargs) as client:
            resp = await execute_with_resilience(
                "amazon_in",
                lambda: client.get(
                    self.base_url,
                    params=params,
                    headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                ),
                self.rate_limiter,
                self.circuit_breaker,
            )
            payload = resp.json()
            raw_list = payload.get("reviews") or payload.get("data") or []
            next_cursor = payload.get("next_cursor")
            has_more = bool(next_cursor or payload.get("has_more"))
            return raw_list, None, resp.status_code, has_more, next_cursor, None

    async def healthcheck(self) -> SourceHealth:
        configured = bool(self.api_key)
        return SourceHealth(
            marketplace="amazon_in",
            provider=self.name,
            status="healthy" if configured else "unconfigured",
            live_capable=configured,
            reason="API key configured" if configured else "ENRICHEDNOW_API_KEY missing",
            checked_at=utc_now_iso(),
        )


class AmazonIndiaSource(ReviewSource):
    """Amazon India ReviewSource implementation with caching, resilience, and normalization."""

    marketplace = "amazon_in"

    def __init__(
        self,
        adapter: SourceAdapter | None = None,
        resolve_dns: bool = True,
        cache_ttl_seconds: float = 900.0,
    ) -> None:
        if adapter is None:
            api_key = os.getenv("ENRICHEDNOW_API_KEY", "").strip()
            self.adapter: SourceAdapter = (
                EnrichedNowAmazonAdapter(api_key=api_key) if api_key else DirectAmazonIndiaAdapter()
            )
        else:
            self.adapter = adapter
        self.resolve_dns = resolve_dns
        self._cache: TTLCache[ReviewPageResult] = TTLCache(max_size=128, ttl_seconds=cache_ttl_seconds)

    async def validate_url(self, url: str) -> CanonicalProductURL:
        parsed = validate_host_and_ip(url, resolve_dns=self.resolve_dns)
        host = (parsed.hostname or "").lower()
        target = url
        if host in ALLOWED_SHORTLINK_HOSTS:
            target = await resolve_shortlink_safely(url, resolve_dns=self.resolve_dns)
        return canonicalize_amazon_in_url(target, resolve_dns=self.resolve_dns)

    async def resolve_product(self, url: str) -> ProductMetadata:
        canonical = await self.validate_url(url)
        return await self.adapter.resolve_product(canonical)

    async def fetch_review_page(
        self,
        product: ProductMetadata,
        page: int = 1,
        cursor: str | None = None,
    ) -> ReviewPageResult:
        cache_key = f"{self.adapter.name}:{product.source_product_id}:{page}:{cursor or ''}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return ReviewPageResult(
                marketplace=cached.marketplace,
                source_product_id=cached.source_product_id,
                page=cached.page,
                reviews=cached.reviews,
                raw_count=cached.raw_count,
                next_page=cached.next_page,
                next_cursor=cached.next_cursor,
                has_more=cached.has_more,
                status=cached.status,
                http_status=cached.http_status,
                provider=cached.provider,
                source_url=cached.source_url,
                message=cached.message,
                product_update=cached.product_update,
                from_cache=True,
            )

        page_url = f"{product.reviews_url}/?pageNumber={page}"
        try:
            raw_reviews, prod_update, status_code, has_more, next_cursor, msg = await self.adapter.fetch_review_page(
                product, page=page, cursor=cursor
            )
        except AccessRestrictedError as exc:
            return ReviewPageResult(
                marketplace="amazon_in",
                source_product_id=product.source_product_id,
                page=page,
                reviews=[],
                raw_count=0,
                next_page=None,
                next_cursor=None,
                has_more=False,
                status="blocked",
                http_status=exc.status_code,
                provider=self.adapter.name,
                source_url=page_url,
                message=exc.reason,
            )
        except RateLimitedError as exc:
            return ReviewPageResult(
                marketplace="amazon_in",
                source_product_id=product.source_product_id,
                page=page,
                reviews=[],
                raw_count=0,
                next_page=None,
                next_cursor=None,
                has_more=False,
                status="rate_limited",
                http_status=429,
                provider=self.adapter.name,
                source_url=page_url,
                message=str(exc),
            )
        except QuotaExhaustedError as exc:
            return ReviewPageResult(
                marketplace="amazon_in",
                source_product_id=product.source_product_id,
                page=page,
                reviews=[],
                raw_count=0,
                next_page=None,
                next_cursor=None,
                has_more=False,
                status="quota_exhausted",
                http_status=402,
                provider=self.adapter.name,
                source_url=page_url,
                message=str(exc),
            )
        except (CircuitOpenError, httpx.HTTPError) as exc:
            is_circuit = isinstance(exc, CircuitOpenError)
            http_st = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            return ReviewPageResult(
                marketplace="amazon_in",
                source_product_id=product.source_product_id,
                page=page,
                reviews=[],
                raw_count=0,
                next_page=None,
                next_cursor=None,
                has_more=False,
                status="blocked" if is_circuit else "error",
                http_status=http_st,
                provider=self.adapter.name,
                source_url=page_url,
                message=str(exc),
            )

        normalized = [self.normalize_review(raw, product, page_url) for raw in raw_reviews]
        result = ReviewPageResult(
            marketplace="amazon_in",
            source_product_id=product.source_product_id,
            page=page,
            reviews=normalized,
            raw_count=len(raw_reviews),
            next_page=(page + 1) if has_more else None,
            next_cursor=next_cursor,
            has_more=has_more,
            status="ok",
            http_status=status_code,
            provider=self.adapter.name,
            source_url=page_url,
            message=msg,
            product_update=prod_update,
        )
        if normalized:
            self._cache.set(cache_key, result)
        return result

    def normalize_review(
        self,
        raw: dict[str, Any],
        product: ProductMetadata,
        source_url: str,
    ) -> NormalizedReview:
        star_rating, raw_rating, flags = parse_integer_star_rating(raw.get("rating"))
        original_text = str(raw.get("text") or raw.get("review") or "").strip()
        cleaned_text = clean_review_text_preserving_signals(original_text)
        if not cleaned_text:
            flags.append("empty_text")

        title = clean_review_text_preserving_signals(str(raw.get("title") or ""))
        vp_raw = raw.get("verified_purchase")
        if vp_raw is True or str(vp_raw).lower() == "true":
            verified: Any = "true"
        elif vp_raw is False or str(vp_raw).lower() == "false":
            verified = "false"
        else:
            verified = "unknown"

        helpful_raw = raw.get("helpful_votes") or raw.get("helpful_count")
        helpful_votes = int(helpful_raw) if isinstance(helpful_raw, (int, float)) else None

        rid = raw.get("source_review_id") or raw.get("review_id")
        rdate = raw.get("review_date") or raw.get("written")
        return NormalizedReview(
            marketplace="amazon_in",
            source_product_id=product.source_product_id,
            source_review_id=rid,
            rating=star_rating,
            raw_rating=raw_rating,
            title=title,
            original_text=original_text,
            cleaned_text=cleaned_text,
            language=str(raw.get("language") or "unknown"),
            review_date=rdate,
            verified_purchase=verified,
            helpful_votes=helpful_votes,
            source_url=str(raw.get("url") or source_url),
            fetched_at=str(raw.get("fetched_at") or utc_now_iso()),
            provenance=self.adapter.name,
            content_hash=compute_content_hash(
                "amazon_in",
                product.source_product_id,
                cleaned_text,
                star_rating,
                source_review_id=str(rid) if rid else None,
                review_date=str(rdate) if rdate else None,
                title=title,
            ),
            quality_flags=flags,
            variant=raw.get("variant") or raw.get("version") or product.variant,
        )

    async def healthcheck(self) -> SourceHealth:
        return await self.adapter.healthcheck()
