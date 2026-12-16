"""Pydantic v2 request and response schemas for ReviewSense API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

MarketplaceId = Literal["amazon_in", "flipkart", "myntra", "meesho"]


class AuthRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class AuthLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str


class ResolveProductRequest(BaseModel):
    url: str = Field(min_length=10, max_length=2048)
    selected_marketplace: MarketplaceId | None = None


class CreateAnalysisRequest(BaseModel):
    url: str = Field(min_length=10, max_length=2048)
    selected_marketplace: MarketplaceId | None = None
    target_mode: Literal["count", "all"] = "count"
    limit: int | None = Field(default=100, ge=1, le=50000)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def _validate_target_limit(self) -> "CreateAnalysisRequest":
        if self.target_mode == "count" and self.limit is None:
            self.limit = 100
        if self.target_mode == "all":
            self.limit = None
        return self


class ImportTextRequest(BaseModel):
    product_title: str = Field(default="Imported Product Reviews", min_length=2, max_length=200)
    marketplace: str = Field(default="import", max_length=32)
    content: str = Field(min_length=3, max_length=10_000_000)
    column_mapping: dict[str, str] | None = None


class CreateComparisonRequest(BaseModel):
    title: str = Field(default="Product Comparison", min_length=2, max_length=200)
    run_ids: list[str] = Field(min_length=2, max_length=4)


class ChatRequest(BaseModel):
    run_id: str
    question: str = Field(min_length=2, max_length=1000)


class ProductSummary(BaseModel):
    id: str
    marketplace: str
    source_product_id: str
    canonical_url: str
    title: str | None
    brand: str | None = None
    category: str | None = None
    variant: str | None = None
    image_url: str | None = None
    aggregate_rating: float | None = None
    aggregate_rating_count: int | None = None
    total_written_reviews_count: int | None = None


class AnalysisRunResponse(BaseModel):
    id: str
    source_mode: Literal["live", "import", "demo"]
    state: str
    input_url: str | None = None
    target_mode: Literal["count", "all"] = "count"
    requested_limit: int | None = None
    received_count: int
    valid_count: int
    unique_count: int = 0
    duplicate_count: int = 0
    quarantined_count: int = 0
    current_page: int = 1
    next_cursor: str | None = None
    current_batch: int = 0
    active_phase: str = "queued"
    stop_reason: str | None = None
    paused_requested: bool = False
    progress_pct: int | None = 0
    model_version: str
    provider_used: str | None = None
    error_message: str | None = None
    status_detail: str | None = None
    snapshot_id: str | None = None
    product: ProductSummary | None = None
    created_at: str
    updated_at: str
    completed_at: str | None = None


class ReviewItemResponse(BaseModel):
    id: str
    source_review_id: str | None = None
    rating: int | None = None
    raw_rating: float | None = None
    title: str
    original_text: str
    cleaned_text: str
    language: str
    review_date: str | None = None
    verified_purchase: str
    helpful_votes: int | None = None
    source_url: str
    fetched_at: str
    provenance: str
    quality_flags: list[str]
    is_duplicate: bool
    is_quarantined: bool
    word_count: int
    char_count: int
    sentiment: dict[str, Any] | None = None
    aspects: list[dict[str, Any]] = Field(default_factory=list)


class PaginatedReviewsResponse(BaseModel):
    run_id: str
    snapshot_id: str | None
    total: int
    page: int
    page_size: int
    items: list[ReviewItemResponse]
