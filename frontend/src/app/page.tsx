"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Info,
  Link2,
  Loader2,
  Scale,
  ShieldCheck,
  ThumbsUp,
} from "lucide-react";
import { Header } from "@/components/Header";
import { HeroProductShowcase } from "@/components/HeroProductShowcase";
import { MarketplaceEmblem, MARKETPLACE_META, ReviewSenseLogo } from "@/components/Logo";
import { Button } from "@/components/ui/Primitives";
import {
  api,
  detectMarketplaceFromInput,
  type MarketplaceId,
  type SourceHealthItem,
  type TargetMode,
} from "@/lib/api";

const PLATFORMS: MarketplaceId[] = ["amazon_in", "flipkart", "myntra", "meesho"];

type CountChoice = "10" | "50" | "100" | "500" | "1000" | "custom" | "all";

export default function HomePage() {
  const router = useRouter();
  const [selectedPlatform, setSelectedPlatform] = useState<MarketplaceId>("flipkart");
  const [url, setUrl] = useState("");
  const [countChoice, setCountChoice] = useState<CountChoice>("100");
  const [customCount, setCustomCount] = useState("250");
  const [healthMap, setHealthMap] = useState<Record<string, SourceHealthItem>>({});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSourcesHealth()
      .then((res) => {
        const next: Record<string, SourceHealthItem> = {};
        for (const s of res.sources) next[s.marketplace] = s;
        setHealthMap(next);
      })
      .catch(() => {});
  }, []);

  const detectedPlatform = detectMarketplaceFromInput(url);
  const hasMismatch = Boolean(detectedPlatform && detectedPlatform !== selectedPlatform);
  const selectedMeta = MARKETPLACE_META[selectedPlatform];
  const selectedHealth = healthMap[selectedPlatform];

  const handleAnalyzeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const trimmed = url.trim();
    if (!trimmed) {
      setError(`Paste a valid ${selectedMeta.name} product link to start.`);
      return;
    }

    let targetMode: TargetMode = "count";
    let limit: number | null = 100;
    if (countChoice === "all") {
      targetMode = "all";
      limit = null;
    } else if (countChoice === "custom") {
      const parsed = parseInt(customCount, 10);
      if (!Number.isFinite(parsed) || parsed < 1 || parsed > 50000) {
        setError("Enter a custom review count between 1 and 50,000.");
        return;
      }
      limit = parsed;
    } else {
      limit = parseInt(countChoice, 10);
    }

    setSubmitting(true);
    try {
      const created = await api.createAnalysis({
        url: trimmed,
        selected_marketplace: selectedPlatform,
        target_mode: targetMode,
        limit,
      });
      router.push(`/workspace?tab=analyze&platform=${selectedPlatform}&run=${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start analysis for this product link.");
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <Header active="home" />

      <main>
        {/* Product-First Hero */}
        <section className="mx-auto max-w-5xl px-4 pb-6 pt-8 sm:px-6 sm:pt-12">
          <div className="grid grid-cols-1 items-center gap-8 md:grid-cols-12">
            <div className="text-center md:col-span-6 md:text-left">
              <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-[42px] sm:leading-[1.15]">
                Shop smarter.
                <br />
                Buy with{" "}
                <span className="relative inline-block">
                  <span>confidence.</span>
                  <svg
                    viewBox="0 0 180 14"
                    fill="none"
                    aria-hidden="true"
                    className="absolute -bottom-1.5 left-0 w-full h-3 text-primary"
                  >
                    <path
                      d="M3 10C48 4 128 3 177 7"
                      stroke="currentColor"
                      strokeWidth="3.2"
                      strokeLinecap="round"
                    />
                  </svg>
                </span>
              </h1>

              <p className="mx-auto mt-4 max-w-md text-sm leading-relaxed text-muted sm:text-base md:mx-0">
                Discover what real customers love, dislike and wish they knew before buying.
              </p>
            </div>

            <div className="hidden justify-center md:col-span-6 md:flex">
              <HeroProductShowcase />
            </div>
          </div>

          {/* Direct Product Analysis Panel Immediately Above the Fold */}
          <form
            onSubmit={handleAnalyzeSubmit}
            className="mt-7 rounded-2xl border border-borderSubtle bg-surface/90 p-4 shadow-card-sm sm:p-6"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm font-semibold text-ink">Where are you shopping?</span>
              <button
                type="button"
                onClick={() => {
                  setUrl(selectedMeta.exampleUrl);
                  setError(null);
                }}
                className="text-xs font-medium text-primary hover:underline"
              >
                Try sample {selectedMeta.shortName} link
              </button>
            </div>

            {/* 4 Legitimate Storefront Selection Cards (2x2 on phones, 4-col on desktop) */}
            <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              {PLATFORMS.map((pid) => {
                const meta = MARKETPLACE_META[pid];
                const isSelected = selectedPlatform === pid;
                return (
                  <button
                    key={pid}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => {
                      setSelectedPlatform(pid);
                      setError(null);
                    }}
                    className={`relative flex min-h-[52px] items-center gap-2.5 rounded-xl border px-3 py-2.5 text-left transition-all ${
                      isSelected
                        ? "border-primary bg-primarySoft/70 ring-1 ring-primary/30"
                        : "border-borderSubtle bg-card hover:border-primary/40"
                    }`}
                  >
                    <MarketplaceEmblem marketplace={pid} className="h-7 w-7 shrink-0" />
                    <span className="text-sm font-semibold text-ink truncate">{meta.shortName}</span>
                    {isSelected && (
                      <span
                        aria-hidden="true"
                        className="ml-auto inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primaryBtn text-white"
                      >
                        <Check className="h-3 w-3" />
                      </span>
                    )}
                  </button>
                );
              })}
            </div>

            {/* Honest availability notice only when restricted / preview marketplace is active */}
            {selectedHealth && (!selectedHealth.live_capable || selectedHealth.status === "degraded") && (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-warning/30 bg-warningSoft px-3.5 py-2.5 text-xs text-ink">
                <span className="flex items-start gap-2">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning" />
                  <span>
                    <strong>{selectedMeta.name}:</strong> {selectedHealth.reason}
                  </span>
                </span>
                {!selectedHealth.live_capable && (
                  <Link
                    href={`/workspace?tab=analyze&platform=${selectedPlatform}&mode=upload`}
                    className="font-semibold text-primary hover:underline shrink-0"
                  >
                    Upload CSV / Paste Reviews →
                  </Link>
                )}
              </div>
            )}

            {/* URL Input + Review Count Selector + Primary CTA */}
            <div className="mt-4 grid grid-cols-1 gap-3 lg:grid-cols-12 lg:items-end">
              <div className="lg:col-span-6">
                <label htmlFor="home-product-url" className="block text-xs font-semibold text-ink">
                  Paste your {selectedMeta.shortName} product link
                </label>
                <div className="relative mt-1.5">
                  <Link2 className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
                  <input
                    id="home-product-url"
                    type="url"
                    value={url}
                    onChange={(e) => {
                      setUrl(e.target.value);
                      setError(null);
                    }}
                    placeholder="https://..."
                    className="h-11 w-full rounded-xl border border-borderSubtle bg-card pl-9 pr-3.5 text-sm text-ink placeholder:text-muted/70 focus:border-primary focus:outline-none"
                  />
                </div>
              </div>

              <div className="lg:col-span-3">
                <label htmlFor="home-review-count" className="block text-xs font-semibold text-ink">
                  Reviews to analyze
                </label>
                <select
                  id="home-review-count"
                  value={countChoice}
                  onChange={(e) => setCountChoice(e.target.value as CountChoice)}
                  className="mt-1.5 h-11 w-full rounded-xl border border-borderSubtle bg-card px-3 text-sm font-medium text-ink focus:border-primary focus:outline-none"
                >
                  <option value="10">10 reviews</option>
                  <option value="50">50 reviews</option>
                  <option value="100">100 reviews</option>
                  <option value="500">500 reviews</option>
                  <option value="1000">1,000 reviews</option>
                  <option value="custom">Custom count…</option>
                  <option value="all">All available reviews</option>
                </select>
              </div>

              <div className="lg:col-span-3">
                <Button
                  type="submit"
                  variant="primary"
                  disabled={submitting}
                  className="h-11 w-full rounded-xl text-sm font-semibold"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      <span>Starting…</span>
                    </>
                  ) : (
                    <>
                      <span>Analyze product</span>
                      <ArrowRight className="h-4 w-4" />
                    </>
                  )}
                </Button>
              </div>
            </div>

            {countChoice === "custom" && (
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <label htmlFor="home-custom-count" className="text-xs font-medium text-muted">
                  Custom review count (1 – 50,000):
                </label>
                <input
                  id="home-custom-count"
                  type="number"
                  min={1}
                  max={50000}
                  value={customCount}
                  onChange={(e) => setCustomCount(e.target.value)}
                  className="h-9 w-32 rounded-lg border border-borderSubtle bg-card px-3 text-sm text-ink focus:border-primary focus:outline-none"
                />
              </div>
            )}

            {hasMismatch && detectedPlatform && (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-warning/30 bg-warningSoft px-3.5 py-2 text-xs text-ink">
                <span>
                  This link belongs to <strong>{MARKETPLACE_META[detectedPlatform].name}</strong> while{" "}
                  <strong>{selectedMeta.name}</strong> is selected.
                </span>
                <button
                  type="button"
                  onClick={() => setSelectedPlatform(detectedPlatform)}
                  className="font-semibold text-primary hover:underline"
                >
                  Switch to {MARKETPLACE_META[detectedPlatform].shortName}
                </button>
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="mt-3 flex items-center gap-2 rounded-xl border border-negative/25 bg-negativeSoft px-3.5 py-2.5 text-xs text-negative"
              >
                <AlertTriangle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div className="mt-4 flex flex-wrap items-center justify-center gap-x-5 gap-y-1.5 text-xs text-muted">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-primary" />
                No account required to start exploring.
              </span>
              <Link href="/workspace?tab=results" className="font-medium text-primary hover:underline">
                View sample product report →
              </Link>
              <Link
                href="/workspace?tab=analyze&mode=upload"
                className="font-medium text-muted hover:text-ink hover:underline"
              >
                Upload CSV or paste text
              </Link>
            </div>
          </form>
        </section>

        {/* Secondary Value Section: Know before you buy */}
        <section className="mx-auto max-w-5xl px-4 pb-16 pt-8 sm:px-6">
          <div className="flex items-center gap-4">
            <div className="h-px flex-1 bg-borderSubtle" />
            <h2 className="text-lg font-bold tracking-tight text-ink sm:text-xl">
              Know before you buy
            </h2>
            <div className="h-px flex-1 bg-borderSubtle" />
          </div>

          <div className="mt-8 grid grid-cols-1 gap-8 md:grid-cols-3">
            <div className="flex items-start gap-3.5">
              <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-positiveSoft text-positive">
                <ThumbsUp className="h-5 w-5" />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-ink">What buyers love</h3>
                <p className="mt-1 text-xs leading-relaxed text-muted">
                  Discover the real strengths from verified reviews and feature-level sentiment.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3.5">
              <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-warningSoft text-warning">
                <AlertTriangle className="h-5 w-5" />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-ink">What goes wrong</h3>
                <p className="mt-1 text-xs leading-relaxed text-muted">
                  Identify recurring issues, small-sample caveats, and common buyer complaints.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3.5">
              <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primarySoft text-primary">
                <Scale className="h-5 w-5" />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-ink">Compare products</h3>
                <p className="mt-1 text-xs leading-relaxed text-muted">
                  Evaluate similar products side by side with clear sample sizes before deciding.
                </p>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-borderSubtle bg-surface/60 py-7">
        <div className="mx-auto flex max-w-5xl flex-col items-start justify-between gap-3 px-4 sm:flex-row sm:items-center sm:px-6">
          <ReviewSenseLogo variant="mono" size="sm" />
          <p className="text-xs text-muted">
            Public storefront availability varies by platform. Personal reviewer names are never stored or exported.
          </p>
        </div>
      </footer>
    </div>
  );
}
