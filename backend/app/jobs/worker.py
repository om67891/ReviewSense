"""Durable DB-backed background job worker with lease recovery and graceful shutdown."""

from __future__ import annotations

import asyncio
import logging
import signal
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.models import AnalysisRun
from app.db.session import get_sessionmaker
from app.services.ingestion import execute_live_analysis_run

logger = logging.getLogger("reviewsense.worker")


def recover_stale_jobs(db: Session, stale_seconds: int = 300) -> int:
    """Re-queue runs left in active fetching/analyzing states after a worker crash/restart."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=stale_seconds)
    stale_runs = db.scalars(
        select(AnalysisRun).where(
            AnalysisRun.state.in_(["fetching", "validating", "analyzing", "indexing"]),
            AnalysisRun.locked_at.is_not(None),
            AnalysisRun.locked_at < cutoff,
        )
    ).all()
    recovered = 0
    for r in stale_runs:
        if r.attempts < r.max_attempts:
            r.state = "queued"
            r.locked_by = None
            r.locked_at = None
            r.status_detail = "Re-queued automatically after worker lease timeout."
        else:
            r.state = "failed"
            r.error_message = "Exceeded maximum worker retry attempts after stale lock recovery."
        recovered += 1
    if recovered:
        db.commit()
    return recovered


def claim_next_queued_run(db: Session, worker_id: str) -> AnalysisRun | None:
    """Claim one queued run atomically (uses SKIP LOCKED on PostgreSQL)."""
    stmt = (
        select(AnalysisRun)
        .where(AnalysisRun.state == "queued", AnalysisRun.cancel_requested.is_(False))
        .order_by(AnalysisRun.created_at.asc())
        .limit(1)
    )
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    run = db.scalar(stmt)
    if run is None:
        return None
    run.locked_by = worker_id
    run.locked_at = datetime.now(timezone.utc)
    run.attempts += 1
    db.commit()
    db.refresh(run)
    return run


async def run_worker_once(db: Session, worker_id: str) -> bool:
    recover_stale_jobs(db)
    run = claim_next_queued_run(db, worker_id)
    if run is None:
        return False
    logger.info("Claimed run=%s attempt=%s", run.id, run.attempts)
    await execute_live_analysis_run(db, run)
    return True


async def worker_loop() -> None:
    configure_logging()
    settings = get_settings()
    worker_id = f"worker-{uuid.uuid4().hex[:8]}"
    stop_event = asyncio.Event()

    def _handle_stop(*_args):
        logger.info("Shutdown signal received for %s", worker_id)
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _handle_stop)
        except Exception:
            pass

    logger.info("Started ReviewSense durable job worker %s", worker_id)
    SessionLocal = get_sessionmaker()
    while not stop_event.is_set():
        db = SessionLocal()
        try:
            processed = await run_worker_once(db, worker_id)
        except Exception as exc:
            logger.exception("Worker loop error: %s", exc)
            processed = False
        finally:
            db.close()

        if not processed:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=settings.worker_poll_interval_seconds)
            except asyncio.TimeoutError:
                pass


if __name__ == "__main__":
    asyncio.run(worker_loop())
