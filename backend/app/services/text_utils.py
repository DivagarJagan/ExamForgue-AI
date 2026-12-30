import math
import re
from collections import Counter
from typing import Iterable, List, Set

STOPWORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "before", "between", "by", "can",
    "could", "do", "does", "during", "each", "for", "from", "given", "has", "have",
    "how", "if", "in", "into", "is", "it", "its", "may", "more", "most", "no", "not",
    "of", "on", "one", "only", "or", "other", "over", "should", "since", "so", "some",
    "such", "than", "that", "the", "their", "them", "then", "there", "these", "they",
    "this", "those", "through", "to", "two", "under", "used", "using", "via", "was",
    "were", "what", "when", "where", "which", "while", "who", "why", "will", "with",
    "would", "you", "your",
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9\-_]{1,}")


def tokenize(text: str, remove_stopwords: bool = True) -> List[str]:
    tokens = [m.group(0).lower() for m in _TOKEN_RE.finditer(text)]
    if not remove_stopwords:
        return tokens
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def estimate_tokens(text: str) -> int:
    return max(1, int(round(len(text.split()) * 1.3)))


def jaccard_similarity(text_a: str, text_b: str) -> float:
    set_a = set(tokenize(text_a))
    set_b = set(tokenize(text_b))
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return round(intersection / union, 4) if union else 0.0


def cosine_similarity(text_a: str, text_b: str) -> float:
    vec_a = Counter(tokenize(text_a))
    vec_b = Counter(tokenize(text_b))
    if not vec_a or not vec_b:
        return 0.0
    common = set(vec_a) & set(vec_b)
    dot = sum(vec_a[k] * vec_b[k] for k in common)
    mag_a = math.sqrt(sum(v * v for v in vec_a.values()))
    mag_b = math.sqrt(sum(v * v for v in vec_b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return round(dot / (mag_a * mag_b), 4)


def grounding_overlap(claim_text: str, source_text: str) -> float:
    """Measure how strongly a question/answer is anchored in a source chunk."""
    claim_tokens = [t for t in tokenize(claim_text) if len(t) > 2]
    source_set = set(tokenize(source_text))
    if not claim_tokens or not source_set:
        return 0.0
    unique_claim = set(claim_tokens)
    matched = len(unique_claim & source_set)
    coverage = matched / len(unique_claim)
    cos = cosine_similarity(claim_text, source_text)
    score = 0.65 * coverage + 0.35 * cos
    return round(max(0.0, min(1.0, score)), 2)


def extract_key_terms(text: str, limit: int = 8) -> List[str]:
    counts = Counter(t for t in tokenize(text) if len(t) >= 4 and not t.isdigit())
    return [term for term, _ in counts.most_common(limit)]


def infer_topic_label(text: str, fallback: str = "General Course Concept") -> str:
    # Prefer a short capitalized phrase or top key terms
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines:
        first = lines[0]
        if 3 <= len(first) <= 48 and not first.endswith(".") and len(first.split()) <= 6:
            return first.strip("#: -")
    terms = extract_key_terms(text, limit=2)
    if terms:
        return " & ".join(t.replace("-", " ").title() for t in terms)
    return fallback


def split_sentences(text: str) -> List[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+", cleaned)
    return [p.strip() for p in parts if len(p.strip()) >= 18]


def pick_best_sentence(sentences: Iterable[str]) -> str:
    ranked = sorted(
        sentences,
        key=lambda s: (1 if 50 <= len(s) <= 220 else 0, len(extract_key_terms(s, 10))),
        reverse=True,
    )
    return ranked[0] if ranked else ""


_CHOICE_NUM_RE = re.compile(r"^(\d+)([ab])$", re.IGNORECASE)


def parse_choice_group(number: str) -> str | None:
    """Return base question number (e.g., '11') for either/or labels like '11a' / '11b'."""
    match = _CHOICE_NUM_RE.match(str(number).strip())
    return match.group(1) if match else None


def is_or_followup(prev_number: str, curr_number: str) -> bool:
    """Return True when curr_number is the '(b)' alternative immediately following '(a)'."""
    prev_m = _CHOICE_NUM_RE.match(str(prev_number).strip())
    curr_m = _CHOICE_NUM_RE.match(str(curr_number).strip())
    return bool(
        prev_m
        and curr_m
        and prev_m.group(1) == curr_m.group(1)
        and prev_m.group(2).lower() == "a"
        and curr_m.group(2).lower() == "b"
    )


def calculate_effective_marks(questions: Iterable[dict]) -> int:
    """Sum exam marks counting each either/or pair (e.g., 11a and 11b) once."""
    total = 0
    choice_groups: dict[str, int] = {}
    for q in questions:
        marks = int(q.get("marks", 0))
        group = parse_choice_group(str(q.get("number", "")))
        if group is not None:
            choice_groups[group] = max(choice_groups.get(group, 0), marks)
        else:
            total += marks
    return total + sum(choice_groups.values())
