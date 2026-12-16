"""Diagnostic check for Amazon India /dp/ HTML structure and ordinary Playwright check for Flipkart."""

from __future__ import annotations

import asyncio
import httpx
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}


async def check_amazon() -> None:
    urls = [
        "https://www.amazon.in/dp/B00NW4UWN6",
        "https://www.amazon.in/dp/B0DSVTKT2C",
        "https://www.amazon.in/product-reviews/B00NW4UWN6",
    ]
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=15.0) as client:
        for url in urls:
            try:
                r = await client.get(url)
                soup = BeautifulSoup(r.text, "lxml")
                title = soup.title.get_text(strip=True) if soup.title else None
                h1 = soup.select_one("#productTitle")
                revs = soup.select("div[data-hook='review'], li[data-hook='review']")
                print(f"[AMAZON HTTP] url={url} status={r.status_code} final={r.url} title={title!r} productTitle={h1.get_text(strip=True)[:60] if h1 else None!r} reviews_on_page={len(revs)}")
            except Exception as e:
                print(f"[AMAZON HTTP] url={url} error={e}")


async def check_flipkart_http_and_pw() -> None:
    url = "https://www.flipkart.com/redmi-note-14-pro-5g-titan-black-128-gb/product-reviews/itm901beaf85e746?pid=MOBH89EKJNVD8N2Y&page=1"
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=15.0) as client:
        r = await client.get(url)
        soup = BeautifulSoup(r.text, "lxml")
        title = soup.title.get_text(strip=True) if soup.title else None
        print(f"[FLIPKART HTTP] status={r.status_code} final={r.url} title={title!r} len={len(r.text)} has_recaptcha={'recaptcha' in r.text.lower()}")


if __name__ == "__main__":
    asyncio.run(check_amazon())
    asyncio.run(check_flipkart_http_and_pw())
