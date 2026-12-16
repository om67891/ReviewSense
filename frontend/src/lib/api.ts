export type SourceMode = "live" | "import" | "demo";
export type MarketplaceId = "amazon_in" | "flipkart" | "myntra" | "meesho";
export type TargetMode = "count" | "all";

export interface ProductSummary {
  id: string;
  marketplace: string;
  source_product_id: string;
  canonical_url: string;
  title: string | null;
  brand?: string | null;
  category?: string | null;
  variant?: string | null;
  image_url?: string | null;
  aggregate_rating?: number | null;
  aggregate_rating_count?: number | null;
  total_written_reviews_count?: number | null;
}

export interface SourceHealthItem {
  marketplace: string;
  provider: string;
  status: string;
  live_capable: boolean;
  reason: string;
  checked_at: string;
  capabilities?: Record<string, unknown>;
}

export interface ProductResolveResponse {
  marketplace: MarketplaceId | string;
  source_product_id: string;
  canonical_url: string;
  title: string | null;
  brand?: string | null;
  category?: string | null;
  variant?: string | null;
  image_url?: string | null;
  aggregate_rating?: number | null;
  aggregate_rating_count?: number | null;
  total_written_reviews_count?: number | null;
  health?: SourceHealthItem;
}

export interface AnalysisRun {
  id: string;
  source_mode: SourceMode;
  state: string;
  input_url?: string | null;
  target_mode: TargetMode;
  requested_limit: number | null;
  received_count: number;
  valid_count: number;
  unique_count: number;
  duplicate_count: number;
  quarantined_count: number;
  current_page: number;
  next_cursor?: string | null;
  current_batch: number;
  active_phase: string;
  stop_reason?: string | null;
  paused_requested: boolean;
  progress_pct: number | null;
  model_version: string;
  provider_used?: string | null;
  error_message?: string | null;
  status_detail?: string | null;
  snapshot_id?: string | null;
  product?: ProductSummary | null;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
}

export interface AspectSummary {
  aspect: string;
  reviews_mentioning: number;
  mention_share_pct: number;
  mention_hits: number;
  positive: number;
  negative: number;
  neutral: number;
  mixed: number;
  positive_share_pct: number | null;
  negative_share_pct: number | null;
  excerpts: Array<{
    review_id: string;
    polarity: string;
    rating: number | null;
    excerpt: string;
  }>;
}

export interface ConsumerSummary {
  headline: string;
  takeaway: string;
  pros: Array<{
    aspect: string;
    positive_count: number;
    total_mentions: number;
    share_pct: number | null;
    supporting_reviews?: Array<{
      review_id: string;
      polarity: string;
      rating: number | null;
      excerpt: string;
    }>;
  }>;
  cons: Array<{
    aspect: string;
    complaint_count: number;
    share_pct: number | null;
    supporting_reviews?: Array<{
      review_id: string;
      polarity: string;
      rating: number | null;
      excerpt: string;
    }>;
  }>;
  sample_warning: string | null;
}

export interface SnapshotMetrics {
  run_id: string;
  source_mode: SourceMode;
  state: string;
  quality: {
    input_rows: number;
    valid_rows: number;
    quarantined_rows: number;
    duplicate_rows_excluded: number;
    missing_fields_count: number;
    missing_ratings_count?: number;
    missing_dates_count?: number;
    analyzed_population: number;
    filtered_count: number;
    is_filtered: boolean;
    requested_limit?: number | null;
    stop_reason?: string | null;
    sample_coverage_band?: string;
    sample_coverage_label?: string;
    marketplace_aggregate_rating: number | null;
    marketplace_aggregate_rating_count: number | null;
  };
  consumer_summary?: ConsumerSummary;
  kpis: {
    analyzed_reviews: number;
    verified_buyer_count?: number;
    mean_sample_rating: number | null;
    median_sample_rating: number | null;
    ratings_ge_4_pct: number | null;
    positive_sentiment_pct: number | null;
    mixed_sentiment_pct?: number | null;
    neutral_sentiment_pct?: number | null;
    negative_sentiment_pct: number | null;
    most_discussed_aspect: string | null;
    mean_word_count: number | null;
    median_word_count: number | null;
    mean_char_count: number | null;
  };
  rating_distribution: Array<{ rating: number; count: number; pct: number | null }>;
  sentiment_distribution: Array<{ label: string; count: number; pct: number }>;
  rating_vs_sentiment_summary?: Array<{
    rating: number;
    count: number;
    mean_calibrated_sentiment: number | null;
  }>;
  baseline_comparison: {
    textblob: Record<string, number>;
    vader: Record<string, number>;
    calibrated: Record<string, number>;
    rating_sentiment_disagreements: number;
  };
  aspects: AspectSummary[];
  aspect_by_rating: Array<{
    rating: number;
    review_count: number;
    aspects: Record<string, { count: number; normalized_rate: number | null }>;
  }>;
  word_length_histogram: Array<{ bucket: string; count: number }>;
  correlations: Array<{
    metric: string;
    sample_size: number;
    pearson_r: number | null;
    pearson_p: number | null;
    spearman_r: number | null;
    spearman_p: number | null;
    significant_alpha_05: boolean | null;
    note: string;
  }>;
  normality_test: {
    test?: string;
    statistic?: number | null;
    p_value?: number | null;
    shapiro_w?: number | null;
    shapiro_p?: number | null;
    sample_size: number;
  };
  top_terms: Array<{ term: string; count: number }>;
  top_bigrams: Array<{ bigram: string; count: number }>;
  complaint_clusters: Array<{
    aspect: string;
    negative_reviews: number;
    share_of_analyzed_pct: number;
    sample_complaints: Array<{
      review_id: string;
      polarity: string;
      rating: number | null;
      excerpt: string;
    }>;
  }>;
  language_breakdown: Array<{ language: string; count: number; pct: number }>;
  suspicious_signals: {
    duplicate_text_count: number;
    rating_sentiment_mismatch_count: number;
    note: string;
  };
  trends: Array<{ period: string; count: number; mean_rating: number }>;
}

export interface ReviewItem {
  id: string;
  source_review_id: string | null;
  rating: number | null;
  raw_rating: number | null;
  title: string;
  original_text: string;
  cleaned_text: string;
  language: string;
  review_date: string | null;
  verified_purchase: string;
  helpful_votes: number | null;
  source_url: string;
  fetched_at: string;
  provenance: string;
  quality_flags: string[];
  is_duplicate: boolean;
  is_quarantined: boolean;
  word_count: number;
  char_count: number;
  sentiment: {
    textblob_polarity: number;
    textblob_label: string;
    vader_compound: number;
    vader_label: string;
    calibrated_score: number;
    calibrated_label: string;
    final_label: string;
    rating_disagreement: boolean;
  } | null;
  aspects: Array<{
    aspect: string;
    polarity: string;
    confidence: number;
    hit_count: number;
    evidence_span: string;
  }>;
}

export interface ActiveFilters {
  rating?: number | null;
  sentiment?: string;
  verified_purchase?: string;
  aspect?: string;
  language?: string;
  search?: string;
}

export interface SearchEvidenceItem {
  review_id: string;
  source_review_id: string | null;
  rating: number | null;
  title: string;
  excerpt: string;
  source_url: string;
  sentiment: string;
  score: number;
}

export interface ComparisonResponse {
  id: string;
  title: string;
  run_ids: string[];
  created_at?: string;
  products: Array<{
    run_id: string;
    title: string;
    marketplace: string;
    source_mode: SourceMode;
    variant?: string | null;
    fetched_at?: string | null;
    analyzed_reviews: number;
    mean_sample_rating: number | null;
    marketplace_aggregate_rating: number | null;
    positive_sentiment_pct: number | null;
    negative_sentiment_pct: number | null;
  }>;
  comparable_aspects: Array<{
    aspect: string;
    products: Record<
      string,
      {
        reviews_mentioning: number;
        mention_share_pct: number;
        positive_share_pct: number | null;
        negative_share_pct: number | null;
      }
    >;
  }>;
  disclosures: string[];
}

function getGuestToken(): string {
  if (typeof window === "undefined") return "ssr-guest";
  let tok = window.localStorage.getItem("rs_guest_token");
  if (!tok) {
    tok = `guest-${Math.random().toString(36).slice(2)}-${Date.now().toString(36)}`;
    window.localStorage.setItem("rs_guest_token", tok);
  }
  return tok;
}

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem("rs_auth_token");
}

export function setAuthSession(token: string | null, email: string | null): void {
  if (typeof window === "undefined") return;
  if (token && email) {
    window.localStorage.setItem("rs_auth_token", token);
    window.localStorage.setItem("rs_auth_email", email);
  } else {
    window.localStorage.removeItem("rs_auth_token");
    window.localStorage.removeItem("rs_auth_email");
  }
}

export function getAuthEmail(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem("rs_auth_email");
}

function buildHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = {
    "X-Guest-Token": getGuestToken(),
    ...extra,
  };
  const jwt = getAuthToken();
  if (jwt) {
    headers["Authorization"] = `Bearer ${jwt}`;
  }
  return headers;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, {
    ...init,
    headers: buildHeaders(init?.headers as Record<string, string> | undefined),
  });
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const data = await resp.json();
      if (data?.detail) msg = String(data.detail);
    } catch {
      // ignore non-json error
    }
    throw new Error(msg);
  }
  if (resp.status === 204) return undefined as T;
  return (await resp.json()) as T;
}

export function filtersToQuery(filters?: ActiveFilters): string {
  if (!filters) return "";
  const sp = new URLSearchParams();
  if (filters.rating) sp.set("rating", String(filters.rating));
  if (filters.sentiment && filters.sentiment !== "all") sp.set("sentiment", filters.sentiment);
  if (filters.verified_purchase && filters.verified_purchase !== "all")
    sp.set("verified_purchase", filters.verified_purchase);
  if (filters.aspect && filters.aspect !== "all") sp.set("aspect", filters.aspect);
  if (filters.language && filters.language !== "all") sp.set("language", filters.language);
  if (filters.search && filters.search.trim()) sp.set("search", filters.search.trim());
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export const api = {
  listAnalyses: (sourceMode?: string) =>
    apiFetch<AnalysisRun[]>(
      `/api/v1/analyses${sourceMode && sourceMode !== "all" ? `?source_mode=${encodeURIComponent(sourceMode)}` : ""}`
    ),
  getAnalysis: (id: string) => apiFetch<AnalysisRun>(`/api/v1/analyses/${id}`),
  resolveProduct: (url: string, selectedMarketplace?: MarketplaceId) =>
    apiFetch<ProductResolveResponse>("/api/v1/resolve-product", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url,
        selected_marketplace: selectedMarketplace || null,
      }),
    }),
  createAnalysis: (params: {
    url: string;
    selected_marketplace?: MarketplaceId;
    target_mode?: TargetMode;
    limit?: number | null;
  }) =>
    apiFetch<AnalysisRun>("/api/v1/analyses", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: params.url,
        selected_marketplace: params.selected_marketplace || null,
        target_mode: params.target_mode || "count",
        limit: params.target_mode === "all" ? null : (params.limit ?? 100),
      }),
    }),
  stepAnalysis: (id: string) =>
    apiFetch<AnalysisRun>(`/api/v1/analyses/${id}/step`, { method: "POST" }),
  pauseAnalysis: (id: string) =>
    apiFetch<AnalysisRun>(`/api/v1/analyses/${id}/pause`, { method: "POST" }),
  resumeAnalysis: (id: string) =>
    apiFetch<AnalysisRun>(`/api/v1/analyses/${id}/resume`, { method: "POST" }),
  cancelAnalysis: (id: string) =>
    apiFetch<AnalysisRun>(`/api/v1/analyses/${id}/cancel`, { method: "POST" }),
  retryAnalysis: (id: string) =>
    apiFetch<AnalysisRun>(`/api/v1/analyses/${id}/retry`, { method: "POST" }),
  deleteAnalysis: (id: string) =>
    apiFetch<void>(`/api/v1/analyses/${id}`, { method: "DELETE" }),
  importText: (
    productTitle: string,
    content: string,
    marketplace = "import",
    columnMapping?: Record<string, string>
  ) =>
    apiFetch<AnalysisRun>("/api/v1/imports", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        product_title: productTitle,
        marketplace,
        content,
        column_mapping: columnMapping,
      }),
    }),
  importFile: async (
    file: File,
    productTitle: string,
    marketplace = "import",
    columnMapping?: Record<string, string>
  ): Promise<AnalysisRun> => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("product_title", productTitle);
    fd.append("marketplace", marketplace);
    if (columnMapping) fd.append("column_mapping", JSON.stringify(columnMapping));
    return apiFetch<AnalysisRun>("/api/v1/imports", { method: "POST", body: fd });
  },
  getMetrics: (id: string, filters?: ActiveFilters) =>
    apiFetch<SnapshotMetrics>(`/api/v1/analyses/${id}/metrics${filtersToQuery(filters)}`),
  getReviews: (
    id: string,
    filters?: ActiveFilters,
    page = 1,
    pageSize = 15,
    sort = "default"
  ) => {
    const base = filtersToQuery(filters);
    const sep = base ? "&" : "?";
    return apiFetch<{
      run_id: string;
      total: number;
      page: number;
      page_size: number;
      items: ReviewItem[];
    }>(`/api/v1/analyses/${id}/reviews${base}${sep}page=${page}&page_size=${pageSize}&sort=${sort}`);
  },
  semanticSearch: (id: string, query: string) =>
    apiFetch<{ run_id: string; query: string; results: SearchEvidenceItem[] }>(
      `/api/v1/analyses/${id}/search?q=${encodeURIComponent(query)}`
    ),
  createComparison: (title: string, runIds: string[]) =>
    apiFetch<ComparisonResponse>("/api/v1/comparisons", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, run_ids: runIds }),
    }),
  listComparisons: () => apiFetch<ComparisonResponse[]>("/api/v1/comparisons"),
  getSourcesHealth: () =>
    apiFetch<{
      sources: SourceHealthItem[];
      llm_configured: boolean;
      llm_model: string;
    }>("/api/v1/sources/health"),
  register: (email: string, password: string) =>
    apiFetch<{ access_token: string; user_id: string; email: string }>("/api/v1/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }),
  login: (email: string, password: string) =>
    apiFetch<{ access_token: string; user_id: string; email: string }>("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }),
  downloadExport: async (
    id: string,
    format: "csv" | "pdf",
    filters?: ActiveFilters
  ): Promise<void> => {
    const base = filtersToQuery(filters);
    const sep = base ? "&" : "?";
    const resp = await fetch(`/api/v1/analyses/${id}/export${base}${sep}format=${format}`, {
      headers: buildHeaders(),
    });
    if (!resp.ok) throw new Error(`Export failed (${resp.status})`);
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `reviewsense-${id.slice(0, 8)}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};

export function detectMarketplaceFromInput(url: string): MarketplaceId | null {
  const lowered = url.trim().toLowerCase();
  if (!lowered) return null;
  if (lowered.includes("amazon.in") || lowered.includes("amzn.in") || lowered.includes("amzn.to"))
    return "amazon_in";
  if (lowered.includes("flipkart.com") || lowered.includes("fkrt.it")) return "flipkart";
  if (lowered.includes("myntra.com")) return "myntra";
  if (lowered.includes("meesho.com")) return "meesho";
  return null;
}
