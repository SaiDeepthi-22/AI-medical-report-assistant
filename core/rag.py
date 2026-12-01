"""Lightweight retrieval over one report (TF-IDF + cosine similarity, via scikit-learn).

A single report is only a few kilobytes, so a classic TF-IDF index is accurate, instant and needs
no model download. The interface (build_chunks / retrieve) is deliberately small so it can be
swapped for embeddings + FAISS/ChromaDB later without touching the chatbot code.
"""
from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from .analysis import range_text, value_text


def build_chunks(params: list[dict], raw_text: str, window: int = 4) -> list[str]:
    chunks = []
    for p in params:
        rng = range_text(p) if p.get("range_source") != "none" else "not available"
        chunks.append(f"{p['name']}: {value_text(p)}; reference range {rng}; status {p['status']}")
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    step = max(1, window - 1)
    for i in range(0, len(lines), step):
        chunks.append(" ".join(lines[i:i + window]))
    return chunks


def retrieve(question: str, chunks: list[str], k: int = 4) -> list[tuple[float, str]]:
    if not chunks or not question.strip():
        return []
    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        matrix = vec.fit_transform(chunks + [question])
    except ValueError:  # empty vocabulary (e.g. question made only of stop words)
        return []
    scores = linear_kernel(matrix[-1], matrix[:-1]).ravel()
    ranked = sorted(zip(scores, chunks), key=lambda t: t[0], reverse=True)
    return [(float(s), c) for s, c in ranked[:k] if s > 0]
