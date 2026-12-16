"""Reproducible legacy baseline and corrected-metrics audit script for ReviewSense 2.0 (C0).

Reads legacy/redmi_note14_reviews.csv without modifying any legacy file,
reproduces the historical notebook figures, identifies defects, and computes
corrected metrics after applying C0 defect fixes.
"""

from __future__ import annotations

import csv
import html
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
LEGACY_CSV = ROOT / "legacy" / "redmi_note14_reviews.csv"
ANON_FIXTURE = ROOT / "backend" / "tests" / "fixtures" / "legacy_redmi_anonymized.csv"

FEATURE_KEYWORDS: dict[str, list[str]] = {
    "camera": ["front camera", "back camera", "camera", "camara", "photo", "picture", "selfie", "image", "dslr"],
    "battery": ["battery life", "battery backup", "battery", "batary", "charge", "charging", "backup", "power"],
    "performance": ["performance", "perfomance", "processor", "speed", "lag", "laging", "lagging", "hanging", "heating", "smooth", "warking"],
    "display": ["display quality", "display", "screen", "120hz", "viewing"],
    "design": ["design", "look", "slim", "premium", "build", "appearance", "color"],
    "value": ["value for money", "value of money", "worth every penny", "worth the money", "worth", "price", "value", "money", "budget", "cost"],
}


def clean_ui_artifacts(text: str) -> str:
    """Decode HTML, normalize Unicode, strip Flipkart UI artifacts like concatenated READ MORE."""
    if not text:
        return ""
    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text)
    # Remove trailing or concatenated READ MORE / Read More artifacts
    text = re.sub(r"(?i)\s*READ\s*MORE\s*$", "", text)
    text = re.sub(r"(?i)READ\s*MORE", " ", text)
    # Insert space at lowercase->uppercase boundary from collapsed DOM text (e.g. "colorAwesome")
    text = re.sub(r"([a-z\.!\?])([A-Z])", r"\1 \2", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def count_feature_mentions_distinct(text: str) -> dict[str, tuple[int, int]]:
    """Return {feature: (review_has_mention_0_or_1, distinct_span_hits)} with boundary-safe longest-first matching."""
    lowered = text.lower()
    out: dict[str, tuple[int, int]] = {}
    for feat, phrases in FEATURE_KEYWORDS.items():
        # Sort longest first and mask matched spans to prevent double-counting overlapping phrases
        masked = lowered
        hits = 0
        for phrase in sorted(phrases, key=len, reverse=True):
            pattern = re.compile(rf"\b{re.escape(phrase)}\b")
            matches = list(pattern.finditer(masked))
            if matches:
                hits += len(matches)
                masked = pattern.sub(" ", masked)
        out[feat] = (1 if hits > 0 else 0, hits)
    return out


def compute_textblob_polarity(text: str) -> float:
    """Compute TextBlob polarity if available, else return 0.0."""
    try:
        from textblob import TextBlob
        return float(TextBlob(text).sentiment.polarity)
    except ImportError:
        return 0.0


def run_audit() -> dict[str, Any]:
    df = pd.read_csv(LEGACY_CSV)
    assert len(df) == 100, f"Expected 100 rows, got {len(df)}"

    # Export anonymized fixture (strip personal names)
    ANON_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    anon_rows = []
    for idx, row in df.iterrows():
        anon_rows.append({
            "row_index": idx,
            "reviewer_alias": f"reviewer_{idx + 1:03d}",
            "title": str(row["title"]),
            "rating": row["rating"],
            "review": str(row["review"]),
        })
    with open(ANON_FIXTURE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["row_index", "reviewer_alias", "title", "rating", "review"])
        writer.writeheader()
        writer.writerows(anon_rows)

    # 1. Historical reproduction (legacy notebook logic on 100 rows)
    legacy_cleaned = df["review"].astype(str).apply(lambda t: re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t)).strip())
    legacy_mean_rating = float(df["rating"].mean())
    legacy_ge4_count = int((df["rating"] >= 4).sum())
    legacy_polarities = legacy_cleaned.apply(compute_textblob_polarity)
    legacy_sent_cats = legacy_polarities.apply(
        lambda s: "Positive" if s > 0.1 else ("Negative" if s < -0.1 else "Neutral")
    )
    legacy_sent_counts = legacy_sent_cats.value_counts().to_dict()

    legacy_kw = {
        "camera": ["camera", "photo", "picture", "selfie", "front camera", "back camera", "image"],
        "battery": ["battery", "charge", "charging", "backup", "power", "battery life"],
        "performance": ["performance", "speed", "fast", "slow", "lag", "smooth", "processor"],
        "display": ["display", "screen", "120hz", "hz", "viewing", "display quality"],
        "design": ["design", "look", "slim", "premium", "build", "appearance"],
        "value": ["price", "value", "money", "budget", "worth", "cost"],
    }
    legacy_feature_mentions = {}
    for feat, kws in legacy_kw.items():
        legacy_feature_mentions[feat] = int(
            legacy_cleaned.apply(lambda t: sum(1 for kw in kws if kw in t.lower())).sum()
        )

    # 2. Corrected analysis
    df["cleaned_text"] = df["review"].astype(str).apply(clean_ui_artifacts)
    df["is_integer_star"] = df["rating"].apply(lambda r: float(r).is_integer() and 1.0 <= float(r) <= 5.0)
    df["exact_dup_key"] = df.apply(lambda r: (str(r["title"]).strip().lower(), str(r["rating"]), str(r["cleaned_text"]).strip().lower()), axis=1)
    df["text_dup_key"] = df["cleaned_text"].str.strip().str.lower()

    quarantined_fractional = df[~df["is_integer_star"]]
    valid_star_df = df[df["is_integer_star"]].copy()

    # Deduplicate on text_dup_key (keeping first occurrence, tracking exact vs text-only duplicates)
    exact_dup_count = int(df.duplicated(subset=["exact_dup_key"]).sum())
    text_dup_total = int(df.duplicated(subset=["text_dup_key"]).sum())

    canonical_df = valid_star_df.drop_duplicates(subset=["text_dup_key"], keep="first").copy()
    valid_text_dups_removed = len(valid_star_df) - len(canonical_df)

    canonical_df["word_count"] = canonical_df["cleaned_text"].apply(lambda t: len(t.split()))
    canonical_df["char_count"] = canonical_df["cleaned_text"].apply(len)
    canonical_df["tb_polarity_clean"] = canonical_df["cleaned_text"].apply(compute_textblob_polarity)
    canonical_df["tb_label"] = canonical_df["tb_polarity_clean"].apply(
        lambda s: "Positive" if s > 0.1 else ("Negative" if s < -0.1 else "Neutral")
    )

    # Feature counts (distinct reviews mentioning vs total hits) on canonical_df
    feat_review_counts: Counter[str] = Counter()
    feat_hit_counts: Counter[str] = Counter()
    for text in canonical_df["cleaned_text"]:
        res = count_feature_mentions_distinct(text)
        for feat, (has_m, hits) in res.items():
            feat_review_counts[feat] += has_m
            feat_hit_counts[feat] += hits

    # Correlations on canonical_df (n = len(canonical_df))
    n_canon = len(canonical_df)
    r_word_p, p_word_p = stats.pearsonr(canonical_df["rating"], canonical_df["word_count"])
    r_word_s, p_word_s = stats.spearmanr(canonical_df["rating"], canonical_df["word_count"])
    r_char_p, p_char_p = stats.pearsonr(canonical_df["rating"], canonical_df["char_count"])
    r_char_s, p_char_s = stats.spearmanr(canonical_df["rating"], canonical_df["char_count"])
    shapiro_w, shapiro_p = stats.shapiro(canonical_df["rating"])

    # Rating vs Sentiment disagreement (excluding quarantined rows)
    disagreements = canonical_df[
        ((canonical_df["rating"] <= 2) & (canonical_df["tb_polarity_clean"] > 0.1))
        | ((canonical_df["rating"] >= 4) & (canonical_df["tb_polarity_clean"] < -0.1))
    ]

    report = {
        "input_rows": len(df),
        "historical_reproduction": {
            "mean_rating": round(legacy_mean_rating, 4),
            "ratings_ge_4_count": legacy_ge4_count,
            "textblob_counts": legacy_sent_counts,
            "feature_keyword_sums": legacy_feature_mentions,
            "read_token_count_raw": int(sum(1 for t in legacy_cleaned if "read" in t.lower().split())),
        },
        "data_quality": {
            "input_rows": len(df),
            "quarantined_fractional_ratings": int(len(quarantined_fractional)),
            "quarantined_row_indices": [int(i) for i in quarantined_fractional.index.tolist()],
            "quarantined_rating_values": sorted({float(x) for x in quarantined_fractional["rating"]}),
            "exact_duplicates_in_raw": exact_dup_count,
            "identical_text_duplicates_in_raw": text_dup_total,
            "duplicates_excluded_after_quarantine": valid_text_dups_removed,
            "analyzed_canonical_population": n_canon,
            "missing_fields_count": int(df.isna().sum().sum()),
        },
        "corrected_metrics": {
            "mean_sample_rating": round(float(canonical_df["rating"].mean()), 4),
            "median_sample_rating": float(canonical_df["rating"].median()),
            "ratings_ge_4_count": int((canonical_df["rating"] >= 4).sum()),
            "ratings_ge_4_pct": round(float((canonical_df["rating"] >= 4).mean() * 100), 2),
            "mean_word_count": round(float(canonical_df["word_count"].mean()), 2),
            "median_word_count": float(canonical_df["word_count"].median()),
            "mean_char_count": round(float(canonical_df["char_count"].mean()), 2),
            "textblob_counts_canonical": canonical_df["tb_label"].value_counts().to_dict(),
            "rating_sentiment_disagreement_count": int(len(disagreements)),
            "feature_reviews_mentioning": dict(feat_review_counts),
            "feature_distinct_hits": dict(feat_hit_counts),
            "correlations": {
                "sample_size": n_canon,
                "rating_normality_shapiro_w": round(float(shapiro_w), 4),
                "rating_normality_shapiro_p": round(float(shapiro_p), 6),
                "rating_vs_word_count_pearson_r": round(float(r_word_p), 4),
                "rating_vs_word_count_pearson_p": round(float(p_word_p), 4),
                "rating_vs_word_count_spearman_r": round(float(r_word_s), 4),
                "rating_vs_word_count_spearman_p": round(float(p_word_s), 4),
                "rating_vs_char_count_pearson_r": round(float(r_char_p), 4),
                "rating_vs_char_count_pearson_p": round(float(p_char_p), 4),
                "rating_vs_char_count_spearman_r": round(float(r_char_s), 4),
                "rating_vs_char_count_spearman_p": round(float(p_char_s), 4),
            },
        },
    }
    return report


if __name__ == "__main__":
    result = run_audit()
    print(json.dumps(result, indent=2))
