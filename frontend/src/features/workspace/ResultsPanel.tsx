"use client";

import React, { useState } from "react";
import Image from "next/image";
import {
  AlertTriangle,
  ArrowRight,
  BatteryCharging,
  Camera,
  ChevronRight,
  Cpu,
  Download,
  ExternalLink,
  Info,
  MessageSquareQuote,
  MonitorSmartphone,
  Package,
  Palette,
  ShieldCheck,
  Shirt,
  Star,
  Tag,
  Thermometer,
  Truck,
  Volume2,
  Wifi,
} from "lucide-react";
import { MarketplaceEmblem, MARKETPLACE_META } from "@/components/Logo";
import {
  Badge,
  Button,
  Card,
  formatAspectLabel,
  formatCoverageBadge,
} from "@/components/ui/Primitives";
import { AdvancedAnalyticsAccordion } from "@/features/workspace/AdvancedAnalyticsAccordion";
import {
  api,
  type ActiveFilters,
  type AnalysisRun,
  type AspectSummary,
  type MarketplaceId,
  type SnapshotMetrics,
} from "@/lib/api";

function AspectIcon({ aspect }: { aspect: string }) {
  const cls = "h-4 w-4 text-muted shrink-0";
  switch (aspect) {
    case "camera":
      return <Camera className={cls} />;
    case "battery":
      return <BatteryCharging className={cls} />;
    case "performance":
      return <Cpu className={cls} />;
    case "display":
      return <MonitorSmartphone className={cls} />;
    case "audio":
      return <Volume2 className={cls} />;
    case "value":
      return <Tag className={cls} />;
    case "heating":
      return <Thermometer className={cls} />;
    case "connectivity":
      return <Wifi className={cls} />;
    case "fit_size":
    case "material_fabric":
      return <Shirt className={cls} />;
    case "shade_finish":
      return <Palette className={cls} />;
    case "packaging":
      return <Package className={cls} />;
    case "delivery":
      return <Truck className={cls} />;
    default:
      return <ShieldCheck className={cls} />;
  }
}

function StarRow({ rating }: { rating: number }) {
  const stars = [1, 2, 3, 4, 5];
  return (
    <span role="img" className="inline-flex items-center gap-0.5" aria-label={`${rating} out of 5 stars`}>
      {stars.map((s) => {
        const filled = rating >= s - 0.25;
        return (
          <Star
            key={s}
            className={`h-4 w-4 ${filled ? "fill-amber-400 text-amber-400" : "fill-slate-200 text-slate-200 dark:fill-slate-700 dark:text-slate-700"}`}
          />
        );
      })}
    </span>
  );
}

function SentimentDonutChart({
  distribution,
}: {
  distribution: Array<{ label: string; count: number; pct: number }>;
}) {
  const ordered = ["positive", "mixed", "neutral", "negative"].map((lbl) => {
    const found = distribution.find((d) => d.label === lbl);
    return found || { label: lbl, count: 0, pct: 0 };
  });

  const colorMap: Record<string, string> = {
    positive: "#16A34A",
    mixed: "#F59E0B",
    neutral: "#94A3B8",
    negative: "#DC2626",
  };

  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  let cumulative = 0;

  const totalPct = ordered.reduce((acc, s) => acc + s.pct, 0);
  const posItem = ordered[0];

  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-center">
      <div className="relative h-36 w-36 shrink-0">
        <svg viewBox="0 0 140 140" className="h-full w-full -rotate-90" role="img" aria-label={`Sentiment chart: ${posItem.pct}% positive`}>
          <circle
            cx="70"
            cy="70"
            r={radius}
            fill="transparent"
            stroke="var(--rs-border)"
            strokeWidth="18"
          />
          {totalPct > 0 &&
            ordered.map((slice) => {
              if (slice.pct <= 0) return null;
              const dash = (slice.pct / 100) * circumference;
              const offset = -cumulative;
              cumulative += dash;
              return (
                <circle
                  key={slice.label}
                  cx="70"
                  cy="70"
                  r={radius}
                  fill="transparent"
                  stroke={colorMap[slice.label]}
                  strokeWidth="18"
                  strokeDasharray={`${dash} ${circumference}`}
                  strokeDashoffset={offset}
                />
              );
            })}
        </svg>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-2xl font-bold text-ink">{Math.round(posItem.pct)}%</span>
          <span className="text-[11px] font-medium text-muted">Positive</span>
        </div>
      </div>

      <ul className="flex-1 space-y-2.5 text-sm w-full">
        {ordered.map((row) => (
          <li key={row.label} className="flex items-center justify-between gap-3">
            <span className="inline-flex items-center gap-2 font-medium text-ink capitalize">
              <span
                className="h-2.5 w-2.5 rounded-sm shrink-0"
                style={{ backgroundColor: colorMap[row.label] }}
              />
              <span>{row.label}</span>
            </span>
            <span className="text-xs text-muted tabular-nums">
              {row.count} {row.count === 1 ? "review" : "reviews"} ({Math.round(row.pct)}%)
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function aspectStatusBadge(asp: AspectSummary): {
  label: string;
  tone: "positive" | "warning" | "negative" | "neutral";
  barColor: string;
} {
  const pos = asp.positive_share_pct ?? 0;
  const neg = asp.negative_share_pct ?? 0;
  if (asp.positive > 0 && asp.negative > 0 && pos < 70) {
    return { label: "Mixed feedback", tone: "warning", barColor: "#F59E0B" };
  }
  if (neg >= 45 || (asp.negative > asp.positive && asp.negative > 0)) {
    return { label: "Some complaints", tone: "negative", barColor: "#DC2626" };
  }
  if (pos >= 60 && asp.positive > 0) {
    return { label: "Generally positive", tone: "positive", barColor: "#16A34A" };
  }
  if (asp.neutral === asp.reviews_mentioning) {
    return { label: "Neutral mentions", tone: "neutral", barColor: "#94A3B8" };
  }
  return { label: "Mixed feedback", tone: "warning", barColor: "#F59E0B" };
}

export function ResultsPanel({
  run,
  metrics,
  filters,
  onChangeFilters,
  onOpenReviews,
}: {
  run: AnalysisRun;
  metrics: SnapshotMetrics | null;
  filters: ActiveFilters;
  onChangeFilters: (next: ActiveFilters) => void;
  onOpenReviews: (aspect?: string) => void;
}) {
  const [expandedAspect, setExpandedAspect] = useState<string | null>(null);

  if (!run.snapshot_id || !metrics) {
    return (
      <Card>
        <div className="py-10 text-center">
          <p className="text-base font-semibold text-ink">Waiting for review data</p>
          <p className="mt-1 text-sm text-muted">
            {run.status_detail || "Start or resume an analysis to view buyer sentiment and insights."}
          </p>
        </div>
      </Card>
    );
  }

  const coverage = formatCoverageBadge(metrics.quality.sample_coverage_band);
  const marketName =
    MARKETPLACE_META[run.product?.marketplace as MarketplaceId]?.name ||
    run.product?.marketplace ||
    "Storefront";

  const verifiedBuyers = metrics.kpis.verified_buyer_count ?? 0;
  const noticeText =
    metrics.quality.sample_coverage_band === "very_limited" ||
    metrics.quality.sample_coverage_band === "small" ||
    run.state === "partial"
      ? metrics.consumer_summary?.sample_warning || run.status_detail
      : null;

  return (
    <div className="space-y-6">
      {/* Product Header Grid (Matches Reference Image 3 Top Section) */}
      <div className="grid grid-cols-1 gap-5 rounded-2xl border border-borderSubtle bg-card p-5 shadow-card-sm lg:grid-cols-12 lg:items-center">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-center lg:col-span-8">
          <div className="flex h-28 w-28 shrink-0 items-center justify-center rounded-xl border border-borderSubtle bg-surface p-2">
            {run.product?.image_url ? (
              <Image
                src={run.product.image_url}
                alt={run.product.title || "Product photograph"}
                width={104}
                height={104}
                unoptimized
                className="h-full w-full object-contain"
              />
            ) : (
              <MarketplaceEmblem marketplace={run.product?.marketplace || "flipkart"} className="h-14 w-14" />
            )}
          </div>

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
              <span className="inline-flex items-center gap-1.5 font-medium text-ink">
                <MarketplaceEmblem marketplace={run.product?.marketplace || "flipkart"} className="h-4 w-4" />
                <span>{marketName}</span>
              </span>
              {run.product?.category && (
                <>
                  <span>·</span>
                  <span>{run.product.category}</span>
                </>
              )}
              {run.source_mode === "demo" && <Badge tone="neutral">Sample Product</Badge>}
              {run.state === "partial" && <Badge tone="warning">Partial Collection</Badge>}
            </div>

            <h1 className="mt-1.5 text-xl font-bold tracking-tight text-ink sm:text-2xl">
              {run.product?.title || "Analyzed Product"}
            </h1>

            {(run.product?.brand || run.product?.variant) && (
              <p className="mt-0.5 text-xs text-muted">
                {[run.product.brand, run.product.variant].filter(Boolean).join(" · ")}
              </p>
            )}

            <div className="mt-3 flex flex-wrap items-center gap-3">
              <span className="text-3xl font-bold tracking-tight text-primary">
                {metrics.kpis.mean_sample_rating !== null
                  ? metrics.kpis.mean_sample_rating.toFixed(2)
                  : "—"}
              </span>
              {metrics.kpis.mean_sample_rating !== null && (
                <StarRow rating={metrics.kpis.mean_sample_rating} />
              )}
            </div>

            <p className="mt-1 text-xs text-muted">
              Based on <strong>{metrics.kpis.analyzed_reviews.toLocaleString()}</strong> analyzed{" "}
              {metrics.kpis.analyzed_reviews === 1 ? "review" : "reviews"}
              {verifiedBuyers > 0 && ` · ${verifiedBuyers} confirmed verified buyers`}
              {run.product?.canonical_url?.startsWith("https://") && (
                <>
                  {" · "}
                  <a
                    href={run.product.canonical_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                  >
                    <span>Store listing</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </>
              )}
            </p>
          </div>
        </div>

        {/* Genuine Fact Highlights (Strictly from Run & Storefront Data, Never Fabricated Specs) */}
        <div className="rounded-xl bg-surface p-4 border border-borderSubtle/80 lg:col-span-4 space-y-2.5 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Sample tier</span>
            <Badge tone={coverage.tone}>{coverage.label}</Badge>
          </div>
          {metrics.quality.marketplace_aggregate_rating !== null && (
            <div className="flex items-center justify-between gap-2">
              <span className="text-muted">Storefront aggregate</span>
              <span className="font-semibold text-ink">
                {metrics.quality.marketplace_aggregate_rating} / 5
                {metrics.quality.marketplace_aggregate_rating_count
                  ? ` (${metrics.quality.marketplace_aggregate_rating_count.toLocaleString()})`
                  : ""}
              </span>
            </div>
          )}
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Requested / Filtered out</span>
            <span className="font-semibold text-ink">
              {run.target_mode === "all"
                ? "All available"
                : `${run.requested_limit ?? metrics.kpis.analyzed_reviews} target`}{" "}
              · {metrics.quality.duplicate_rows_excluded + metrics.quality.quarantined_rows} excluded
            </span>
          </div>
          <div className="flex flex-wrap gap-2 pt-1 border-t border-borderSubtle">
            <Button
              variant="secondary"
              size="sm"
              className="flex-1"
              onClick={() => api.downloadExport(run.id, "csv", filters)}
            >
              <Download className="h-3.5 w-3.5" />
              <span>CSV</span>
            </Button>
            <Button
              variant="secondary"
              size="sm"
              className="flex-1"
              onClick={() => api.downloadExport(run.id, "pdf", filters)}
            >
              <Download className="h-3.5 w-3.5" />
              <span>PDF</span>
            </Button>
          </div>
        </div>
      </div>

      {/* Quick Filter Controls */}
      <div className="flex flex-wrap items-center gap-2.5">
        <select
          aria-label="Filter by star rating"
          value={filters.rating ? String(filters.rating) : ""}
          onChange={(e) =>
            onChangeFilters({
              ...filters,
              rating: e.target.value ? Number(e.target.value) : null,
            })
          }
          className="h-10 rounded-lg border border-borderSubtle bg-card px-3 text-xs font-medium text-ink"
        >
          <option value="">All star ratings</option>
          {[5, 4, 3, 2, 1].map((s) => (
            <option key={s} value={s}>
              {s} Star reviews
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by customer sentiment"
          value={filters.sentiment || "all"}
          onChange={(e) => onChangeFilters({ ...filters, sentiment: e.target.value })}
          className="h-10 rounded-lg border border-borderSubtle bg-card px-3 text-xs font-medium text-ink"
        >
          <option value="all">All sentiment</option>
          <option value="positive">Positive</option>
          <option value="mixed">Mixed</option>
          <option value="neutral">Neutral</option>
          <option value="negative">Negative</option>
        </select>

        {verifiedBuyers > 0 && (
          <select
            aria-label="Filter by verified buyers"
            value={filters.verified_purchase || "all"}
            onChange={(e) => onChangeFilters({ ...filters, verified_purchase: e.target.value })}
            className="h-10 rounded-lg border border-borderSubtle bg-card px-3 text-xs font-medium text-ink"
          >
            <option value="all">All buyers</option>
            <option value="true">Confirmed verified buyers</option>
          </select>
        )}

        {metrics.quality.is_filtered && (
          <button
            type="button"
            onClick={() => onChangeFilters({})}
            className="text-xs font-semibold text-primary hover:underline px-2"
          >
            Reset filters ({metrics.kpis.analyzed_reviews} shown)
          </button>
        )}
      </div>

      {/* Main Two-Column Reference Grid: What Customers Think + How Does It Perform */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Sentiment Donut + Concise Evidence Summary + Single Sample Notice */}
        <Card className="lg:col-span-5 flex flex-col justify-between gap-5">
          <div>
            <h2 className="text-lg font-bold text-ink">What customers think</h2>
            <div className="mt-5">
              <SentimentDonutChart distribution={metrics.sentiment_distribution} />
            </div>
            <p className="mt-5 text-xs leading-relaxed text-muted">
              {metrics.consumer_summary?.takeaway}
            </p>
          </div>

          {noticeText && (
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-xl bg-primarySoft/70 border border-primary/15 p-3.5 text-xs leading-relaxed text-ink"
            >
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
              <span>{noticeText}</span>
            </div>
          )}
        </Card>

        {/* Right: Feature-by-Feature Performance Bars */}
        <Card className="lg:col-span-7">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-lg font-bold text-ink">How does it perform?</h2>
            <span className="text-xs text-muted">
              % positive among reviews mentioning each feature
            </span>
          </div>

          {metrics.aspects.length === 0 ? (
            <p className="mt-6 rounded-xl bg-surface p-4 text-xs text-muted">
              No recurring product features had enough mentions in this sample. Inspect the review text directly below.
            </p>
          ) : (
            <div className="mt-5 divide-y divide-borderSubtle/70">
              {metrics.aspects.slice(0, 7).map((asp) => {
                const status = aspectStatusBadge(asp);
                const posShare = Math.round(asp.positive_share_pct ?? 0);
                const isExpanded = expandedAspect === asp.aspect;
                return (
                  <div key={asp.aspect} className="py-3 first:pt-0 last:pb-0">
                    <div className="grid grid-cols-12 items-center gap-2 sm:gap-3">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedAspect(isExpanded ? null : asp.aspect)
                        }
                        className="col-span-5 sm:col-span-4 flex items-center gap-2 text-left text-xs sm:text-sm font-medium text-ink hover:text-primary"
                      >
                        <AspectIcon aspect={asp.aspect} />
                        <span className="truncate">{formatAspectLabel(asp.aspect)}</span>
                      </button>

                      <div className="col-span-4 sm:col-span-4">
                        <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface border border-borderSubtle/60">
                          <div
                            className="h-full rounded-full transition-all duration-300"
                            style={{
                              width: `${Math.max(asp.reviews_mentioning > 0 ? 4 : 0, posShare)}%`,
                              backgroundColor: status.barColor,
                            }}
                          />
                        </div>
                      </div>

                      <div className="col-span-3 sm:col-span-4 flex items-center justify-end gap-2">
                        <span className="text-xs font-semibold text-ink tabular-nums">
                          {posShare}%
                        </span>
                        <Badge tone={status.tone} className="hidden sm:inline-flex">
                          {status.label}
                        </Badge>
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="mt-2.5 rounded-xl bg-surface p-3 text-xs space-y-2 border border-borderSubtle/80">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-muted">
                          <span>
                            Mentioned in <strong>{asp.reviews_mentioning}</strong> of{" "}
                            <strong>{metrics.kpis.analyzed_reviews}</strong> analyzed reviews (
                            {asp.positive} pos, {asp.mixed} mixed, {asp.neutral} neutral, {asp.negative} neg)
                          </span>
                          <button
                            type="button"
                            onClick={() => onOpenReviews(asp.aspect)}
                            className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                          >
                            <span>Read all {formatAspectLabel(asp.aspect)} reviews</span>
                            <ChevronRight className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        {asp.excerpts.slice(0, 2).map((ex, i) => (
                          <div key={`${ex.review_id}-${i}`} className="flex items-start gap-2 text-ink">
                            <Badge
                              tone={
                                ex.polarity === "positive"
                                  ? "positive"
                                  : ex.polarity === "negative"
                                  ? "negative"
                                  : "warning"
                              }
                            >
                              {ex.polarity}
                            </Badge>
                            <span className="italic text-muted">&ldquo;{ex.excerpt}&rdquo;</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      </div>

      {/* Concise Ranked Praise & Complaints with Non-Repeated Excerpts */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card>
          <h3 className="text-sm font-bold text-ink">What buyers praise most</h3>
          <div className="mt-3 space-y-2.5">
            {metrics.consumer_summary?.pros && metrics.consumer_summary.pros.length > 0 ? (
              metrics.consumer_summary.pros.map((pro) => {
                const quote = pro.supporting_reviews?.[0]?.excerpt;
                return (
                  <button
                    key={pro.aspect}
                    type="button"
                    onClick={() => onOpenReviews(pro.aspect)}
                    className="w-full rounded-xl border border-borderSubtle/80 bg-surface p-3 text-left transition-colors hover:border-primary/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-ink">
                        {formatAspectLabel(pro.aspect)}
                      </span>
                      <Badge tone="positive">
                        {Math.round(pro.share_pct ?? 0)}% positive among {pro.total_mentions} mentions
                      </Badge>
                    </div>
                    {quote && (
                      <p className="mt-1 text-xs italic text-muted line-clamp-2">
                        &ldquo;{quote}&rdquo;
                      </p>
                    )}
                  </button>
                );
              })
            ) : (
              <p className="rounded-xl bg-surface p-3.5 text-xs text-muted">
                No topic had multiple positive mentions in this sample.
              </p>
            )}
          </div>
        </Card>

        <Card>
          <h3 className="text-sm font-bold text-ink">Recurring complaints</h3>
          <div className="mt-3 space-y-2.5">
            {metrics.consumer_summary?.cons && metrics.consumer_summary.cons.length > 0 ? (
              metrics.consumer_summary.cons.map((con) => {
                const quote = con.supporting_reviews?.[0]?.excerpt;
                return (
                  <button
                    key={con.aspect}
                    type="button"
                    onClick={() => onOpenReviews(con.aspect)}
                    className="w-full rounded-xl border border-borderSubtle/80 bg-surface p-3 text-left transition-colors hover:border-negative/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-ink">
                        {formatAspectLabel(con.aspect)}
                      </span>
                      <Badge tone="negative">
                        {con.complaint_count} of {metrics.kpis.analyzed_reviews} reviews ({Math.round(con.share_pct ?? 0)}%)
                      </Badge>
                    </div>
                    {quote && (
                      <p className="mt-1 text-xs italic text-muted line-clamp-2">
                        &ldquo;{quote}&rdquo;
                      </p>
                    )}
                  </button>
                );
              })
            ) : (
              <div className="flex items-center gap-2 rounded-xl bg-positiveSoft p-3.5 text-xs text-positive">
                <AlertTriangle className="h-4 w-4 shrink-0 hidden" />
                <span>No concentrated feature complaints appeared in the analyzed sample.</span>
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* Bottom Supporting Reviews CTA Banner (Matches Reference Image 3 Bottom Bar) */}
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-primary/15 bg-primarySoft/65 p-5 sm:flex-row sm:items-center">
        <div className="flex items-center gap-3.5">
          <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primaryBtn text-white">
            <MessageSquareQuote className="h-5 w-5" />
          </span>
          <div>
            <h3 className="text-base font-bold text-ink">Read what buyers actually said</h3>
            <p className="text-xs text-muted">
              Explore original supporting reviews ({metrics.kpis.analyzed_reviews} matching current filters).
            </p>
          </div>
        </div>
        <Button variant="primary" onClick={() => onOpenReviews()} className="shrink-0">
          <span>View Supporting Reviews</span>
          <ArrowRight className="h-4 w-4" />
        </Button>
      </div>

      {/* Technical & Statistical Disclosure (Collapsed by default) */}
      <AdvancedAnalyticsAccordion metrics={metrics} />
    </div>
  );
}
