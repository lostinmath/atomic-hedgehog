"""Reference tests: independent answers, small fixtures, and defect regressions."""

import math
import sys

import numpy as np
import pytest

from atomic_hedgehog.core.algorithms import (
    bm25,
    cosine_scores,
    rank_by_cosine,
    rrf_fuse,
    tokenize,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("Cost $2.8M: 95%", ["cost", "$", "2.8m", "95", "%"], id="quantities"),
        pytest.param("Model A vs MODEL B", ["model", "a", "vs", "model", "b"], id="case"),
        pytest.param("", [], id="empty"),
    ],
)
def test_tokenize_preserves_supported_search_terms(text: str, expected: list[str]) -> None:
    assert tokenize(text) == expected


def test_bm25_matches_hand_calculated_rare_term_score(lexical_corpus: list[list[str]]) -> None:
    # N=3, df=1, tf=1, equal lengths: term saturation is one; IDF is ln(8/3).
    assert bm25(["a"], lexical_corpus) == pytest.approx([math.log(8 / 3), 0.0, 0.0])


def test_bm25_scores_shared_term_equally(lexical_corpus: list[list[str]]) -> None:
    assert bm25(["model"], lexical_corpus) == pytest.approx([math.log(1.6), math.log(1.6), 0.0])


def test_bm25_applies_term_saturation_and_length_normalization() -> None:
    # N=3, df=2, average length=4/3; hand-derived saturation factors: 4/3 and 12/11.
    scores = bm25(["a"], [["a", "a"], ["a"], ["b"]], k1=2.0, b=0.5)
    assert scores == pytest.approx([math.log(1.6) * 4 / 3, math.log(1.6) * 12 / 11, 0.0])


@pytest.mark.parametrize(
    ("query", "corpus", "expected"),
    [
        pytest.param(["a"], [], [], id="empty-corpus"),
        pytest.param([], [["a"]], [0.0], id="empty-query"),
        pytest.param(["a"], [[], []], [0.0, 0.0], id="empty-documents"),
        pytest.param(["missing"], [["a"]], [0.0], id="no-match"),
    ],
)
def test_bm25_handles_absent_evidence(
    query: list[str], corpus: list[list[str]], expected: list[float]
) -> None:
    assert bm25(query, corpus) == expected


def test_rrf_uses_rank_positions_not_input_scores() -> None:
    ranked = rrf_fuse([[("a", -100.0), ("b", 100.0)], [("b", 0.0)]])
    assert [key for key, _ in ranked] == ["b", "a"]
    assert dict(ranked) == pytest.approx({"a": 1 / 61, "b": 1 / 62 + 1 / 61})


def test_rrf_honors_damping_and_key_ties() -> None:
    ranked = rrf_fuse([[("b", 100.0)], [("a", 0.001)]], k0=1)
    assert ranked == [("a", 0.5), ("b", 0.5)]


def test_rrf_empty_rankings_contribute_nothing() -> None:
    assert rrf_fuse([[], []]) == []
    assert rrf_fuse([[], [("a", 0.9)]]) == [("a", pytest.approx(1 / 61))]


@pytest.mark.parametrize("keys", [["a", "a"], ["a", "b", "a"]], ids=["adjacent", "separated"])
def test_rrf_rejects_duplicate_keys_within_one_ranking(keys: list[str]) -> None:
    # 3.5.4: malformed rankings must not give one candidate additional mass.
    with pytest.raises(ValueError, match="unique"):
        rrf_fuse([[(key, 1.0) for key in keys]])


def test_rrf_zero_damping_allows_recurrence_across_rankings() -> None:
    assert rrf_fuse([[("a", 0.1), ("b", 0.9)], [("a", -1.0)]], k0=0) == [("a", 2.0), ("b", 0.5)]


@pytest.mark.parametrize("empty", [False, True], ids=["populated", "empty"])
@pytest.mark.parametrize(
    "bad",
    [True, False, 1.5, float("nan"), float("inf"), "60"],
    ids=["true", "false", "fraction", "nan", "infinity", "text"],
)
def test_rrf_rejects_wrong_damping_types_even_without_candidates(bad: object, empty: bool) -> None:
    # 3.5.5: annotations alone do not enforce the runtime parameter contract.
    with pytest.raises(TypeError, match="integer"):
        rrf_fuse([] if empty else [[("a", 1.0)]], k0=bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("empty", [False, True], ids=["populated", "empty"])
@pytest.mark.parametrize("bad", [-1, 10**400], ids=["negative", "unrepresentable"])
def test_rrf_rejects_invalid_damping_ranges(bad: int, empty: bool) -> None:
    with pytest.raises(ValueError):
        rrf_fuse([] if empty else [[("a", 1.0)]], k0=bad)


def test_rrf_checks_largest_denominator_not_only_damping() -> None:
    # 3.5.9: k0 converts to a finite float, but k0 + rank overflows at rank two.
    k0 = int(sys.float_info.max) + 2**970 - 2
    assert math.isfinite(float(k0))
    with pytest.raises(ValueError, match="denominators"):
        rrf_fuse([[("a", 1.0)], [("b", 1.0), ("c", 0.5)]], k0=k0)


def test_rrf_accepts_large_representable_damping() -> None:
    score = rrf_fuse([[("a", 1.0)]], k0=int(sys.float_info.max))[0][1]
    assert math.isfinite(score) and score > 0.0
    assert score == pytest.approx(1.0 / sys.float_info.max, rel=1e-12, abs=0.0)


@pytest.mark.parametrize("zero_query", [False, True], ids=["directions", "zero-query"])
def test_cosine_scores_match_known_geometry(
    vector_rows: list[tuple[str, tuple[float, ...]]], zero_query: bool
) -> None:
    matrix = np.array([vector for _, vector in vector_rows], dtype=np.float32)
    query = np.array([0.0 if zero_query else 1.0, 0.0], dtype=np.float32)
    expected = [0.0] * 5 if zero_query else [1.0, -1.0, 0.0, 1.0, 0.0]
    assert cosine_scores(matrix, query) == pytest.approx(expected)


def test_rank_by_cosine_orders_ties_independently_of_input_order(
    vector_rows: list[tuple[str, tuple[float, ...]]],
) -> None:
    for rows in (vector_rows, list(reversed(vector_rows))):
        ranked = rank_by_cosine([1.0, 0.0], rows)
        assert [key for key, _ in ranked] == ["near_a", "near_b", "orthogonal", "zero", "negative"]
        assert [score for _, score in ranked] == pytest.approx([1.0, 1.0, 0.0, 0.0, -1.0])


def test_rank_by_cosine_accepts_empty_candidates() -> None:
    assert rank_by_cosine([1.0, 0.0], []) == []


def test_rank_by_cosine_rejects_incompatible_dimensions() -> None:
    with pytest.raises(ValueError):
        rank_by_cosine([1.0, 0.0], [("a", (1.0,))])


def test_cosine_normalizes_the_query_as_well_as_rows() -> None:
    ranked = rank_by_cosine([3.0, 4.0], [("x", (2.0, 0.0)), ("y", (0.0, 7.0))])
    assert [key for key, _ in ranked] == ["y", "x"]
    assert dict(ranked) == pytest.approx({"x": 0.6, "y": 0.8})


@pytest.mark.parametrize(
    "magnitude",
    [
        pytest.param(1e20, id="3.5.1-float32-overflow"),
        pytest.param(1e-30, id="3.5.2-float32-underflow"),
        pytest.param(1e300, id="float64-large"),
        pytest.param(1e-300, id="float64-small"),
        pytest.param(float.fromhex("0x0.0000000000001p-1022"), id="smallest-subnormal"),
    ],
)
def test_cosine_preserves_geometry_at_extreme_magnitudes(magnitude: float) -> None:
    query = [magnitude, 0.0]
    rows = [("same", (magnitude, 0.0)), ("opposite", (-magnitude, 0.0)), ("zero", (0.0, 0.0))]
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        direct = cosine_scores(np.array([v for _, v in rows]), np.array(query))
        ranked = rank_by_cosine(query, rows)
    assert direct == pytest.approx([1.0, -1.0, 0.0])
    assert [key for key, _ in ranked] == ["same", "zero", "opposite"]
    assert [score for _, score in ranked] == pytest.approx([1.0, 0.0, -1.0])


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_cosine_rejects_nonfinite_inputs_in_both_paths(bad: float) -> None:
    # 3.5.3: invalid evidence must not acquire a ranking, even with an empty corpus.
    for matrix, query in [([[bad, 0.0]], [1.0, 0.0]), ([[1.0, 0.0]], [bad, 0.0])]:
        with pytest.raises(ValueError, match="finite"):
            cosine_scores(np.array(matrix), np.array(query))
        with pytest.raises(ValueError, match="finite"):
            rank_by_cosine(query, [("a", tuple(matrix[0]))])
    with pytest.raises(ValueError, match="finite"):
        rank_by_cosine([bad, 0.0], [])


@pytest.mark.parametrize(
    ("matrix", "query"),
    [
        pytest.param([1.0, 0.0], [1.0, 0.0], id="flat-matrix"),
        pytest.param([[1.0, 0.0]], [[1.0, 0.0]], id="nested-query"),
        pytest.param([[1.0, 0.0]], [1.0], id="dimension-mismatch"),
        pytest.param([[]], [], id="zero-features"),
    ],
)
def test_cosine_rejects_invalid_shapes(matrix: list, query: list) -> None:
    with pytest.raises(ValueError):
        cosine_scores(np.array(matrix), np.array(query))


def test_empty_candidates_still_require_a_valid_query() -> None:
    with pytest.raises(ValueError):
        rank_by_cosine([], [])
    assert cosine_scores(np.empty((0, 2)), np.array([1.0, 0.0])).shape == (0,)


@pytest.mark.parametrize("bad", [1 + 2j, "1", True], ids=["complex", "text", "boolean"])
def test_cosine_rejects_non_real_array_types(bad: object) -> None:
    with pytest.raises(ValueError, match="real numbers"):
        cosine_scores(np.array([[bad]]), np.array([1.0]))


def test_cosine_preserves_input_arrays() -> None:
    matrix = np.array([[3.0, 4.0], [0.0, 0.0]])
    query = np.array([0.0, 2.0])
    before_matrix, before_query = matrix.copy(), query.copy()
    assert cosine_scores(matrix, query) == pytest.approx([0.8, 0.0])
    np.testing.assert_array_equal(matrix, before_matrix)
    np.testing.assert_array_equal(query, before_query)
