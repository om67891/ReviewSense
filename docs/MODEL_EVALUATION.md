# ReviewSense 2.0 — NLP & Aspect Sentiment Evaluation (T05)

**Evaluation Script:** [scripts/evaluate_nlp_models.py](file:///c:/Users/spyte/Desktop/ReviewSense/scripts/evaluate_nlp_models.py)  
**Dataset:** [backend/tests/fixtures/eval_reviews_anonymized.json](file:///c:/Users/spyte/Desktop/ReviewSense/backend/tests/fixtures/eval_reviews_anonymized.json)  
**Label Policy:** 4 classes (`positive`, `negative`, `neutral`, `mixed`) annotated independently of star ratings. Mixed applies when a review expresses clear opposing sentiment across aspects.

## 1. Held-Out Split Results (`n = 12` stratified: positive, negative, neutral, mixed, short, negation, sarcasm, Hindi, Hinglish)

| Model | Macro-F1 | Weighted-F1 | Aspect Polarity Accuracy |
|---|---:|---:|---:|
| **TextBlob (Classical Baseline)** | 0.4030 | 0.4707 | N/A |
| **VADER (Classical Baseline)** | 0.4732 | 0.5833 | N/A |
| **Calibrated Hybrid + Clause ABSA** | **0.8115** | **0.8320** | **17 / 19 (89.47%)** |

### Per-Class Metrics on Held-Out Split (Calibrated Hybrid)
| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| `positive` | 1.0000 | 0.7500 | 0.8571 | 4 |
| `negative` | 0.8000 | 1.0000 | 0.8889 | 4 |
| `neutral` | 0.5000 | 0.5000 | 0.5000 | 2 |
| `mixed` | 1.0000 | 1.0000 | 1.0000 | 2 |

### Confusion Matrix (Held-Out `n=12`, rows=true, cols=`[positive, negative, neutral, mixed]`)
```text
[[3, 0, 1, 0],
 [0, 4, 0, 0],
 [0, 1, 1, 0],
 [0, 0, 0, 2]]
```

## 2. Observed Limitations & Failure Analysis
1. **Devanagari Hindi (`ho-08`):** The offline lexicon covers Romanized Hinglish (`accha`, `bekar`, `kharab`, `nahi`) and English, while Devanagari Hindi is explicitly detected (`hi`) and falls back to neutral unless an external multilingual transformer/LLM is enabled.
2. **Subtle Sarcasm / "Average" Edge Cases (`ho-11`):** `"Average phone, nothing special about design or speed."` was predicted `negative` instead of `neutral` because `average` is in `DOMAIN_NEGATIVE_CUES`.
3. **Small Evaluation Sample (`n=10` dev, `n=12` held-out):** Metrics establish baseline regression behavior rather than population generalization.
