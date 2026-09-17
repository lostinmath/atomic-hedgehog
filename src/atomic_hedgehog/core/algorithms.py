"""Pure ranking algorithms — lexical scoring, rank fusion, guarded cosine.

Standalone functions over plain keys and vectors, free of any pipeline types,
so they can back any retrieval lane without dragging one in. Implementations
verified correct under their own tests; the single-vector dense retrieval LANE
originally built on them was disproved in the source project — see the growth
note in `query/GROWTH.md`. They stay available as building blocks, not as an
endorsement of that architecture.

Rank fusion uses the damping constant k0=60 from the method's original
evaluation (Cormack, Clarke & Buettcher, "Reciprocal Rank Fusion outperforms
Condorcet and individual Rank Learning Methods", SIGIR 2009), untuned here.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Protocol

import numpy as np

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:\.[a-z0-9]+)*|\$|%")

RRF_K0 = 60


class Sortable(Protocol):
    """A key ordered by `<` — what the deterministic tie-breaks require."""

    def __lt__(self, other: Any, /) -> bool: ...


def tokenize(text: str) -> list[str]:
    """Lowercase term list; decimals stay whole, `$`/`%` are their own terms.

    Keeping "2.8" one token means an exact figure a dense ranking misses is
    still a matchable lexical term rather than two meaningless fragments.
    """
    return _TOKEN_RE.findall(text.lower())


def bm25(
    query_tokens: list[str], corpus: list[list[str]], *, k1: float = 1.2, b: float = 0.75
) -> list[float]:
    """Okapi BM25 score of each document in `corpus` against `query_tokens`."""
    n = len(corpus)
    if n == 0:
        return []
    lengths = [len(doc) for doc in corpus]
    avgdl = (sum(lengths) / n) or 1.0
    doc_freq: dict[str, int] = {}
    for doc in corpus:
        for term in set(doc):
            doc_freq[term] = doc_freq.get(term, 0) + 1
    query_terms = set(query_tokens)
    scores: list[float] = []
    for doc, length in zip(corpus, lengths, strict=True):
        term_freq = Counter(doc)
        score = 0.0
        for term in query_terms:
            freq = term_freq.get(term, 0)
            if freq == 0:
                continue
            idf = math.log(1 + (n - doc_freq[term] + 0.5) / (doc_freq[term] + 0.5))
            score += idf * (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * length / avgdl))
        scores.append(score)
    return scores


def rrf_fuse[K: Sortable](
    rankings: list[list[tuple[K, float]]], *, k0: int = RRF_K0
) -> list[tuple[K, float]]:
    """Fuse ranked lists with reciprocal rank fusion, best fused score first.

    A key's fused score is the sum over lists of `1 / (k0 + rank)` for its
    1-based rank in that list, so a key topping any single list rises even when
    the others miss it. The input scores carry no further; the fused score
    replaces them. Ties break on the key for a stable, reproducible order.
    """
    fused: dict[K, float] = {}
    for ranked in rankings:
        for rank, (key, _score) in enumerate(ranked, start=1):
            fused[key] = fused.get(key, 0.0) + 1.0 / (k0 + rank)
    order = sorted(fused, key=lambda key: (-fused[key], key))
    return [(key, fused[key]) for key in order]


def cosine_scores(matrix: np.ndarray, query: np.ndarray) -> np.ndarray:
    """Cosine similarity of each matrix row to the query, guarding zero-norm rows.

    A zero-norm row (or query) scores 0 instead of dividing by zero, so an
    all-zero vector can never rank — nor crash the ranking.
    """
    row_norms = np.linalg.norm(matrix, axis=1)
    query_norm = np.linalg.norm(query)
    denom = row_norms * query_norm
    safe = np.where(denom == 0.0, 1.0, denom)
    return (matrix @ query) / safe


def rank_by_cosine[K: Sortable](
    query_vector: list[float], rows: list[tuple[K, tuple[float, ...]]]
) -> list[tuple[K, float]]:
    """Every row scored by cosine to the query, highest first; the key breaks ties.

    The tie-break makes the order deterministic across runs and platforms, so a
    ranking is reproducible evidence rather than an accident of sort stability.
    """
    if not rows:
        return []
    matrix = np.array([vector for _key, vector in rows], dtype=np.float32)
    query = np.array(query_vector, dtype=np.float32)
    scores = cosine_scores(matrix, query)
    order = sorted(range(len(rows)), key=lambda i: (-float(scores[i]), rows[i][0]))
    return [(rows[index][0], float(scores[index])) for index in order]
