"""FastAPI dependencies: authentication, guest isolation, rate limiting, and run authorization."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Any

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.models import AnalysisRun, User
from app.db.session import get_db

_RATE_WINDOWS: dict[str, deque[float]] = defaultdict(deque)


def reset_rate_limits() -> None:
    _RATE_WINDOWS.clear()


def enforce_rate_limit(request: Request) -> None:
    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    q = _RATE_WINDOWS[client_ip]
    while q and (now - q[0]) > 60.0:
        q.popleft()
    if len(q) >= settings.rate_limit_requests_per_min:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please retry shortly.",
        )
    q.append(now)


def get_current_user_optional(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )
    user = db.get(User, payload["sub"])
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
        )
    return user


def get_guest_token(x_guest_token: str | None = Header(default=None)) -> str:
    if x_guest_token and x_guest_token.strip():
        return x_guest_token.strip()[:128]
    return "default-guest"


def authorize_run_access(
    run: AnalysisRun | None,
    user: User | None,
    guest_token: str,
    require_write: bool = False,
) -> AnalysisRun:
    """Enforce strict owner / guest / public-demo isolation on AnalysisRun."""
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis run not found.")

    if run.source_mode == "demo":
        if require_write:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Public demo analysis cannot be modified or deleted.",
            )
        return run

    if run.owner_id is not None:
        if user is None or user.id != run.owner_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this analysis.",
            )
        return run

    # Guest-owned run: isolated strictly by guest_token (must match!)
    if run.guest_token and run.guest_token != guest_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this guest analysis.",
        )
    return run


def run_to_dict(run: AnalysisRun) -> dict[str, Any]:
    prod = run.product
    return {
        "id": run.id,
        "source_mode": run.source_mode,
        "state": run.state,
        "input_url": run.input_url,
        "target_mode": run.target_mode,
        "requested_limit": run.requested_limit,
        "received_count": run.received_count,
        "valid_count": run.valid_count,
        "unique_count": run.unique_count,
        "duplicate_count": run.duplicate_count,
        "quarantined_count": run.quarantined_count,
        "current_page": run.current_page,
        "next_cursor": run.next_cursor,
        "current_batch": run.current_batch,
        "active_phase": run.active_phase,
        "stop_reason": run.stop_reason,
        "paused_requested": run.paused_requested,
        "progress_pct": run.progress_pct,
        "model_version": run.model_version,
        "provider_used": run.provider_used,
        "error_message": run.error_message,
        "status_detail": run.status_detail,
        "snapshot_id": run.snapshot_id,
        "product": {
            "id": prod.id,
            "marketplace": prod.marketplace,
            "source_product_id": prod.source_product_id,
            "canonical_url": prod.canonical_url,
            "title": prod.title,
            "brand": prod.brand,
            "category": prod.category,
            "variant": prod.variant,
            "image_url": prod.image_url,
            "aggregate_rating": prod.aggregate_rating,
            "aggregate_rating_count": prod.aggregate_rating_count,
            "total_written_reviews_count": prod.total_written_reviews_count,
        }
        if prod
        else None,
        "created_at": run.created_at.isoformat(),
        "updated_at": run.updated_at.isoformat(),
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }
