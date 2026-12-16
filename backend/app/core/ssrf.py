"""SSRF-safe URL validation, canonicalization, and short-link resolution for 4 Indian marketplaces."""

from __future__ import annotations

import ipaddress
import re
import socket
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import ParseResult, parse_qs, urlencode, urljoin, urlparse, urlunparse

import httpx

ALLOWED_SHORTLINK_HOSTS: frozenset[str] = frozenset({
    "amzn.in",
    "amzn.to",
    "fkrt.it",
    "dl.flipkart.com",
})

ALLOWED_AMAZON_IN_HOSTS: frozenset[str] = frozenset({
    "amazon.in",
    "www.amazon.in",
    "m.amazon.in",
})

ALLOWED_FLIPKART_HOSTS: frozenset[str] = frozenset({
    "flipkart.com",
    "www.flipkart.com",
    "m.flipkart.com",
})

ALLOWED_MYNTRA_HOSTS: frozenset[str] = frozenset({
    "myntra.com",
    "www.myntra.com",
    "m.myntra.com",
})

ALLOWED_MEESHO_HOSTS: frozenset[str] = frozenset({
    "meesho.com",
    "www.meesho.com",
})

ALL_ALLOWED_HOSTS: frozenset[str] = (
    ALLOWED_AMAZON_IN_HOSTS
    | ALLOWED_FLIPKART_HOSTS
    | ALLOWED_MYNTRA_HOSTS
    | ALLOWED_MEESHO_HOSTS
    | ALLOWED_SHORTLINK_HOSTS
)

INTERNAL_HOST_SUFFIXES = (".local", ".internal", ".localhost", ".lan", ".home")

ASIN_RE = re.compile(r"/(?:dp|gp/product|gp/aw/d|product-reviews)/([A-Z0-9]{10})(?:[/?#]|$)", re.IGNORECASE)
FLIPKART_ITM_RE = re.compile(r"/(?:[^/]+/)?(?:p|product-reviews)/(itm[a-z0-9]+)", re.IGNORECASE)
MYNTRA_ID_RE = re.compile(r"/(?:reviews/|[^?#]+/)?(\d{5,10})(?:/buy|/reviews|[/?#]|$)", re.IGNORECASE)
MEESHO_ID_RE = re.compile(r"/(?:[^/]+/)?(?:s/)?p/([a-z0-9]{4,16})(?:[/?#]|$)", re.IGNORECASE)


class SSRFError(ValueError):
    """Raised when a URL fails HTTPS, host allowlist, or IP validation."""


class URLValidationError(ValueError):
    """Raised when a URL is malformed, mismatched, or unsupported for a marketplace."""


@dataclass(frozen=True)
class CanonicalProductURL:
    marketplace: str  # "amazon_in" | "flipkart" | "myntra" | "meesho"
    source_product_id: str
    item_id: str | None
    canonical_url: str
    reviews_url: str
    variant: str | None = None
    original_url: str = ""


def _is_blocked_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return True
    if isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"):
        return True
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return _is_blocked_ip(str(ip.ipv4_mapped))
    return False


def validate_host_and_ip(
    url: str,
    allowed_hosts: Iterable[str] = ALL_ALLOWED_HOSTS,
    resolve_dns: bool = True,
) -> ParseResult:
    """Enforce HTTPS, explicit host allowlist, no userinfo/non-standard ports, and public IPs."""
    if not url or not isinstance(url, str):
        raise URLValidationError("URL must be a non-empty string.")
    raw = url.strip()
    if len(raw) > 2048:
        raise URLValidationError("URL exceeds maximum allowed length (2048 characters).")

    parsed = urlparse(raw)
    if parsed.scheme.lower() != "https":
        raise SSRFError(f"Only HTTPS URLs are permitted (got scheme '{parsed.scheme}').")
    if parsed.username or parsed.password:
        raise SSRFError("URLs containing embedded credentials are forbidden.")
    if parsed.port not in (None, 443):
        raise SSRFError(f"Non-standard port {parsed.port} is forbidden.")

    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise URLValidationError("URL is missing a hostname.")
    if host == "localhost" or host.endswith(INTERNAL_HOST_SUFFIXES):
        raise SSRFError(f"Internal hostname '{host}' is forbidden.")

    try:
        ipaddress.ip_address(host)
        raise SSRFError("Raw IP literal hosts are forbidden.")
    except ValueError:
        pass

    allowed_set = {h.lower() for h in allowed_hosts}
    if host not in allowed_set:
        raise SSRFError(f"Host '{host}' is not in the marketplace allowlist.")

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise SSRFError(f"DNS resolution failed for '{host}': {exc}") from exc
        if not infos:
            raise SSRFError(f"No DNS records found for '{host}'.")
        for info in infos:
            addr = info[4][0]
            if _is_blocked_ip(addr):
                raise SSRFError(f"Host '{host}' resolved to blocked IP '{addr}'.")

    return parsed


def validate_public_image_url(url: str | None) -> str | None:
    """Validate optional product image URL is HTTPS on known CDN/marketplace domains."""
    if not url or not isinstance(url, str):
        return None
    cleaned = url.strip()
    if cleaned.startswith("http://"):
        cleaned = "https://" + cleaned.removeprefix("http://")
    parsed = urlparse(cleaned)
    if parsed.scheme != "https" or not parsed.hostname:
        return None
    host = parsed.hostname.lower()
    allowed_cdn_suffixes = (
        "myntassets.com",
        "flixcart.com",
        "fkcdn.com",
        "media-amazon.com",
        "images-amazon.com",
        "ssl-images-amazon.com",
        "meesho.com",
    )
    if not any(host == s or host.endswith("." + s) for s in allowed_cdn_suffixes):
        return None
    return cleaned


async def resolve_shortlink_safely(
    url: str,
    max_hops: int = 5,
    timeout_seconds: float = 8.0,
    resolve_dns: bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str:
    """Resolve short links step-by-step while validating every redirect target against SSRF rules."""
    current = url.strip()
    validate_host_and_ip(current, allowed_hosts=ALL_ALLOWED_HOSTS, resolve_dns=resolve_dns)

    client_kwargs: dict = {
        "follow_redirects": False,
        "timeout": httpx.Timeout(timeout_seconds),
        "headers": {
            "User-Agent": "ReviewSense/1.0 (+https://reviewsense.local; product-research)",
            "Accept": "text/html,application/xhtml+xml",
        },
    }
    if transport is not None:
        client_kwargs["transport"] = transport

    non_short = ALLOWED_AMAZON_IN_HOSTS | ALLOWED_FLIPKART_HOSTS | ALLOWED_MYNTRA_HOSTS | ALLOWED_MEESHO_HOSTS
    async with httpx.AsyncClient(**client_kwargs) as client:
        for _ in range(max_hops):
            parsed = validate_host_and_ip(current, allowed_hosts=ALL_ALLOWED_HOSTS, resolve_dns=resolve_dns)
            host = (parsed.hostname or "").lower()
            if host in non_short:
                return current
            resp = await client.head(current)
            if resp.status_code in (405, 501):
                resp = await client.get(current)
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("location")
                if not loc:
                    raise SSRFError("Redirect response missing Location header.")
                next_url = urljoin(current, loc)
                validate_host_and_ip(next_url, allowed_hosts=ALL_ALLOWED_HOSTS, resolve_dns=resolve_dns)
                current = next_url
                continue
            raise URLValidationError(
                f"Short link did not redirect to a supported marketplace page (status {resp.status_code})."
            )
    raise SSRFError(f"Exceeded maximum redirect hops ({max_hops}).")


def canonicalize_amazon_in_url(url: str, resolve_dns: bool = True) -> CanonicalProductURL:
    parsed = validate_host_and_ip(url, allowed_hosts=ALLOWED_AMAZON_IN_HOSTS, resolve_dns=resolve_dns)
    match = ASIN_RE.search(parsed.path)
    if not match:
        qs = parse_qs(parsed.query)
        asin_candidates = qs.get("asin") or qs.get("ASIN") or []
        if asin_candidates and re.fullmatch(r"[A-Z0-9]{10}", asin_candidates[0], re.IGNORECASE):
            asin = asin_candidates[0].upper()
        else:
            raise URLValidationError("Could not extract a valid 10-character Amazon ASIN from URL.")
    else:
        asin = match.group(1).upper()

    return CanonicalProductURL(
        marketplace="amazon_in",
        source_product_id=asin,
        item_id=None,
        canonical_url=f"https://www.amazon.in/dp/{asin}",
        reviews_url=f"https://www.amazon.in/product-reviews/{asin}",
        original_url=url,
    )


def canonicalize_flipkart_url(url: str, resolve_dns: bool = True) -> CanonicalProductURL:
    parsed = validate_host_and_ip(url, allowed_hosts=ALLOWED_FLIPKART_HOSTS, resolve_dns=resolve_dns)
    qs = parse_qs(parsed.query)
    pid_list = qs.get("pid") or qs.get("PID") or []
    pid = pid_list[0].strip() if pid_list and pid_list[0].strip() else None

    itm_match = FLIPKART_ITM_RE.search(parsed.path)
    item_id = itm_match.group(1) if itm_match else None

    if not pid and not item_id:
        raise URLValidationError("Could not extract Flipkart 'pid' or item ID ('itm...') from URL.")

    source_pid = pid or item_id or ""
    if pid and not re.fullmatch(r"[A-Z0-9_-]{6,32}", pid, re.IGNORECASE):
        raise URLValidationError(f"Invalid Flipkart PID format: '{pid}'.")

    clean_path = parsed.path or "/"
    if item_id:
        slug_parts = [p for p in clean_path.split("/") if p]
        if "p" in slug_parts:
            idx = slug_parts.index("p")
            slug = slug_parts[idx - 1] if idx > 0 else "product"
        elif "product-reviews" in slug_parts:
            idx = slug_parts.index("product-reviews")
            slug = slug_parts[idx - 1] if idx > 0 else "product"
        else:
            slug = "product"
        query_str = urlencode({"pid": pid}) if pid else ""
        canonical = urlunparse(("https", "www.flipkart.com", f"/{slug}/p/{item_id}", "", query_str, ""))
        reviews_query = urlencode({k: v for k, v in (("pid", pid), ("marketplace", "FLIPKART")) if v})
        reviews_url = urlunparse(("https", "www.flipkart.com", f"/{slug}/product-reviews/{item_id}", "", reviews_query, ""))
    else:
        query_str = urlencode({"pid": source_pid})
        canonical = urlunparse(("https", "www.flipkart.com", clean_path, "", query_str, ""))
        reviews_url = canonical

    return CanonicalProductURL(
        marketplace="flipkart",
        source_product_id=source_pid,
        item_id=item_id,
        canonical_url=canonical,
        reviews_url=reviews_url,
        original_url=url,
    )


def canonicalize_myntra_url(url: str, resolve_dns: bool = True) -> CanonicalProductURL:
    parsed = validate_host_and_ip(url, allowed_hosts=ALLOWED_MYNTRA_HOSTS, resolve_dns=resolve_dns)
    match = MYNTRA_ID_RE.search(parsed.path)
    if not match:
        qs = parse_qs(parsed.query)
        id_cand = qs.get("styleId") or qs.get("productId") or []
        if id_cand and re.fullmatch(r"\d{5,10}", id_cand[0]):
            style_id = id_cand[0]
        else:
            raise URLValidationError("Could not extract numeric Myntra style ID from URL (expected /.../1234567/buy or /reviews/1234567).")
    else:
        style_id = match.group(1)

    return CanonicalProductURL(
        marketplace="myntra",
        source_product_id=style_id,
        item_id=style_id,
        canonical_url=f"https://www.myntra.com/{style_id}/buy",
        reviews_url=f"https://www.myntra.com/reviews/{style_id}",
        original_url=url,
    )


def canonicalize_meesho_url(url: str, resolve_dns: bool = True) -> CanonicalProductURL:
    parsed = validate_host_and_ip(url, allowed_hosts=ALLOWED_MEESHO_HOSTS, resolve_dns=resolve_dns)
    match = MEESHO_ID_RE.search(parsed.path)
    if not match:
        raise URLValidationError("Could not extract Meesho product ID from URL (expected /s/p/<id> or /.../p/<id>).")
    pid = match.group(1)
    return CanonicalProductURL(
        marketplace="meesho",
        source_product_id=pid,
        item_id=pid,
        canonical_url=f"https://www.meesho.com/s/p/{pid}",
        reviews_url=f"https://www.meesho.com/s/p/{pid}",
        original_url=url,
    )


def detect_and_canonicalize_url(
    url: str,
    resolve_dns: bool = True,
    expected_marketplace: str | None = None,
) -> CanonicalProductURL:
    """Detect marketplace from URL, enforce optional expected_marketplace match, and canonicalize."""
    parsed = validate_host_and_ip(url, allowed_hosts=ALL_ALLOWED_HOSTS, resolve_dns=resolve_dns)
    host = (parsed.hostname or "").lower()
    if host in ALLOWED_AMAZON_IN_HOSTS:
        canon = canonicalize_amazon_in_url(url, resolve_dns=resolve_dns)
    elif host in ALLOWED_FLIPKART_HOSTS:
        canon = canonicalize_flipkart_url(url, resolve_dns=resolve_dns)
    elif host in ALLOWED_MYNTRA_HOSTS:
        canon = canonicalize_myntra_url(url, resolve_dns=resolve_dns)
    elif host in ALLOWED_MEESHO_HOSTS:
        canon = canonicalize_meesho_url(url, resolve_dns=resolve_dns)
    else:
        raise URLValidationError(
            f"Host '{host}' is a short-link domain; resolve redirects before canonicalizing."
        )

    if expected_marketplace and canon.marketplace != expected_marketplace:
        raise URLValidationError(
            f"Platform mismatch: you selected '{expected_marketplace}' but pasted a '{canon.marketplace}' URL."
        )
    return canon
