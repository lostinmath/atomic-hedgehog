"""Pure ranking algorithms — lexical scoring, rank fusion, guarded cosine.

Standalone functions over plain keys and vectors, free of any pipeline types,
so they can back any retrieval lane without dragging one in. They remain building
blocks, not evidence for a particular retrieval architecture. Experimental choices
and limitations of inherited evidence are recorded in `docs/research/protocol.md`.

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

    Keys must be hashable, mutually orderable, and unique within each ranking;
    recurrence across rankings is valid. Damping must be a non-boolean Python int
    >= 0, with every denominator representable as a finite float. Wrong damping
    types raise TypeError; invalid ranges or duplicate keys raise ValueError.
    Damping is validated even for empty rankings.
    """
    if isinstance(k0, bool) or not isinstance(k0, int):
        raise TypeError("k0 must be a non-boolean Python integer")
    if k0 < 0:
        raise ValueError("k0 must be nonnegative")
    max_rank = max((len(ranked) for ranked in rankings), default=0)
    try:
        largest_denominator = float(k0 + max_rank)
    except OverflowError as exc:
        raise ValueError("RRF denominators must be representable as finite floats") from exc
    if not math.isfinite(largest_denominator):
        raise ValueError("RRF denominators must be representable as finite floats")
    fused: dict[K, float] = {}
    for ranked in rankings:
        seen: set[K] = set()
        for rank, (key, _score) in enumerate(ranked, start=1):
            if key in seen:
                raise ValueError("keys must be unique within each ranking")
            seen.add(key)
            fused[key] = fused.get(key, 0.0) + 1.0 / (k0 + rank)
    order = sorted(fused, key=lambda key: (-fused[key], key))
    return [(key, fused[key]) for key in order]


def _real_vectors(values: Any) -> np.ndarray:
    """Convert real numeric inputs to finite float64 without silently erasing values."""
    raw = np.asarray(values)
    if raw.dtype.kind not in "iuf":
        raise ValueError("vectors must contain real numbers")
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        converted = raw.astype(np.float64)
    if not np.isfinite(converted).all() or np.any((raw != 0) & (converted == 0)):
        raise ValueError("vectors must contain finite values representable in float64")
    return converted


def _unit_vectors(vectors: np.ndarray) -> np.ndarray:
    """Normalize along the last axis, scaling before squaring; leave zeros unchanged."""
    scale = np.max(np.abs(vectors), axis=-1, keepdims=True)
    with np.errstate(under="ignore"):
        scaled = vectors / np.where(scale == 0.0, 1.0, scale)
        norms = np.linalg.norm(scaled, axis=-1, keepdims=True)
        return scaled / np.where(norms == 0.0, 1.0, norms)


def cosine_scores(matrix: np.ndarray, query: np.ndarray) -> np.ndarray:
    """Score finite real rows against a query using stable float64 normalization.

    Require an (n, d) matrix and (d,) query with d > 0; invalid inputs raise
    ValueError. Zero rows or a zero query score zero. Empty matrices are valid.
    Scores are clipped to [-1, 1] to bound floating-point roundoff.
    """
    matrix = _real_vectors(matrix)
    query = _real_vectors(query)
    if matrix.ndim != 2 or query.ndim != 1 or query.size == 0:
        raise ValueError("expected a matrix and a nonempty one-dimensional query")
    if matrix.shape[1] != query.size:
        raise ValueError("matrix and query dimensions must match")
    with np.errstate(under="ignore"):
        scores = _unit_vectors(matrix) @ _unit_vectors(query)
    return np.clip(scores, -1.0, 1.0)


def rank_by_cosine[K: Sortable](
    query_vector: list[float], rows: list[tuple[K, tuple[float, ...]]]
) -> list[tuple[K, float]]:
    """Rank finite real vectors by descending cosine score, then key for exact ties.

    Zero-score rows remain eligible and precede negative scores. Invalid vectors
    raise ValueError, including invalid queries with no candidates. Key tie-breaking
    does not guarantee identical floating-point scores across platforms.
    """
    query = _real_vectors(query_vector)
    matrix = (
        np.asarray([vector for _key, vector in rows])
        if rows
        else np.empty((0, query.size), dtype=np.float64)
    )
    scores = cosine_scores(matrix, query)
    order = sorted(range(len(rows)), key=lambda i: (-float(scores[i]), rows[i][0]))
    return [(rows[index][0], float(scores[index])) for index in order]
