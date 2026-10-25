"""Small synthetic inputs shared by ranking-contract tests."""

import pytest


@pytest.fixture
def lexical_corpus() -> list[list[str]]:
    """Equal document lengths isolate term-frequency and document-frequency effects."""
    return [["model", "a"], ["model", "b"], ["baseline", "c"]]


@pytest.fixture
def vector_rows() -> list[tuple[str, tuple[float, ...]]]:
    """Hand-checkable directions include ties, zero, and opposite vectors."""
    return [
        ("near_b", (1.0, 0.0)),
        ("negative", (-1.0, 0.0)),
        ("zero", (0.0, 0.0)),
        ("near_a", (2.0, 0.0)),
        ("orthogonal", (0.0, 1.0)),
    ]
