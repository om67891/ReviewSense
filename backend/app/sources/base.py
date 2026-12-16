"""ReviewSource abstract interface and canonical connector data structures."""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from app.core.ssrf import CanonicalProductURL

AccessState = Literal["ok", "partial", "blocked", "rate_limited", "quota_exhausted", "error"]


@dataclass(frozen=True)
class ProductMetadata:
    marketplace: str
    source_product_id: str
    canonical_url: str
    reviews_url: str
    title: str | None = None
    brand: str | None = None
    category: str | None = None
    variant: str | None = None
    image_url: str | None = None
    aggregate_rating: float | None = None
    aggregate_rating_count: int | None = None
    total_written_reviews_count: int | None = None
    item_id: str | None = None
    raw_meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NormalizedReview:
    marketplace: str
    source_product_id: str
    source_review_id: str | None
    rating: int | None  # Integer 1..5 stars; fractional ratings quarantined as None with quality flag
    raw_rating: float | None
    title: str
    original_text: str
    cleaned_text: str
    language: str
    review_date: str | None
    verified_purchase: Literal["true", "false", "unknown"]
    helpful_votes: int | None
    source_url: str
    fetched_at: str
    provenance: str
    content_hash: str
    quality_flags: list[str] = field(default_factory=list)
    variant: str | None = None


@dataclass(frozen=True)
class ReviewPageResult:
    marketplace: str
    source_product_id: str
    page: int
    reviews: list[NormalizedReview]
    raw_count: int
    next_page: int | None
    next_cursor: str | None
    has_more: bool
    status: AccessState
    http_status: int | None
    provider: str
    source_url: str
    message: str | None = None
    product_update: ProductMetadata | None = None
    from_cache: bool = False


@dataclass(frozen=True)
class SourceHealth:
    marketplace: str
    provider: str
    status: Literal["healthy", "degraded", "blocked", "unconfigured"]
    live_capable: bool
    reason: str
    checked_at: str
    capabilities: dict[str, Any] = field(default_factory=dict)


def clean_review_text_preserving_signals(text: str) -> str:
    """Clean UI fragments (e.g. READ MORE) and HTML entities while preserving negation, punctuation, and emoji."""
    if not text:
        return ""
    cleaned = html.unescape(text)
    cleaned = unicodedata.normalize("NFKC", cleaned)
    # Remove zero-width spaces often embedded in Myntra/Flipkart mobile reviews
    cleaned = cleaned.replace("\u200b", " ").replace("\ufeff", " ")
    cleaned = re.sub(r"(?i)\s*(?:READ\s*MORE|Read\s*more|Show\s*less)\s*$", "", cleaned)
    cleaned = re.sub(r"(?i)READ\s*MORE", " ", cleaned)
    cleaned = re.sub(r"([a-z\.!\?])([A-Z])", r"\1 \2", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def compute_content_hash(
    marketplace: str,
    product_id: str,
    text: str,
    rating: int | None,
    source_review_id: str | None = None,
    review_date: str | None = None,
    title: str = "",
) -> str:
    """Conservative scoped fingerprint; prefers stable source_review_id when available."""
    if source_review_id:
        payload = f"{marketplace}:{product_id}:id:{source_review_id}".encode("utf-8")
    else:
        payload = f"{marketplace}:{product_id}:{rating}:{review_date or ''}:{title.strip().lower()}:{text.strip().lower()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def parse_integer_star_rating(raw_value: Any) -> tuple[int | None, float | None, list[str]]:
    """Validate integer star rating (1..5); quarantine fractional values instead of rounding."""
    if raw_value is None:
        return None, None, ["missing_rating"]
    if isinstance(raw_value, bool):
        return None, None, ["invalid_rating"]
    text = str(raw_value).strip()
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    if not match:
        return None, None, ["invalid_rating"]
    val = float(match.group(1))
    if val < 1.0 or val > 5.0:
        return None, val, ["out_of_range_rating"]
    if not val.is_integer():
        return None, val, ["suspect_fractional_rating"]
    return int(val), val, []


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def detect_challenge_or_login(html_text: str, final_url: str = "") -> str | None:
    """Detect marketplace CAPTCHA, bot challenge, WAF block, or login wall without attempting bypass."""
    url_l = final_url.lower()
    if "/ap/signin" in url_l or "amazon.in/ap/" in url_l or "/login" in url_l:
        return "Redirected to marketplace sign-in gate"
    if "validatecaptcha" in url_l:
        return "Redirected to Amazon CAPTCHA challenge"
    lowered = html_text.lower()
    markers = [
        ("enter the characters you see below", "Amazon CAPTCHA challenge page"),
        ("sorry, we just need to make sure you're not a robot", "Amazon robot check page"),
        ("click the button below to continue shopping", "Amazon bot-check interstitial"),
        ("type the characters you see in this image", "CAPTCHA challenge detected"),
        ('class="g-recaptcha"', "reCAPTCHA challenge widget detected"),
        ("cf-turnstile", "Cloudflare Turnstile challenge detected"),
        ("errors.edgesuite.net", "Akamai WAF access denied"),
        ("you don't have permission to access", "HTTP access denied by edge WAF"),
        ("you are blocked", "Marketplace block page"),
        ("access denied", "Access denied block page"),
    ]
    for marker, reason in markers:
        if marker in lowered:
            return reason
    return None


class SourceAdapter(ABC):
    """Pluggable transport/provider adapter for a marketplace."""

    name: str

    @abstractmethod
    async def resolve_product(self, canonical: CanonicalProductURL) -> ProductMetadata:
        ...

    @abstractmethod
    async def fetch_review_page(
        self,
        product: ProductMetadata,
        page: int = 1,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], ProductMetadata | None, int | None, bool, str | None, str | None]:
        """Return (raw_reviews, product_update, http_status, has_more, next_cursor, message)."""

    @abstractmethod
    async def healthcheck(self) -> SourceHealth:
        ...


class ReviewSource(ABC):
    """Mandatory ReviewSource interface for marketplace connectors."""

    marketplace: str

    @abstractmethod
    async def validate_url(self, url: str) -> CanonicalProductURL:
        ...

    @abstractmethod
    async def resolve_product(self, url: str) -> ProductMetadata:
        ...

    @abstractmethod
    async def fetch_review_page(
        self,
        product: ProductMetadata,
        page: int = 1,
        cursor: str | None = None,
    ) -> ReviewPageResult:
        ...

    @abstractmethod
    def normalize_review(
        self,
        raw: dict[str, Any],
        product: ProductMetadata,
        source_url: str,
    ) -> NormalizedReview:
        ...

    @abstractmethod
    async def healthcheck(self) -> SourceHealth:
        ...
