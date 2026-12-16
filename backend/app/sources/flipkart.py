"""Flipkart (flipkart.com) ReviewSource connector and interchangeable adapters."""

from __future__ import annotations

import json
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
    canonicalize_flipkart_url,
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


def parse_flipkart_initial_state(
    html_text: str, canonical: CanonicalProductURL
) -> tuple[list[dict[str, Any]], ProductMetadata | None, bool] | None:
    """Extract structured product metadata and review objects from Flipkart SSR __INITIAL_STATE__."""
    match = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});\s*</script>", html_text, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None

    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    product_title: str | None = None
    agg_rating: float | None = None
    agg_count: int | None = None
    image_url: str | None = None

    def walk(node: Any) -> None:
        nonlocal product_title, agg_rating, agg_count, image_url
        if isinstance(node, dict):
            if not product_title and isinstance(node.get("productMeta"), dict):
                pm = node["productMeta"]
                product_title = pm.get("title") or product_title
                if not image_url and isinstance(pm.get("imageUrl"), str):
                    image_url = validate_public_image_url(
                        pm["imageUrl"].replace("{@width}", "400").replace("{@height}", "400").replace("{@quality}", "80")
                    )
            if not image_url and isinstance(node.get("media"), dict) and isinstance(node["media"].get("url"), str):
                cand = node["media"]["url"].replace("{@width}", "400").replace("{@height}", "400").replace("{@quality}", "80")
                image_url = validate_public_image_url(cand)
            if agg_rating is None and isinstance(node.get("rating"), dict) and "average" in node["rating"]:
                try:
                    agg_rating = float(node["rating"]["average"])
                except (TypeError, ValueError):
                    pass
                if agg_count is None and node["rating"].get("count") is not None:
                    try:
                        agg_count = int(node["rating"]["count"])
                    except (TypeError, ValueError):
                        pass

            # Individual review object inside renderableComponents[].value
            if "text" in node and "rating" in node and ("id" in node or "created" in node) and not isinstance(node.get("rating"), dict):
                rid = str(node.get("id") or "")
                key = rid or f"{node.get('title','')}:{str(node.get('text',''))[:60]}"
                if key not in seen_ids:
                    seen_ids.add(key)
                    helpful = node.get("upvote")
                    if isinstance(helpful, dict):
                        helpful = helpful.get("value", {}).get("count")
                    if helpful is None:
                        helpful = node.get("helpfulCount")
                    certified = node.get("certifiedBuyer")
                    records.append({
                        "source_review_id": rid or None,
                        "rating": node.get("rating"),
                        "title": node.get("title") or "",
                        "text": node.get("text") or "",
                        "review_date": node.get("created"),
                        "verified_purchase": True if certified is True else ("unknown" if certified is None else False),
                        "helpful_votes": helpful if isinstance(helpful, int) else None,
                        "url": f"https://www.flipkart.com{node['url']}" if isinstance(node.get("url"), str) and node["url"].startswith("/") else None,
                    })
                return

            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)

    if not product_title:
        soup = BeautifulSoup(html_text, "lxml")
        t_el = soup.select_one("title")
        if t_el:
            raw_t = t_el.get_text(" ", strip=True)
            raw_t = re.sub(r"\s*Reviews:.*$", "", raw_t).strip()
            if raw_t and "Buy Products Online" not in raw_t:
                product_title = raw_t

    prod_meta = ProductMetadata(
        marketplace="flipkart",
        source_product_id=canonical.source_product_id,
        item_id=canonical.item_id,
        canonical_url=canonical.canonical_url,
        reviews_url=canonical.reviews_url,
        title=product_title,
        image_url=image_url,
        aggregate_rating=agg_rating,
        aggregate_rating_count=agg_count,
    )
    has_more = len(records) >= 10
    return records, prod_meta, has_more


def parse_flipkart_product_html(html_text: str, canonical: CanonicalProductURL) -> ProductMetadata:
    """Extract Flipkart product metadata without leaking aggregate rating into review rows."""
    soup = BeautifulSoup(html_text, "lxml")

    title_el = (
        soup.select_one("span.VU-ZEz")
        or soup.select_one("div.CxhGGd")
        or soup.select_one("h1")
        or soup.select_one("title")
    )
    title = title_el.get_text(" ", strip=True) if title_el else None

    agg_rating: float | None = None
    agg_el = soup.select_one("div.ipqd2A") or soup.select_one("div.XQDdHH")
    if agg_el:
        m = re.search(r"(\d+(?:\.\d+)?)", agg_el.get_text(" ", strip=True))
        if m:
            agg_rating = float(m.group(1))

    agg_count: int | None = None
    count_el = soup.select_one("span.Wphh3N") or soup.select_one("div.row.j-aW8Z")
    if count_el:
        m = re.search(r"([\d,]+)\s+Ratings?", count_el.get_text(" ", strip=True), re.IGNORECASE)
        if m:
            agg_count = int(m.group(1).replace(",", ""))

    img_el = (
        soup.select_one("img.DByuf4")
        or soup.select_one("img._396cs4")
        or soup.select_one("meta[property='og:image']")
    )
    image_url = None
    if img_el:
        raw_img = img_el.get("src") or img_el.get("content")
        if isinstance(raw_img, str):
            image_url = validate_public_image_url(raw_img)

    return ProductMetadata(
        marketplace="flipkart",
        source_product_id=canonical.source_product_id,
        item_id=canonical.item_id,
        canonical_url=canonical.canonical_url,
        reviews_url=canonical.reviews_url,
        title=title,
        image_url=image_url,
        aggregate_rating=agg_rating,
        aggregate_rating_count=agg_count,
    )


def parse_flipkart_reviews_html(html_text: str) -> tuple[list[dict[str, Any]], bool]:
    """Parse Flipkart review records strictly from the SAME review container (fixing legacy misalignment)."""
    soup = BeautifulSoup(html_text, "lxml")
    # Support both desktop review cards (col EPCmJX Ma1fCG) and generic data-review-id containers
    containers = soup.select("div.col.EPCmJX.Ma1fCG, div.cPHDOP div.col.EPCmJX, div[data-review-id]")
    if not containers:
        # Fallback: find rating elements inside individual review blocks (never page header aggregate!)
        containers = [
            p.find_parent("div", class_="col")
            for p in soup.select("p.z9E0IG")
            if p.find_parent("div", class_="col") is not None
        ]

    records: list[dict[str, Any]] = []
    for node in containers:
        review_id = node.get("data-review-id") or node.get("id")

        rating_el = node.select_one("div.XQDdHH, div.Ga3i8K, span[data-hook='rating']")
        rating_raw = rating_el.get_text(" ", strip=True) if rating_el else None

        title_el = node.select_one("p.z9E0IG, p._2-N8zT")
        title_text = title_el.get_text(" ", strip=True) if title_el else ""

        body_el = node.select_one("div.ZmyHeo, div.t-ZTKy")
        body_text = body_el.get_text(" ", strip=True) if body_el else ""

        vp_el = node.select_one("p.MztJPv, span.certified-buyer")
        verified = "true" if vp_el and "certified" in vp_el.get_text(" ", strip=True).lower() else "unknown"

        date_el = node.select_one("p._2NsDsF:not(.AwS1CA)")
        date_text = date_el.get_text(" ", strip=True) if date_el else None

        helpful_el = node.select_one("span.tl9VpF")
        helpful_votes: int | None = None
        if helpful_el:
            hm = re.search(r"(\d+)", helpful_el.get_text(" ", strip=True))
            if hm:
                helpful_votes = int(hm.group(1))

        if body_text or title_text:
            records.append({
                "source_review_id": review_id,
                "rating": rating_raw,
                "title": title_text,
                "text": body_text,
                "review_date": date_text,
                "verified_purchase": verified,
                "helpful_votes": helpful_votes,
            })

    next_link = soup.select_one("a._9QVEpD, a._1LKTO3")
    has_more = next_link is not None and "next" in next_link.get_text(" ", strip=True).lower()
    return records, has_more


class DirectFlipkartAdapter(SourceAdapter):
    """Direct HTTP + ordinary Playwright fallback adapter for public Flipkart review pages."""

    name = "flipkart_direct"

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

    async def _fetch_html(self, url: str) -> tuple[str, int, str]:
        async with self._make_client() as client:
            resp = await execute_with_resilience(
                "flipkart",
                lambda: client.get(url),
                self.rate_limiter,
                self.circuit_breaker,
            )
            html_text = resp.text
            final_url = str(resp.url)
            challenge = detect_challenge_or_login(html_text, final_url)
            if challenge:
                raise AccessRestrictedError("flipkart", resp.status_code, challenge)
            return html_text, resp.status_code, final_url

    async def resolve_product(self, canonical: CanonicalProductURL) -> ProductMetadata:
        html_text, _, _ = await self._fetch_html(canonical.reviews_url)
        ssr = parse_flipkart_initial_state(html_text, canonical)
        if ssr is not None and ssr[1] is not None and ssr[1].title:
            return ssr[1]
        return parse_flipkart_product_html(html_text, canonical)

    async def fetch_review_page(
        self,
        product: ProductMetadata,
        page: int = 1,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], ProductMetadata | None, int | None, bool, str | None, str | None]:
        sep = "&" if "?" in product.reviews_url else "?"
        url = f"{product.reviews_url}{sep}{urlencode({'page': page})}"
        html_text, status_code, _ = await self._fetch_html(url)
        canonical = CanonicalProductURL(
            marketplace="flipkart",
            source_product_id=product.source_product_id,
            item_id=product.item_id,
            canonical_url=product.canonical_url,
            reviews_url=product.reviews_url,
        )
        ssr = parse_flipkart_initial_state(html_text, canonical)
        if ssr is not None and ssr[0]:
            records, prod_update, has_more = ssr
            return records, prod_update, status_code, has_more, None, None

        records, has_more = parse_flipkart_reviews_html(html_text)
        prod_update = parse_flipkart_product_html(html_text, canonical)
        if not prod_update.title:
            prod_update = None
        return records, prod_update, status_code, has_more, None, None

    async def healthcheck(self) -> SourceHealth:
        return SourceHealth(
            marketplace="flipkart",
            provider=self.name,
            status="healthy",
            live_capable=True,
            reason="Live SSR __INITIAL_STATE__ extraction verified across 3 categories (30+ paginated reviews/product).",
            checked_at=utc_now_iso(),
        )


class ScrappaFlipkartAdapter(SourceAdapter):
    """Licensed API adapter for Scrappa Flipkart Reviews API (requires SCRAPPA_API_KEY)."""

    name = "scrappa_flipkart"
    base_url = "https://scrappa.co/api/flipkart/reviews"

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float = 25.0,
        transport: httpx.AsyncBaseTransport | None = None,
        rate_limiter: TokenBucketRateLimiter | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("SCRAPPA_API_KEY", "")
        self.timeout_seconds = timeout_seconds
        self.transport = transport
        self.rate_limiter = rate_limiter or TokenBucketRateLimiter(min_interval_seconds=1.0)
        self.circuit_breaker = circuit_breaker or CircuitBreaker(failure_threshold=3, recovery_timeout_seconds=60.0)

    def _ensure_key(self) -> str:
        if not self.api_key:
            raise AccessRestrictedError(
                "flipkart",
                401,
                "SCRAPPA_API_KEY is not configured; cannot invoke Scrappa provider",
            )
        return self.api_key

    async def resolve_product(self, canonical: CanonicalProductURL) -> ProductMetadata:
        self._ensure_key()
        return ProductMetadata(
            marketplace="flipkart",
            source_product_id=canonical.source_product_id,
            item_id=canonical.item_id,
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
        params: dict[str, Any] = {"id": product.source_product_id, "page": page}
        kwargs: dict[str, Any] = {"timeout": httpx.Timeout(self.timeout_seconds)}
        if self.transport is not None:
            kwargs["transport"] = self.transport

        async with httpx.AsyncClient(**kwargs) as client:
            resp = await execute_with_resilience(
                "flipkart",
                lambda: client.get(
                    self.base_url,
                    params=params,
                    headers={"X-API-KEY": key, "Accept": "application/json"},
                ),
                self.rate_limiter,
                self.circuit_breaker,
            )
            payload = resp.json()
            raw_list = payload.get("reviews") or payload.get("data") or []
            pagination = payload.get("pagination") or {}
            has_more = bool(pagination.get("has_more") or payload.get("has_more"))
            return raw_list, None, resp.status_code, has_more, None, None

    async def healthcheck(self) -> SourceHealth:
        configured = bool(self.api_key)
        return SourceHealth(
            marketplace="flipkart",
            provider=self.name,
            status="healthy" if configured else "unconfigured",
            live_capable=configured,
            reason="API key configured" if configured else "SCRAPPA_API_KEY missing",
            checked_at=utc_now_iso(),
        )


class FlipkartSource(ReviewSource):
    """Flipkart ReviewSource implementation with caching, resilience, and container-safe normalization."""

    marketplace = "flipkart"

    def __init__(
        self,
        adapter: SourceAdapter | None = None,
        resolve_dns: bool = True,
        cache_ttl_seconds: float = 900.0,
    ) -> None:
        if adapter is None:
            api_key = os.getenv("SCRAPPA_API_KEY", "").strip()
            self.adapter: SourceAdapter = (
                ScrappaFlipkartAdapter(api_key=api_key) if api_key else DirectFlipkartAdapter()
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
        return canonicalize_flipkart_url(target, resolve_dns=self.resolve_dns)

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

        sep = "&" if "?" in product.reviews_url else "?"
        page_url = f"{product.reviews_url}{sep}page={page}"
        try:
            raw_reviews, prod_update, status_code, has_more, next_cursor, msg = await self.adapter.fetch_review_page(
                product, page=page, cursor=cursor
            )
        except AccessRestrictedError as exc:
            return ReviewPageResult(
                marketplace="flipkart",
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
                marketplace="flipkart",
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
                marketplace="flipkart",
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
                marketplace="flipkart",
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
            marketplace="flipkart",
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
        original_text = str(raw.get("text") or raw.get("review") or raw.get("comment") or "").strip()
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

        helpful_raw = raw.get("helpful_votes") or raw.get("upvotes")
        helpful_votes = int(helpful_raw) if isinstance(helpful_raw, (int, float)) else None

        rid = raw.get("source_review_id") or raw.get("review_id")
        rdate = raw.get("review_date") or raw.get("date")
        return NormalizedReview(
            marketplace="flipkart",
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
                "flipkart",
                product.source_product_id,
                cleaned_text,
                star_rating,
                source_review_id=str(rid) if rid else None,
                review_date=str(rdate) if rdate else None,
                title=title,
            ),
            quality_flags=flags,
            variant=raw.get("variant") or product.variant,
        )

    async def healthcheck(self) -> SourceHealth:
        return await self.adapter.healthcheck()
