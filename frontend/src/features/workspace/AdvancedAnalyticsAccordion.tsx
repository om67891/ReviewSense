"use client";

import React, { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge, Card } from "@/components/ui/Primitives";
import type { SnapshotMetrics } from "@/lib/api";

export function AdvancedAnalyticsAccordion({ metrics }: { metrics: SnapshotMetrics }) {
  const [open, setOpen] = useState(false);

  const starData = metrics.rating_distribution.map((r) => ({
    star: `${r.rating}★`,
    count: r.count,
  }));

  const jbStat = metrics.normality_test.statistic ?? metrics.normality_test.shapiro_w;
  const jbP = metrics.normality_test.p_value ?? metrics.normality_test.shapiro_p;

  return (
    <Card className="p-0 overflow-hidden">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-5 py-4 text-left hover:bg-surface/70 transition-colors"
      >
        <div>
          <div className="text-sm font-semibold text-ink">Advanced Analytics</div>
          <div className="text-xs text-muted">
            Rating distribution, statistical correlations, language breakdown, and NLP model comparisons
          </div>
        </div>
        <span className="inline-flex items-center gap-1 text-xs font-medium text-primary">
          <span>{open ? "Hide" : "Show details"}</span>
          {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </span>
      </button>

      {open && (
        <div className="space-y-6 border-t border-borderSubtle bg-surface/40 p-5">
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            {/* Rating Distribution */}
            <Card>
              <h3 className="text-sm font-semibold text-ink">Star Rating Breakdown</h3>
              <p className="mt-0.5 text-xs text-muted">
                Median: {metrics.kpis.median_sample_rating ?? "—"} · Mean word length:{" "}
                {metrics.kpis.mean_word_count ?? "—"} words
              </p>
              <div className="mt-4 h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={starData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--rs-border)" />
                    <XAxis dataKey="star" tick={{ fill: "var(--rs-muted)", fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fill: "var(--rs-muted)", fontSize: 12 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--rs-card)",
                        borderColor: "var(--rs-border)",
                        borderRadius: "10px",
                        fontSize: "12px",
                      }}
                    />
                    <Bar dataKey="count" fill="var(--rs-primary)" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Language & Quality */}
            <Card>
              <h3 className="text-sm font-semibold text-ink">Sample Composition & Baseline Models</h3>
              <div className="mt-3 space-y-3 text-xs">
                <div className="flex flex-wrap gap-2">
                  {metrics.language_breakdown.map((l) => (
                    <Badge key={l.language} tone="neutral">
                      {l.language}: {l.count} ({l.pct}%)
                    </Badge>
                  ))}
                </div>
                <div className="rounded-xl border border-borderSubtle bg-surface p-3 space-y-1.5">
                  <div className="font-medium text-ink">Data cleaning summary</div>
                  <div className="text-muted">
                    Input rows: <strong>{metrics.quality.input_rows}</strong> · Valid:{" "}
                    <strong>{metrics.quality.valid_rows}</strong> · Duplicates excluded:{" "}
                    <strong>{metrics.quality.duplicate_rows_excluded}</strong> · Quarantined:{" "}
                    <strong>{metrics.quality.quarantined_rows}</strong>
                  </div>
                  <div className="text-muted">
                    Rating–sentiment mismatches flagged:{" "}
                    <strong>{metrics.baseline_comparison.rating_sentiment_disagreements}</strong>
                  </div>
                </div>
                <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                  <div className="font-medium text-ink">Correlations & Normality</div>
                  {metrics.correlations.map((c) => (
                    <div key={c.metric} className="mt-1 text-muted">
                      {c.metric} (n={c.sample_size}): Pearson r={c.pearson_r ?? "—"} (p={c.pearson_p ?? "—"}), Spearman rho={c.spearman_r ?? "—"}
                    </div>
                  ))}
                  <div className="mt-1 text-muted">
                    Jarque-Bera stat={jbStat ?? "—"} (p={jbP ?? "—"}, n={metrics.normality_test.sample_size})
                  </div>
                </div>
              </div>
            </Card>
          </div>

          {/* Frequent Keywords */}
          {(metrics.top_terms.length > 0 || metrics.top_bigrams.length > 0) && (
            <Card>
              <h3 className="text-sm font-semibold text-ink">Common Buyer Phrases</h3>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {metrics.top_bigrams.slice(0, 10).map((b) => (
                  <Badge key={b.bigram} tone="primary">
                    {b.bigram} ({b.count})
                  </Badge>
                ))}
                {metrics.top_terms.slice(0, 10).map((t) => (
                  <Badge key={t.term} tone="neutral">
                    {t.term} ({t.count})
                  </Badge>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}
    </Card>
  );
}
