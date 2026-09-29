"""Structured report contract — the typed answer one question produces.

A question's answer is not prose: it is typed blocks (text, bullets, table,
key-value, chart) whose every datum is a `Cell` carrying its value, unit, the year
it holds, and the citations that ground it — or an explicit gap. This is what cures
verbosity and ungrounded claims: the decision-grade data lives in structured,
citable cells rather than narrative, and no free-text field ships unchecked.
A renderer turns this into the deliverable; nothing here decides how it looks.

Closed unions instead of free-form maps, so a malformed block halts on read
rather than degrading silently.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

_STRICT = ConfigDict(frozen=True, extra="forbid")


class DataType(StrEnum):
    """How a table column's values are typed, so the renderer formats them."""

    string = "string"
    number = "number"
    currency_usd = "currency_usd"
    currency_eur = "currency_eur"
    currency_gbp = "currency_gbp"
    year = "year"
    date = "date"
    url = "url"
    boolean = "boolean"
    free_text = "free_text"


class ChartKind(StrEnum):
    """The shape of a chart block; data lives in its series."""

    bar = "bar"
    stacked_bar = "stacked_bar"
    grouped_bar = "grouped_bar"
    line = "line"
    area = "area"
    pie = "pie"
    scatter = "scatter"
    waterfall = "waterfall"


class EvidenceGrade(StrEnum):
    """Source authority, so a renderer can weight or flag a citation."""

    peer_reviewed = "peer_reviewed"
    preprint = "preprint"
    official_documentation = "official_documentation"
    benchmark_leaderboard = "benchmark_leaderboard"
    technical_report = "technical_report"
    survey = "survey"
    blog_post = "blog_post"
    unknown = "unknown"


class Cell(BaseModel):
    """One datum with its provenance: a value (or an explicit gap), unit, year, citations.

    `as_of` is the year or date the value holds — the temporal context a
    measured figure is meaningless without. A non-gap cell must cite at least
    one source; a gap cell carries no value and names why it is missing.
    """

    model_config = _STRICT

    value: str | float | None = None
    unit: str | None = None
    as_of: str | None = None
    is_gap: bool = False
    gap_reason: str | None = None
    cite_ids: tuple[str, ...] = ()
    is_label: bool = False

    @model_validator(mode="after")
    def _check_grounded(self) -> Cell:
        if self.is_gap or self.is_label:
            return self
        if self.value is None:
            msg = "non-gap Cell must carry a value"
            raise ValueError(msg)
        if not self.cite_ids:
            msg = "non-gap Cell must cite at least one source"
            raise ValueError(msg)
        return self


class _BlockBase(BaseModel):
    model_config = _STRICT

    block_id: str
    title: str
    intent: str | None = Field(default=None, description="Which decision this block informs.")


class TextBlock(_BlockBase):
    """A short prose block — used sparingly; data belongs in typed blocks."""

    block_type: Literal["text"] = "text"
    value: str | None = None
    is_gap: bool = False
    cite_ids: tuple[str, ...] = ()


class BulletsBlock(_BlockBase):
    """A list of grounded points, each a cited cell."""

    block_type: Literal["bullets"] = "bullets"
    items: tuple[Cell, ...]


class TableColumn(BaseModel):
    """One typed column of a table block."""

    model_config = _STRICT

    id: str
    label: str
    data_type: DataType


class TableRow(BaseModel):
    """One table row: a cell per column, keyed by column id."""

    model_config = _STRICT

    row_id: str
    cells: dict[str, Cell]


class TableBlock(_BlockBase):
    """A typed table — the workhorse for comparative, decision-grade data."""

    block_type: Literal["table"] = "table"
    columns: tuple[TableColumn, ...]
    rows: tuple[TableRow, ...]


class KvField(BaseModel):
    """One labelled key-value datum, for headline figures like a benchmark score."""

    model_config = _STRICT

    key: str
    label: str
    cell: Cell


class KvBlock(_BlockBase):
    """A set of headline key-value figures."""

    block_type: Literal["kv"] = "kv"
    fields: tuple[KvField, ...]


class ChartPoint(BaseModel):
    """One grounded (x, y) point of a chart series."""

    model_config = _STRICT

    x: str | float | None = None
    y: str | float | None = None
    label: str | None = None
    is_gap: bool = False
    cite_ids: tuple[str, ...] = ()


class ChartSeries(BaseModel):
    """One named series of chart points."""

    model_config = _STRICT

    name: str
    points: tuple[ChartPoint, ...]


class ChartBlock(_BlockBase):
    """Chart data for the renderer to plot; carries data, not pixels."""

    block_type: Literal["chart"] = "chart"
    chart_kind: ChartKind
    x_label: str | None = None
    y_label: str | None = None
    series: tuple[ChartSeries, ...]


ReportBlock = Annotated[
    TextBlock | BulletsBlock | TableBlock | KvBlock | ChartBlock,
    Field(discriminator="block_type"),
]


class Citation(BaseModel):
    """A short tag a cell references, resolving to a grounded source span."""

    model_config = _STRICT

    id: str
    fact_id: str | None = None
    kind: str | None = Field(
        default=None,
        description=(
            "The extracted fact's kind (e.g. benchmark_result), so the artifact says what "
            "type of claim it grounds without a round-trip to the corpus. Null for a "
            "raw-chunk citation."
        ),
    )
    chunk_id: str | None = None
    doc_id: str | None = None
    source_url: str | None = None
    source_title: str | None = None
    source_type: str | None = None
    external_id_kind: str | None = None
    external_id: str | None = None
    evidence_grade: EvidenceGrade = EvidenceGrade.unknown
    verbatim_quote: str | None = None
    paragraph_text: str | None = None
    as_of: str | None = None
    raw_artifact_key: str | None = None
    parsed_artifact_key: str | None = None


class ReportGap(BaseModel):
    """An explicit missing datum: what is absent, why, what would fill it, is it blocking."""

    model_config = _STRICT

    id: str
    what: str
    why: str | None = None
    block_ids: tuple[str, ...] = ()
    remedy: str | None = None
    blocking: bool = False
    nli_scores: tuple[float, float, float] | None = Field(
        default=None,
        description=(
            "(entailment, neutral, contradiction) when the gap was raised by the NLI "
            "verify gate."
        ),
    )


class OnTrackVerdict(BaseModel):
    """Whether one claim answers any of the question's sub-questions.

    The on-track gate's per-claim judgment: `answers_sub_question` is the index
    of the sub-question the claim addresses, or null when the claim is off-track
    — on-topic-sounding but answering nothing that was asked. An off-track claim
    is dropped and recorded, never shipped as if it answered the question.
    """

    model_config = _STRICT

    claim_index: int = Field(ge=0)
    answers_sub_question: int | None = None
    confidence: float = Field(ge=0.0, le=1.0)


class QuestionReport(BaseModel):
    """The structured answer to one question: typed blocks, citations, gaps.

    The renderer's input. The substance is in `blocks`, every datum citable via
    `citations`, every absence explicit in `gaps`; there is no free-text prose
    field, so nothing ships that is not a grounded, quote-checked block. Each
    `cite_id` referenced by a cell must resolve to a `Citation`.
    """

    model_config = _STRICT

    question_id: str
    question_text: str | None = Field(
        default=None, description="The question as asked — the section's subject line."
    )
    headline: str | None = Field(
        default=None, description="Short display title used as the section <h1>."
    )
    blocks: tuple[ReportBlock, ...] = ()
    citations: tuple[Citation, ...] = ()
    gaps: tuple[ReportGap, ...] = ()
