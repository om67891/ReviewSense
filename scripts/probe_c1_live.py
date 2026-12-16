"""Checkpoint 1 (C1) Live Connector Probe for Amazon India and Flipkart.

Tests real HTTP and Playwright access (when permitted, NO stealth/evasion/CAPTCHA bypass)
against at least 3 valid product URLs across at least 2 categories per marketplace.
Logs real returned counts, pagination, HTTP status, redacted samples, and blockers.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.sources.amazon_india import AmazonIndiaSource
from app.sources.flipkart import FlipkartSource

AMAZON_URLS = [
    ("smartphones", "https://www.amazon.in/dp/B0D812G7FL"),       # Samsung Galaxy M35 5G
    ("audio", "https://www.amazon.in/dp/B0FC2YFSN4"),             # boAt Airdopes 219
    ("kitchen_appliances", "https://www.amazon.in/dp/B00NW4UWN6"),# Prestige Electric Kettle
]

FLIPKART_URLS = [
    ("smartphones", "https://www.flipkart.com/redmi-note-14-pro-5g-titan-black-128-gb/product-reviews/itm901beaf85e746?pid=MOBH89EKJNVD8N2Y"),
    ("kitchen_appliances", "https://www.flipkart.com/prestige-pkoss-electric-kettle/product-reviews/itmbb912f6254bbb?pid=EKTERHHDFKZ55GHW"),
    ("audio", "https://www.flipkart.com/boat-airdopes-131-gen-2-13mm-drivers-70h-battery-enx-app-bluetooth/product-reviews/itma0ea2cce3d648?pid=ACCHDYCG92CUSJFT"),
]


def redact_sample(rev) -> dict:
    return {
        "source_review_id": rev.source_review_id,
        "rating": rev.rating,
        "raw_rating": rev.raw_rating,
        "title": rev.title[:80],
        "cleaned_text_preview": rev.cleaned_text[:120],
        "verified_purchase": rev.verified_purchase,
        "review_date": rev.review_date,
        "quality_flags": rev.quality_flags,
    }


async def probe_source(source, items: list[tuple[str, str]]) -> list[dict]:
    results = []
    for category, url in items:
        entry: dict = {
            "marketplace": source.marketplace,
            "category": category,
            "input_url": url,
            "provider": source.adapter.name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        try:
            product = await source.resolve_product(url)
            entry["canonical_url"] = product.canonical_url
            entry["source_product_id"] = product.source_product_id
            entry["product_title"] = product.title
            entry["aggregate_rating"] = product.aggregate_rating
            entry["aggregate_rating_count"] = product.aggregate_rating_count

            pages_fetched = []
            distinct_hashes = set()
            samples = []
            for p in (1, 2, 3):
                res = await source.fetch_review_page(product, page=p)
                pages_fetched.append({
                    "page": p,
                    "status": res.status,
                    "http_status": res.http_status,
                    "raw_count": res.raw_count,
                    "normalized_count": len(res.reviews),
                    "has_more": res.has_more,
                    "from_cache": res.from_cache,
                    "message": res.message,
                })
                for r in res.reviews:
                    distinct_hashes.add(r.content_hash)
                    if len(samples) < 3:
                        samples.append(redact_sample(r))
                if res.status != "ok" or not res.has_more:
                    break

            entry["pages"] = pages_fetched
            entry["distinct_reviews_collected"] = len(distinct_hashes)
            entry["redacted_samples"] = samples
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
        results.append(entry)
    return results


async def main() -> None:
    amz = AmazonIndiaSource()
    fk = FlipkartSource()

    amz_health = await amz.healthcheck()
    fk_health = await fk.healthcheck()

    amz_res = await probe_source(amz, AMAZON_URLS)
    fk_res = await probe_source(fk, FLIPKART_URLS)

    out = {
        "healthchecks": {
            "amazon_in": amz_health.__dict__,
            "flipkart": fk_health.__dict__,
        },
        "amazon_in_probe": amz_res,
        "flipkart_probe": fk_res,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
