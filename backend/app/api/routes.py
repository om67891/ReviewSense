"""Versioned REST API routes (/api/v1/*) and health/readiness endpoints."""

from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import desc, or_, select, text
from sqlalchemy.orm import Session, selectinload

from app.analytics.metrics import compare_run_metrics, compute_snapshot_metrics
from app.api.deps import (
    authorize_run_access,
    enforce_rate_limit,
    get_current_user_optional,
    get_guest_token,
    run_to_dict,
)
from app.core.config import get_settings
from app.core.resilience import AccessRestrictedError, QuotaExhaustedError, RateLimitedError, TTLCache
from app.core.security import create_access_token, hash_password, verify_password
from app.core.ssrf import SSRFError, URLValidationError, detect_and_canonicalize_url, validate_host_and_ip
from app.db.models import AnalysisRun, AnalysisSnapshot, Comparison, Product, Review, User
from app.db.session import get_db
from app.rag.copilot import retrieve_hybrid_evidence, run_copilot_query
from app.schemas.api import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthTokenResponse,
    ChatRequest,
    CreateAnalysisRequest,
    CreateComparisonRequest,
    ImportTextRequest,
    ResolveProductRequest,
)
from app.services.exports import generate_analysis_pdf, generate_reviews_csv
from app.services.ingestion import (
    execute_batch_step,
    get_source_for_url,
    parse_csv_or_text_payload,
    persist_and_analyze_snapshot,
    upsert_product,
)
from app.sources.amazon_india import AmazonIndiaSource
from app.sources.flipkart import FlipkartSource
from app.sources.meesho import MeeshoSource
from app.sources.myntra import MyntraSource

router = APIRouter()
_METRICS_CACHE: TTLCache[dict[str, Any]] = TTLCache(max_size=128, ttl_seconds=900.0)
_METRICS_LOCK = threading.Lock()


def _query_filtered_reviews(
    db: Session,
    run: AnalysisRun,
    rating: int | None = None,
    sentiment: str | None = None,
    verified_purchase: str | None = None,
    aspect: str | None = None,
    language: str | None = None,
    search: str | None = None,
    include_quarantined: bool = False,
) -> tuple[list[Review], bool]:
    """Return reviews for a run's snapshot matching all active filters."""
    if not run.snapshot_id:
        return [], False

    stmt = (
        select(Review)
        .where(Review.snapshot_id == run.snapshot_id, Review.is_duplicate.is_(False))
        .options(selectinload(Review.sentiment_result), selectinload(Review.aspect_results))
    )
    if not include_quarantined:
        stmt = stmt.where(Review.is_quarantined.is_(False))
    if rating is not None:
        stmt = stmt.where(Review.rating == rating)
    if verified_purchase and verified_purchase != "all":
        stmt = stmt.where(Review.verified_purchase == verified_purchase)
    if language and language != "all":
        stmt = stmt.where(Review.language == language)

    reviews = list(db.scalars(stmt).all())

    is_filtered = any([
        rating is not None,
        bool(sentiment and sentiment != "all"),
        bool(verified_purchase and verified_purchase != "all"),
        bool(aspect and aspect != "all"),
        bool(language and language != "all"),
        bool(search and search.strip()),
        include_quarantined,
    ])

    if sentiment and sentiment != "all":
        reviews = [
            r for r in reviews
            if r.sentiment_result and r.sentiment_result.final_label == sentiment.lower()
        ]
    if aspect and aspect != "all":
        asp_l = aspect.lower()
        reviews = [
            r for r in reviews
            if any(ar.aspect == asp_l for ar in (r.aspect_results or []))
        ]
    if search and search.strip():
        q = search.strip().lower()
        reviews = [
            r for r in reviews
            if q in (r.cleaned_text or "").lower() or q in (r.title or "").lower()
        ]

    return reviews, is_filtered


def _filters_description(
    rating: int | None,
    sentiment: str | None,
    verified_purchase: str | None,
    aspect: str | None,
    language: str | None,
    search: str | None,
) -> str:
    parts = []
    if rating is not None:
        parts.append(f"rating={rating}")
    if sentiment and sentiment != "all":
        parts.append(f"sentiment={sentiment}")
    if verified_purchase and verified_purchase != "all":
        parts.append(f"verified={verified_purchase}")
    if aspect and aspect != "all":
        parts.append(f"aspect={aspect}")
    if language and language != "all":
        parts.append(f"language={language}")
    if search and search.strip():
        parts.append(f"search={search.strip()[:40]}")
    return ", ".join(parts) if parts else "none"


def _review_to_dict(r: Review) -> dict[str, Any]:
    return {
        "id": r.id,
        "source_review_id": r.source_review_id,
        "rating": r.rating,
        "raw_rating": r.raw_rating,
        "title": r.title,
        "original_text": r.original_text,
        "cleaned_text": r.cleaned_text,
        "language": r.language,
        "review_date": r.review_date,
        "verified_purchase": r.verified_purchase,
        "helpful_votes": r.helpful_votes,
        "source_url": r.source_url,
        "fetched_at": r.fetched_at,
        "provenance": r.provenance,
        "quality_flags": r.quality_flags or [],
        "is_duplicate": r.is_duplicate,
        "is_quarantined": r.is_quarantined,
        "word_count": r.word_count,
        "char_count": r.char_count,
        "sentiment": {
            "textblob_polarity": r.sentiment_result.textblob_polarity,
            "textblob_label": r.sentiment_result.textblob_label,
            "vader_compound": r.sentiment_result.vader_compound,
            "vader_label": r.sentiment_result.vader_label,
            "calibrated_score": r.sentiment_result.calibrated_score,
            "calibrated_label": r.sentiment_result.calibrated_label,
            "final_label": r.sentiment_result.final_label,
            "rating_disagreement": r.sentiment_result.rating_disagreement,
        }
        if r.sentiment_result
        else None,
        "aspects": [
            {
                "aspect": a.aspect,
                "polarity": a.polarity,
                "confidence": a.confidence,
                "hit_count": a.hit_count,
                "evidence_span": a.evidence_span,
            }
            for a in (r.aspect_results or [])
        ],
    }


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "reviewsense-api"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


@router.get("/api/v1/sources/health")
async def sources_health() -> dict[str, Any]:
    amz = await AmazonIndiaSource().healthcheck()
    fk = await FlipkartSource().healthcheck()
    myn = await MyntraSource().healthcheck()
    msh = await MeeshoSource().healthcheck()
    settings = get_settings()
    return {
        "sources": [amz.__dict__, fk.__dict__, myn.__dict__, msh.__dict__],
        "llm_configured": bool(settings.llm_api_key),
        "llm_model": settings.llm_model if settings.llm_api_key else "deterministic-fallback",
    }


@router.post("/api/v1/resolve-product", dependencies=[Depends(enforce_rate_limit)])
async def resolve_product(payload: ResolveProductRequest) -> dict[str, Any]:
    """Safely validate a marketplace product URL and return preview metadata + connector status."""
    try:
        validate_host_and_ip(payload.url, resolve_dns=False)
        detect_and_canonicalize_url(
            payload.url,
            resolve_dns=False,
            expected_marketplace=payload.selected_marketplace,
        )
        source, _ = get_source_for_url(payload.url)
        health = await source.healthcheck()
        meta = await source.resolve_product(payload.url)
        return {
            "marketplace": meta.marketplace,
            "source_product_id": meta.source_product_id,
            "canonical_url": meta.canonical_url,
            "title": meta.title,
            "brand": meta.brand,
            "category": meta.category,
            "variant": meta.variant,
            "image_url": meta.image_url,
            "aggregate_rating": meta.aggregate_rating,
            "aggregate_rating_count": meta.aggregate_rating_count,
            "total_written_reviews_count": meta.total_written_reviews_count,
            "health": health.__dict__,
        }
    except (SSRFError, URLValidationError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except (AccessRestrictedError, RateLimitedError, QuotaExhaustedError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


# ---- Auth Routes ----

@router.post("/api/v1/auth/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: AuthRegisterRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email, user.role)
    return {"access_token": token, "token_type": "bearer", "user_id": user.id, "email": user.email}


@router.post("/api/v1/auth/login", response_model=AuthTokenResponse)
def login(payload: AuthLoginRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    token = create_access_token(user.id, user.email, user.role)
    return {"access_token": token, "token_type": "bearer", "user_id": user.id, "email": user.email}


@router.get("/api/v1/auth/me")
def me(user: User | None = Depends(get_current_user_optional)) -> dict[str, Any]:
    if user is None:
        return {"authenticated": False, "user": None}
    return {"authenticated": True, "user": {"id": user.id, "email": user.email, "role": user.role}}


# ---- Analyses & Ingestion Routes ----

@router.post("/api/v1/analyses", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(enforce_rate_limit)])
async def create_analysis(
    payload: CreateAnalysisRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    settings = get_settings()
    if payload.idempotency_key:
        existing = db.scalar(select(AnalysisRun).where(AnalysisRun.idempotency_key == payload.idempotency_key))
        if existing is not None:
            authorize_run_access(existing, user, guest_token)
            return run_to_dict(existing)

    # SSRF and marketplace URL check before queueing
    try:
        validate_host_and_ip(payload.url, resolve_dns=False)
        detect_and_canonicalize_url(
            payload.url,
            resolve_dns=False,
            expected_marketplace=payload.selected_marketplace,
        )
        source, _ = get_source_for_url(payload.url)
        canon = await source.validate_url(payload.url)
        if payload.selected_marketplace and canon.marketplace != payload.selected_marketplace:
            raise URLValidationError(
                f"Selected marketplace '{payload.selected_marketplace}' does not match resolved URL marketplace '{canon.marketplace}'."
            )
    except (SSRFError, URLValidationError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    # Guest daily quota check
    if user is None:
        guest_runs = db.query(AnalysisRun).filter(AnalysisRun.guest_token == guest_token, AnalysisRun.source_mode == "live").count()
        if guest_runs >= settings.guest_daily_run_quota:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Guest live analysis quota reached. Please sign in.")

    prod = db.scalar(
        select(Product).where(
            Product.marketplace == canon.marketplace,
            Product.source_product_id == canon.source_product_id,
        )
    )
    if prod is None:
        prod = Product(
            marketplace=canon.marketplace,
            source_product_id=canon.source_product_id,
            canonical_url=canon.canonical_url,
        )
        db.add(prod)
        db.flush()

    req_limit = min(payload.limit, settings.max_reviews_per_run) if (payload.target_mode == "count" and payload.limit) else None
    run = AnalysisRun(
        owner_id=user.id if user else None,
        guest_token=None if user else guest_token,
        product_id=prod.id,
        source_mode="live",
        target_mode=payload.target_mode,
        input_url=canon.canonical_url,
        state="queued",
        active_phase="queued",
        requested_limit=req_limit,
        idempotency_key=payload.idempotency_key,
        status_detail=f"Queued for {canon.marketplace} ({canon.source_product_id}).",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run_to_dict(run)


@router.post("/api/v1/imports", status_code=status.HTTP_201_CREATED, dependencies=[Depends(enforce_rate_limit)])
async def import_reviews(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    settings = get_settings()
    content_type = (request.headers.get("content-type") or "").lower()

    product_title = "Imported Product Reviews"
    marketplace = "import"
    column_mapping: dict[str, str] | None = None
    content_text = ""

    if "multipart/form-data" in content_type:
        form = await request.form()
        product_title = str(form.get("product_title") or product_title)
        marketplace = str(form.get("marketplace") or marketplace)
        mapping_raw = form.get("column_mapping")
        if mapping_raw and isinstance(mapping_raw, str):
            try:
                column_mapping = json.loads(mapping_raw)
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=422, detail="Invalid column_mapping JSON.") from exc

        upload = form.get("file")
        if upload is not None and hasattr(upload, "read"):
            filename = getattr(upload, "filename", "") or ""
            if filename and not filename.lower().endswith((".csv", ".txt")):
                raise HTTPException(status_code=415, detail="Only .csv and .txt files are supported.")
            raw_bytes = await upload.read()
            if len(raw_bytes) > settings.max_upload_bytes:
                raise HTTPException(status_code=413, detail="Uploaded file exceeds 5 MB size limit.")
            try:
                content_text = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                content_text = raw_bytes.decode("latin-1")
        else:
            content_text = str(form.get("content") or "")
    else:
        try:
            body = await request.json()
            req = ImportTextRequest(**body)
            product_title = req.product_title
            marketplace = req.marketplace
            content_text = req.content
            column_mapping = req.column_mapping
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Invalid import payload: {exc}") from exc

    if len(content_text.encode("utf-8")) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Import content exceeds size limit.")

    try:
        meta, records = parse_csv_or_text_payload(
            content_text,
            product_title=product_title,
            marketplace=marketplace,
            source_mode="import",
            column_mapping=column_mapping,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    product = upsert_product(db, meta)
    run = AnalysisRun(
        owner_id=user.id if user else None,
        guest_token=None if user else guest_token,
        product_id=product.id,
        source_mode="import",
        input_url=meta.canonical_url,
        state="analyzing",
        requested_limit=len(records),
        received_count=len(records),
        provider_used="user_import",
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()

    snapshot = persist_and_analyze_snapshot(db, product, "import", records, run=run)
    run.valid_count = snapshot.valid_count
    run.progress_pct = 100
    run.state = "completed"
    run.completed_at = datetime.now(timezone.utc)
    run.status_detail = (
        f"Imported {snapshot.analyzed_count} valid reviews "
        f"({snapshot.quarantined_count} quarantined, {snapshot.duplicate_count} duplicates excluded)."
    )
    db.commit()
    db.refresh(run)
    return run_to_dict(run)


@router.get("/api/v1/analyses")
def list_analyses(
    source_mode: str | None = Query(default=None),
    state: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> list[dict[str, Any]]:
    stmt = select(AnalysisRun).options(selectinload(AnalysisRun.product)).order_by(desc(AnalysisRun.created_at))
    if user is not None:
        stmt = stmt.where(or_(AnalysisRun.owner_id == user.id, AnalysisRun.source_mode == "demo"))
    else:
        stmt = stmt.where(
            or_(
                AnalysisRun.source_mode == "demo",
                (AnalysisRun.owner_id.is_(None) & (AnalysisRun.guest_token == guest_token)),
            )
        )
    if source_mode and source_mode != "all":
        stmt = stmt.where(AnalysisRun.source_mode == source_mode)
    if state and state != "all":
        stmt = stmt.where(AnalysisRun.state == state)
    runs = db.scalars(stmt.limit(100)).all()
    return [run_to_dict(r) for r in runs]


@router.get("/api/v1/analyses/{run_id}")
def get_analysis(
    run_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token)
    assert run is not None
    return run_to_dict(run)


@router.post("/api/v1/analyses/{run_id}/step")
async def step_analysis(
    run_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    """Execute one bounded, durable batch step (ideal for Vercel serverless and UI step driving)."""
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token, require_write=True)
    assert run is not None
    if run.source_mode != "live":
        return run_to_dict(run)
    await execute_batch_step(db, run)
    if run.snapshot_id:
        with _METRICS_LOCK:
            _METRICS_CACHE.clear()
    db.refresh(run)
    return run_to_dict(run)


@router.post("/api/v1/analyses/{run_id}/pause")
def pause_analysis(
    run_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token, require_write=True)
    assert run is not None
    if run.state in ("completed", "failed", "canceled", "partial", "paused"):
        return run_to_dict(run)
    run.paused_requested = True
    run.state = "paused"
    run.active_phase = "paused"
    run.stop_reason = "paused_by_user"
    run.status_detail = f"Paused with {run.unique_count} analyzed reviews saved (next page {run.current_page})."
    db.commit()
    db.refresh(run)
    return run_to_dict(run)


@router.post("/api/v1/analyses/{run_id}/resume")
def resume_analysis(
    run_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token, require_write=True)
    assert run is not None
    if run.source_mode != "live":
        raise HTTPException(status_code=400, detail="Only live analyses can be resumed.")
    if run.state in ("completed", "canceled"):
        return run_to_dict(run)
    run.paused_requested = False
    run.cancel_requested = False
    run.stop_reason = None
    run.state = "queued"
    run.active_phase = "queued"
    run.completed_at = None
    run.error_message = None
    run.status_detail = f"Resuming from page {run.current_page} ({run.unique_count} reviews already saved)."
    db.commit()
    db.refresh(run)
    return run_to_dict(run)


@router.post("/api/v1/analyses/{run_id}/cancel")
def cancel_analysis(
    run_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token, require_write=True)
    assert run is not None
    if run.state in ("completed", "failed", "canceled"):
        return run_to_dict(run)
    run.cancel_requested = True
    if run.state in ("queued", "paused", "fetching"):
        run.state = "canceled"
        run.active_phase = "canceled"
        run.stop_reason = "canceled_by_user"
        run.completed_at = datetime.now(timezone.utc)
        run.status_detail = "Canceled by user."
    else:
        run.status_detail = "Cancellation requested."
    db.commit()
    db.refresh(run)
    return run_to_dict(run)


@router.post("/api/v1/analyses/{run_id}/retry")
def retry_analysis(
    run_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token, require_write=True)
    assert run is not None
    if run.source_mode != "live":
        raise HTTPException(status_code=400, detail="Only live URL analyses can be retried.")
    run.state = "queued"
    run.active_phase = "queued"
    run.cancel_requested = False
    run.paused_requested = False
    run.stop_reason = None
    run.error_message = None
    run.locked_by = None
    run.locked_at = None
    run.snapshot_id = None
    run.current_page = 1
    run.next_cursor = None
    run.current_batch = 0
    run.received_count = 0
    run.valid_count = 0
    run.unique_count = 0
    run.duplicate_count = 0
    run.quarantined_count = 0
    run.completed_at = None
    run.progress_pct = 0
    run.status_detail = "Re-queued for retry."
    db.commit()
    db.refresh(run)
    return run_to_dict(run)


@router.delete("/api/v1/analyses/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(
    run_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> Response:
    run = db.get(AnalysisRun, run_id)
    authorize_run_access(run, user, guest_token, require_write=True)
    assert run is not None
    snap_id = run.snapshot_id
    db.delete(run)
    db.flush()
    if snap_id:
        with _METRICS_LOCK:
            _METRICS_CACHE.clear()
        snap = db.get(AnalysisSnapshot, snap_id)
        if snap is not None:
            db.delete(snap)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/v1/analyses/{run_id}/metrics")
def get_analysis_metrics(
    run_id: str,
    rating: int | None = Query(default=None, ge=1, le=5),
    sentiment: str | None = Query(default=None),
    verified_purchase: str | None = Query(default=None),
    aspect: str | None = Query(default=None),
    language: str | None = Query(default=None),
    search: str | None = Query(default=None),
    include_quarantined: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token)
    assert run is not None
    if not run.snapshot_id:
        raise HTTPException(status_code=409, detail="Analysis has not produced a snapshot yet.")
    cache_key = (
        f"{run.snapshot_id}:{rating}:{sentiment}:{verified_purchase}:"
        f"{aspect}:{language}:{search}:{include_quarantined}"
    )
    with _METRICS_LOCK:
        cached = _METRICS_CACHE.get(cache_key)
    if cached is not None:
        return {**cached, "run_id": run.id, "source_mode": run.source_mode, "state": run.state}

    snapshot = db.get(AnalysisSnapshot, run.snapshot_id)
    reviews, is_filtered = _query_filtered_reviews(
        db,
        run,
        rating=rating,
        sentiment=sentiment,
        verified_purchase=verified_purchase,
        aspect=aspect,
        language=language,
        search=search,
        include_quarantined=include_quarantined,
    )
    metrics = compute_snapshot_metrics(
        reviews,
        snapshot,
        run.product,
        filtered_mode=is_filtered,
        requested_limit=run.requested_limit,
        stop_reason=run.stop_reason,
    )
    with _METRICS_LOCK:
        _METRICS_CACHE.set(cache_key, metrics)
    metrics["run_id"] = run.id
    metrics["source_mode"] = run.source_mode
    metrics["state"] = run.state
    return metrics


@router.get("/api/v1/analyses/{run_id}/reviews")
def get_analysis_reviews(
    run_id: str,
    rating: int | None = Query(default=None, ge=1, le=5),
    sentiment: str | None = Query(default=None),
    verified_purchase: str | None = Query(default=None),
    aspect: str | None = Query(default=None),
    language: str | None = Query(default=None),
    search: str | None = Query(default=None),
    include_quarantined: bool = Query(default=False),
    sort: str = Query(default="default"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id))
    authorize_run_access(run, user, guest_token)
    assert run is not None
    reviews, _ = _query_filtered_reviews(
        db,
        run,
        rating=rating,
        sentiment=sentiment,
        verified_purchase=verified_purchase,
        aspect=aspect,
        language=language,
        search=search,
        include_quarantined=include_quarantined,
    )
    if sort == "rating_desc":
        reviews.sort(key=lambda r: (r.rating or 0), reverse=True)
    elif sort == "rating_asc":
        reviews.sort(key=lambda r: (r.rating if r.rating is not None else 99))
    elif sort == "longest":
        reviews.sort(key=lambda r: r.word_count, reverse=True)

    total = len(reviews)
    start = (page - 1) * page_size
    sliced = reviews[start : start + page_size]
    return {
        "run_id": run.id,
        "snapshot_id": run.snapshot_id,
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_review_to_dict(r) for r in sliced],
    }


@router.get("/api/v1/analyses/{run_id}/aspects")
def get_analysis_aspects(
    run_id: str,
    rating: int | None = Query(default=None, ge=1, le=5),
    sentiment: str | None = Query(default=None),
    verified_purchase: str | None = Query(default=None),
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token)
    assert run is not None
    if not run.snapshot_id:
        raise HTTPException(status_code=409, detail="Analysis has not produced a snapshot yet.")
    snapshot = db.get(AnalysisSnapshot, run.snapshot_id)
    reviews, is_filtered = _query_filtered_reviews(
        db, run, rating=rating, sentiment=sentiment, verified_purchase=verified_purchase, language=language
    )
    metrics = compute_snapshot_metrics(
        reviews,
        snapshot,
        run.product,
        filtered_mode=is_filtered,
        requested_limit=run.requested_limit,
        stop_reason=run.stop_reason,
    )
    return {
        "run_id": run.id,
        "analyzed_reviews": metrics["kpis"]["analyzed_reviews"],
        "aspects": metrics["aspects"],
        "complaint_clusters": metrics["complaint_clusters"],
        "aspect_by_rating": metrics["aspect_by_rating"],
    }


@router.get("/api/v1/analyses/{run_id}/search")
def semantic_search_reviews(
    run_id: str,
    q: str = Query(min_length=2, max_length=300),
    top_k: int = Query(default=8, ge=1, le=30),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id))
    authorize_run_access(run, user, guest_token)
    assert run is not None
    if not run.snapshot_id:
        return {"run_id": run.id, "query": q, "results": []}
    results = retrieve_hybrid_evidence(db, [run.snapshot_id], q, top_k=top_k, min_score=0.05)
    return {
        "run_id": run.id,
        "query": q,
        "results": [r.__dict__ for r in results],
    }


@router.get("/api/v1/analyses/{run_id}/export")
def export_analysis(
    run_id: str,
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    rating: int | None = Query(default=None, ge=1, le=5),
    sentiment: str | None = Query(default=None),
    verified_purchase: str | None = Query(default=None),
    aspect: str | None = Query(default=None),
    language: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> Response:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == run_id).options(selectinload(AnalysisRun.product)))
    authorize_run_access(run, user, guest_token)
    assert run is not None
    if not run.snapshot_id:
        raise HTTPException(status_code=409, detail="Analysis has not produced a snapshot yet.")

    reviews, is_filtered = _query_filtered_reviews(
        db,
        run,
        rating=rating,
        sentiment=sentiment,
        verified_purchase=verified_purchase,
        aspect=aspect,
        language=language,
        search=search,
    )
    filters_desc = _filters_description(rating, sentiment, verified_purchase, aspect, language, search)
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", run.id)[:16]

    if format == "csv":
        csv_body = generate_reviews_csv(reviews, run, run.product, filters_desc=filters_desc)
        return PlainTextResponse(
            content=csv_body,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="reviewsense-{safe_id}.csv"'},
        )

    snapshot = db.get(AnalysisSnapshot, run.snapshot_id)
    metrics = compute_snapshot_metrics(
        reviews,
        snapshot,
        run.product,
        filtered_mode=is_filtered,
        requested_limit=run.requested_limit,
        stop_reason=run.stop_reason,
    )
    pdf_bytes = generate_analysis_pdf(run, run.product, metrics, filters_desc=filters_desc)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="reviewsense-{safe_id}.pdf"'},
    )


# ---- Comparisons & RAG Copilot ----

@router.post("/api/v1/comparisons", status_code=status.HTTP_201_CREATED)
def create_comparison(
    payload: CreateComparisonRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    items = []
    for rid in payload.run_ids:
        run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == rid).options(selectinload(AnalysisRun.product)))
        authorize_run_access(run, user, guest_token)
        assert run is not None
        if not run.snapshot_id:
            raise HTTPException(status_code=409, detail=f"Run {rid} is not yet analyzed.")
        snap = db.get(AnalysisSnapshot, run.snapshot_id)
        revs, _ = _query_filtered_reviews(db, run)
        metrics = compute_snapshot_metrics(revs, snap, run.product)
        items.append({
            "run_id": run.id,
            "product_title": run.product.title if run.product else "Untitled Product",
            "marketplace": run.product.marketplace if run.product else "unknown",
            "source_mode": run.source_mode,
            "variant": run.product.variant if run.product else None,
            "fetched_at": run.completed_at.isoformat() if run.completed_at else run.created_at.isoformat(),
            "metrics": metrics,
        })

    summary = compare_run_metrics(items)
    comp = Comparison(
        owner_id=user.id if user else None,
        guest_token=None if user else guest_token,
        title=payload.title,
        run_ids_json=payload.run_ids,
        summary_json=summary,
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)
    return {"id": comp.id, "title": comp.title, "run_ids": comp.run_ids_json, **comp.summary_json}


@router.get("/api/v1/comparisons")
def list_comparisons(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> list[dict[str, Any]]:
    stmt = select(Comparison).order_by(desc(Comparison.created_at))
    if user is not None:
        stmt = stmt.where(Comparison.owner_id == user.id)
    else:
        stmt = stmt.where(Comparison.owner_id.is_(None), Comparison.guest_token == guest_token)
    rows = db.scalars(stmt.limit(50)).all()
    return [
        {"id": c.id, "title": c.title, "run_ids": c.run_ids_json, "created_at": c.created_at.isoformat(), **c.summary_json}
        for c in rows
    ]


@router.post("/api/v1/chat", dependencies=[Depends(enforce_rate_limit)])
async def chat_copilot(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
    guest_token: str = Depends(get_guest_token),
) -> dict[str, Any]:
    run = db.scalar(select(AnalysisRun).where(AnalysisRun.id == payload.run_id))
    authorize_run_access(run, user, guest_token)
    assert run is not None
    result = await run_copilot_query(db, run, payload.question)
    return {"run_id": run.id, "question": payload.question, **result}
