"""Idempotent anonymized demo dataset seeder using verified, aligned reviews."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models import AnalysisRun
from app.services.ingestion import persist_and_analyze_snapshot, upsert_product
from app.sources.base import (
    NormalizedReview,
    ProductMetadata,
    clean_review_text_preserving_signals,
    compute_content_hash,
    parse_integer_star_rating,
    utc_now_iso,
)

DEMO_FIXTURE_PATH = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures" / "verified_demo_redmi_anonymized.json"
DEMO_RUN_ID = "00000000-0000-4000-8000-000000000001"


def seed_demo_analysis(db: Session) -> AnalysisRun | None:
    """Seed the verified, anonymized Redmi Note 14 Pro 5G demo analysis run if not already present."""
    existing = db.get(AnalysisRun, DEMO_RUN_ID)
    if existing is not None:
        return existing
    if not DEMO_FIXTURE_PATH.exists():
        return None

    payload = json.loads(DEMO_FIXTURE_PATH.read_text(encoding="utf-8"))
    prod_data = payload["product"]
    raw_reviews = payload["reviews"]
    now_iso = utc_now_iso()

    meta = ProductMetadata(
        marketplace=prod_data["marketplace"],
        source_product_id=f"{prod_data['source_product_id']}-DEMO",
        canonical_url=prod_data["canonical_url"],
        reviews_url=prod_data["canonical_url"],
        title="Redmi Note 14 Pro 5G (Verified Anonymized Sample)",
        brand=prod_data.get("brand") or "Redmi",
        category=prod_data.get("category") or "Smartphones",
        aggregate_rating=prod_data.get("aggregate_rating"),
        aggregate_rating_count=prod_data.get("aggregate_rating_count"),
    )

    records: list[NormalizedReview] = []
    for item in raw_reviews:
        raw_text = str(item.get("text") or "").strip()
        cleaned = clean_review_text_preserving_signals(raw_text)
        title_val = clean_review_text_preserving_signals(str(item.get("title") or ""))
        star, raw_r, flags = parse_integer_star_rating(item.get("rating"))
        if not cleaned:
            flags.append("empty_text")
        vp = item.get("verified_purchase") or "unknown"
        if vp not in ("true", "false", "unknown"):
            vp = "unknown"
        rid = str(item.get("source_review_id") or "") or None
        date_val = item.get("review_date")
        records.append(
            NormalizedReview(
                marketplace=meta.marketplace,
                source_product_id=meta.source_product_id,
                source_review_id=rid,
                rating=star,
                raw_rating=raw_r,
                title=title_val,
                original_text=raw_text,
                cleaned_text=cleaned,
                language="unknown",
                review_date=date_val,
                verified_purchase=vp,  # type: ignore[arg-type]
                helpful_votes=item.get("helpful_votes"),
                source_url=str(item.get("source_url") or meta.canonical_url),
                fetched_at=now_iso,
                provenance="verified_anonymized_demo",
                content_hash=compute_content_hash(
                    meta.marketplace,
                    meta.source_product_id,
                    cleaned,
                    star,
                    source_review_id=rid,
                    review_date=date_val,
                    title=title_val,
                ),
                quality_flags=flags,
            )
        )

    product = upsert_product(db, meta)
    run = AnalysisRun(
        id=DEMO_RUN_ID,
        owner_id=None,
        guest_token="public-demo",
        product_id=product.id,
        source_mode="demo",
        target_mode="count",
        input_url=meta.canonical_url,
        state="analyzing",
        active_phase="analyzing",
        requested_limit=len(records),
        received_count=len(records),
        model_version="reviewsense-nlp-engine",
        provider_used="verified_anonymized_demo",
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()

    snapshot = persist_and_analyze_snapshot(db, product, "demo", records, run=run)
    run.valid_count = snapshot.valid_count
    run.unique_count = snapshot.analyzed_count
    run.duplicate_count = snapshot.duplicate_count
    run.quarantined_count = snapshot.quarantined_count
    run.progress_pct = 100
    run.state = "completed"
    run.active_phase = "completed"
    run.stop_reason = "target_reached"
    run.completed_at = datetime.now(timezone.utc)
    run.status_detail = (
        f"Verified demo snapshot: {snapshot.analyzed_count} aligned reviews ready for instant exploration."
    )
    db.commit()
    return run
