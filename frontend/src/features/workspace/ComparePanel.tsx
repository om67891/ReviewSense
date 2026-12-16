"use client";

import React, { useState } from "react";
import Image from "next/image";
import { AlertTriangle, GitCompare, Loader2 } from "lucide-react";
import { MarketplaceEmblem, MARKETPLACE_META } from "@/components/Logo";
import { Badge, Button, Card, formatAspectLabel } from "@/components/ui/Primitives";
import {
  api,
  type AnalysisRun,
  type ComparisonResponse,
  type MarketplaceId,
} from "@/lib/api";

export function ComparePanel({ runs }: { runs: AnalysisRun[] }) {
  const readyRuns = runs.filter((r) => Boolean(r.snapshot_id));
  const [selectedIds, setSelectedIds] = useState<string[]>(() =>
    readyRuns.slice(0, 2).map((r) => r.id)
  );
  const [title, setTitle] = useState("Product Comparison");
  const [result, setResult] = useState<ComparisonResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggleRun = (id: string) => {
    setSelectedIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 4) return prev;
      return [...prev, id];
    });
  };

  const handleCompare = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (selectedIds.length < 2) {
      setError("Pick at least 2 analyzed products to compare.");
      return;
    }
    setLoading(true);
    try {
      const comp = await api.createComparison(title.trim() || "Product Comparison", selectedIds);
      setResult(comp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not compare selected products.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Compare Products</h1>
        <p className="mt-1 text-sm text-muted">
          Compare customer sentiment, ratings, and shared topics across 2 to 4 analyzed products.
        </p>
      </div>

      <Card>
        <form onSubmit={handleCompare} className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex-1">
              <label htmlFor="comp-title" className="block text-xs font-semibold uppercase tracking-wide text-muted">
                Comparison Title
              </label>
              <input
                id="comp-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="mt-1.5 w-full rounded-control border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-ink focus:border-primary focus:bg-card focus:outline-none"
              />
            </div>
            <Button type="submit" variant="primary" disabled={loading || selectedIds.length < 2}>
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <GitCompare className="h-4 w-4" />}
              <span>Compare Selected ({selectedIds.length})</span>
            </Button>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {readyRuns.map((r) => {
              const checked = selectedIds.includes(r.id);
              const market =
                MARKETPLACE_META[r.product?.marketplace as MarketplaceId]?.name ||
                r.product?.marketplace ||
                "Store";
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => toggleRun(r.id)}
                  className={`flex items-center justify-between gap-3 rounded-xl border p-3 text-left transition-colors ${
                    checked
                      ? "border-primary bg-primarySoft/35 ring-1 ring-primary/30"
                      : "border-borderSubtle bg-surface hover:border-primary/40"
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <MarketplaceEmblem marketplace={r.product?.marketplace || "flipkart"} className="h-8 w-8 shrink-0" />
                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold text-ink">
                        {r.product?.title || "Analyzed Product"}
                      </div>
                      <div className="text-xs text-muted">
                        {market} · {r.unique_count || r.valid_count} reviews
                      </div>
                    </div>
                  </div>
                  <Badge tone={checked ? "primary" : "neutral"}>
                    {checked ? "Selected" : "Select"}
                  </Badge>
                </button>
              );
            })}
          </div>

          {error && (
            <div className="flex items-center gap-2 rounded-xl border border-negative/30 bg-negativeSoft p-3 text-xs text-negative">
              <AlertTriangle className="h-4 w-4" />
              <span>{error}</span>
            </div>
          )}
        </form>
      </Card>

      {result && (
        <div className="space-y-5">
          {result.disclosures.length > 0 && (
            <div className="space-y-2 rounded-card border border-warning/35 bg-warningSoft p-4 text-xs text-ink">
              <div className="flex items-center gap-2 font-semibold">
                <AlertTriangle className="h-4 w-4 text-warning" />
                <span>Important comparison notes</span>
              </div>
              <ul className="list-disc space-y-1 pl-5 text-muted">
                {result.disclosures.map((d, idx) => (
                  <li key={idx}>{d}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            {result.products.map((p) => {
              const matchedRun = runs.find((r) => r.id === p.run_id);
              const imgUrl = matchedRun?.product?.image_url;
              return (
                <Card key={p.run_id}>
                  <div className="flex items-start gap-3">
                    {imgUrl ? (
                      <Image
                        src={imgUrl}
                        alt={p.title}
                        width={48}
                        height={48}
                        unoptimized
                        className="h-12 w-12 shrink-0 rounded-lg border border-borderSubtle bg-white object-contain p-0.5"
                      />
                    ) : (
                      <MarketplaceEmblem marketplace={p.marketplace} className="h-10 w-10 shrink-0" />
                    )}
                    <div className="min-w-0">
                      <Badge tone="primary">
                        {MARKETPLACE_META[p.marketplace as MarketplaceId]?.shortName || p.marketplace}
                      </Badge>
                      <h3 className="mt-1 line-clamp-2 text-sm font-semibold text-ink">{p.title}</h3>
                    </div>
                  </div>
                  <div className="mt-3 space-y-1.5 text-xs">
                    <div className="flex justify-between">
                      <span className="text-muted">Reviews analyzed</span>
                      <strong>{p.analyzed_reviews}</strong>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted">Sample rating</span>
                      <strong>{p.mean_sample_rating?.toFixed(2) ?? "—"}★</strong>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted">Positive share</span>
                      <strong className="text-positive">{p.positive_sentiment_pct ?? 0}%</strong>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted">Negative share</span>
                      <strong className="text-negative">{p.negative_sentiment_pct ?? 0}%</strong>
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>

          {result.comparable_aspects.length > 0 && (
            <Card>
              <h3 className="text-base font-semibold text-ink">Shared Topic Comparison</h3>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-borderSubtle text-muted">
                      <th className="py-2 pr-4 font-semibold">Topic</th>
                      {result.products.map((p) => (
                        <th key={p.run_id} className="px-3 py-2 font-semibold">
                          {p.title.slice(0, 26)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {result.comparable_aspects.map((row) => (
                      <tr key={row.aspect} className="border-b border-borderSubtle/60">
                        <td className="py-2.5 pr-4 font-medium text-ink">
                          {formatAspectLabel(row.aspect)}
                        </td>
                        {result.products.map((p) => {
                          const cell = row.products[p.run_id];
                          return (
                            <td key={p.run_id} className="px-3 py-2.5 text-muted">
                              {cell && cell.reviews_mentioning > 0 ? (
                                <span>
                                  <strong className="text-positive">
                                    {cell.positive_share_pct ?? 0}% pos
                                  </strong>{" "}
                                  ({cell.reviews_mentioning})
                                </span>
                              ) : (
                                "—"
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
