"""Ingestion orchestration, normalization, deduplication, quarantine, NLP indexing, and durable resumable batching."""

from __future__ import annotations

import csv
import io
import time
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.resilience import AccessRestrictedError
from app.core.ssrf import detect_and_canonicalize_url
from app.db.models import (
    AnalysisRun,
    AnalysisSnapshot,
    AspectResult,
    Product,
    Review,
    ReviewEmbedding,
    SentimentResult,
)
from app.nlp.pipeline import (
    compute_deterministic_embedding,
    detect_language,
    extract_aspect_sentiments,
    score_sentiment,
)
from app.sources.amazon_india import AmazonIndiaSource
from app.sources.base import (
    NormalizedReview,
    ProductMetadata,
    clean_review_text_preserving_signals,
    compute_content_hash,
    parse_integer_star_rating,
    utc_now_iso,
)
from app.sources.flipkart import FlipkartSource
from app.sources.meesho import MeeshoSource
from app.sources.myntra import MyntraSource

AnyReviewSource = AmazonIndiaSource | FlipkartSource | MyntraSource | MeeshoSource


def get_source_for_url(url: str) -> tuple[AnyReviewSource, str]:
    lowered = url.lower()
    if "amazon.in" in lowered or "amzn.in" in lowered or "amzn.to" in lowered:
        return AmazonIndiaSource(), "amazon_in"
    if "flipkart.com" in lowered or "fkrt.it" in lowered:
        return FlipkartSource(), "flipkart"
    if "myntra.com" in lowered:
        return MyntraSource(), "myntra"
    if "meesho.com" in lowered:
        return MeeshoSource(), "meesho"

    canon = detect_and_canonicalize_url(url, resolve_dns=False)
    if canon.marketplace == "amazon_in":
        return AmazonIndiaSource(), "amazon_in"
    if canon.marketplace == "myntra":
        return MyntraSource(), "myntra"
    if canon.marketplace == "meesho":
        return MeeshoSource(), "meesho"
    return FlipkartSource(), "flipkart"


def upsert_product(db: Session, meta: ProductMetadata) -> Product:
    existing = db.scalar(
        select(Product).where(
            Product.marketplace == meta.marketplace,
            Product.source_product_id == meta.source_product_id,
        )
    )
    if existing:
        if meta.title:
            existing.title = meta.title
        if meta.brand:
            existing.brand = meta.brand
        if meta.category:
            existing.category = meta.category
        if meta.variant:
            existing.variant = meta.variant
        if meta.image_url:
            existing.image_url = meta.image_url
        if meta.aggregate_rating is not None:
            existing.aggregate_rating = meta.aggregate_rating
        if meta.aggregate_rating_count is not None:
            existing.aggregate_rating_count = meta.aggregate_rating_count
        if meta.total_written_reviews_count is not None:
            existing.total_written_reviews_count = meta.total_written_reviews_count
        existing.canonical_url = meta.canonical_url
        db.flush()
        return existing

    prod = Product(
        marketplace=meta.marketplace,
        source_product_id=meta.source_product_id,
        canonical_url=meta.canonical_url,
        title=meta.title,
        brand=meta.brand,
        category=meta.category,
        variant=meta.variant,
        image_url=meta.image_url,
        aggregate_rating=meta.aggregate_rating,
        aggregate_rating_count=meta.aggregate_rating_count,
        total_written_reviews_count=meta.total_written_reviews_count,
    )
    db.add(prod)
    db.flush()
    return prod


def _ingest_records_into_snapshot(
    db: Session,
    snapshot: AnalysisSnapshot,
    product: Product,
    normalized_reviews: list[NormalizedReview],
    seen_hashes: set[str],
    max_unique_to_add: int | None = None,
) -> tuple[int, int, int, int]:
    """Append validated records into snapshot, analyze NLP + embeddings, and update snapshot counts."""
    added_input = 0
    added_valid = 0
    added_quarantined = 0
    added_duplicates = 0
    added_missing = 0
    analyzed_reviews: list[Review] = []

    for nr in normalized_reviews:
        if max_unique_to_add is not None and added_valid >= max_unique_to_add:
            break

        flags = list(nr.quality_flags)
        is_quarantined = (
            ("suspect_fractional_rating" in flags)
            or ("out_of_range_rating" in flags)
            or ("empty_text" in flags and not nr.title)
        )
        is_dup = False
        if not is_quarantined:
            if nr.content_hash in seen_hashes:
                is_dup = True
                flags.append("duplicate_text")
                added_duplicates += 1
            else:
                seen_hashes.add(nr.content_hash)

        if is_quarantined:
            added_quarantined += 1
        elif not is_dup:
            added_valid += 1

        added_input += 1
        if nr.rating is None:
            added_missing += 1
        if not nr.review_date:
            added_missing += 1

        lang = nr.language if nr.language not in ("unknown", "") else detect_language(f"{nr.title} {nr.cleaned_text}")
        word_count = len(nr.cleaned_text.split()) if nr.cleaned_text else 0
        char_count = len(nr.cleaned_text)

        rev = Review(
            snapshot_id=snapshot.id,
            product_id=product.id,
            source_review_id=nr.source_review_id,
            rating=nr.rating,
            raw_rating=nr.raw_rating,
            title=nr.title,
            original_text=nr.original_text,
            cleaned_text=nr.cleaned_text,
            language=lang,
            review_date=nr.review_date,
            verified_purchase=nr.verified_purchase,
            helpful_votes=nr.helpful_votes,
            source_url=nr.source_url,
            fetched_at=nr.fetched_at,
            provenance=nr.provenance,
            content_hash=nr.content_hash,
            quality_flags=flags,
            is_duplicate=is_dup,
            is_quarantined=is_quarantined,
            word_count=word_count,
            char_count=char_count,
            variant=nr.variant,
        )
        db.add(rev)
        if not is_quarantined and not is_dup:
            analyzed_reviews.append(rev)

    db.flush()

    for rev in analyzed_reviews:
        aspects = extract_aspect_sentiments(f"{rev.title}. {rev.cleaned_text}".strip(". "), language=rev.language)
        sent = score_sentiment(
            rev.cleaned_text,
            title=rev.title,
            rating=rev.rating,
            language=rev.language,
            aspects=aspects,
        )
        db.add(
            SentimentResult(
                review_id=rev.id,
                snapshot_id=snapshot.id,
                textblob_polarity=sent.textblob_polarity,
                textblob_label=sent.textblob_label,
                vader_compound=sent.vader_compound,
                vader_label=sent.vader_label,
                calibrated_label=sent.calibrated_label,
                calibrated_score=sent.calibrated_score,
                final_label=sent.final_label,
                rating_disagreement=sent.rating_disagreement,
            )
        )
        for asp in aspects:
            db.add(
                AspectResult(
                    review_id=rev.id,
                    snapshot_id=snapshot.id,
                    aspect=asp.aspect,
                    polarity=asp.polarity,
                    confidence=asp.confidence,
                    hit_count=asp.hit_count,
                    evidence_span=asp.evidence_span,
                )
            )
        vec = compute_deterministic_embedding(f"{rev.title} {rev.cleaned_text}")
        db.add(
            ReviewEmbedding(
                review_id=rev.id,
                snapshot_id=snapshot.id,
                product_id=product.id,
                embedding=vec,
                model_name="hashed-tfidf-128",
            )
        )

    snapshot.input_count += added_input
    snapshot.valid_count += added_valid
    snapshot.quarantined_count += added_quarantined
    snapshot.duplicate_count += added_duplicates
    snapshot.missing_fields_count += added_missing
    snapshot.analyzed_count += len(analyzed_reviews)
    db.flush()
    return added_input, added_valid, added_quarantined, added_duplicates


def persist_and_analyze_snapshot(
    db: Session,
    product: Product,
    source_mode: str,
    normalized_reviews: list[NormalizedReview],
    run: AnalysisRun | None = None,
) -> AnalysisSnapshot:
    """Create canonical snapshot, deduplicate, quarantine invalid records, run NLP + embeddings."""
    snapshot = AnalysisSnapshot(
        product_id=product.id,
        source_mode=source_mode,
        input_count=0,
    )
    db.add(snapshot)
    db.flush()

    if run is not None:
        run.snapshot_id = snapshot.id
        run.product_id = product.id
        run.state = "analyzing"
        run.active_phase = "analyzing"
        run.progress_pct = 55
        db.flush()

    seen_hashes: set[str] = set()
    _ingest_records_into_snapshot(db, snapshot, product, normalized_reviews, seen_hashes)
    if run is not None:
        run.received_count = snapshot.input_count
        run.valid_count = snapshot.valid_count
        run.unique_count = snapshot.analyzed_count
        run.duplicate_count = snapshot.duplicate_count
        run.quarantined_count = snapshot.quarantined_count
        db.flush()
    return snapshot


async def execute_batch_step(
    db: Session,
    run: AnalysisRun,
    page_budget: int | None = None,
    time_budget_s: float | None = None,
) -> bool:
    """Execute one bounded, resumable batch step for a live AnalysisRun.

    Returns True if more batches remain, or False if the run reached a terminal or paused state.
    """
    settings = get_settings()
    max_pages_step = page_budget if page_budget is not None else settings.batch_page_budget
    max_seconds_step = time_budget_s if time_budget_s is not None else settings.batch_time_budget_seconds
    t0 = time.monotonic()

    if run.state in ("completed", "failed", "canceled", "partial"):
        return False

    if run.cancel_requested:
        run.state = "canceled"
        run.active_phase = "canceled"
        run.stop_reason = "canceled_by_user"
        run.completed_at = datetime.now(timezone.utc)
        run.status_detail = "Canceled by user."
        db.commit()
        return False

    if run.paused_requested and run.state == "paused":
        return False

    try:
        assert run.input_url, "input_url is required for live runs"
        source, _ = get_source_for_url(run.input_url)
        run.provider_used = source.adapter.name
        if run.started_at is None:
            run.started_at = datetime.now(timezone.utc)
        run.paused_requested = False
        run.state = "fetching"
        run.active_phase = "fetching"

        if run.product is None or not run.product.title:
            try:
                prod_meta = await source.resolve_product(run.input_url)
            except AccessRestrictedError as exc:
                run.state = "failed"
                run.active_phase = "failed"
                run.stop_reason = "blocked"
                run.error_message = str(exc)
                run.status_detail = exc.reason
                run.completed_at = datetime.now(timezone.utc)
                db.commit()
                return False
            product = upsert_product(db, prod_meta)
            run.product_id = product.id
        else:
            product = run.product
            prod_meta = ProductMetadata(
                marketplace=product.marketplace,
                source_product_id=product.source_product_id,
                canonical_url=product.canonical_url,
                reviews_url=product.canonical_url,
                title=product.title,
                brand=product.brand,
                category=product.category,
                variant=product.variant,
                image_url=product.image_url,
                aggregate_rating=product.aggregate_rating,
                aggregate_rating_count=product.aggregate_rating_count,
                total_written_reviews_count=product.total_written_reviews_count,
            )

        if run.snapshot_id:
            snapshot = db.get(AnalysisSnapshot, run.snapshot_id)
            if snapshot is None:
                snapshot = AnalysisSnapshot(product_id=product.id, source_mode=run.source_mode, input_count=0)
                db.add(snapshot)
                db.flush()
                run.snapshot_id = snapshot.id
        else:
            snapshot = AnalysisSnapshot(product_id=product.id, source_mode=run.source_mode, input_count=0)
            db.add(snapshot)
            db.flush()
            run.snapshot_id = snapshot.id

        seen_hashes: set[str] = set(
            db.scalars(select(Review.content_hash).where(Review.snapshot_id == snapshot.id)).all()
        )
        db.commit()

        page = max(1, int(run.current_page or 1))
        cursor = run.next_cursor
        pages_processed = 0
        stop_reason: str | None = None
        terminal_message: str | None = None

        while pages_processed < max_pages_step:
            if (time.monotonic() - t0) >= max_seconds_step and pages_processed > 0:
                break

            paused_now, canceled_now = db.execute(
                select(AnalysisRun.paused_requested, AnalysisRun.cancel_requested).where(AnalysisRun.id == run.id)
            ).one()
            if canceled_now:
                run.cancel_requested = True
                run.state = "canceled"
                run.active_phase = "canceled"
                run.stop_reason = "canceled_by_user"
                run.completed_at = datetime.now(timezone.utc)
                run.status_detail = "Canceled by user during fetch."
                db.commit()
                return False
            if paused_now:
                run.paused_requested = True
                run.state = "paused"
                run.active_phase = "paused"
                run.stop_reason = "paused_by_user"
                run.status_detail = f"Paused after saving {snapshot.analyzed_count} analyzed reviews (next page {page})."
                db.commit()
                return False

            remaining_needed: int | None = None
            if run.target_mode == "count" and run.requested_limit is not None:
                remaining_needed = max(0, int(run.requested_limit) - int(snapshot.analyzed_count))
                if remaining_needed <= 0:
                    stop_reason = "target_reached"
                    break

            # Cap total pages to safe hard ceiling (~1000 pages) on unlimited runs
            if page > 1000:
                stop_reason = "max_page_ceiling"
                break

            res = await source.fetch_review_page(prod_meta, page=page, cursor=cursor)
            pages_processed += 1
            if res.product_update is not None:
                product = upsert_product(db, res.product_update)
                prod_meta = res.product_update

            if res.status in ("blocked", "rate_limited", "quota_exhausted", "error"):
                stop_reason = res.status
                terminal_message = res.message or f"Source returned {res.status} (HTTP {res.http_status}) on page {page}."
                break

            _, added_valid, _, _ = _ingest_records_into_snapshot(
                db,
                snapshot,
                product,
                res.reviews,
                seen_hashes,
                max_unique_to_add=remaining_needed,
            )

            next_page = res.next_page or (page + 1)
            next_cursor = res.next_cursor

            run.received_count = snapshot.input_count
            run.valid_count = snapshot.valid_count
            run.unique_count = snapshot.analyzed_count
            run.duplicate_count = snapshot.duplicate_count
            run.quarantined_count = snapshot.quarantined_count

            if run.target_mode == "count" and run.requested_limit:
                run.progress_pct = min(95, max(10, int(90 * snapshot.analyzed_count / max(run.requested_limit, 1))))
            elif product.total_written_reviews_count:
                run.progress_pct = min(
                    95,
                    max(10, int(90 * snapshot.analyzed_count / max(product.total_written_reviews_count, 1))),
                )
            else:
                run.progress_pct = None

            if res.has_more and next_page == page and next_cursor == cursor:
                stop_reason = "repeating_cursor"
                break

            page = next_page
            cursor = next_cursor
            run.current_page = page
            run.next_cursor = cursor

            if run.target_mode == "count" and run.requested_limit and snapshot.analyzed_count >= run.requested_limit:
                stop_reason = "target_reached"
                break

            if not res.has_more or added_valid == 0:
                stop_reason = "all_available_exhausted" if not res.has_more else "no_new_reviews"
                break

            db.commit()

        run.current_batch += 1

        if stop_reason is None:
            paused_now, canceled_now = db.execute(
                select(AnalysisRun.paused_requested, AnalysisRun.cancel_requested).where(AnalysisRun.id == run.id)
            ).one()
            if canceled_now:
                run.cancel_requested = True
                run.state = "canceled"
                run.active_phase = "canceled"
                run.stop_reason = "canceled_by_user"
                run.completed_at = datetime.now(timezone.utc)
                run.status_detail = "Canceled by user."
                db.commit()
                return False
            if paused_now:
                run.paused_requested = True
                run.state = "paused"
                run.active_phase = "paused"
                run.stop_reason = "paused_by_user"
                run.status_detail = f"Paused after batch {run.current_batch} ({snapshot.analyzed_count} reviews saved; next page {page})."
                db.commit()
                return False

            run.state = "fetching"
            run.active_phase = "fetching"
            run.status_detail = (
                f"Batch {run.current_batch} saved ({snapshot.analyzed_count} unique reviews analyzed; "
                f"continuing from page {run.current_page})."
            )
            db.commit()
            return True

        # Finalize run cleanly
        run.stop_reason = stop_reason
        if snapshot.input_count == 0 and stop_reason in ("blocked", "rate_limited", "quota_exhausted", "error"):
            run.state = "failed"
            run.active_phase = "failed"
            run.error_message = terminal_message
            run.status_detail = terminal_message
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
            return False

        run.completed_at = datetime.now(timezone.utc)
        if run.target_mode == "count" and run.requested_limit is not None and snapshot.analyzed_count < run.requested_limit:
            run.progress_pct = min(99, max(1, int(round(100 * snapshot.analyzed_count / max(run.requested_limit, 1)))))
        else:
            run.progress_pct = 100

        if stop_reason in ("blocked", "rate_limited", "quota_exhausted", "error"):
            run.state = "partial"
            run.active_phase = "partial"
            run.status_detail = (
                f"Retrieved {snapshot.analyzed_count} valid reviews before access boundary: {terminal_message}"
            )
        elif (
            run.target_mode == "count"
            and run.requested_limit is not None
            and snapshot.analyzed_count < run.requested_limit
            and source.marketplace == "amazon_in"
        ):
            run.state = "partial"
            run.active_phase = "partial"
            run.status_detail = (
                f"Retrieved {snapshot.analyzed_count} of {run.requested_limit} requested reviews ({run.progress_pct}% target attained; "
                f"{snapshot.quarantined_count} quarantined, {snapshot.duplicate_count} duplicates)."
            )
        elif run.target_mode == "count" and run.requested_limit is not None and snapshot.analyzed_count < run.requested_limit:
            run.state = "completed"
            run.active_phase = "completed"
            run.status_detail = (
                f"Processing finished: collected {snapshot.analyzed_count} of {run.requested_limit} requested reviews "
                f"({run.progress_pct}% target attained; storefront pages exhausted)."
            )
        else:
            run.state = "completed"
            run.active_phase = "completed"
            run.status_detail = (
                f"Target reached: completed with {snapshot.analyzed_count} valid reviews "
                f"({snapshot.quarantined_count} quarantined, {snapshot.duplicate_count} duplicates)."
            )
        db.commit()
        return False
    except Exception as exc:
        db.rollback()
        run.state = "failed"
        run.active_phase = "failed"
        run.stop_reason = "error"
        run.error_message = f"{type(exc).__name__}: {str(exc)[:300]}"
        run.status_detail = run.error_message
        run.completed_at = datetime.now(timezone.utc)
        db.add(run)
        db.commit()
        return False


async def execute_live_analysis_run(db: Session, run: AnalysisRun) -> None:
    """Execute a live AnalysisRun to completion or pause using resumable batches."""
    while True:
        has_more = await execute_batch_step(db, run)
        if not has_more:
            break


def parse_csv_or_text_payload(
    content_text: str,
    product_title: str,
    marketplace: str = "import",
    source_mode: str = "import",
    column_mapping: dict[str, str] | None = None,
) -> tuple[ProductMetadata, list[NormalizedReview]]:
    """Parse CSV with optional schema mapping or plain newline-delimited review text, omitting personal PII."""
    mapping = {k.lower(): v for k, v in (column_mapping or {}).items()}
    stripped = content_text.strip()
    if not stripped:
        raise ValueError("Uploaded CSV or pasted review text is empty.")

    now_iso = utc_now_iso()
    pid = f"import-{abs(hash(product_title)) % 10**8}"
    meta = ProductMetadata(
        marketplace=marketplace,
        source_product_id=pid,
        canonical_url=f"reviewsense://{marketplace}/{pid}",
        reviews_url=f"reviewsense://{marketplace}/{pid}",
        title=product_title.strip() or "Imported Product Reviews",
    )

    records: list[NormalizedReview] = []
    first_line = stripped.splitlines()[0]
    if "," in first_line and any(
        tok in first_line.lower()
        for tok in ("review", "text", "comment", "rating", "title", mapping.get("text", "").lower())
    ):
        reader = csv.DictReader(io.StringIO(stripped))
        if not reader.fieldnames:
            raise ValueError("CSV file has no header row.")
        lower_fields = {f.lower().strip(): f for f in reader.fieldnames}
        text_col = mapping.get("text") or next(
            (lower_fields[k] for k in ("review", "text", "review_text", "comment", "body") if k in lower_fields), None
        )
        rating_col = mapping.get("rating") or next(
            (lower_fields[k] for k in ("rating", "stars", "score") if k in lower_fields), None
        )
        title_col = mapping.get("title") or next(
            (lower_fields[k] for k in ("title", "headline", "summary") if k in lower_fields), None
        )
        date_col = mapping.get("date") or next(
            (lower_fields[k] for k in ("review_date", "date", "created") if k in lower_fields), None
        )
        vp_col = mapping.get("verified_purchase") or next(
            (lower_fields[k] for k in ("verified_purchase", "verified") if k in lower_fields), None
        )

        if not text_col:
            raise ValueError("CSV must contain a 'review' or 'text' column (or provide column_mapping.text).")

        for idx, row in enumerate(reader):
            raw_text = str(row.get(text_col) or "").strip()
            cleaned = clean_review_text_preserving_signals(raw_text)
            raw_rating_val = row.get(rating_col) if rating_col else None
            star, raw_r, flags = parse_integer_star_rating(raw_rating_val) if rating_col else (None, None, ["missing_rating"])
            if not cleaned:
                flags.append("empty_text")
            title_val = clean_review_text_preserving_signals(str(row.get(title_col) or "")) if title_col else ""
            vp_raw = str(row.get(vp_col) or "").strip().lower() if vp_col else ""
            vp = "true" if vp_raw in ("true", "1", "yes") else ("false" if vp_raw in ("false", "0", "no") else "unknown")
            date_val = str(row.get(date_col)).strip() if (date_col and row.get(date_col)) else None

            records.append(
                NormalizedReview(
                    marketplace=marketplace,
                    source_product_id=pid,
                    source_review_id=f"row-{idx + 1}",
                    rating=star,
                    raw_rating=raw_r,
                    title=title_val,
                    original_text=raw_text,
                    cleaned_text=cleaned,
                    language="unknown",
                    review_date=date_val,
                    verified_purchase=vp,  # type: ignore[arg-type]
                    helpful_votes=None,
                    source_url=meta.canonical_url,
                    fetched_at=now_iso,
                    provenance=f"{source_mode}_upload",
                    content_hash=compute_content_hash(
                        marketplace,
                        pid,
                        cleaned,
                        star,
                        review_date=date_val,
                        title=title_val,
                    ),
                    quality_flags=flags,
                )
            )
    else:
        for idx, line in enumerate(stripped.splitlines()):
            raw_text = line.strip()
            if not raw_text:
                continue
            cleaned = clean_review_text_preserving_signals(raw_text)
            records.append(
                NormalizedReview(
                    marketplace=marketplace,
                    source_product_id=pid,
                    source_review_id=f"line-{idx + 1}",
                    rating=None,
                    raw_rating=None,
                    title="",
                    original_text=raw_text,
                    cleaned_text=cleaned,
                    language="unknown",
                    review_date=None,
                    verified_purchase="unknown",
                    helpful_votes=None,
                    source_url=meta.canonical_url,
                    fetched_at=now_iso,
                    provenance=f"{source_mode}_paste",
                    content_hash=compute_content_hash(marketplace, pid, cleaned, None),
                    quality_flags=["missing_rating"],
                )
            )

    if not records:
        raise ValueError("No valid review rows were parsed from the input.")
    return meta, records
