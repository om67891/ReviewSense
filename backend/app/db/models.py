"""Canonical SQLAlchemy models for ReviewSense."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


JSONType = JSON().with_variant(JSONB(), "postgresql")
EmbeddingVectorType = Vector(128).with_variant(JSON(), "sqlite")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="user", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    runs: Mapped[list[AnalysisRun]] = relationship(back_populates="owner")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("marketplace", "source_product_id", name="uq_product_marketplace_pid"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    marketplace: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_product_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    canonical_url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand: Mapped[str | None] = mapped_column(String(255), nullable=True)
    category: Mapped[str | None] = mapped_column(String(255), nullable=True)
    variant: Mapped[str | None] = mapped_column(String(255), nullable=True)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    aggregate_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    aggregate_rating_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_written_reviews_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )

    snapshots: Mapped[list[AnalysisSnapshot]] = relationship(back_populates="product")
    runs: Mapped[list[AnalysisRun]] = relationship(back_populates="product")


class AnalysisSnapshot(Base):
    __tablename__ = "analysis_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    source_mode: Mapped[str] = mapped_column(String(16), nullable=False)  # live | import | demo
    input_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quarantined_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_fields_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    analyzed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    product: Mapped[Product] = relationship(back_populates="snapshots")
    reviews: Mapped[list[Review]] = relationship(back_populates="snapshot", cascade="all, delete-orphan")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        Index("ix_reviews_snapshot_product", "snapshot_id", "product_id"),
        Index("ix_reviews_content_hash", "snapshot_id", "content_hash"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("analysis_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_review_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raw_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    title: Mapped[str] = mapped_column(Text, default="", nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    cleaned_text: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    review_date: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verified_purchase: Mapped[str] = mapped_column(String(16), default="unknown", nullable=False)
    helpful_votes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at: Mapped[str] = mapped_column(String(64), nullable=False)
    provenance: Mapped[str] = mapped_column(String(64), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    quality_flags: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_quarantined: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    variant: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    snapshot: Mapped[AnalysisSnapshot] = relationship(back_populates="reviews")
    sentiment_result: Mapped[SentimentResult | None] = relationship(
        back_populates="review", uselist=False, cascade="all, delete-orphan"
    )
    aspect_results: Mapped[list[AspectResult]] = relationship(
        back_populates="review", cascade="all, delete-orphan"
    )
    embedding: Mapped[ReviewEmbedding | None] = relationship(
        back_populates="review", uselist=False, cascade="all, delete-orphan"
    )


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    __table_args__ = (
        Index("ix_runs_state_created", "state", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    guest_token: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    snapshot_id: Mapped[str | None] = mapped_column(
        ForeignKey("analysis_snapshots.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_mode: Mapped[str] = mapped_column(String(16), nullable=False)  # live | import | demo
    input_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    state: Mapped[str] = mapped_column(String(24), default="queued", nullable=False, index=True)
    target_mode: Mapped[str] = mapped_column(String(16), default="count", nullable=False)  # count | all
    requested_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    received_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unique_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quarantined_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_page: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    next_cursor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    current_batch: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active_phase: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    stop_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    progress_pct: Mapped[int | None] = mapped_column(Integer, default=0, nullable=True)
    model_version: Mapped[str] = mapped_column(String(64), default="reviewsense-nlp-engine", nullable=False)
    provider_used: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    paused_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    locked_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )

    owner: Mapped[User | None] = relationship(back_populates="runs")
    product: Mapped[Product | None] = relationship(back_populates="runs")
    snapshot: Mapped[AnalysisSnapshot | None] = relationship()


class SentimentResult(Base):
    __tablename__ = "sentiment_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    review_id: Mapped[str] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("analysis_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    textblob_polarity: Mapped[float] = mapped_column(Float, nullable=False)
    textblob_label: Mapped[str] = mapped_column(String(16), nullable=False)
    vader_compound: Mapped[float] = mapped_column(Float, nullable=False)
    vader_label: Mapped[str] = mapped_column(String(16), nullable=False)
    calibrated_label: Mapped[str] = mapped_column(String(16), nullable=False)
    calibrated_score: Mapped[float] = mapped_column(Float, nullable=False)
    final_label: Mapped[str] = mapped_column(String(16), nullable=False)  # positive | negative | neutral | mixed
    rating_disagreement: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    review: Mapped[Review] = relationship(back_populates="sentiment_result")


class AspectResult(Base):
    __tablename__ = "aspect_results"
    __table_args__ = (
        Index("ix_aspect_snapshot_aspect", "snapshot_id", "aspect"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    review_id: Mapped[str] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False, index=True
    )
    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("analysis_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    aspect: Mapped[str] = mapped_column(String(64), nullable=False)
    polarity: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    hit_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    evidence_span: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    review: Mapped[Review] = relationship(back_populates="aspect_results")


class ReviewEmbedding(Base):
    __tablename__ = "review_embeddings"
    __table_args__ = (
        Index("ix_embed_snapshot_product", "snapshot_id", "product_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    review_id: Mapped[str] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("analysis_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    embedding: Mapped[list[float]] = mapped_column(EmbeddingVectorType, nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), default="hashed-tfidf-128", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    review: Mapped[Review] = relationship(back_populates="embedding")


class Comparison(Base):
    __tablename__ = "comparisons"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    guest_token: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    run_ids_json: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    summary_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
