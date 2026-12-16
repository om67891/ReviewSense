"""Explicit T03 live connector acceptance tests (skipped unless RUN_LIVE_TESTS=1)."""

from __future__ import annotations

import os

import pytest

from app.sources.amazon_india import AmazonIndiaSource
from app.sources.flipkart import FlipkartSource
from app.sources.meesho import MeeshoSource
from app.sources.myntra import MyntraSource

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.getenv("RUN_LIVE_TESTS") != "1",
        reason="Set RUN_LIVE_TESTS=1 to run live marketplace acceptance tests",
    ),
]


@pytest.mark.asyncio
async def test_live_flipkart_three_categories_thirty_reviews_and_cache() -> None:
    source = FlipkartSource()
    urls = [
        "https://www.flipkart.com/redmi-note-14-pro-5g-titan-black-128-gb/product-reviews/itm901beaf85e746?pid=MOBH89EKJNVD8N2Y",
        "https://www.flipkart.com/prestige-pkoss-electric-kettle/product-reviews/itmbb912f6254bbb?pid=EKTERHHDFKZ55GHW",
        "https://www.flipkart.com/boat-airdopes-131-gen-2-13mm-drivers-70h-battery-enx-app-bluetooth/product-reviews/itma0ea2cce3d648?pid=ACCHDYCG92CUSJFT",
    ]
    for url in urls:
        product = await source.resolve_product(url)
        seen = set()
        for page in (1, 2, 3):
            res = await source.fetch_review_page(product, page=page)
            assert res.status == "ok"
            assert res.http_status == 200
            for rev in res.reviews:
                assert rev.rating in (1, 2, 3, 4, 5)
                assert rev.cleaned_text
                seen.add(rev.content_hash)
        assert len(seen) >= 25
        # Verify cache hit on repeat page 1 fetch
        cached = await source.fetch_review_page(product, page=1)
        assert cached.from_cache is True


@pytest.mark.asyncio
async def test_live_amazon_india_three_categories_and_partial_gate() -> None:
    source = AmazonIndiaSource()
    urls = [
        "https://www.amazon.in/dp/B0D812G7FL",
        "https://www.amazon.in/dp/B0FC2YFSN4",
        "https://www.amazon.in/dp/B00NW4UWN6",
    ]
    for url in urls:
        product = await source.resolve_product(url)
        assert product.title
        page1 = await source.fetch_review_page(product, page=1)
        assert page1.status == "ok"
        assert len(page1.reviews) >= 5
        for rev in page1.reviews:
            assert rev.rating in (1, 2, 3, 4, 5)
            assert rev.cleaned_text or rev.title
        cached = await source.fetch_review_page(product, page=1)
        assert cached.from_cache is True
        page2 = await source.fetch_review_page(product, page=2)
        assert page2.status in ("ok", "blocked")


@pytest.mark.asyncio
async def test_live_myntra_three_categories_pagination_and_cache() -> None:
    source = MyntraSource()
    urls = [
        "https://www.myntra.com/tshirts/hrx-by-hrithik-roshan/hrx-by-hrithik-roshan-men-teal-printed-t-shirt/2275365/buy",
        "https://www.myntra.com/kurtas/anouk/anouk-floral-printed-straight-kurta/32885032/buy",
        "https://www.myntra.com/lipstick/maybelline/maybelline-new-york-superstay-vinyl-ink/27916434/buy",
    ]
    for url in urls:
        product = await source.resolve_product(url)
        assert product.title
        seen = set()
        for page in (1, 2):
            res = await source.fetch_review_page(product, page=page)
            assert res.status == "ok"
            assert res.http_status == 200
            for rev in res.reviews:
                assert rev.rating in (1, 2, 3, 4, 5)
                assert rev.cleaned_text or "empty_text" in rev.quality_flags
                if rev.cleaned_text:
                    seen.add(rev.content_hash)
        assert len(seen) >= 15
        cached = await source.fetch_review_page(product, page=1)
        assert cached.from_cache is True


@pytest.mark.asyncio
async def test_live_meesho_honest_waf_gate() -> None:
    from app.core.resilience import AccessRestrictedError
    source = MeeshoSource()
    health = await source.healthcheck()
    if not health.live_capable:
        assert health.status == "blocked"
        with pytest.raises(AccessRestrictedError) as exc_info:
            await source.resolve_product("https://www.meesho.com/trendy-kurti/p/czpvm")
        assert exc_info.value.status_code == 403
