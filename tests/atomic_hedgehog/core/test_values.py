"""Tests for deterministic value normalization — scale precedence is the x1000 guard."""

from __future__ import annotations

import pytest

from atomic_hedgehog.core.values import (
    digit_runs,
    normalize_value,
    parse_first_value,
    parse_unit,
    parse_value,
    run_grounded,
    scale_from_note,
    value_digits_grounded,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("115.8", (115.8, None)),
        ("62,273", (62273.0, None)),
        ("7.97 billion", (7.97, 1e9)),
        ("3.1 million", (3.1, 1e6)),
        ("115.8M", (115.8, 1e6)),
        ("$2.2 million", (2.2, 1e6)),
        ("200", (200.0, None)),
    ],
)
def test_parse_value_single_numbers(raw: str, expected: tuple[float, float | None]) -> None:
    assert parse_value(raw) == expected


@pytest.mark.parametrize("raw", ["1.35M to 2.05M", "62,273 and 11,583", "n/a", "several"])
def test_parse_value_rejects_ranges_and_prose(raw: str) -> None:
    assert parse_value(raw) is None


def test_parse_value_percentages_and_echoed_currency() -> None:
    assert parse_value("41.35%") == (41.35, None)
    assert parse_value("22,550 USD") == (22550.0, None)


def test_parse_value_lowercase_m_is_not_a_scale() -> None:
    """"3 m" is metres, not millions — only unambiguous letters scale."""
    assert parse_value("3 m") is None
    assert parse_value("3 M") == (3.0, 1e6)
    assert parse_value("45k") == (45.0, 1e3)


def test_parse_unit_currency_and_scale() -> None:
    assert parse_unit("USD million") == ("USD", 1e6, ())
    assert parse_unit("USD") == ("USD", None, ())
    assert parse_unit("days") == (None, None, ("days",))


def test_parse_unit_compound_keeps_the_residual_visible() -> None:
    currency, factor, residual = parse_unit("USD per unit")
    assert currency == "USD" and factor is None
    assert residual == ("per", "unit")


def test_parse_unit_denominator_scale_never_scales_the_magnitude() -> None:
    currency, factor, _ = parse_unit("USD per million units")
    assert currency == "USD" and factor is None


def test_scale_from_note() -> None:
    assert scale_from_note("in thousands") == 1e3
    assert scale_from_note("in millions of dollars") == 1e6
    assert scale_from_note(None) is None


def test_normalize_value_precedence_guards_double_scaling() -> None:
    """A value's own scale word wins; the table scale applies only to bare values."""
    assert normalize_value("62.3 million", "USD", "in thousands") == 62.3e6
    assert normalize_value("62,273", "USD", "in thousands") == 62_273_000.0
    assert normalize_value("115.8", "USD million", "in thousands") == 115.8e6
    assert normalize_value("500", None, None) == 500.0


def test_table_scale_never_touches_non_money_values() -> None:
    """An "in thousands" table can carry duration and percent columns."""
    assert normalize_value("18", "days", "in thousands") == 18.0
    assert normalize_value("80.62%", "%", "in thousands") == 80.62


def test_dot_thousands_shape_is_rejected_as_ambiguous() -> None:
    """"1.000" is EU one-thousand or US one — never guessed as 1.0."""
    assert parse_value("1.000") is None
    assert parse_value("115.800") is None
    assert parse_value("1,000") == (1000.0, None)
    assert parse_value("1.5") == (1.5, None)
    assert parse_value("1234.567") == (1234.567, None)


def test_parse_first_value_targets_the_stated_low_end() -> None:
    assert parse_first_value("$1.35M-$2.05M") == (1.35, 1e6)
    assert parse_first_value("10 to 20") == (10.0, None)
    assert parse_first_value("115.8M") == (115.8, 1e6)
    assert parse_first_value("n/a") is None


def test_digit_runs_never_merge_separate_numbers() -> None:
    assert digit_runs("trained on 115.8M tokens in 2025") == ["1158", "2025"]
    assert digit_runs("no digits here") == []


def test_run_grounded_matches_whole_runs_only() -> None:
    assert run_grounded("1158", ["1158", "2025"])
    assert run_grounded("115.8".replace(".", ""), ["11580"])
    assert not run_grounded("15", ["1158"])
    assert not run_grounded("", ["1158"])


def test_value_digits_grounded_cannot_assemble_from_unrelated_numbers() -> None:
    """"23.45" must not ground against a quote holding only "2023" and "45"."""
    assert not value_digits_grounded("23.45", "approved in 2023 for 45 units")
    assert value_digits_grounded("$2.2M", "a training cost of 2.2 million dollars")
    assert value_digits_grounded("ResNet-D", "any quote")
    assert not value_digits_grounded("15", "a 115.8 million figure")
