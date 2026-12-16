"""ASGI entrypoint for Vercel Services and Uvicorn."""

from app.main import app

__all__ = ["app"]
