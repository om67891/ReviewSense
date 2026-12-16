"""Unit and contract tests for SSRF protection, URL parsing, resilience, and source connectors."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from app.core.resilience import (
    CircuitBreaker,
    QuotaExhaustedError,
    TokenBucketRateLimiter,
    execute_with_resilience,
)
from app.core.ssrf import (
    SSRFError,
    URLValidationError,
    canonicalize_amazon_in_url,
    canonicalize_flipkart_url,
    detect_and_canonicalize_url,
    resolve_shortlink_safely,
    validate_host_and_ip,
)
from app.sources.amazon_india import (
    AmazonIndiaSource,
    DirectAmazonIndiaAdapter,
    parse_amazon_product_html,
    parse_amazon_reviews_html,
)
from app.sources.base import (
    clean_review_text_preserving_signals,
    parse_integer_star_rating,
)
from app.sources.flipkart import (
    DirectFlipkartAdapter,
    FlipkartSource,
    parse_flipkart_product_html,
    parse_flipkart_reviews_html,
)

FIXTURES = Path(__file__).parent / "fixtures"


class TestSSRFAndURLValidation:
    def test_blocks_http_and_private_and_internal_hosts(self) -> None:
        for bad_url in [
            "http://www.amazon.in/dp/B0DSVTKT2C",
            "https://localhost/dp/B0DSVTKT2C",
            "https://127.0.0.1/dp/B0DSVTKT2C",
            "https://169.254.169.254/latest/meta-data/",
            "https://internal.service.local/dp/B0DSVTKT2C",
            "https://user:pass@www.amazon.in/dp/B0DSVTKT2C",
            "https://www.amazon.in:8443/dp/B0DSVTKT2C",
            "https://evil.example.com/dp/B0DSVTKT2C",
        ]:
            with pytest.raises((SSRFError, URLValidationError)):
                validate_host_and_ip(bad_url, resolve_dns=False)

    def test_canonicalize_amazon_in_strips_tracking(self) -> None:
        raw = "https://www.amazon.in/Redmi-Note-14-Pro/dp/B0DSVTKT2C/ref=sr_1_1?tag=foo&qid=123&sr=8-1"
        res = canonicalize_amazon_in_url(raw, resolve_dns=False)
        assert res.marketplace == "amazon_in"
        assert res.source_product_id == "B0DSVTKT2C"
        assert res.canonical_url == "https://www.amazon.in/dp/B0DSVTKT2C"
        assert res.reviews_url == "https://www.amazon.in/product-reviews/B0DSVTKT2C"

    def test_canonicalize_flipkart_strips_tracking(self) -> None:
        raw = (
            "https://www.flipkart.com/redmi-note-14-pro-5g/product-reviews/itm901beaf85e746"
            "?pid=MOBH89EKJNVD8N2Y&lid=LSTMOBH&otracker=search&fm=organic"
        )
        res = canonicalize_flipkart_url(raw, resolve_dns=False)
        assert res.marketplace == "flipkart"
        assert res.source_product_id == "MOBH89EKJNVD8N2Y"
        assert res.item_id == "itm901beaf85e746"
        assert "otracker" not in res.canonical_url
        assert "lid=" not in res.canonical_url

    def test_detect_rejects_shortlink_before_resolution(self) -> None:
        with pytest.raises(URLValidationError):
            detect_and_canonicalize_url("https://amzn.in/d/abc123", resolve_dns=False)

    @pytest.mark.asyncio
    async def test_shortlink_redirect_blocks_unsafe_target(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(302, headers={"Location": "http://127.0.0.1/admin"})

        transport = httpx.MockTransport(handler)
        with pytest.raises(SSRFError):
            await resolve_shortlink_safely(
                "https://amzn.in/d/test123", resolve_dns=False, transport=transport
            )

    @pytest.mark.asyncio
    async def test_shortlink_redirect_allows_safe_amazon_target(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(301, headers={"Location": "https://www.amazon.in/dp/B0DSVTKT2C?tag=abc"})

        transport = httpx.MockTransport(handler)
        resolved = await resolve_shortlink_safely(
            "https://amzn.in/d/test123", resolve_dns=False, transport=transport
        )
        assert resolved.startswith("https://www.amazon.in/dp/B0DSVTKT2C")


class TestNormalizationAndCleaning:
    def test_ui_artifact_removal_preserves_negation_and_emoji(self) -> None:
        raw = "Battery is not good &amp; camera is decent 👍READ MORE"
        cleaned = clean_review_text_preserving_signals(raw)
        assert "READ MORE" not in cleaned
        assert "not good" in cleaned
        assert "& camera" in cleaned
        assert "👍" in cleaned

    def test_concatenated_dom_boundary_split(self) -> None:
        raw = "Nice colorAwesome CameraExcellent DesignREAD MORE"
        cleaned = clean_review_text_preserving_signals(raw)
        assert "color Awesome" in cleaned
        assert "Camera Excellent" in cleaned
        assert "READ" not in cleaned

    def test_fractional_rating_quarantined(self) -> None:
        star, raw_val, flags = parse_integer_star_rating(4.3)
        assert star is None
        assert raw_val == 4.3
        assert "suspect_fractional_rating" in flags

        star2, raw_val2, flags2 = parse_integer_star_rating("5")
        assert star2 == 5
        assert raw_val2 == 5.0
        assert flags2 == []


class TestResilienceAndSimulatedErrors:
    @pytest.mark.asyncio
    async def test_403_triggers_blocked_and_circuit_breaker(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(403, text="Forbidden")

        adapter = DirectAmazonIndiaAdapter(
            transport=httpx.MockTransport(handler),
            rate_limiter=TokenBucketRateLimiter(min_interval_seconds=0.0),
            circuit_breaker=CircuitBreaker(failure_threshold=2, recovery_timeout_seconds=60.0),
        )
        source = AmazonIndiaSource(adapter=adapter, resolve_dns=False)
        from app.sources.base import ProductMetadata
        pm = ProductMetadata(
            marketplace="amazon_in",
            source_product_id="B0DSVTKT2C",
            canonical_url="https://www.amazon.in/dp/B0DSVTKT2C",
            reviews_url="https://www.amazon.in/product-reviews/B0DSVTKT2C",
        )
        res1 = await source.fetch_review_page(pm, page=1)
        assert res1.status == "blocked"
        assert res1.http_status == 403
        res2 = await source.fetch_review_page(pm, page=2)
        assert res2.status == "blocked"
        # Circuit breaker should now be open
        res3 = await source.fetch_review_page(pm, page=3)
        assert res3.status == "blocked"
        assert "Circuit breaker" in (res3.message or "")

    @pytest.mark.asyncio
    async def test_429_respects_retry_after_and_surfaces_rate_limit(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, headers={"Retry-After": "15"}, text="Too Many Requests")

        adapter = DirectFlipkartAdapter(
            transport=httpx.MockTransport(handler),
            rate_limiter=TokenBucketRateLimiter(min_interval_seconds=0.0),
        )
        source = FlipkartSource(adapter=adapter, resolve_dns=False)
        from app.sources.base import ProductMetadata
        pm = ProductMetadata(
            marketplace="flipkart",
            source_product_id="MOBH89EKJNVD8N2Y",
            canonical_url="https://www.flipkart.com/p/itm123?pid=MOBH89EKJNVD8N2Y",
            reviews_url="https://www.flipkart.com/product-reviews/itm123?pid=MOBH89EKJNVD8N2Y",
        )
        res = await source.fetch_review_page(pm, page=1)
        assert res.status == "rate_limited"
        assert res.http_status == 429

    @pytest.mark.asyncio
    async def test_402_surfaces_quota_exhausted(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(402, text="Payment Required / Quota Exhausted")

        rl = TokenBucketRateLimiter(min_interval_seconds=0.0)
        cb = CircuitBreaker()
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(QuotaExhaustedError):
                await execute_with_resilience("test", lambda: client.get("https://example.com"), rl, cb)

    @pytest.mark.asyncio
    async def test_5xx_retries_and_recovers(self) -> None:
        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            if calls["n"] < 2:
                return httpx.Response(503, text="Service Unavailable")
            return httpx.Response(200, text="<html><body>ok</body></html>")

        rl = TokenBucketRateLimiter(min_interval_seconds=0.0)
        cb = CircuitBreaker()
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            resp = await execute_with_resilience(
                "test", lambda: client.get("https://example.com"), rl, cb, max_retries=2, base_backoff=0.01
            )
            assert resp.status_code == 200
            assert calls["n"] == 2

    def test_flipkart_container_parser_does_not_leak_aggregate_rating(self) -> None:
        html_doc = """
        <html><body>
          <span class="VU-ZEz">Test Phone (Black, 128 GB)</span>
          <div class="ipqd2A">4.3</div>
          <div class="XQDdHH">4.3</div>
          <div class="col EPCmJX Ma1fCG" data-review-id="rev-1">
            <div class="XQDdHH">1</div>
            <p class="z9E0IG">Unsatisfactory</p>
            <div class="ZmyHeo"><div><div>I don't like the battery lifeREAD MORE</div></div></div>
            <p class="MztJPv">Certified Buyer</p>
          </div>
          <div class="col EPCmJX Ma1fCG" data-review-id="rev-2">
            <div class="XQDdHH">5</div>
            <p class="z9E0IG">Great phone</p>
            <div class="ZmyHeo"><div><div>Camera is super sharp</div></div></div>
          </div>
        </body></html>
        """
        canon = canonicalize_flipkart_url(
            "https://www.flipkart.com/test/p/itm123?pid=MOBTEST123", resolve_dns=False
        )
        prod = parse_flipkart_product_html(html_doc, canon)
        assert prod.aggregate_rating == 4.3
        rows, has_more = parse_flipkart_reviews_html(html_doc)
        assert len(rows) == 2
        assert rows[0]["rating"] == "1"
        assert "don't like" in rows[0]["text"]
        assert rows[1]["rating"] == "5"
        assert has_more is False

    def test_amazon_container_parser_extracts_aligned_fields(self) -> None:
        html_doc = """
        <html><body>
          <span id="productTitle">Test Audio Buds</span>
          <span data-hook="rating-out-of-text">4.1 out of 5 stars</span>
          <div data-hook="cr-filter-info-review-rating-count">1,240 total ratings, 310 with reviews</div>
          <div id="R123ABC" data-hook="review">
            <i data-hook="review-star-rating"><span class="a-icon-alt">2.0 out of 5 stars</span></i>
            <a data-hook="review-title"><span>2.0 out of 5 stars Mic issue</span></a>
            <span data-hook="review-body"><span>Sound is okay but mic is not clear.</span></span>
            <span data-hook="avp-badge">Verified Purchase</span>
            <span data-hook="review-date">Reviewed in India on 10 October 2026</span>
            <span data-hook="helpful-vote-statement">One person found this helpful</span>
          </div>
        </body></html>
        """
        canon = canonicalize_amazon_in_url("https://www.amazon.in/dp/B0TEST1234", resolve_dns=False)
        prod = parse_amazon_product_html(html_doc, canon)
        assert prod.title == "Test Audio Buds"
        assert prod.aggregate_rating == 4.1
        assert prod.aggregate_rating_count == 1240
        rows, has_more = parse_amazon_reviews_html(html_doc)
        assert len(rows) == 1
        assert rows[0]["source_review_id"] == "R123ABC"
        assert rows[0]["rating"] == "2.0"
        assert rows[0]["title"] == "Mic issue"
        assert rows[0]["verified_purchase"] == "true"
        assert rows[0]["helpful_votes"] == 1
        assert has_more is False

    @pytest.mark.asyncio
    async def test_zero_reviews_malformed_html_and_cache_reproducibility(self) -> None:
        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            return httpx.Response(200, text="<html><body><div class='broken'><<<unclosed</body></html>")

        adapter = DirectFlipkartAdapter(
            transport=httpx.MockTransport(handler),
            rate_limiter=TokenBucketRateLimiter(min_interval_seconds=0.0),
        )
        source = FlipkartSource(adapter=adapter, resolve_dns=False)
        from app.sources.base import ProductMetadata
        pm = ProductMetadata(
            marketplace="flipkart",
            source_product_id="MOBZERO123",
            canonical_url="https://www.flipkart.com/p/itm000?pid=MOBZERO123",
            reviews_url="https://www.flipkart.com/product-reviews/itm000?pid=MOBZERO123",
        )
        res = await source.fetch_review_page(pm, page=1)
        assert res.status == "ok"
        assert res.reviews == []
        assert res.has_more is False
        assert calls["n"] == 1

    @pytest.mark.asyncio
    async def test_timeout_retries_and_raises_after_exhaustion(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("Simulated read timeout")

        rl = TokenBucketRateLimiter(min_interval_seconds=0.0)
        cb = CircuitBreaker(failure_threshold=2)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(httpx.ReadTimeout):
                await execute_with_resilience(
                    "test", lambda: client.get("https://example.com"), rl, cb, max_retries=1, base_backoff=0.01
                )

    @pytest.mark.asyncio
    async def test_cache_hit_on_second_page_fetch(self) -> None:
        calls = {"n": 0}
        html_doc = """
        <html><body>
          <div class="col EPCmJX Ma1fCG" data-review-id="r1">
            <div class="XQDdHH">5</div>
            <p class="z9E0IG">Solid</p>
            <div class="ZmyHeo"><div><div>Works well</div></div></div>
          </div>
        </body></html>
        """

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            return httpx.Response(200, text=html_doc)

        adapter = DirectFlipkartAdapter(
            transport=httpx.MockTransport(handler),
            rate_limiter=TokenBucketRateLimiter(min_interval_seconds=0.0),
        )
        source = FlipkartSource(adapter=adapter, resolve_dns=False)
        from app.sources.base import ProductMetadata
        pm = ProductMetadata(
            marketplace="flipkart",
            source_product_id="MOBCACHE1",
            canonical_url="https://www.flipkart.com/p/itm1?pid=MOBCACHE1",
            reviews_url="https://www.flipkart.com/product-reviews/itm1?pid=MOBCACHE1",
        )
        r1 = await source.fetch_review_page(pm, page=1)
        r2 = await source.fetch_review_page(pm, page=1)
        assert r1.from_cache is False
        assert r2.from_cache is True
        assert calls["n"] == 1
        assert r1.reviews[0].content_hash == r2.reviews[0].content_hash
