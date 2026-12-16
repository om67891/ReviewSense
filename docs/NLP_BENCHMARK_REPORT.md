# NLP & Aspect-Based Sentiment (ABSA) Benchmark Report

Benchmark script: [`scripts/evaluate_nlp_models.py`](file:///c:/Users/spyte/Desktop/ReviewSense/scripts/evaluate_nlp_models.py)
Dataset fixture: [`backend/tests/fixtures/eval_reviews_anonymized.json`](file:///c:/Users/spyte/Desktop/ReviewSense/backend/tests/fixtures/eval_reviews_anonymized.json)

## Dataset Scope & Label Policy
- **Total Annotated Reviews:** **220** (`60` development examples, `160` unseen held-out examples).
- **Total Aspect Polarity Annotations:** **271** (`73` dev, `198` held-out).
- **Domains Covered:** Electronics (smartphones, earbuds, laptops), Fashion & Apparel (`fit_size`, `material_fabric`), Beauty (`shade_finish`), Kitchen & Home (`build_quality`), Logistics (`delivery`, `packaging`).
- **Hard Slices:** Negation (`"no heating"`, `"not bad"`), Sarcasm (`"Oh great, another broken lid"`), Idiomatic criticism (`"Could be way better"`), Hindi (Devanagari), Hinglish, Short 1-word reviews, Mixed multi-clause reviews.

---

## Held-Out Split Results (N = 160 Reviews, 198 Aspect Annotations)

| Model | Accuracy | Macro-F1 | Weighted-F1 | Positive F1 | Negative F1 | Neutral F1 | Mixed F1 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **TextBlob Baseline** | 0.5125 | 0.4316 | 0.4524 | 0.6087 | 0.5882 | 0.5294 | 0.0000 |
| **VADER Baseline** | 0.5750 | 0.4858 | 0.5095 | 0.6226 | 0.7273 | 0.5934 | 0.0000 |
| **ReviewSense Calibrated Hybrid** | **0.7625** | **0.7525** | **0.7581** | **0.7525** | **0.8421** | **0.7246** | **0.6909** |

### Calibrated Hybrid Held-Out Confusion Matrix (`positive`, `negative`, `neutral`, `mixed`)
| True \ Pred | Positive | Negative | Neutral | Mixed | Support |
| --- | :---: | :---: | :---: | :---: | :---: |
| **Positive** | 38 | 3 | 4 | 0 | 45 |
| **Negative** | 1 | 40 | 3 | 1 | 45 |
| **Neutral** | 6 | 4 | 25 | 0 | 35 |
| **Mixed** | 11 | 3 | 2 | 19 | 35 |

### Held-Out Aspect Extraction & Polarity (ABSA)
- **Aspect Annotations Total:** `198` (`TP = 189`, `FP = 32`, `FN = 9`)
- **Aspect Detection Precision / Recall / F1:** `0.8552` / `0.9545` / **`0.9021`**
- **Aspect Polarity Accuracy:** **`0.7929`** (`157 / 198`)

## Dev Split Summary (N = 60 Reviews, 73 Aspect Annotations)
- **Calibrated Hybrid:** Macro-F1 **`0.8079`**, Weighted-F1 **`0.8335`**, Accuracy **`0.8333`** (`positive` 0.9048, `negative` 0.8649, `neutral` 0.7000, `mixed` 0.7619).
- **Dev ABSA:** Detection F1 **`0.9412`**, Polarity Accuracy **`0.9041`** (`66 / 73`).

## Regression Fixes Verified
1. Bare `"5g"` removed from `connectivity` so `"vivo T4 Lite 5G hang problem"` classifies cleanly under `performance` instead of `connectivity`.
2. Bare `"quality"` removed from `build_quality` so `"camera quality"` classifies strictly under `camera`.
3. Added `NEGATIVE_IDIOM_RE` (`"could be way better"`) + expanded cues (`blurry`, `drains`) while keeping star ratings strictly immutable (`rating_disagreement=True` flagged when 4–5★ text is strongly negative).
