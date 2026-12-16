"use client";

import React, { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Search, SlidersHorizontal } from "lucide-react";
import { Badge, Button, Card, formatAspectLabel } from "@/components/ui/Primitives";
import {
  api,
  type ActiveFilters,
  type ReviewItem,
  type SearchEvidenceItem,
} from "@/lib/api";

export function ReviewExplorerPanel({
  runId,
  filters,
  onChangeFilters,
}: {
  runId: string;
  filters: ActiveFilters;
  onChangeFilters: (next: ActiveFilters) => void;
}) {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("default");
  const [loading, setLoading] = useState(false);
  const [showMobileFilters, setShowMobileFilters] = useState(false);

  const [semanticQuery, setSemanticQuery] = useState("");
  const [semanticResults, setSemanticResults] = useState<SearchEvidenceItem[] | null>(null);
  const [searchingSemantic, setSearchingSemantic] = useState(false);

  const pageSize = 12;

  useEffect(() => {
    setPage(1);
  }, [runId, filters, sort]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getReviews(runId, filters, page, pageSize, sort)
      .then((res) => {
        if (!active) return;
        setItems(res.items);
        setTotal(res.total);
      })
      .catch(() => {
        if (active) setItems([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [runId, filters, page, sort]);

  const handleSemanticSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = semanticQuery.trim();
    if (q.length < 2) {
      setSemanticResults(null);
      return;
    }
    setSearchingSemantic(true);
    try {
      const res = await api.semanticSearch(runId, q);
      setSemanticResults(res.results);
    } catch {
      setSemanticResults([]);
    } finally {
      setSearchingSemantic(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Supporting Reviews</h1>
        <p className="mt-1 text-sm text-muted">
          Read verified buyer feedback, filter by star rating or topic, or search by question.
        </p>
      </div>

      {/* Topic / Meaning Search + Standard Filters */}
      <Card>
        <form onSubmit={handleSemanticSearch} className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              type="text"
              value={semanticQuery}
              onChange={(e) => {
                setSemanticQuery(e.target.value);
                if (!e.target.value.trim()) setSemanticResults(null);
              }}
              placeholder="Find reviews about a topic (e.g. battery life, fabric softness, heating)..."
              aria-label="Search supporting reviews"
              className="w-full rounded-control border border-borderSubtle bg-surface py-2 pl-9 pr-3 text-sm text-ink focus:border-primary focus:bg-card focus:outline-none"
            />
          </div>
          <Button type="submit" variant="primary" disabled={searchingSemantic || semanticQuery.trim().length < 2}>
            <Search className="h-4 w-4" />
            <span>{searchingSemantic ? "Searching..." : "Find Matching Reviews"}</span>
          </Button>
          {semanticResults !== null && (
            <Button
              variant="ghost"
              onClick={() => {
                setSemanticQuery("");
                setSemanticResults(null);
              }}
            >
              Clear
            </Button>
          )}
          <Button
            variant="secondary"
            className="sm:hidden"
            onClick={() => setShowMobileFilters((v) => !v)}
          >
            <SlidersHorizontal className="h-4 w-4" />
            <span>{showMobileFilters ? "Hide filters" : "Filters"}</span>
          </Button>
        </form>

        <div className={`${showMobileFilters ? "flex" : "hidden sm:flex"} mt-4 flex-wrap items-center gap-2.5 border-t border-borderSubtle pt-3.5`}>
          <input
            type="text"
            value={filters.search || ""}
            onChange={(e) => onChangeFilters({ ...filters, search: e.target.value })}
            placeholder="Filter exact word..."
            aria-label="Filter exact keyword"
            className="w-44 rounded-control border border-borderSubtle bg-surface px-3 py-1.5 text-xs text-ink focus:border-primary focus:bg-card focus:outline-none"
          />

          <select
            aria-label="Filter reviews by rating"
            value={filters.rating ? String(filters.rating) : ""}
            onChange={(e) =>
              onChangeFilters({
                ...filters,
                rating: e.target.value ? Number(e.target.value) : null,
              })
            }
            className="rounded-control border border-borderSubtle bg-surface px-3 py-1.5 text-xs text-ink"
          >
            <option value="">All ratings</option>
            {[5, 4, 3, 2, 1].map((s) => (
              <option key={s} value={s}>
                {s}★
              </option>
            ))}
          </select>

          <select
            aria-label="Filter reviews by sentiment"
            value={filters.sentiment || "all"}
            onChange={(e) => onChangeFilters({ ...filters, sentiment: e.target.value })}
            className="rounded-control border border-borderSubtle bg-surface px-3 py-1.5 text-xs text-ink"
          >
            <option value="all">All sentiment</option>
            <option value="positive">Positive</option>
            <option value="mixed">Mixed</option>
            <option value="negative">Negative</option>
            <option value="neutral">Neutral</option>
          </select>

          <select
            aria-label="Filter reviews by topic"
            value={filters.aspect || "all"}
            onChange={(e) => onChangeFilters({ ...filters, aspect: e.target.value })}
            className="rounded-control border border-borderSubtle bg-surface px-3 py-1.5 text-xs text-ink"
          >
            <option value="all">All topics</option>
            {[
              "camera",
              "battery",
              "performance",
              "display",
              "fit_size",
              "material_fabric",
              "shade_finish",
              "build_quality",
              "audio",
              "heating",
              "value",
              "delivery",
              "packaging",
            ].map((a) => (
              <option key={a} value={a}>
                {formatAspectLabel(a)}
              </option>
            ))}
          </select>

          <select
            aria-label="Sort reviews"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="rounded-control border border-borderSubtle bg-surface px-3 py-1.5 text-xs text-ink"
          >
            <option value="default">Default order</option>
            <option value="rating_desc">Highest rating</option>
            <option value="rating_asc">Lowest rating</option>
            <option value="longest">Most detailed</option>
          </select>
        </div>
      </Card>

      {/* Topic Relevance Matches when active */}
      {semanticResults !== null && (
        <Card subtle>
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-ink">
              Top matching quotes for &ldquo;{semanticQuery}&rdquo;
            </h2>
            <span className="text-xs text-muted">{semanticResults.length} matches</span>
          </div>
          {semanticResults.length === 0 ? (
            <p className="mt-2 text-xs text-muted">No closely matching reviews found for that phrase.</p>
          ) : (
            <div className="mt-3 space-y-2.5">
              {semanticResults.map((ev) => (
                <div
                  key={ev.review_id}
                  className="rounded-xl border border-borderSubtle bg-card p-3.5 text-sm"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    {ev.rating !== null && <Badge tone="primary">{ev.rating}★</Badge>}
                    <Badge
                      tone={
                        ev.sentiment === "positive"
                          ? "positive"
                          : ev.sentiment === "negative"
                          ? "negative"
                          : "warning"
                      }
                    >
                      {ev.sentiment}
                    </Badge>
                    {ev.title && <span className="font-semibold text-ink">{ev.title}</span>}
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-muted">{ev.excerpt}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* Paginated Review List */}
      <div className="flex items-center justify-between text-xs text-muted">
        <span>
          Showing {items.length} of {total} reviews
        </span>
        <span>
          Page {page} of {totalPages}
        </span>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((k) => (
            <div key={k} className="h-24 animate-pulse rounded-card border border-borderSubtle bg-surface" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <Card>
          <p className="py-6 text-center text-sm text-muted">
            No reviews match the active filters.
          </p>
        </Card>
      ) : (
        <div className="space-y-3">
          {items.map((rev) => {
            const sentLabel = rev.sentiment?.final_label || "neutral";
            const sentTone =
              sentLabel === "positive"
                ? "positive"
                : sentLabel === "negative"
                ? "negative"
                : sentLabel === "mixed"
                ? "warning"
                : "neutral";

            return (
              <Card key={rev.id} className="p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="primary">{rev.rating !== null ? `${rev.rating}★` : "Unrated"}</Badge>
                    <Badge tone={sentTone}>{sentLabel}</Badge>
                    {rev.verified_purchase === "true" ? (
                      <Badge tone="positive">Verified buyer</Badge>
                    ) : rev.verified_purchase === "unknown" ? (
                      <Badge tone="neutral">Verification unknown</Badge>
                    ) : null}
                    {rev.sentiment?.rating_disagreement && (
                      <Badge tone="warning">Rating–text mismatch</Badge>
                    )}
                  </div>
                  <span className="text-xs text-muted">
                    {rev.review_date || "Date unavailable"} · {rev.language.toUpperCase()}
                  </span>
                </div>

                {rev.title && (
                  <h3 className="mt-2 text-sm font-semibold text-ink">{rev.title}</h3>
                )}
                <p className="mt-1 text-sm leading-relaxed text-ink/90">{rev.cleaned_text}</p>

                {rev.aspects.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {rev.aspects.map((a) => (
                      <Badge
                        key={`${rev.id}-${a.aspect}`}
                        tone={
                          a.polarity === "positive"
                            ? "positive"
                            : a.polarity === "negative"
                            ? "negative"
                            : a.polarity === "mixed"
                            ? "warning"
                            : "neutral"
                        }
                      >
                        {formatAspectLabel(a.aspect)}: {a.polarity}
                      </Badge>
                    ))}
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-2 pt-2">
          <Button
            variant="secondary"
            size="sm"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            <ChevronLeft className="h-4 w-4" />
            <span>Previous</span>
          </Button>
          <Button
            variant="secondary"
            size="sm"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
          >
            <span>Next</span>
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )}
    </div>
  );
}
