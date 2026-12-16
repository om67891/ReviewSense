"use client";

import React, { useEffect, useRef, useState } from "react";
import Image from "next/image";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileText,
  Info,
  Link2,
  Loader2,
  Pause,
  Play,
  Square,
  UploadCloud,
} from "lucide-react";
import { MarketplaceEmblem, MARKETPLACE_META } from "@/components/Logo";
import { Badge, Button, Card } from "@/components/ui/Primitives";
import {
  api,
  detectMarketplaceFromInput,
  type AnalysisRun,
  type MarketplaceId,
  type ProductResolveResponse,
  type SourceHealthItem,
  type TargetMode,
} from "@/lib/api";

const PLATFORMS: MarketplaceId[] = ["flipkart", "myntra", "amazon_in", "meesho"];

type CountPreset = "10" | "50" | "100" | "500" | "1000" | "custom" | "all";

function platformAvailabilityBadge(health?: SourceHealthItem): {
  label: string;
  tone: "positive" | "warning" | "neutral";
} {
  if (!health) return { label: "Checking", tone: "neutral" };
  if (health.marketplace === "meesho" && !health.live_capable) {
    return { label: "CSV / Paste only", tone: "warning" };
  }
  if (health.marketplace === "amazon_in" && health.status === "degraded") {
    return { label: "Page 1 preview", tone: "warning" };
  }
  if (health.live_capable) {
    return { label: "Live ready", tone: "positive" };
  }
  return { label: "Restricted", tone: "warning" };
}

export function AnalyzePanel({
  initialPlatform,
  initialInputTab = "url",
  activeLiveRun,
  onRunStarted,
  onRunUpdated,
  onOpenResults,
}: {
  initialPlatform?: MarketplaceId | null;
  initialInputTab?: "url" | "upload";
  activeLiveRun: AnalysisRun | null;
  onRunStarted: (run: AnalysisRun) => void;
  onRunUpdated: (run: AnalysisRun) => void;
  onOpenResults: (runId: string) => void;
}) {
  const [inputTab, setInputTab] = useState<"url" | "upload">(initialInputTab);
  const [selectedPlatform, setSelectedPlatform] = useState<MarketplaceId>(initialPlatform || "flipkart");
  const [url, setUrl] = useState("");
  const [preset, setPreset] = useState<CountPreset>("100");
  const [customCount, setCustomCount] = useState("250");
  const [sourcesHealth, setSourcesHealth] = useState<Record<string, SourceHealthItem>>({});
  const [preview, setPreview] = useState<ProductResolveResponse | null>(null);
  const [resolving, setResolving] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [stepping, setStepping] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // CSV / Text import state
  const [importTitle, setImportTitle] = useState("");
  const [importMarketplace, setImportMarketplace] = useState<string>("flipkart");
  const [importText, setImportText] = useState("");
  const [importFile, setImportFile] = useState<File | null>(null);

  const stepAbortRef = useRef(false);

  useEffect(() => {
    if (initialPlatform) {
      setSelectedPlatform(initialPlatform);
    }
  }, [initialPlatform]);

  useEffect(() => {
    if (initialInputTab) {
      setInputTab(initialInputTab);
    }
  }, [initialInputTab]);

  useEffect(() => {
    api
      .getSourcesHealth()
      .then((res) => {
        const next: Record<string, SourceHealthItem> = {};
        for (const s of res.sources) next[s.marketplace] = s;
        setSourcesHealth(next);
      })
      .catch(() => {});
  }, []);

  // Automatically advance durable batch steps for non-terminal/non-paused live runs
  useEffect(() => {
    if (!activeLiveRun) return;
    if (activeLiveRun.source_mode !== "live") return;
    if (!["queued", "fetching"].includes(activeLiveRun.state)) return;

    let cancelled = false;
    stepAbortRef.current = false;

    const runStep = async () => {
      if (cancelled || stepAbortRef.current) return;
      setStepping(true);
      try {
        const updated = await api.stepAnalysis(activeLiveRun.id);
        if (!cancelled) {
          onRunUpdated(updated);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Batch step interrupted.");
        }
      } finally {
        if (!cancelled) setStepping(false);
      }
    };

    const timer = window.setTimeout(runStep, 300);
    return () => {
      cancelled = true;
      stepAbortRef.current = true;
      window.clearTimeout(timer);
    };
  }, [activeLiveRun, onRunUpdated]);

  const detectedPlatform = detectMarketplaceFromInput(url);
  const hasMismatch = Boolean(detectedPlatform && detectedPlatform !== selectedPlatform);
  const selectedMeta = MARKETPLACE_META[selectedPlatform];
  const selectedHealth = sourcesHealth[selectedPlatform];

  const resolvedTarget = (): { targetMode: TargetMode; limit: number | null } => {
    if (preset === "all") return { targetMode: "all", limit: null };
    if (preset === "custom") {
      const parsed = parseInt(customCount, 10);
      return { targetMode: "count", limit: Number.isFinite(parsed) && parsed > 0 ? parsed : 100 };
    }
    return { targetMode: "count", limit: parseInt(preset, 10) };
  };

  const handlePreview = async () => {
    setError(null);
    setPreview(null);
    const trimmed = url.trim();
    if (!trimmed) {
      setError(`Paste a valid ${selectedMeta.name} product link first.`);
      return;
    }
    setResolving(true);
    try {
      const data = await api.resolveProduct(trimmed, selectedPlatform);
      setPreview(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not preview this product link.");
    } finally {
      setResolving(false);
    }
  };

  const handleStartLive = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const trimmed = url.trim();
    if (!trimmed) {
      setError(`Paste a valid ${selectedMeta.name} product link first.`);
      return;
    }
    const { targetMode, limit } = resolvedTarget();
    if (targetMode === "count" && (limit === null || limit < 1 || limit > 50000)) {
      setError("Please enter a review count between 1 and 50,000, or choose All available.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await api.createAnalysis({
        url: trimmed,
        selected_marketplace: selectedPlatform,
        target_mode: targetMode,
        limit,
      });
      onRunStarted(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start analysis.");
    } finally {
      setSubmitting(false);
    }
  };

  const handlePause = async () => {
    if (!activeLiveRun) return;
    stepAbortRef.current = true;
    try {
      const updated = await api.pauseAnalysis(activeLiveRun.id);
      onRunUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not pause run.");
    }
  };

  const handleResume = async () => {
    if (!activeLiveRun) return;
    try {
      const updated = await api.resumeAnalysis(activeLiveRun.id);
      onRunUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not resume run.");
    }
  };

  const handleCancel = async () => {
    if (!activeLiveRun) return;
    stepAbortRef.current = true;
    try {
      const updated = await api.cancelAnalysis(activeLiveRun.id);
      onRunUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not cancel run.");
    }
  };

  const handleImportSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const title = importTitle.trim() || "Imported Product Reviews";
      const run = importFile
        ? await api.importFile(importFile, title, importMarketplace)
        : await api.importText(title, importText, importMarketplace);
      onRunStarted(run);
      onOpenResults(run.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to import review data.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Mode Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Analyze Product Reviews</h1>
          <p className="mt-1 text-sm text-muted">
            Select a store, paste a product URL, and choose how many reviews to inspect.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-borderSubtle bg-surface p-1">
          <button
            type="button"
            onClick={() => {
              setInputTab("url");
              setError(null);
            }}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
              inputTab === "url" ? "bg-card text-ink shadow-card-sm" : "text-muted hover:text-ink"
            }`}
          >
            <Link2 className="h-4 w-4" />
            <span>Store Link</span>
          </button>
          <button
            type="button"
            onClick={() => {
              setInputTab("upload");
              setError(null);
            }}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
              inputTab === "upload" ? "bg-card text-ink shadow-card-sm" : "text-muted hover:text-ink"
            }`}
          >
            <UploadCloud className="h-4 w-4" />
            <span>CSV / Paste Text</span>
          </button>
        </div>
      </div>

      {/* Active Batch Progress Tracker */}
      {activeLiveRun && activeLiveRun.source_mode === "live" && (
        <Card className="border-primary/30 bg-primarySoft/25">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-ink">
                  {activeLiveRun.product?.title || activeLiveRun.input_url || "Live Product Run"}
                </span>
                <Badge
                  tone={
                    activeLiveRun.state === "completed"
                      ? "positive"
                      : activeLiveRun.state === "failed" || activeLiveRun.state === "canceled"
                      ? "negative"
                      : "warning"
                  }
                >
                  {activeLiveRun.state.toUpperCase()}
                </Badge>
              </div>
              <p className="text-xs text-muted">
                {activeLiveRun.status_detail || "Preparing batch collection..."}
              </p>
              <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-ink">
                <span>
                  Analyzed: <strong>{activeLiveRun.unique_count}</strong>
                  {activeLiveRun.requested_limit ? ` / ${activeLiveRun.requested_limit}` : " (All available)"}
                </span>
                <span>
                  Batch: <strong>{activeLiveRun.current_batch}</strong>
                </span>
                <span>
                  Page: <strong>{activeLiveRun.current_page}</strong>
                </span>
                {activeLiveRun.duplicate_count > 0 && (
                  <span>
                    Duplicates skipped: <strong>{activeLiveRun.duplicate_count}</strong>
                  </span>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {["queued", "fetching"].includes(activeLiveRun.state) && (
                <>
                  <Button variant="secondary" size="sm" onClick={handlePause}>
                    <Pause className="h-3.5 w-3.5" />
                    <span>Pause</span>
                  </Button>
                  <Button variant="danger" size="sm" onClick={handleCancel}>
                    <Square className="h-3.5 w-3.5" />
                    <span>Cancel</span>
                  </Button>
                </>
              )}
              {["paused", "partial"].includes(activeLiveRun.state) && (
                <Button variant="secondary" size="sm" onClick={handleResume}>
                  <Play className="h-3.5 w-3.5" />
                  <span>Resume</span>
                </Button>
              )}
              {activeLiveRun.snapshot_id && (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => onOpenResults(activeLiveRun.id)}
                >
                  <span>View Results</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              )}
            </div>
          </div>

          <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-surface border border-borderSubtle">
            <div
              className={`h-full rounded-full bg-primary transition-all duration-300 ${
                activeLiveRun.progress_pct === null && ["queued", "fetching"].includes(activeLiveRun.state)
                  ? "w-1/2 animate-pulse"
                  : ""
              }`}
              style={
                activeLiveRun.progress_pct !== null
                  ? { width: `${Math.max(4, Math.min(100, activeLiveRun.progress_pct))}%` }
                  : undefined
              }
            />
          </div>
          {stepping && (
            <p className="mt-2 inline-flex items-center gap-1.5 text-xs text-muted">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
              <span>Saving next batch to database...</span>
            </p>
          )}
        </Card>
      )}

      {inputTab === "url" ? (
        <form onSubmit={handleStartLive} className="space-y-6">
          {/* Step 1: Select Storefront */}
          <Card>
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
                Step 1 · Choose Marketplace
              </h2>
              <span className="text-xs text-muted">4 stores supported</span>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
              {PLATFORMS.map((pid) => {
                const meta = MARKETPLACE_META[pid];
                const health = sourcesHealth[pid];
                const badge = platformAvailabilityBadge(health);
                const isSelected = selectedPlatform === pid;
                return (
                  <button
                    key={pid}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => {
                      setSelectedPlatform(pid);
                      setPreview(null);
                      setError(null);
                    }}
                    className={`rounded-card border p-4 text-left transition-all ${
                      isSelected
                        ? "border-primary bg-primarySoft/35 ring-2 ring-primary/25"
                        : "border-borderSubtle bg-card hover:border-primary/40 hover:bg-surface"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <MarketplaceEmblem marketplace={pid} className="h-9 w-9" />
                      <Badge tone={badge.tone}>{badge.label}</Badge>
                    </div>
                    <div className="mt-3 font-semibold text-ink">{meta.name}</div>
                    <div className="mt-0.5 text-xs text-muted line-clamp-2">{meta.tagline}</div>
                  </button>
                );
              })}
            </div>

            {/* Honest platform disclosure when selected store has a live limitation */}
            {selectedHealth && (!selectedHealth.live_capable || selectedHealth.status === "degraded") && (
              <div className="mt-4 flex flex-col justify-between gap-3 rounded-xl border border-warning/30 bg-warningSoft p-3.5 sm:flex-row sm:items-center">
                <div className="flex items-start gap-2.5 text-xs text-ink">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
                  <div>
                    <span className="font-semibold">{selectedMeta.name} availability notice: </span>
                    <span className="text-muted">{selectedHealth.reason}</span>
                  </div>
                </div>
                {!selectedHealth.live_capable && (
                  <Button
                    variant="secondary"
                    size="sm"
                    className="shrink-0"
                    onClick={() => {
                      setImportMarketplace(selectedPlatform);
                      setInputTab("upload");
                    }}
                  >
                    Switch to CSV / Paste
                  </Button>
                )}
              </div>
            )}
          </Card>

          {/* Step 2: URL Input + Product Preview */}
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
                Step 2 · Paste {selectedMeta.name} Product Link
              </h2>
              <button
                type="button"
                onClick={() => {
                  setUrl(selectedMeta.exampleUrl);
                  setPreview(null);
                  setError(null);
                }}
                className="text-xs font-medium text-primary hover:underline"
              >
                Use sample {selectedMeta.shortName} link
              </button>
            </div>

            <div className="mt-3 flex flex-col gap-3 sm:flex-row">
              <input
                type="url"
                value={url}
                onChange={(e) => {
                  setUrl(e.target.value);
                  setPreview(null);
                }}
                placeholder={selectedMeta.exampleUrl}
                aria-label={`${selectedMeta.name} product URL`}
                className="flex-1 rounded-control border border-borderSubtle bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-muted/70 focus:border-primary focus:bg-card focus:outline-none"
              />
              <Button
                variant="secondary"
                onClick={handlePreview}
                disabled={resolving || !url.trim()}
                className="shrink-0"
              >
                {resolving ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                <span>Preview Product</span>
              </Button>
            </div>

            {hasMismatch && detectedPlatform && (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-warning/30 bg-warningSoft px-3.5 py-2.5 text-xs">
                <span className="flex items-center gap-2 text-ink">
                  <AlertTriangle className="h-4 w-4 text-warning" />
                  This looks like a <strong>{MARKETPLACE_META[detectedPlatform].name}</strong> link, while{" "}
                  <strong>{selectedMeta.name}</strong> is selected.
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setSelectedPlatform(detectedPlatform)}
                >
                  Switch to {MARKETPLACE_META[detectedPlatform].name}
                </Button>
              </div>
            )}

            {preview && (
              <div className="mt-4 flex flex-col gap-4 rounded-xl border border-borderSubtle bg-surface p-4 sm:flex-row sm:items-center">
                {preview.image_url ? (
                  <Image
                    src={preview.image_url}
                    alt={preview.title || "Product preview"}
                    width={80}
                    height={80}
                    unoptimized
                    className="h-20 w-20 shrink-0 rounded-lg border border-borderSubtle bg-white object-contain p-1"
                  />
                ) : (
                  <MarketplaceEmblem marketplace={preview.marketplace} className="h-14 w-14 shrink-0" />
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="primary">{MARKETPLACE_META[preview.marketplace as MarketplaceId]?.name || preview.marketplace}</Badge>
                    {preview.brand && <Badge tone="neutral">{preview.brand}</Badge>}
                    {preview.category && <Badge tone="neutral">{preview.category}</Badge>}
                  </div>
                  <div className="mt-1.5 truncate text-sm font-semibold text-ink">
                    {preview.title || "Product resolved"}
                  </div>
                  <div className="mt-1 flex flex-wrap gap-4 text-xs text-muted">
                    {preview.aggregate_rating !== null && preview.aggregate_rating !== undefined && (
                      <span>Store Rating: <strong>{preview.aggregate_rating} / 5</strong></span>
                    )}
                    {preview.aggregate_rating_count !== null && preview.aggregate_rating_count !== undefined && (
                      <span>Total Ratings: <strong>{preview.aggregate_rating_count.toLocaleString()}</strong></span>
                    )}
                    {preview.total_written_reviews_count !== null && preview.total_written_reviews_count !== undefined && (
                      <span>Written Reviews: <strong>{preview.total_written_reviews_count.toLocaleString()}</strong></span>
                    )}
                  </div>
                </div>
              </div>
            )}
          </Card>

          {/* Step 3: Review Quantity Target */}
          <Card>
            <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
              Step 3 · How Many Reviews to Analyze
            </h2>
            <p className="mt-1 text-xs text-muted">
              Choose a preset sample or enter any custom number (including 1,000+), or fetch every review available on the storefront.
            </p>

            <div className="mt-4 flex flex-wrap gap-2">
              {(["10", "50", "100", "500", "1000", "custom", "all"] as CountPreset[]).map((opt) => {
                const label =
                  opt === "1000"
                    ? "1,000"
                    : opt === "custom"
                    ? "Custom"
                    : opt === "all"
                    ? "All available"
                    : opt;
                const active = preset === opt;
                return (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => setPreset(opt)}
                    className={`rounded-control border px-3.5 py-2 text-sm font-medium transition-colors ${
                      active
                        ? "border-primaryBtn bg-primaryBtn text-white shadow-card-sm"
                        : "border-borderSubtle bg-surface text-ink hover:border-primary/40"
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>

            {preset === "custom" && (
              <div className="mt-4 flex items-center gap-3">
                <label htmlFor="custom-review-count" className="text-xs font-medium text-muted">
                  Custom review count (1 – 50,000):
                </label>
                <input
                  id="custom-review-count"
                  type="number"
                  min={1}
                  max={50000}
                  value={customCount}
                  onChange={(e) => setCustomCount(e.target.value)}
                  className="w-32 rounded-control border border-borderSubtle bg-surface px-3 py-1.5 text-sm text-ink focus:border-primary focus:bg-card focus:outline-none"
                />
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="mt-4 flex items-start gap-2 rounded-xl border border-negative/30 bg-negativeSoft p-3 text-xs text-negative"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-borderSubtle pt-4">
              <p className="text-xs text-muted">
                Larger counts (500+ or All) are processed cleanly in resumable saved batches.
              </p>
              <Button type="submit" variant="primary" size="lg" disabled={submitting}>
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
                <span>Start Review Analysis</span>
              </Button>
            </div>
          </Card>
        </form>
      ) : (
        /* CSV Upload or Plain Text Paste */
        <Card>
          <form onSubmit={handleImportSubmit} className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="import-title" className="block text-xs font-semibold uppercase tracking-wide text-muted">
                  Product Name
                </label>
                <input
                  id="import-title"
                  type="text"
                  value={importTitle}
                  onChange={(e) => setImportTitle(e.target.value)}
                  placeholder="e.g., Meesho Festive Kurti or Custom Product"
                  className="mt-1.5 w-full rounded-control border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-ink focus:border-primary focus:bg-card focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="import-store" className="block text-xs font-semibold uppercase tracking-wide text-muted">
                  Marketplace Label
                </label>
                <select
                  id="import-store"
                  value={importMarketplace}
                  onChange={(e) => setImportMarketplace(e.target.value)}
                  className="mt-1.5 w-full rounded-control border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-ink focus:border-primary focus:bg-card focus:outline-none"
                >
                  <option value="flipkart">Flipkart</option>
                  <option value="myntra">Myntra</option>
                  <option value="amazon_in">Amazon India</option>
                  <option value="meesho">Meesho</option>
                  <option value="import">Other / Custom CSV</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wide text-muted">
                Upload .csv or .txt file (up to 10 MB)
              </label>
              <label className="mt-1.5 flex cursor-pointer items-center justify-between rounded-xl border border-dashed border-borderSubtle bg-surface px-4 py-3 text-sm hover:border-primary/50">
                <span className="flex items-center gap-2 text-muted">
                  <FileText className="h-4 w-4 text-primary" />
                  <span>{importFile ? importFile.name : "Choose a CSV or plain text file..."}</span>
                </span>
                <input
                  type="file"
                  accept=".csv,.txt"
                  onChange={(e) => setImportFile(e.target.files?.[0] || null)}
                  className="hidden"
                />
                {importFile && (
                  <button
                    type="button"
                    onClick={(ev) => {
                      ev.preventDefault();
                      setImportFile(null);
                    }}
                    className="text-xs text-negative hover:underline"
                  >
                    Clear
                  </button>
                )}
              </label>
            </div>

            {!importFile && (
              <div>
                <label htmlFor="import-paste" className="block text-xs font-semibold uppercase tracking-wide text-muted">
                  Or paste reviews directly (CSV with rating,title,review OR one review per line)
                </label>
                <textarea
                  id="import-paste"
                  rows={6}
                  value={importText}
                  onChange={(e) => setImportText(e.target.value)}
                  placeholder={"rating,title,review\n5,Great cotton fabric,Very soft and breathable fit!\n2,Tight sleeves,Size chart ran small."}
                  className="mt-1.5 w-full rounded-control border border-borderSubtle bg-surface p-3 text-sm text-ink focus:border-primary focus:bg-card focus:outline-none"
                />
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-xl border border-negative/30 bg-negativeSoft p-3 text-xs text-negative"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div className="flex justify-end">
              <Button type="submit" variant="primary" size="lg" disabled={submitting || (!importFile && !importText.trim())}>
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
                <span>Analyze Imported Reviews</span>
              </Button>
            </div>
          </form>
        </Card>
      )}
    </div>
  );
}
