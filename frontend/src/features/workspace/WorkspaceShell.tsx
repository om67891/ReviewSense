"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Header, type NavSection } from "@/components/Header";
import { AnalyzePanel } from "@/features/workspace/AnalyzePanel";
import { ComparePanel } from "@/features/workspace/ComparePanel";
import { ResultsPanel } from "@/features/workspace/ResultsPanel";
import { ReviewExplorerPanel } from "@/features/workspace/ReviewExplorerPanel";
import {
  api,
  type ActiveFilters,
  type AnalysisRun,
  type MarketplaceId,
  type SnapshotMetrics,
} from "@/lib/api";

type WorkspaceTab = "analyze" | "results" | "reviews" | "compare";

function normalizeTab(raw: string | null): WorkspaceTab {
  if (!raw) return "results";
  const lower = raw.toLowerCase();
  if (lower === "analyze" || lower === "new") return "analyze";
  if (lower === "reviews") return "reviews";
  if (lower === "compare") return "compare";
  if (lower === "settings") return "analyze";
  return "results";
}

function normalizePlatform(raw: string | null): MarketplaceId | null {
  if (!raw) return null;
  if (raw === "amazon_in" || raw === "flipkart" || raw === "myntra" || raw === "meesho") {
    return raw;
  }
  return null;
}

export function WorkspaceShell() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const tab = normalizeTab(searchParams.get("tab"));
  const initialPlatform = normalizePlatform(searchParams.get("platform"));
  const initialImportMode = searchParams.get("mode") === "upload" ? "upload" : "url";
  const urlRunId = searchParams.get("run");

  const [runs, setRuns] = useState<AnalysisRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>("");
  const [metrics, setMetrics] = useState<SnapshotMetrics | null>(null);
  const [filters, setFilters] = useState<ActiveFilters>({});

  const refreshRuns = useCallback(async (preferredRunId?: string) => {
    try {
      const list = await api.listAnalyses();
      setRuns(list);
      setSelectedRunId((prev) => {
        const cand = preferredRunId || urlRunId || prev;
        if (cand && list.some((r) => r.id === cand)) return cand;
        const firstReady = list.find((r) => r.snapshot_id) || list[0];
        return firstReady?.id || "";
      });
    } catch {
      // keep existing state cleanly
    }
  }, [urlRunId]);

  useEffect(() => {
    refreshRuns();
  }, [refreshRuns]);

  const activeRun = useMemo(
    () => runs.find((r) => r.id === selectedRunId) || runs[0] || null,
    [runs, selectedRunId]
  );

  // Persist active live run id cleanly across refreshes/re-navigation
  const activeLiveRun = useMemo(
    () =>
      runs.find((r) => r.id === selectedRunId && r.source_mode === "live") ||
      runs.find((r) => r.source_mode === "live" && ["queued", "fetching", "paused"].includes(r.state)) ||
      null,
    [runs, selectedRunId]
  );

  useEffect(() => {
    if (!activeRun || !activeRun.snapshot_id) {
      setMetrics(null);
      return;
    }
    let active = true;
    api
      .getMetrics(activeRun.id, filters)
      .then((m) => {
        if (active) setMetrics(m);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [activeRun, filters]);

  const navigateTab = (nextTab: WorkspaceTab, nextRunId?: string) => {
    const sp = new URLSearchParams(searchParams.toString());
    sp.set("tab", nextTab);
    if (nextRunId || selectedRunId) sp.set("run", nextRunId || selectedRunId);
    router.push(`/workspace?${sp.toString()}`);
  };

  const handleRunStarted = (created: AnalysisRun) => {
    setRuns((prev) => [created, ...prev.filter((r) => r.id !== created.id)]);
    setSelectedRunId(created.id);
    setFilters({});
  };

  const handleRunUpdated = useCallback((updated: AnalysisRun) => {
    setRuns((prev) => {
      const idx = prev.findIndex((r) => r.id === updated.id);
      if (idx === -1) return [updated, ...prev];
      const copy = [...prev];
      copy[idx] = updated;
      return copy;
    });
  }, []);

  const navSection: NavSection = tab;

  const switcherSlot =
    runs.length > 0 ? (
      <select
        aria-label="Switch active product analysis"
        value={activeRun?.id || ""}
        onChange={(e) => {
          setSelectedRunId(e.target.value);
          setFilters({});
        }}
        className="max-w-[125px] sm:max-w-[240px] truncate rounded-lg border border-borderSubtle bg-card px-2 py-1.5 text-xs font-medium text-ink"
      >
        {runs.map((r) => (
          <option key={r.id} value={r.id}>
            {(r.product?.title || r.input_url || "Analysis").slice(0, 42)} ({r.unique_count || r.valid_count})
          </option>
        ))}
      </select>
    ) : undefined;

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <Header active={navSection} rightSlot={switcherSlot} />

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {tab === "analyze" && (
          <AnalyzePanel
            initialPlatform={initialPlatform}
            initialInputTab={initialImportMode}
            activeLiveRun={activeLiveRun}
            onRunStarted={handleRunStarted}
            onRunUpdated={handleRunUpdated}
            onOpenResults={(rid) => {
              setSelectedRunId(rid);
              navigateTab("results", rid);
            }}
          />
        )}

        {tab === "results" && activeRun && (
          <ResultsPanel
            run={activeRun}
            metrics={metrics}
            filters={filters}
            onChangeFilters={setFilters}
            onOpenReviews={(aspect) => {
              if (aspect) setFilters((prev) => ({ ...prev, aspect }));
              navigateTab("reviews", activeRun.id);
            }}
          />
        )}

        {tab === "results" && !activeRun && (
          <div className="py-12 text-center text-sm text-muted">
            No analyzed products found yet. Start by picking a marketplace in Analyze.
          </div>
        )}

        {tab === "reviews" && activeRun && (
          <ReviewExplorerPanel
            runId={activeRun.id}
            filters={filters}
            onChangeFilters={setFilters}
          />
        )}

        {tab === "compare" && <ComparePanel runs={runs} />}
      </main>
    </div>
  );
}
