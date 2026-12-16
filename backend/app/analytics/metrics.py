"""Deterministic analytics, pure-Python statistical tests, sample-coverage bands, and comparison engine."""

from __future__ import annotations

import math
import re
import statistics
from collections import Counter, defaultdict
from typing import Any

STOPWORDS = frozenset({
    "the", "a", "an", "and", "or", "is", "are", "was", "were", "it", "this", "that",
    "to", "of", "in", "for", "on", "with", "as", "by", "at", "from", "be", "have", "has",
    "had", "i", "my", "me", "we", "you", "your", "they", "them", "its", "so", "very",
    "really", "just", "all", "also", "only", "can", "will", "phone", "product", "mobile",
    "one", "use", "using", "used", "after", "days", "day", "got", "buy", "bought",
})

NEGATION_WORDS = frozenset({"not", "no", "never", "dont", "don't", "didnt", "didn't", "wont", "won't", "cannot", "cant"})


def _safe_float(val: float | Any) -> float | None:
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 4)
    except (TypeError, ValueError):
        return None


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for incomplete beta function (Numerical Recipes)."""
    max_iter = 200
    eps = 3.0e-7
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betai(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _pearson_and_p(x: list[float], y: list[float]) -> tuple[float | None, float | None]:
    n = len(x)
    if n < 3 or len(set(x)) < 2 or len(set(y)) < 2:
        return None, None
    mx = sum(x) / n
    my = sum(y) / n
    num = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y, strict=True))
    dx = math.sqrt(sum((xi - mx) ** 2 for xi in x))
    dy = math.sqrt(sum((yi - my) ** 2 for yi in y))
    if dx == 0.0 or dy == 0.0:
        return None, None
    r = max(-1.0, min(1.0, num / (dx * dy)))
    if abs(r) >= 1.0 - 1e-12:
        return round(r, 4), 0.0
    df = n - 2
    t_sq = (r * r * df) / (1.0 - r * r)
    p = _betai(0.5 * df, 0.5, df / (df + t_sq))
    return round(r, 4), round(max(0.0, min(1.0, p)), 4)


def _average_ranks(vals: list[float]) -> list[float]:
    indexed = sorted(enumerate(vals), key=lambda pair: pair[1])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def _spearman_and_p(x: list[float], y: list[float]) -> tuple[float | None, float | None]:
    rx = _average_ranks(x)
    ry = _average_ranks(y)
    return _pearson_and_p(rx, ry)


def _jarque_bera_normality(vals: list[float]) -> dict[str, Any]:
    n = len(vals)
    if n < 3 or len(set(vals)) < 2:
        return {"test": "jarque_bera", "statistic": None, "p_value": None, "sample_size": n}
    mean = sum(vals) / n
    m2 = sum((v - mean) ** 2 for v in vals) / n
    if m2 <= 0.0:
        return {"test": "jarque_bera", "statistic": None, "p_value": None, "sample_size": n}
    m3 = sum((v - mean) ** 3 for v in vals) / n
    m4 = sum((v - mean) ** 4 for v in vals) / n
    skew = m3 / (m2 ** 1.5)
    kurt = m4 / (m2 ** 2)
    jb = (n / 6.0) * (skew ** 2 + 0.25 * ((kurt - 3.0) ** 2))
    # For df=2 chi-square, survival function is exp(-jb / 2)
    p = math.exp(-jb / 2.0)
    return {"test": "jarque_bera", "statistic": round(jb, 4), "p_value": round(p, 6), "sample_size": n}


def _compute_corr_pair(x: list[float], y: list[float], label: str) -> dict[str, Any]:
    n = len(x)
    pr, pp = _pearson_and_p(x, y)
    sr, sp = _spearman_and_p(x, y)
    if pr is None or sr is None:
        return {
            "metric": label,
            "sample_size": n,
            "pearson_r": None,
            "pearson_p": None,
            "spearman_r": None,
            "spearman_p": None,
            "significant_alpha_05": None,
            "note": "Insufficient sample size or zero variance for correlation test (n < 3 or constant variable).",
        }
    return {
        "metric": label,
        "sample_size": n,
        "pearson_r": pr,
        "pearson_p": pp,
        "spearman_r": sr,
        "spearman_p": sp,
        "significant_alpha_05": bool(sp is not None and sp < 0.05),
        "note": "Correlation measures association within this sample only; non-significance does not prove zero relationship and significance does not imply causation.",
    }


def classify_sample_coverage(n: int) -> tuple[str, str]:
    """Descriptive sample-size bands (NOT statistical confidence or representativeness)."""
    if n <= 0:
        return "empty", "No valid reviews collected"
    if n <= 9:
        return "very_limited", f"Very limited sample ({n} reviews)"
    if n <= 49:
        return "small", f"Small sample ({n} reviews)"
    if n <= 99:
        return "moderate", f"Moderate sample ({n} reviews)"
    if n <= 499:
        return "larger", f"Larger sample ({n} reviews)"
    if n <= 999:
        return "extensive", f"Extensive sample ({n} reviews)"
    return "large", f"Large sample ({n} reviews)"


def _extract_terms_and_bigrams(texts: list[str], top_k: int = 15) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    unigram_counts: Counter[str] = Counter()
    bigram_counts: Counter[str] = Counter()
    for text in texts:
        raw_tokens = re.findall(r"[a-zA-Z0-9']+", text.lower())
        filtered_uni = [t for t in raw_tokens if len(t) > 2 and t not in STOPWORDS]
        unigram_counts.update(filtered_uni)

        bg_tokens = [t for t in raw_tokens if len(t) > 1 and (t not in STOPWORDS or t in NEGATION_WORDS)]
        for i in range(len(bg_tokens) - 1):
            a, b = bg_tokens[i], bg_tokens[i + 1]
            if a in NEGATION_WORDS or (a not in STOPWORDS and b not in STOPWORDS):
                bigram_counts[f"{a} {b}"] += 1

    top_terms = [{"term": k, "count": v} for k, v in unigram_counts.most_common(top_k)]
    top_bigrams = [{"bigram": k, "count": v} for k, v in bigram_counts.most_common(top_k)]
    return top_terms, top_bigrams


def compute_snapshot_metrics(
    reviews: list[Any],
    snapshot: Any,
    product: Any,
    filtered_mode: bool = False,
    requested_limit: int | None = None,
    stop_reason: str | None = None,
) -> dict[str, Any]:
    """Compute deterministic consumer summaries and advanced analytics over the provided review records."""
    n = len(reviews)
    band, band_label = classify_sample_coverage(n)

    missing_ratings = sum(1 for r in reviews if r.rating is None)
    missing_dates = sum(1 for r in reviews if not r.review_date)

    quality_panel = {
        "input_rows": int(snapshot.input_count),
        "valid_rows": int(snapshot.valid_count),
        "quarantined_rows": int(snapshot.quarantined_count),
        "duplicate_rows_excluded": int(snapshot.duplicate_count),
        "missing_fields_count": int(snapshot.missing_fields_count),
        "missing_ratings_count": missing_ratings,
        "missing_dates_count": missing_dates,
        "analyzed_population": int(snapshot.analyzed_count),
        "filtered_count": n,
        "is_filtered": filtered_mode,
        "requested_limit": requested_limit,
        "stop_reason": stop_reason,
        "sample_coverage_band": band,
        "sample_coverage_label": band_label,
        "marketplace_aggregate_rating": _safe_float(product.aggregate_rating) if product else None,
        "marketplace_aggregate_rating_count": int(product.aggregate_rating_count) if (product and product.aggregate_rating_count is not None) else None,
    }

    if n == 0:
        return {
            "quality": quality_panel,
            "consumer_summary": {
                "headline": "No valid reviews available in this snapshot",
                "takeaway": "Insufficient evidence: 0 valid reviews matched your snapshot or active filters. Try clearing filters or running another collection.",
                "pros": [],
                "cons": [],
                "sample_warning": "No reviews analyzed; numeric scores are intentionally omitted rather than fabricated.",
            },
            "kpis": {
                "analyzed_reviews": 0,
                "verified_buyer_count": 0,
                "mean_sample_rating": None,
                "median_sample_rating": None,
                "ratings_ge_4_pct": None,
                "positive_sentiment_pct": None,
                "negative_sentiment_pct": None,
                "most_discussed_aspect": None,
                "mean_word_count": None,
                "median_word_count": None,
                "mean_char_count": None,
            },
            "rating_distribution": [{"rating": s, "count": 0, "pct": None} for s in range(1, 6)],
            "sentiment_distribution": [],
            "baseline_comparison": {
                "textblob": {},
                "vader": {},
                "calibrated": {},
                "rating_sentiment_disagreements": 0,
            },
            "aspects": [],
            "aspect_by_rating": [],
            "word_length_histogram": [],
            "correlations": [],
            "normality_test": {"test": "jarque_bera", "statistic": None, "p_value": None, "sample_size": 0},
            "top_terms": [],
            "top_bigrams": [],
            "complaint_clusters": [],
            "language_breakdown": [],
            "suspicious_signals": {"duplicate_text_count": 0, "rating_sentiment_mismatch_count": 0, "note": "No reviews in active filter."},
            "trends": [],
        }

    ratings = [float(r.rating) for r in reviews if r.rating is not None]
    word_counts = [int(r.word_count) for r in reviews]
    char_counts = [int(r.char_count) for r in reviews]

    rating_counter = Counter(int(r.rating) for r in reviews if r.rating is not None)
    n_rated = len(ratings)
    rating_dist = [
        {
            "rating": star,
            "count": rating_counter.get(star, 0),
            "pct": round(rating_counter.get(star, 0) / n_rated * 100.0, 2) if n_rated > 0 else None,
        }
        for star in range(1, 6)
    ]

    final_sent_counts: Counter[str] = Counter()
    tb_counts: Counter[str] = Counter()
    vader_counts: Counter[str] = Counter()
    cal_counts: Counter[str] = Counter()
    disagreement_count = 0
    rating_vs_sentiment: dict[int, list[float]] = defaultdict(list)

    for r in reviews:
        sr = r.sentiment_result
        if sr is not None:
            final_sent_counts[sr.final_label] += 1
            tb_counts[sr.textblob_label] += 1
            vader_counts[sr.vader_label] += 1
            cal_counts[sr.calibrated_label] += 1
            if sr.rating_disagreement:
                disagreement_count += 1
            if r.rating is not None:
                rating_vs_sentiment[int(r.rating)].append(float(sr.calibrated_score))

    sentiment_dist = [
        {
            "label": lbl,
            "count": final_sent_counts.get(lbl, 0),
            "pct": round(final_sent_counts.get(lbl, 0) / n * 100.0, 2),
        }
        for lbl in ("positive", "mixed", "neutral", "negative")
    ]

    aspect_rev_sets: dict[str, set[str]] = defaultdict(set)
    aspect_hits: Counter[str] = Counter()
    aspect_pol_counts: dict[str, Counter[str]] = defaultdict(Counter)
    aspect_excerpts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    aspect_by_rating_raw: dict[int, Counter[str]] = defaultdict(Counter)

    for r in reviews:
        for ar in (r.aspect_results or []):
            aspect_rev_sets[ar.aspect].add(str(r.id))
            aspect_hits[ar.aspect] += int(ar.hit_count)
            aspect_pol_counts[ar.aspect][ar.polarity] += 1
            if r.rating is not None:
                aspect_by_rating_raw[int(r.rating)][ar.aspect] += 1
            if len(aspect_excerpts[ar.aspect]) < 4:
                aspect_excerpts[ar.aspect].append({
                    "review_id": str(r.id),
                    "polarity": ar.polarity,
                    "rating": r.rating,
                    "excerpt": ar.evidence_span,
                })

    aspects_list = []
    for aspect, rev_ids in sorted(aspect_rev_sets.items(), key=lambda kv: len(kv[1]), reverse=True):
        rev_cnt = len(rev_ids)
        pols = aspect_pol_counts[aspect]
        pos_c = pols.get("positive", 0)
        neg_c = pols.get("negative", 0)
        mix_c = pols.get("mixed", 0)
        neu_c = pols.get("neutral", 0)
        aspects_list.append({
            "aspect": aspect,
            "reviews_mentioning": rev_cnt,
            "mention_share_pct": round(rev_cnt / n * 100.0, 2),
            "mention_hits": aspect_hits[aspect],
            "positive": pos_c,
            "negative": neg_c,
            "neutral": neu_c,
            "mixed": mix_c,
            "positive_share_pct": round(pos_c / rev_cnt * 100.0, 2) if rev_cnt else None,
            "negative_share_pct": round(neg_c / rev_cnt * 100.0, 2) if rev_cnt else None,
            "excerpts": aspect_excerpts[aspect],
        })

    aspect_by_rating = []
    for star in range(1, 6):
        star_total = rating_counter.get(star, 0)
        counts_map = aspect_by_rating_raw.get(star, Counter())
        aspect_by_rating.append({
            "rating": star,
            "review_count": star_total,
            "aspects": {
                a["aspect"]: {
                    "count": counts_map.get(a["aspect"], 0),
                    "normalized_rate": round(counts_map.get(a["aspect"], 0) / star_total, 4) if star_total > 0 else None,
                }
                for a in aspects_list[:6]
            },
        })

    bins = [(0, 5, "1-5"), (6, 15, "6-15"), (16, 30, "16-30"), (31, 60, "31-60"), (61, 10_000, "61+")]
    word_hist = [
        {"bucket": label, "count": sum(1 for wc in word_counts if lo <= wc <= hi)}
        for lo, hi, label in bins
    ]

    rated_reviews = [r for r in reviews if r.rating is not None]
    r_vals = [float(r.rating) for r in rated_reviews]
    w_vals = [float(r.word_count) for r in rated_reviews]
    c_vals = [float(r.char_count) for r in rated_reviews]
    s_vals = [float(r.sentiment_result.calibrated_score) for r in rated_reviews if r.sentiment_result is not None]

    correlations = [
        _compute_corr_pair(r_vals, w_vals, "rating_vs_word_count"),
        _compute_corr_pair(r_vals, c_vals, "rating_vs_char_count"),
    ]
    if len(s_vals) == len(r_vals):
        correlations.append(_compute_corr_pair(r_vals, s_vals, "rating_vs_calibrated_sentiment"))

    normality = _jarque_bera_normality(r_vals)

    cleaned_texts = [r.cleaned_text for r in reviews if r.cleaned_text]
    top_terms, top_bigrams = _extract_terms_and_bigrams(cleaned_texts)

    complaint_clusters = []
    for a in aspects_list:
        if a["negative"] > 0 or a["mixed"] > 0:
            neg_snippets = [ex for ex in a["excerpts"] if ex["polarity"] in ("negative", "mixed")]
            complaint_clusters.append({
                "aspect": a["aspect"],
                "negative_reviews": a["negative"] + a["mixed"],
                "share_of_analyzed_pct": round((a["negative"] + a["mixed"]) / n * 100.0, 2),
                "sample_complaints": neg_snippets[:3],
            })
    complaint_clusters.sort(key=lambda c: c["negative_reviews"], reverse=True)

    lang_counts = Counter(r.language for r in reviews)
    lang_breakdown = [
        {"language": k, "count": v, "pct": round(v / n * 100.0, 2)}
        for k, v in lang_counts.most_common()
    ]

    date_buckets: dict[str, list[float]] = defaultdict(list)
    for r in reviews:
        if r.review_date and r.rating is not None:
            m_iso = re.match(r"^(\d{4}-\d{2})", str(r.review_date))
            m_year = re.search(r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,]+\d{4})", str(r.review_date), re.IGNORECASE)
            if m_iso:
                date_buckets[m_iso.group(1)].append(float(r.rating))
            elif m_year:
                key = re.sub(r"\s+", " ", m_year.group(1).replace(",", "")).strip()[:8]
                date_buckets[key].append(float(r.rating))
    trends = []
    if len(date_buckets) >= 2:
        for period, vals in sorted(date_buckets.items())[:24]:
            trends.append({
                "period": period,
                "count": len(vals),
                "mean_rating": round(sum(vals) / len(vals), 2),
            })

    mean_rating = round(statistics.mean(ratings), 3) if ratings else None
    median_rating = float(statistics.median(ratings)) if ratings else None
    ge4_pct = round(sum(1 for x in ratings if x >= 4.0) / len(ratings) * 100.0, 2) if ratings else None
    pos_pct = round(final_sent_counts.get("positive", 0) / n * 100.0, 2)
    neg_pct = round(final_sent_counts.get("negative", 0) / n * 100.0, 2)
    mix_pct = round(final_sent_counts.get("mixed", 0) / n * 100.0, 2)
    neu_pct = round(final_sent_counts.get("neutral", 0) / n * 100.0, 2)
    verified_buyer_count = sum(1 for r in reviews if getattr(r, "verified_purchase", "unknown") == "true")

    # Consumer-friendly pros, cons & honest takeaway
    pros = [
        {
            "aspect": a["aspect"],
            "positive_count": a["positive"],
            "total_mentions": a["reviews_mentioning"],
            "share_pct": a["positive_share_pct"],
            "supporting_reviews": [ex for ex in a["excerpts"] if ex["polarity"] == "positive"][:2],
        }
        for a in aspects_list
        if a["positive"] > 0 and a["positive"] >= a["negative"]
    ][:4]

    cons = [
        {
            "aspect": c["aspect"],
            "complaint_count": c["negative_reviews"],
            "share_pct": c["share_of_analyzed_pct"],
            "supporting_reviews": c["sample_complaints"][:2],
        }
        for c in complaint_clusters
    ][:4]

    if band == "very_limited":
        req_note = f" ({n} of {requested_limit} requested)" if requested_limit else ""
        headline = f"Very limited sample{req_note}: early impressions only"
        sample_warning = (
            f"Only {n} valid review(s) were collected{req_note}. "
            "This sample is too small to judge overall product quality or represent typical buyers."
        )
        takeaway = (
            f"Based on only {n} review(s)"
            + (f" (mean {mean_rating}/5)" if mean_rating is not None else "")
            + ", there is not enough feedback yet for a confident buying conclusion. Inspect the individual review text directly."
        )
    else:
        if pos_pct >= 70:
            headline = f"Mostly positive feedback across {n} reviews"
        elif neg_pct >= 40:
            headline = f"Significant customer concerns across {n} reviews"
        else:
            headline = f"Mixed customer feedback across {n} reviews"
        sample_warning = (
            f"{band_label}. Reflects collected/filtered reviews only and is not a statistical claim about all buyers."
        )
        pro_names = ", ".join(p["aspect"].replace("_", " ") for p in pros[:2])
        con_names = ", ".join(c["aspect"].replace("_", " ") for c in cons[:2])
        takeaway_parts = [f"Across {n} valid reviews ({pos_pct}% positive, {neg_pct}% negative"]
        if mean_rating is not None:
            takeaway_parts[0] += f", sample average {mean_rating}/5"
        takeaway_parts[0] += "):"
        if pro_names:
            takeaway_parts.append(f"customers frequently praise {pro_names}")
        if con_names:
            takeaway_parts.append(f"while recurring complaints mention {con_names}")
        takeaway = " ".join(takeaway_parts) + "."

    return {
        "quality": quality_panel,
        "consumer_summary": {
            "headline": headline,
            "takeaway": takeaway,
            "pros": pros,
            "cons": cons,
            "sample_warning": sample_warning,
        },
        "kpis": {
            "analyzed_reviews": n,
            "verified_buyer_count": verified_buyer_count,
            "mean_sample_rating": mean_rating,
            "median_sample_rating": median_rating,
            "ratings_ge_4_pct": ge4_pct,
            "positive_sentiment_pct": pos_pct,
            "mixed_sentiment_pct": mix_pct,
            "neutral_sentiment_pct": neu_pct,
            "negative_sentiment_pct": neg_pct,
            "most_discussed_aspect": aspects_list[0]["aspect"] if aspects_list else None,
            "mean_word_count": round(statistics.mean(word_counts), 2),
            "median_word_count": float(statistics.median(word_counts)),
            "mean_char_count": round(statistics.mean(char_counts), 2),
        },
        "rating_distribution": rating_dist,
        "sentiment_distribution": sentiment_dist,
        "rating_vs_sentiment_summary": [
            {
                "rating": star,
                "count": len(rating_vs_sentiment[star]),
                "mean_calibrated_sentiment": round(sum(rating_vs_sentiment[star]) / len(rating_vs_sentiment[star]), 3)
                if rating_vs_sentiment[star]
                else None,
            }
            for star in range(1, 6)
        ],
        "baseline_comparison": {
            "textblob": dict(tb_counts),
            "vader": dict(vader_counts),
            "calibrated": dict(cal_counts),
            "rating_sentiment_disagreements": disagreement_count,
        },
        "aspects": aspects_list,
        "aspect_by_rating": aspect_by_rating,
        "word_length_histogram": word_hist,
        "correlations": correlations,
        "normality_test": normality,
        "top_terms": top_terms,
        "top_bigrams": top_bigrams,
        "complaint_clusters": complaint_clusters,
        "language_breakdown": lang_breakdown,
        "suspicious_signals": {
            "duplicate_text_count": int(snapshot.duplicate_count),
            "rating_sentiment_mismatch_count": disagreement_count,
            "note": "Signals indicate potential data quality or rating-text divergence for human inspection, NOT automated fake-review verdicts.",
        },
        "trends": trends,
    }


def compare_run_metrics(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare 2+ analyzed product runs side-by-side with explicit uncertainty and bias disclosures."""
    all_aspects: set[str] = set()
    for item in items:
        for asp in item["metrics"]["aspects"]:
            all_aspects.add(asp["aspect"])

    comparable_aspects = []
    for asp_name in sorted(all_aspects):
        row: dict[str, Any] = {"aspect": asp_name, "products": {}}
        for item in items:
            found = next((a for a in item["metrics"]["aspects"] if a["aspect"] == asp_name), None)
            row["products"][item["run_id"]] = {
                "reviews_mentioning": found["reviews_mentioning"] if found else 0,
                "mention_share_pct": found["mention_share_pct"] if found else 0.0,
                "positive_share_pct": found["positive_share_pct"] if found else None,
                "negative_share_pct": found["negative_share_pct"] if found else None,
            }
        comparable_aspects.append(row)

    disclosures = []
    sources = {item["marketplace"] for item in items}
    categories = {item.get("category") for item in items if item.get("category")}
    sizes = [item["metrics"]["kpis"]["analyzed_reviews"] for item in items]
    if len(sources) > 1:
        disclosures.append(
            "Cross-marketplace comparison: rating scales, buyer verification, and sorting differ across platforms."
        )
    if len(categories) > 1:
        disclosures.append(
            f"Different product categories compared ({', '.join(sorted(categories))}); do not treat rankings as directly equivalent."
        )
    if sizes and (max(sizes) - min(sizes) >= 10 or min(sizes) < 20):
        disclosures.append(
            f"Sample size imbalance ({min(sizes)} vs {max(sizes)} analyzed reviews): avoid declaring a winner from small or unequal samples."
        )
    disclosures.append(
        "Sample-based comparison reflects collected reviews only and is not representative of all marketplace buyers."
    )

    return {
        "products": [
            {
                "run_id": item["run_id"],
                "title": item["product_title"],
                "marketplace": item["marketplace"],
                "source_mode": item["source_mode"],
                "image_url": item.get("image_url"),
                "category": item.get("category"),
                "variant": item.get("variant"),
                "fetched_at": item.get("fetched_at"),
                "analyzed_reviews": item["metrics"]["kpis"]["analyzed_reviews"],
                "sample_coverage_band": item["metrics"]["quality"]["sample_coverage_band"],
                "mean_sample_rating": item["metrics"]["kpis"]["mean_sample_rating"],
                "marketplace_aggregate_rating": item["metrics"]["quality"]["marketplace_aggregate_rating"],
                "positive_sentiment_pct": item["metrics"]["kpis"]["positive_sentiment_pct"],
                "negative_sentiment_pct": item["metrics"]["kpis"]["negative_sentiment_pct"],
            }
            for item in items
        ],
        "comparable_aspects": comparable_aspects,
        "disclosures": disclosures,
    }
