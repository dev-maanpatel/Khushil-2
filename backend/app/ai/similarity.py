"""Duplicate ticket detection with TF-IDF and cosine similarity."""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

DUPLICATE_THRESHOLD = 0.35


def find_similar(text: str, candidates: list[tuple[int, str]], limit: int = 3) -> list[tuple[int, float]]:
    """candidates holds (ticket_id, text). Returns (ticket_id, score), best first."""
    if not candidates:
        return []
    vectorizer = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform([text, *(body for _, body in candidates)])
    except ValueError:  # only stop words, nothing to compare
        return []
    # TF-IDF rows have length 1, so the dot product equals cosine similarity.
    scores = linear_kernel(matrix[0], matrix[1:])[0]
    ranked = sorted(zip((c[0] for c in candidates), scores, strict=True), key=lambda x: -x[1])
    return [(ticket_id, float(score)) for ticket_id, score in ranked[:limit] if score >= DUPLICATE_THRESHOLD]
