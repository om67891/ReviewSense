"""Reproducible T05 NLP & ABSA evaluation on anonymized dev and held-out labeled datasets."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from sklearn.metrics import classification_report, confusion_matrix

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.nlp.pipeline import detect_language, extract_aspect_sentiments, score_sentiment

EVAL_PATH = Path(__file__).resolve().parent.parent / "backend" / "tests" / "fixtures" / "eval_reviews_anonymized.json"
LABELS = ["positive", "negative", "neutral", "mixed"]


def evaluate_split(rows: list[dict]) -> dict:
    y_true = [r["label"] for r in rows]
    preds = {"textblob": [], "vader": [], "calibrated_hybrid": []}

    aspect_pol_total = 0
    aspect_pol_correct = 0
    det_tp = 0
    det_fp = 0
    det_fn = 0

    for row in rows:
        lang = detect_language(row["text"])
        aspects = extract_aspect_sentiments(row["text"], language=lang)
        sent = score_sentiment(row["text"], language=lang, aspects=aspects)
        preds["textblob"].append(sent.textblob_label)
        preds["vader"].append(sent.vader_label)
        preds["calibrated_hybrid"].append(sent.final_label)

        got_asps = {a.aspect: a.polarity for a in aspects}
        exp_asps = row.get("expected_aspects", {})

        for exp_a, exp_p in exp_asps.items():
            aspect_pol_total += 1
            if exp_a in got_asps:
                det_tp += 1
                if got_asps[exp_a] == exp_p:
                    aspect_pol_correct += 1
            else:
                det_fn += 1

        # Count extra false-positive aspects only when annotations were provided
        if exp_asps:
            for got_a in got_asps:
                if got_a not in exp_asps:
                    det_fp += 1

    det_prec = round(det_tp / max(det_tp + det_fp, 1), 4)
    det_rec = round(det_tp / max(det_tp + det_fn, 1), 4)
    det_f1 = round((2 * det_prec * det_rec) / max(det_prec + det_rec, 1e-9), 4)

    out = {
        "sample_size": len(rows),
        "aspect_metrics": {
            "annotations_total": aspect_pol_total,
            "detection_tp": det_tp,
            "detection_fp": det_fp,
            "detection_fn": det_fn,
            "detection_precision": det_prec,
            "detection_recall": det_rec,
            "detection_f1": det_f1,
            "polarity_correct": aspect_pol_correct,
            "polarity_accuracy": round(aspect_pol_correct / max(aspect_pol_total, 1), 4),
        },
        "models": {},
    }
    for name, y_pred in preds.items():
        rep = classification_report(y_true, y_pred, labels=LABELS, output_dict=True, zero_division=0)
        cm = confusion_matrix(y_true, y_pred, labels=LABELS).tolist()
        out["models"][name] = {
            "macro_f1": round(rep["macro avg"]["f1-score"], 4),
            "weighted_f1": round(rep["weighted avg"]["f1-score"], 4),
            "accuracy": round(rep["accuracy"], 4),
            "per_class": {
                lbl: {
                    "precision": round(rep[lbl]["precision"], 4),
                    "recall": round(rep[lbl]["recall"], 4),
                    "f1": round(rep[lbl]["f1-score"], 4),
                    "support": int(rep[lbl]["support"]),
                }
                for lbl in LABELS
            },
            "confusion_matrix_labels": LABELS,
            "confusion_matrix": cm,
        }
    return out


if __name__ == "__main__":
    data = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
    report = {
        "label_policy": data["label_policy"],
        "dev": evaluate_split(data["dev"]),
        "held_out": evaluate_split(data["held_out"]),
    }
    print(json.dumps(report, indent=2))
