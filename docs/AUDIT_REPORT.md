# ReviewSense 2.0 — Legacy Project Audit Report (Checkpoint C0)

## 1. Preserved Legacy Assets & SHA-256 Checksums
All original assets were preserved untouched in the workspace root and copied into `legacy/` with verified SHA-256 checksums recorded in [CHECKSUMS.json](file:///c:/Users/spyte/Desktop/ReviewSense/legacy/CHECKSUMS.json):
- [Quantiphi_NLP_Pipeline (1).ipynb](file:///c:/Users/spyte/Desktop/ReviewSense/legacy/Quantiphi_NLP_Pipeline%20(1).ipynb) (`1,354,344` bytes, SHA-256 `a2287b1657144b87...`)
- [redmi_note14_reviews.csv](file:///c:/Users/spyte/Desktop/ReviewSense/legacy/redmi_note14_reviews.csv) (`9,686` bytes, SHA-256 `679f5c86cbc86d86...`)
- [Quantiphi_Report.pdf](file:///c:/Users/spyte/Desktop/ReviewSense/legacy/Quantiphi_Report.pdf) (`1,142,019` bytes, SHA-256 `fdf232d7116e1ddb...`)
- [README.md](file:///c:/Users/spyte/Desktop/ReviewSense/legacy/README.md) (`2,266` bytes, SHA-256 `3bbdee7bf3d92651...`)
- `images/Image1.png` through `images/Image10.png` (10 static charts)

Anonymized regression fixture created at [legacy_redmi_anonymized.csv](file:///c:/Users/spyte/Desktop/ReviewSense/backend/tests/fixtures/legacy_redmi_anonymized.csv) with personal reviewer names replaced by `reviewer_001`..`reviewer_100`.

## 2. Historical Baseline vs. Corrected Metrics
Reproduced via `backend\.venv\Scripts\python.exe scripts\audit_legacy_baseline.py`:

| Metric | Historical Report / Notebook | Corrected Canonical Pipeline | Explanation of Difference |
|---|---:|---:|---|
| Input CSV Rows | 100 | 100 | Same raw source file |
| Quarantined Fractional Ratings (`4.3`) | 0 (included as `4.3`) | **10** (indices `0, 10, ..., 90`) | Product aggregate `4.3` leaked into 1st rating slot of each 10-review page |
| Identical-Text Duplicates Excluded | ~7 (`df` = 93) or 0 (`df_clean` = 100) | **4** (after quarantine; 7 in raw) | One canonical snapshot per run (`100 - 10 quarantined - 4 duplicates = 86`) |
| Analyzed Canonical Population | 100 (Cells 17–29) / 93 (Cell 31) | **86** | Consistent population across every KPI, chart, test, and export |
| Mean Sample Rating | 4.39 / 5 (or 4.36 on 93) | **4.3721 / 5** (median `5.0`) | Computed strictly over valid integer stars (`1..5`) |
| Ratings >= 4 Stars | 87% (`87/100`) / 86% (`93`) | **84.88%** (`73/86`) | Consistent canonical denominator |
| TextBlob Sentiment (Pos / Neu / Neg) | 95 / 4 / 1 (on raw-cleaned 100) | **73 / 6 / 7** (on cleaned 86) | Cleaning UI tokens (`READ MORE`) + splitting joined words (`colorAwesome`) changes lexicon scoring |
| Rating vs TextBlob Disagreements | Uninvestigated | **10** rows | Due to shifted ratings in original CSV (`Azra Tabassum` negative text paired with `5.0`, `Simon Rai` positive text paired with `1.0`) |
| `READ` Artifact Tokens | `read: 31`, `phoneread: 8`, `goodread: 6` | **0** | UI `READ MORE` fragment stripped cleanly |
| Mean Word Count / Char Count | `10.8 words` (overwrote `review_length` chars `67`) | **9.79 words** (median `6.0`), **55.73 chars** | Explicit separate `word_count` and `char_count` units |
| Feature Mentions (Camera / Battery / Value) | `33 / 28 / 22` (overlapping keyword sums) | **Reviews mentioning:** `27 / 16 / 11`; **Hits:** `32 / 20 / 14` | Distinct review count separated from longest-first boundary-safe hit count |
| Rating vs Length Correlation | Pearson `r=0.042, p=0.6887`; Spearman `r=0.069, p=0.5097` (on 93 chars) | Word count Pearson `r=0.0417, p=0.7031` (`n=86`); Spearman `r=0.0583, p=0.5939` | Shapiro-Wilk `W=0.6279, p<0.0001` (non-normal ratings); non-significance does not prove zero relationship |

## 3. Audit Defect Table

| ID | Issue | Evidence in Legacy Notebook / CSV | Severity | Proposed Correction | Regression Test |
|---|---|---|---|---|---|
| **AUD-01** | Separate DOM list scraping misaligned ratings and leaked aggregate `4.3` | Cell 5 builds independent `reviews`, `ratings`, `titles`, `names` lists; CSV rows `0,10,...,90` have `4.3` and row `100` (`Azra Tabassum`) has negative text + rating `5` | **Critical** | Parse all fields strictly from the SAME review card container or SSR JSON object; quarantine fractional individual ratings (`!val.is_integer()`) | `test_flipkart_container_parser_does_not_leak_aggregate_rating`, `test_fractional_rating_quarantined` |
| **AUD-02** | Inconsistent analysis populations (`df` 93 vs `df_clean` 100) and out-of-order state | Cell 10 deduplicates `df` (`93`), Cell 14 reloads `df` (`100`), Cells 17–29 use `df_clean` (`100`), Cell 31 reverts to `df` (`93`) | **High** | Enforce one immutable `AnalysisSnapshot` per run; surface explicit Quality Panel (`input`, `quarantined`, `duplicates`, `analyzed`) | Snapshot consistency test in T02 |
| **AUD-03** | UI collapse text `READ MORE` and concatenated DOM words leaked into corpus | Cell 12 top words: `read: 31`, `phoneread: 8`, `goodread: 6`; Image4/Image5 dominated by `READ` | **High** | Strip `READ MORE` (including concatenated suffixes) and split `lowerUpper` DOM joins while preserving negation, punctuation, and emojis | `test_ui_artifact_removal_preserves_negation_and_emoji`, `test_concatenated_dom_boundary_split` |
| **AUD-04** | `review_length` overloaded between character count and word count | Cell 10/13 uses `len(str(x))` (`67` chars); Cell 21 overwrites `review_length` with `len(str(x).split())` (`10.8` words) | **Medium** | Store `word_count` (words) and `char_count` (characters) as distinct fields with explicit units | `test_word_and_char_counts_explicit` |
| **AUD-05** | Overlapping substring feature counts conflate hits with review share & ignore aspect polarity | Cell 25 matches `'camera'` + `'front camera'`, `'120hz'` + `'hz'`; Cell 27 assumes all 5-star mentions are positive | **High** | Word-boundary longest-first matching with span masking; report both `reviews_mentioning` and `mention_hits`; compute phrase-level aspect sentiment | `test_aspect_matching_non_overlapping_and_polarity` |
| **AUD-06** | TextBlob bias & negation loss in frequency pipeline | Cell 12 removes NLTK stopwords (`not`, `no`, `don't`); Cell 15 strips punctuation/emojis; Cell 19 yields 95/4/1 | **Medium** | Keep TextBlob as classical baseline on minimally cleaned text; compare alongside VADER and pretrained model on labeled eval set; report rating-sentiment disagreements | T05 labeled eval benchmark |
| **AUD-07** | Personal reviewer names exposed in public CSV/UI outputs | CSV `name` column contains full customer names (`Rudrajit Dey`, etc.) | **Medium** | Redact/omit personal reviewer names from UI, public demo fixtures, exports, and LLM prompts | `test_no_pii_in_demo_and_exports` |
