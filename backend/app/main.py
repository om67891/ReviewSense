"""FastAPI application entrypoint with CORS, Request IDs, safe errors, and optional embedded worker."""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_var
from app.db.models import Base
from app.db.session import get_engine, get_sessionmaker
from app.jobs.worker import run_worker_once
from app.services.demo_seed import seed_demo_analysis

logger = logging.getLogger("reviewsense.api")


async def _embedded_worker_task(stop_event: asyncio.Event) -> None:
    worker_id = f"embedded-{uuid.uuid4().hex[:6]}"
    SessionLocal = get_sessionmaker()
    while not stop_event.is_set():
        db = SessionLocal()
        try:
            processed = await run_worker_once(db, worker_id)
        except Exception as exc:
            logger.exception("Embedded worker error: %s", exc)
            processed = False
        finally:
            db.close()
        if not processed:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.8)
            except asyncio.TimeoutError:
                pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    settings = get_settings()
    engine = get_engine()
    Base.metadata.create_all(bind=engine)

    if settings.demo_seed_on_startup:
        db = get_sessionmaker()()
        try:
            seed_demo_analysis(db)
        finally:
            db.close()

    stop_event = asyncio.Event()
    worker_task = None
    embedded_default = "false" if os.getenv("VERCEL") else "true"
    if os.getenv("EMBEDDED_WORKER", embedded_default).lower() in ("1", "true", "yes"):
        worker_task = asyncio.create_task(_embedded_worker_task(stop_event))

    try:
        yield
    finally:
        stop_event.set()
        if worker_task is not None:
            await worker_task


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ReviewSense API",
        version="1.0.0",
        description="Evidence-grounded consumer product review intelligence API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_var.set(rid)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = rid
            return response
        except Exception:
            logger.exception("Unhandled exception for path=%s", request.url.path)
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error", "request_id": rid},
                headers={"X-Request-ID": rid},
            )
        finally:
            request_id_var.reset(token)

    app.include_router(router)
    return app


app = create_app()
