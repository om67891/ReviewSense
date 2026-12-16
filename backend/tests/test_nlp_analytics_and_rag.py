"""T02 numerical correctness & T05 NLP / ABSA / evaluation tests."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sklearn.metrics import classification_report, confusion_matrix

from app.analytics.metrics import compare_run_metrics, compute_snapshot_metrics
from app.nlp.pipeline import (
    compute_deterministic_embedding,
    detect_language,
    extract_aspect_sentiments,
    score_sentiment,
)

EVAL_PATH = Path(__file__).parent / "fixtures" / "eval_reviews_anonymized.json"


@dataclass
class _MockSnap:
    input_count: int = 0
    valid_count: int = 0
    quarantined_count: int = 0
    duplicate_count: int = 0
    missing_fields_count: int = 0
    analyzed_count: int = 0


@dataclass
class _MockProd:
    aggregate_rating: float | None = 4.2
    aggregate_rating_count: int | None = 500


@dataclass
class _MockSent:
    textblob_polarity: float
    textblob_label: str
    vader_compound: float
    vader_label: str
    calibrated_label: str
    calibrated_score: float
    final_label: str
    rating_disagreement: bool


@dataclass
class _MockAsp:
    aspect: str
    polarity: str
    confidence: float
    hit_count: int
    evidence_span: str


@dataclass
class _MockReview:
    id: str
    rating: int | None
    cleaned_text: str
    title: str = ""
    language: str = "en"
    review_date: str | None = None
    verified_purchase: str = "true"
    word_count: int = 0
    char_count: int = 0
    sentiment_result: Any = None
    aspect_results: list[Any] = field(default_factory=list)


class TestLanguageAndABSA:
    def test_language_detection_en_hi_hinglish_unsupported(self) -> None:
        assert detect_language("Great camera and battery backup 👍") == "en"
        assert detect_language("कैमरा बहुत अच्छा है") == "hi"
        assert detect_language("bahut achcha product hai lekin battery thoda kam hai") == "hi-en"
        assert detect_language("Отличный телефон, хорошая камера") == "unsupported"

    def test_mixed_clause_aspect_sentiment_and_no_overlap(self) -> None:
        text = "Excellent front camera but poor battery life"
        aspects = extract_aspect_sentiments(text)
        by_name = {a.aspect: a for a in aspects}
        assert "camera" in by_name
        assert "battery" in by_name
        # Ensure "front camera" + "camera" did NOT double count as 2 hits
        assert by_name["camera"].hit_count == 1
        assert by_name["camera"].polarity == "positive"
        assert "camera" in by_name["camera"].evidence_span.lower()

        assert by_name["battery"].hit_count == 1
        assert by_name["battery"].polarity == "negative"

        sent = score_sentiment(text, rating=3, aspects=aspects)
        assert sent.final_label == "mixed"

    def test_negation_preserved(self) -> None:
        sent = score_sentiment("Battery is not good and camera is not sharp", rating=1)
        assert sent.calibrated_label == "negative"
        assert sent.final_label == "negative"

    def test_5g_model_name_and_hang_classify_performance_not_connectivity(self) -> None:
        text = "Vivo t4 lite 5G hang problem during scrolling"
        aspects = extract_aspect_sentiments(text)
        by_name = {a.aspect: a for a in aspects}
        assert "performance" in by_name
        assert by_name["performance"].polarity == "negative"
        assert "connectivity" not in by_name

    def test_camera_quality_and_rating_mismatch_preserved(self) -> None:
        text = "Camera quality is blurry and battery drains fast"
        aspects = extract_aspect_sentiments(text)
        by_name = {a.aspect: a for a in aspects}
        assert "camera" in by_name
        assert "build_quality" not in by_name
        sent = score_sentiment(text, title="Could be way better", rating=5, aspects=aspects)
        assert sent.final_label == "negative"
        assert sent.rating_disagreement is True

    def test_deterministic_embedding_unit_norm(self) -> None:
        v1 = compute_deterministic_embedding("Good battery life and sharp camera")
        v2 = compute_deterministic_embedding("Good battery life and sharp camera")
        assert len(v1) == 128
        assert v1 == v2
        norm_sq = sum(x * x for x in v1)
        assert abs(norm_sq - 1.0) < 1e-4


class TestHandCalculatedMetricsAndEdgeCases:
    def test_empty_dataset_returns_nulls_not_zeros(self) -> None:
        snap = _MockSnap()
        res = compute_snapshot_metrics([], snap, _MockProd())
        assert res["kpis"]["analyzed_reviews"] == 0
        assert res["kpis"]["mean_sample_rating"] is None
        assert res["kpis"]["median_sample_rating"] is None
        assert res["kpis"]["most_discussed_aspect"] is None
        assert res["correlations"] == []

    def test_hand_calculated_fixture_metrics_exact(self) -> None:
        # 4 hand-calculated reviews: ratings [5, 4, 2, 1] -> mean=3.0, median=3.0, >=4 pct = 50.0%
        texts = [
            ("r1", 5, "Awesome camera and great display"),
            ("r2", 4, "Good battery backup"),
            ("r3", 2, "Slow performance and bad heating"),
            ("r4", 1, "Worst battery"),
        ]
        revs = []
        for rid, rating, txt in texts:
            asps = extract_aspect_sentiments(txt)
            sent = score_sentiment(txt, rating=rating, aspects=asps)
            revs.append(
                _MockReview(
                    id=rid,
                    rating=rating,
                    cleaned_text=txt,
                    word_count=len(txt.split()),
                    char_count=len(txt),
                    sentiment_result=_MockSent(**sent.__dict__),
                    aspect_results=[_MockAsp(**a.__dict__) for a in asps],
                )
            )
        snap = _MockSnap(input_count=6, valid_count=4, quarantined_count=1, duplicate_count=1, analyzed_count=4)
        m = compute_snapshot_metrics(revs, snap, _MockProd())

        assert m["quality"]["input_rows"] == 6
        assert m["quality"]["quarantined_rows"] == 1
        assert m["quality"]["duplicate_rows_excluded"] == 1
        assert m["kpis"]["analyzed_reviews"] == 4
        assert m["kpis"]["mean_sample_rating"] == 3.0
        assert m["kpis"]["median_sample_rating"] == 3.0
        assert m["kpis"]["ratings_ge_4_pct"] == 50.0
        assert m["kpis"]["mean_word_count"] == 3.75  # (5 + 3 + 5 + 2) / 4 = 15/4 = 3.75
        # Verify exact arithmetic: 5, 3, 5, 2 -> 15/4 = 3.75

    def test_hand_calculated_word_count_exact_value(self) -> None:
        texts = [
            ("r1", 5, "Awesome camera and great display"),  # 5 words
            ("r2", 4, "Good battery backup"),               # 3 words
            ("r3", 2, "Slow performance and bad heating"),  # 5 words
            ("r4", 1, "Worst battery"),                     # 2 words
        ]
        revs = []
        for rid, rating, txt in texts:
            asps = extract_aspect_sentiments(txt)
            sent = score_sentiment(txt, rating=rating, aspects=asps)
            revs.append(
                _MockReview(
                    id=rid,
                    rating=rating,
                    cleaned_text=txt,
                    word_count=len(txt.split()),
                    char_count=len(txt),
                    sentiment_result=_MockSent(**sent.__dict__),
                    aspect_results=[_MockAsp(**a.__dict__) for a in asps],
                )
            )
        snap = _MockSnap(input_count=4, valid_count=4, analyzed_count=4)
        m = compute_snapshot_metrics(revs, snap, _MockProd())
        assert m["kpis"]["mean_word_count"] == 3.75
        assert m["kpis"]["median_word_count"] == 4.0
        by_asp = {a["aspect"]: a for a in m["aspects"]}
        assert by_asp["battery"]["reviews_mentioning"] == 2
        assert by_asp["battery"]["positive"] == 1
        assert by_asp["battery"]["negative"] == 1
        # Correlation has sample_size=4 and p-values
        corr = {c["metric"]: c for c in m["correlations"]}
        assert corr["rating_vs_word_count"]["sample_size"] == 4
        assert corr["rating_vs_word_count"]["pearson_p"] is not None

    def test_comparison_discloses_imbalance_and_cross_marketplace(self) -> None:
        snap1 = _MockSnap(input_count=30, valid_count=30, analyzed_count=30)
        snap2 = _MockSnap(input_count=8, valid_count=8, analyzed_count=8)
        m1 = compute_snapshot_metrics([_MockReview(id=f"a{i}", rating=5, cleaned_text="Great camera", word_count=2, char_count=12, sentiment_result=_MockSent(0.8, "positive", 0.6, "positive", "positive", 0.7, "positive", False), aspect_results=[_MockAsp("camera", "positive", 0.8, 1, "Great camera")]) for i in range(30)], snap1, _MockProd())
        m2 = compute_snapshot_metrics([_MockReview(id=f"b{i}", rating=4, cleaned_text="Good battery", word_count=2, char_count=12, sentiment_result=_MockSent(0.7, "positive", 0.4, "positive", "positive", 0.5, "positive", False), aspect_results=[_MockAsp("battery", "positive", 0.7, 1, "Good battery")]) for i in range(8)], snap2, _MockProd())

        comp = compare_run_metrics([
            {"run_id": "run-fk", "product_title": "Phone A", "marketplace": "flipkart", "source_mode": "live", "metrics": m1},
            {"run_id": "run-amz", "product_title": "Phone B", "marketplace": "amazon_in", "source_mode": "live", "metrics": m2},
        ])
        joined = " ".join(comp["disclosures"])
        assert "Cross-marketplace" in joined
        assert "Sample size imbalance" in joined


class TestModelEvaluationHeldOut:
    def test_held_out_evaluation_reports_per_class_and_macro_f1(self) -> None:
        data = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
        held_out = data["held_out"]
        y_true = [row["label"] for row in held_out]

        tb_preds, vader_preds, cal_preds = [], [], []
        for row in held_out:
            lang = detect_language(row["text"])
            asps = extract_aspect_sentiments(row["text"], language=lang)
            res = score_sentiment(row["text"], language=lang, aspects=asps)
            tb_preds.append(res.textblob_label)
            vader_preds.append(res.vader_label)
            cal_preds.append(res.final_label)

        labels = ["positive", "negative", "neutral", "mixed"]
        tb_rep = classification_report(y_true, tb_preds, labels=labels, output_dict=True, zero_division=0)
        vd_rep = classification_report(y_true, vader_preds, labels=labels, output_dict=True, zero_division=0)
        cal_rep = classification_report(y_true, cal_preds, labels=labels, output_dict=True, zero_division=0)
        cm = confusion_matrix(y_true, cal_preds, labels=labels)

        assert cm.shape == (4, 4)
        # Calibrated hybrid model (handling Hinglish, negation, mixed clauses) should beat classical TextBlob baseline on macro-F1
        assert cal_rep["macro avg"]["f1-score"] >= tb_rep["macro avg"]["f1-score"]
        assert cal_rep["macro avg"]["f1-score"] >= 0.4
        assert "positive" in vd_rep
