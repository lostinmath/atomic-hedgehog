"""Tests for the pure ranking algorithms — tokenizer, BM25, RRF, guarded cosine."""

from __future__ import annotations

import numpy as np
import pytest

from atomic_hedgehog.core.algorithms import (
    bm25,
    cosine_scores,
    rank_by_cosine,
    rrf_fuse,
    tokenize,
)


def test_tokenize_keeps_decimals_and_currency_whole() -> None:
    """An exact figure must be a matchable term, not two fragments."""
    assert tokenize("Cost $2.8M 2025") == ["cost", "$", "2.8m", "2025"]


def test_bm25_prefers_the_doc_carrying_the_rare_query_term() -> None:
    """The figure-bearing sentence out-scores generic prose for a figure-bearing query."""
    corpus = [tokenize("the loss plateaued"), tokenize("training cost was $2.8M")]
    scores = bm25(tokenize("$2.8M cost"), corpus, k1=1.2, b=0.75)
    assert scores[1] > scores[0]
    assert scores[0] == 0.0


def test_bm25_empty_corpus_scores_nothing() -> None:
    assert bm25(tokenize("anything"), []) == []


def test_rrf_sums_rank_mass_across_lists() -> None:
    """Each 1-based rank contributes 1/(k0+rank); presence in two lists accumulates."""
    fused = dict(
        rrf_fuse(
            [
                [("top", 0.9), ("deep", 0.5), ("x1", 0.4), ("x2", 0.3)],
                [("y1", 0.9), ("y2", 0.8), ("y3", 0.7), ("deep", 0.1)],
            ]
        )
    )
    assert fused["top"] == pytest.approx(1.0 / 61.0)
    assert fused["deep"] == pytest.approx(1.0 / 62.0 + 1.0 / 64.0)
    assert fused["deep"] > fused["top"] > fused["x1"]


def test_rrf_a_single_list_top_surfaces_even_when_other_lists_miss_it() -> None:
    """A key topping one list out-scores every single-list key ranked deeper."""
    fused = rrf_fuse(
        [
            [("a1", 0.9), ("a2", 0.8), ("a3", 0.7)],
            [("pin", 0.9)],
        ]
    )
    order = [key for key, _score in fused]
    assert order.index("pin") < order.index("a2")
    assert dict(fused)["pin"] == pytest.approx(1.0 / 61.0)


def test_rrf_input_scores_carry_no_further_and_ties_break_on_key() -> None:
    """Only ranks matter; equal fused mass orders deterministically by key."""
    fused = rrf_fuse([[("b", 100.0)], [("a", 0.001)]])
    assert [key for key, _score in fused] == ["a", "b"]
    assert fused[0][1] == fused[1][1] == pytest.approx(1.0 / 61.0)


def test_cosine_scores_guard_zero_norm_rows() -> None:
    matrix = np.array([[1.0, 0.0], [0.0, 0.0]], dtype=np.float32)
    query = np.array([1.0, 0.0], dtype=np.float32)
    scores = cosine_scores(matrix, query)
    assert scores[0] == pytest.approx(1.0)
    assert scores[1] == 0.0


def test_rank_by_cosine_orders_by_similarity_then_key() -> None:
    ranked = rank_by_cosine(
        [1.0, 0.0],
        [("far", (0.0, 1.0)), ("near_b", (1.0, 0.0)), ("near_a", (2.0, 0.0))],
    )
    assert [key for key, _score in ranked] == ["near_a", "near_b", "far"]
    assert ranked[0][1] == pytest.approx(1.0)
    assert rank_by_cosine([1.0, 0.0], []) == []
