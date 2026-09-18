"""Stage name enum — typo-safe, enumerable identifier for every pipeline stage."""

from __future__ import annotations

from enum import StrEnum


class StageName(StrEnum):
    """Closed set of pipeline-stage labels. Used as the `stage` key in run writes.

    The `index` member shadows `str.index` (this inherits `str`); its label is
    load-bearing in artifacts and configs, so the name is kept and the one benign
    method-shadow accepted.
    """

    discover = "discover"
    acquire = "acquire"
    index = "index"  # type: ignore[assignment]
    distill = "distill"
    retrieve = "retrieve"
    rerank = "rerank"
    synthesize = "synthesize"
    verify = "verify"
    report = "report"
