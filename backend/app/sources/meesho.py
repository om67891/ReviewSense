"""Meesho (meesho.com) ReviewSource connector with honest Akamai WAF block reporting and licensed provider adapter."""

from __future__ import annotations

import os
from typing import Any

import httpx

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
from app.core.ssrf import CanonicalProductURL, canonicalize_meesho_url, validate_host_and_ip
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


class DirectMeeshoAdapter(SourceAdapter):
    """Direct HTTP adapter for Meesho; stops immediately on 403 Akamai WAF without bypassing."""

    name = "meesho_direct"

    def __init__(
        self,
        timeout_seconds: float = 12.0,
        transport: httpx.AsyncBaseTransport | None = None,
        rate_limiter: TokenBucketRateLimiter | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.timeout_seconds = timeout_seconds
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

    async def resolve_product(self, canonical: CanonicalProductURL) -> ProductMetadata:
        async with self._make_client() as client:
            resp = await execute_with_resilience(
                "meesho",
                lambda: client.get(canonical.canonical_url),
                self.rate_limiter,
                self.circuit_breaker,
            )
            challenge = detect_challenge_or_login(resp.text, str(resp.url))
            if challenge:
                raise AccessRestrictedError("meesho", resp.status_code, challenge)
            return ProductMetadata(
                marketplace="meesho",
                source_product_id=canonical.source_product_id,
                canonical_url=canonical.canonical_url,
                reviews_url=canonical.reviews_url,
                title=f"Meesho Product {canonical.source_product_id}",
            )

    async def fetch_review_page(
        self,
        product: ProductMetadata,
        page: int = 1,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], ProductMetadata | None, int | None, bool, str | None, str | None]:
        async with self._make_client() as client:
            resp = await execute_with_resilience(
                "meesho",
                lambda: client.get(product.canonical_url),
                self.rate_limiter,
                self.circuit_breaker,
            )
            challenge = detect_challenge_or_login(resp.text, str(resp.url))
            if challenge:
                raise AccessRestrictedError("meesho", resp.status_code, challenge)
            return [], None, resp.status_code, False, None, "Meesho HTML did not expose unauthenticated public reviews."

    async def healthcheck(self) -> SourceHealth:
        return SourceHealth(
            marketplace="meesho",
            provider=self.name,
            status="blocked",
            live_capable=False,
            reason=(
                "Direct Meesho HTTP and Playwright requests return HTTP 403 Access Denied (Akamai Edge WAF). "
                "Requires an authorized provider key (UPSCRAPE_API_KEY or APIFY_API_TOKEN) for live Meesho reviews."
            ),
            checked_at=utc_now_iso(),
            capabilities={
                "supports_pagination": False,
                "vercel_compatible": False,
                "requires_credential": True,
                "recommended_env_vars": ["UPSCRAPE_API_KEY", "APIFY_API_TOKEN"],
            },
        )


class UpscrapeMeeshoAdapter(SourceAdapter):
    """Candidate licensed provider adapter for Meesho reviews (requires UPSCRAPE_API_KEY)."""

    name = "upscrape_meesho"
    base_url = "https://api.upscrape.com/v1/meesho/reviews"

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float = 25.0,
        transport: httpx.AsyncBaseTransport | None = None,
        rate_limiter: TokenBucketRateLimiter | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("UPSCRAPE_API_KEY", "")
        self.timeout_seconds = timeout_seconds
        self.transport = transport
        self.rate_limiter = rate_limiter or TokenBucketRateLimiter(min_interval_seconds=1.0)
        self.circuit_breaker = circuit_breaker or CircuitBreaker(failure_threshold=3, recovery_timeout_seconds=60.0)

    def _ensure_key(self) -> str:
        if not self.api_key:
            raise AccessRestrictedError("meesho", 401, "UPSCRAPE_API_KEY is not configured")
        return self.api_key

    async def resolve_product(self, canonical: CanonicalProductURL) -> ProductMetadata:
        self._ensure_key()
        return ProductMetadata(
            marketplace="meesho",
            source_product_id=canonical.source_product_id,
            canonical_url=canonical.canonical_url,
            reviews_url=canonical.reviews_url,
        )

    async def fetch_review_page(
        self, product: ProductMetadata, page: int = 1, cursor: str | None = None
    ) -> tuple[list[dict[str, Any]], ProductMetadata | None, int | None, bool, str | None, str | None]:
        key = self._ensure_key()
        kwargs: dict[str, Any] = {"timeout": httpx.Timeout(self.timeout_seconds)}
        if self.transport is not None:
            kwargs["transport"] = self.transport
        async with httpx.AsyncClient(**kwargs) as client:
            resp = await execute_with_resilience(
                "meesho",
                lambda: client.get(
                    self.base_url,
                    params={"product_id": product.source_product_id, "page": page},
                    headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                ),
                self.rate_limiter,
                self.circuit_breaker,
            )
            payload = resp.json()
            raw_list = payload.get("reviews") or payload.get("data") or []
            next_c = payload.get("next_cursor")
            has_more = bool(next_c or payload.get("has_more"))
            return raw_list, None, resp.status_code, has_more, next_c, None

    async def healthcheck(self) -> SourceHealth:
        configured = bool(self.api_key)
        return SourceHealth(
            marketplace="meesho",
            provider=self.name,
            status="healthy" if configured else "unconfigured",
            live_capable=configured,
            reason="UPSCRAPE_API_KEY configured" if configured else "UPSCRAPE_API_KEY missing",
            checked_at=utc_now_iso(),
        )


class MeeshoSource(ReviewSource):
    """Meesho ReviewSource implementation with strict non-evasion block surfacing."""

    marketplace = "meesho"

    def __init__(
        self,
        adapter: SourceAdapter | None = None,
        resolve_dns: bool = True,
        cache_ttl_seconds: float = 900.0,
    ) -> None:
        if adapter is None:
            key = os.getenv("UPSCRAPE_API_KEY", "").strip()
            self.adapter: SourceAdapter = UpscrapeMeeshoAdapter(api_key=key) if key else DirectMeeshoAdapter()
        else:
            self.adapter = adapter
        self.resolve_dns = resolve_dns
        self._cache: TTLCache[ReviewPageResult] = TTLCache(max_size=64, ttl_seconds=cache_ttl_seconds)

    async def validate_url(self, url: str) -> CanonicalProductURL:
        validate_host_and_ip(url, resolve_dns=self.resolve_dns)
        return canonicalize_meesho_url(url, resolve_dns=self.resolve_dns)

    async def resolve_product(self, url: str) -> ProductMetadata:
        canonical = await self.validate_url(url)
        return await self.adapter.resolve_product(canonical)

    async def fetch_review_page(
        self, product: ProductMetadata, page: int = 1, cursor: str | None = None
    ) -> ReviewPageResult:
        page_url = f"{product.reviews_url}?page={page}"
        try:
            raw_reviews, prod_update, status_code, has_more, next_cursor, msg = await self.adapter.fetch_review_page(
                product, page=page, cursor=cursor
            )
        except AccessRestrictedError as exc:
            return ReviewPageResult(
                marketplace="meesho",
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
        except (RateLimitedError, QuotaExhaustedError, CircuitOpenError, httpx.HTTPError) as exc:
            st: Any = "rate_limited" if isinstance(exc, RateLimitedError) else ("quota_exhausted" if isinstance(exc, QuotaExhaustedError) else "error")
            return ReviewPageResult(
                marketplace="meesho",
                source_product_id=product.source_product_id,
                page=page,
                reviews=[],
                raw_count=0,
                next_page=None,
                next_cursor=None,
                has_more=False,
                status=st,
                http_status=getattr(exc, "status_code", None),
                provider=self.adapter.name,
                source_url=page_url,
                message=str(exc),
            )

        normalized = [self.normalize_review(raw, product, page_url) for raw in raw_reviews]
        return ReviewPageResult(
            marketplace="meesho",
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

    def normalize_review(
        self, raw: dict[str, Any], product: ProductMetadata, source_url: str
    ) -> NormalizedReview:
        star_rating, raw_rating, flags = parse_integer_star_rating(raw.get("rating"))
        original_text = str(raw.get("comment") or raw.get("text") or "").strip()
        cleaned_text = clean_review_text_preserving_signals(original_text)
        if not cleaned_text:
            flags.append("empty_text")
        rid = raw.get("review_id") or raw.get("id")
        date_str = str(raw.get("created") or raw.get("timestamp") or "") or None
        return NormalizedReview(
            marketplace="meesho",
            source_product_id=product.source_product_id,
            source_review_id=str(rid) if rid else None,
            rating=star_rating,
            raw_rating=raw_rating,
            title="",
            original_text=original_text,
            cleaned_text=cleaned_text,
            language="unknown",
            review_date=date_str,
            verified_purchase="unknown",
            helpful_votes=raw.get("helpful_count") if isinstance(raw.get("helpful_count"), int) else None,
            source_url=source_url,
            fetched_at=utc_now_iso(),
            provenance=self.adapter.name,
            content_hash=compute_content_hash(
                "meesho",
                product.source_product_id,
                cleaned_text,
                star_rating,
                source_review_id=str(rid) if rid else None,
                review_date=date_str,
            ),
            quality_flags=flags,
            variant=product.variant,
        )

    async def healthcheck(self) -> SourceHealth:
        return await self.adapter.healthcheck()
