"""Product-independent NLP pipeline: language detection, TextBlob/VADER/calibrated sentiment, ABSA, and embeddings."""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from dataclasses import dataclass

from textblob import TextBlob
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_VADER = SentimentIntensityAnalyzer()

HINGLISH_MARKERS = frozenset({
    "hai", "nahi", "nhi", "bahut", "bht", "accha", "achcha", "achha",
    "kharab", "bekar", "bekaar", "badhiya", "badiya", "paisa", "wasool",
    "lekin", "thoda", "dhyan", "kaam", "karna", "chalta", "mast",
    "bakwas", "sahi", "bhai", "yaar", "samay", "karte", "aana", "chahiye",
    "tum", "sirf", "dena", "me", "bhi", "mat", "lena", "diya",
})

HINGLISH_POSITIVE = frozenset({
    "accha", "achcha", "achha", "badhiya", "badiya", "mast", "sahi", "wasool", "zabardast", "shandar",
})
HINGLISH_NEGATIVE = frozenset({
    "kharab", "bekar", "bekaar", "bakwas", "faltu", "ganda", "ghatiya", "beech", "dhokha",
})
HINDI_POSITIVE = frozenset({
    "अच्छा", "अच्छी", "बढ़िया", "बेहतरीन", "मस्त", "शानदार", "सही", "खूबसूरत", "लाजवाब", "पसंद",
})
HINDI_NEGATIVE = frozenset({
    "खराब", "बेकार", "घटिया", "बकवास", "गंदा", "गंदी", "टूटा", "टूटी", "महंगा", "कमजोर",
})
HINDI_NEGATION = frozenset({"नहीं", "मत", "ना"})

DOMAIN_POSITIVE_CUES = frozenset({
    "good", "great", "excellent", "awesome", "super", "superb", "best", "nice", "love",
    "loved", "amazing", "fantastic", "worth", "value", "smooth", "fast", "clear", "sharp",
    "comfortable", "comfy", "reliable", "solid", "impressive", "helpful", "brilliant", "outstanding",
    "satisfied", "happy", "recommended", "sleek", "premium", "crispy", "loud", "soft", "breathable",
    "durable", "sturdy", "perfect", "vibrant", "longlasting", "pigmented", "authentic",
})
DOMAIN_NEGATIVE_CUES = frozenset({
    "bad", "poor", "worst", "waste", "wastage", "slow", "slows", "sluggish", "lag", "laging", "lagging", "lags",
    "hang", "hanging", "hangs", "heat", "heating", "heats", "overheats", "hot", "issue", "issues", "problem", "problems",
    "defect", "defective", "broken", "damaged", "late", "delay", "delayed", "pathetic", "horrible",
    "terrible", "disappointed", "disappointing", "disgusting", "noisy", "bloatware", "blurry",
    "improper", "drain", "draining", "drains", "drained", "unresponsive", "refund", "return", "average", "overpriced",
    "tight", "loose", "shrink", "faded", "rough", "itchy", "smudges", "useless", "flimsy", "crushed", "weak",
    "thin", "stiff", "lacks", "cheap", "mediocre", "missing",
})
NEGATIVE_IDIOM_RE = re.compile(
    r"\b(?:could\s+(?:have\s+been|be)\s+(?:way\s+|much\s+|far\s+)?better|expected\s+better|far\s+from\s+(?:good|great)|not\s+up\s+to\s+(?:the\s+)?mark|below\s+average)\b",
    re.IGNORECASE,
)
INTENSIFIER_WORDS = frozenset({"very", "extremely", "super", "really", "too", "so", "highly", "genuinely", "quite", "bahut", "bilkul"})
NEGATION_WORDS = frozenset({"not", "no", "never", "dont", "don't", "didnt", "didn't", "isnt", "isn't", "wont", "won't", "cant", "can't", "cannot", "neither", "nahi", "nhi", "mat"})

ASPECT_SYNONYMS: dict[str, list[str]] = {
    "camera": ["front camera", "back camera", "selfie camera", "camera quality", "night photo", "camera", "camara", "photo", "photos", "picture", "selfie", "image", "dslr", "videography"],
    "battery": ["battery backup", "battery life", "battery health", "fast charging", "charging speed", "battery", "batary", "charge", "charging", "backup", "mah", "charger"],
    "performance": ["performance", "perfomance", "processor", "snapdragon", "exynos", "dimensity", "speed", "smooth", "lag", "laging", "lagging", "hang", "hanging", "hang problem", "gaming", "multitasking", "warking"],
    "display": ["display quality", "super amoled", "refresh rate", "120hz", "display", "screen", "amoled", "viewing", "brightness", "touch"],
    "design": ["in-hand feel", "design", "look", "looks", "looking", "slim", "sleek", "appearance", "finish", "style", "stylish"],
    "value": ["value for money", "value of money", "worth every penny", "worth the money", "pocket friendly", "price", "value", "money", "budget", "worth", "cost", "affordable", "overpriced"],
    "audio": ["sound quality", "call quality", "noise cancellation", "dolby atmos", "speaker", "audio", "sound", "bass", "mic", "microphone", "voice", "calling", "anc", "earbuds"],
    "connectivity": ["bluetooth", "pairing", "5g network", "5g signal", "5g speed", "5g connectivity", "5g issue", "5g drop", "no 5g", "wifi", "wi-fi", "network", "signal", "connectivity", "range", "latency"],
    "heating": ["heating problem", "heating issue", "heats up", "overheating", "heating", "heat", "warm"],
    "build_quality": ["build quality", "glass lid", "stainless steel", "plastic body", "build", "durable", "durability", "sturdy", "handle", "lid", "zipper", "sole", "stitching"],
    "fit_size": ["true to size", "size chart", "fit", "fitting", "size", "sizing", "tight", "loose", "sleeves", "collar", "shrink", "shrinkage", "length"],
    "material_fabric": ["pure cotton", "cotton fabric", "fabric quality", "fabric", "cloth", "cotton", "material", "breathable", "soft", "stitch", "texture", "polyester", "synthetic"],
    "shade_finish": ["shade", "tint", "pigment", "pigmented", "matte", "glossy", "smudge", "fragrance", "scent", "moisturizing", "dryness", "color", "colour"],
    "packaging": ["packaging", "package", "box", "seal", "sealed", "packing"],
    "delivery": ["delivery", "delivered", "shipping", "dispatch", "courier"],
}

CLAUSE_SPLIT_RE = re.compile(r"(?:[.;!?]+|\s*,\s*|\b(?:but|however|except|although|though|yet|lekin|par)\b)", re.IGNORECASE)


@dataclass(frozen=True)
class SentimentOutput:
    textblob_polarity: float
    textblob_label: str
    vader_compound: float
    vader_label: str
    calibrated_score: float
    calibrated_label: str
    final_label: str
    rating_disagreement: bool


@dataclass(frozen=True)
class AspectOutput:
    aspect: str
    polarity: str  # positive | negative | neutral | mixed
    confidence: float
    hit_count: int
    evidence_span: str


def detect_language(text: str) -> str:
    """Explicitly detect English ('en'), Hindi ('hi'), Hinglish ('hi-en'), or 'unsupported'."""
    if not text or not text.strip():
        return "en"
    devanagari_chars = sum(1 for ch in text if "\u0900" <= ch <= "\u097f")
    alpha_chars = [ch for ch in text if ch.isalpha()]
    if not alpha_chars:
        return "en"
    if devanagari_chars / max(len(alpha_chars), 1) >= 0.2:
        return "hi"

    latin_chars = sum(1 for ch in alpha_chars if "A" <= ch.upper() <= "Z")
    if latin_chars / max(len(alpha_chars), 1) < 0.5:
        return "unsupported"

    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    hinglish_hits = sum(1 for t in tokens if t in HINGLISH_MARKERS)
    if hinglish_hits >= 2 or (len(tokens) <= 6 and hinglish_hits >= 1 and any(t in HINGLISH_POSITIVE | HINGLISH_NEGATIVE for t in tokens)):
        return "hi-en"
    return "en"


def _label_from_score(score: float, pos_thresh: float = 0.05, neg_thresh: float = -0.05) -> str:
    if score > pos_thresh:
        return "positive"
    if score < neg_thresh:
        return "negative"
    return "neutral"


def _score_clause_calibrated(clause: str, language: str) -> float:
    """Compute calibrated sentiment in [-1, 1] combining VADER, domain cues, negation, and Hinglish."""
    if language == "unsupported":
        return 0.0
    if NEGATIVE_IDIOM_RE.search(clause):
        return -0.55
    vader = float(_VADER.polarity_scores(clause)["compound"])
    tokens = re.findall(r"[a-zA-Z']+", clause.lower())
    hindi_words = re.findall(r"[\u0900-\u097f]+", clause)

    cue_sum = 0.0
    for i, tok in enumerate(tokens):
        negated = any(tokens[j] in NEGATION_WORDS for j in range(max(0, i - 3), i))
        intensified = any(tokens[j] in INTENSIFIER_WORDS for j in range(max(0, i - 2), i))
        boost = 1.25 if intensified else 1.0
        val = 0.0
        if tok in DOMAIN_POSITIVE_CUES or tok in HINGLISH_POSITIVE:
            val = 0.55 * boost
        elif tok in DOMAIN_NEGATIVE_CUES or tok in HINGLISH_NEGATIVE:
            val = -0.65 * boost
        if val != 0.0:
            if negated:
                val = -val * 0.85
            cue_sum += val

    for i, hw in enumerate(hindi_words):
        trailing_neg = (i + 1 < len(hindi_words) and hindi_words[i + 1] in HINDI_NEGATION)
        leading_neg = (i > 0 and hindi_words[i - 1] in HINDI_NEGATION)
        if hw in HINDI_POSITIVE:
            cue_sum += -0.55 if (trailing_neg or leading_neg) else 0.65
        elif hw in HINDI_NEGATIVE:
            cue_sum += 0.45 if (trailing_neg or leading_neg) else -0.70

    # Handle Hinglish "nahi" trailing negation (e.g. "accha nahi hai")
    if "nahi" in tokens or "nhi" in tokens:
        for i, tok in enumerate(tokens):
            if tok in ("nahi", "nhi") and i > 0 and tokens[i - 1] in (HINGLISH_POSITIVE | DOMAIN_POSITIVE_CUES):
                cue_sum -= 0.9

    cue_score = math.tanh(cue_sum)
    blended = 0.55 * vader + 0.45 * cue_score if (vader != 0.0 and cue_score != 0.0) else (vader or cue_score)
    return max(-1.0, min(1.0, round(blended, 4)))


def extract_aspect_sentiments(text: str, language: str = "en") -> list[AspectOutput]:
    """Extract canonical aspects and associate sentiment with the matching phrase/clause span."""
    if not text or not text.strip():
        return []
    clauses = [c.strip() for c in CLAUSE_SPLIT_RE.split(text) if c and c.strip()]
    if not clauses:
        clauses = [text.strip()]

    per_aspect_spans: dict[str, list[tuple[str, float, int]]] = {}
    for clause in clauses:
        lowered = clause.lower()
        clause_score = _score_clause_calibrated(clause, language)
        for aspect, phrases in ASPECT_SYNONYMS.items():
            masked = lowered
            hits = 0
            for phrase in sorted(phrases, key=len, reverse=True):
                pat = re.compile(rf"\b{re.escape(phrase)}\b")
                found = list(pat.finditer(masked))
                if found:
                    hits += len(found)
                    masked = pat.sub(" ", masked)
            if hits > 0:
                per_aspect_spans.setdefault(aspect, []).append((clause, clause_score, hits))

    results: list[AspectOutput] = []
    for aspect, entries in per_aspect_spans.items():
        total_hits = sum(h for _, _, h in entries)
        scores = [s for _, s, _ in entries]
        has_pos = any(s > 0.1 for s in scores)
        has_neg = any(s < -0.1 for s in scores)
        avg_score = sum(scores) / len(scores)
        if has_pos and has_neg:
            polarity = "mixed"
        else:
            polarity = _label_from_score(avg_score, pos_thresh=0.1, neg_thresh=-0.1)
        confidence = round(min(1.0, max(0.25, abs(avg_score) + (0.15 if len(entries) > 1 else 0.0))), 3)
        best_span = max(entries, key=lambda e: abs(e[1]))[0][:240]
        results.append(
            AspectOutput(
                aspect=aspect,
                polarity=polarity,
                confidence=confidence,
                hit_count=total_hits,
                evidence_span=best_span,
            )
        )
    return results


def score_sentiment(
    cleaned_text: str,
    title: str = "",
    rating: int | None = None,
    language: str = "en",
    aspects: list[AspectOutput] | None = None,
) -> SentimentOutput:
    """Compute TextBlob baseline, VADER baseline, and calibrated hybrid sentiment."""
    combined = f"{title}. {cleaned_text}".strip(". ").strip() if title else cleaned_text
    if language == "unsupported" or not combined:
        return SentimentOutput(
            textblob_polarity=0.0,
            textblob_label="neutral",
            vader_compound=0.0,
            vader_label="neutral",
            calibrated_score=0.0,
            calibrated_label="neutral",
            final_label="neutral",
            rating_disagreement=False,
        )

    tb_pol = round(float(TextBlob(combined).sentiment.polarity), 4)
    tb_label = _label_from_score(tb_pol, pos_thresh=0.1, neg_thresh=-0.1)

    vader_comp = round(float(_VADER.polarity_scores(combined)["compound"]), 4)
    vader_label = _label_from_score(vader_comp, pos_thresh=0.05, neg_thresh=-0.05)

    clauses = [c.strip() for c in CLAUSE_SPLIT_RE.split(combined) if c and c.strip()]
    clause_scores = [_score_clause_calibrated(c, language) for c in clauses] if clauses else [0.0]
    cal_score = round(sum(clause_scores) / len(clause_scores), 4)
    cal_label = _label_from_score(cal_score, pos_thresh=0.08, neg_thresh=-0.08)

    has_pos_clause = any(s > 0.2 for s in clause_scores)
    has_neg_clause = any(s < -0.2 for s in clause_scores)
    aspect_pols = {a.polarity for a in (aspects or [])}
    if (has_pos_clause and has_neg_clause) or ("positive" in aspect_pols and "negative" in aspect_pols) or ("mixed" in aspect_pols):
        final_label = "mixed"
    else:
        final_label = cal_label

    disagreement = False
    if rating is not None:
        if (rating <= 2 and final_label == "positive") or (rating >= 4 and final_label == "negative"):
            disagreement = True

    return SentimentOutput(
        textblob_polarity=tb_pol,
        textblob_label=tb_label,
        vader_compound=vader_comp,
        vader_label=vader_label,
        calibrated_score=cal_score,
        calibrated_label=cal_label,
        final_label=final_label,
        rating_disagreement=disagreement,
    )


def compute_deterministic_embedding(text: str, dim: int = 128) -> list[float]:
    """Deterministic L2-normalized feature-hashed embedding over unigrams and bigrams."""
    vec = [0.0] * dim
    normalized = unicodedata.normalize("NFKC", text or "").lower()
    tokens = re.findall(r"[a-z0-9\u0900-\u097f]+", normalized)
    if not tokens:
        return vec
    grams = list(tokens) + [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
    for gram in grams:
        digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec
