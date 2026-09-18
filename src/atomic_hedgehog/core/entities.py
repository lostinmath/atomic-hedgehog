"""Domain entities crossing step and adapter boundaries.

The persisted evidence model consumed by chunking, extraction, folding, and
retrieval: the chunk models, `FactRecord`, `FactRelationRecord`, and the flat
read rows the corpus store serves back.

A malformed or schema-mismatched record halts the run on read; it is
never silently coerced. The provenance chain every fact preserves:
`fact_id → paragraph_id == chunks.chunk_id → doc_id → source URL`.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    field_validator,
    model_validator,
)

from atomic_hedgehog.core.vocabularies import (
    OBJECT_KINDS_BY_TYPE,
    REQUIRED_CONTEXT,
    EdgeKind,
    FactType,
    ObjectKind,
    QuantityModifier,
    SourceKind,
    TemporalKind,
)

_STRICT = ConfigDict(frozen=True, extra="forbid")


class SourceType(StrEnum):
    """Discovery channel that produced a candidate URL.

    `local_file` is a first-party document already on disk, surfaced through
    the same discover→acquire spine rather than a separate ingest path.
    """

    arxiv = "arxiv"
    rss = "rss"
    manual_url = "manual_url"
    local_file = "local_file"


class VerifierOutcome(StrEnum):
    """Outcome of a second-pass verifier check on a fact-shaped artefact."""

    not_verified = "not_verified"
    verified_pass = "verified_pass"
    verified_fail = "verified_fail"


class _ChunkBase(BaseModel):
    """Shared fields for every chunk variant: paragraph, table, and caption."""

    model_config = _STRICT

    doc_id: str
    chunk_id: str
    order_idx: NonNegativeInt
    heading_str: str | None = None
    text: str = Field(min_length=1)
    char_count: NonNegativeInt


class ParagraphChunk(_ChunkBase):
    """Free-text paragraph as one retrieval / extraction unit."""

    chunk_type: Literal["paragraph"] = "paragraph"


class TableChunk(_ChunkBase):
    """One structured table with header + rows alongside its rendered text."""

    chunk_type: Literal["table"] = "table"
    structured_data: dict = Field(
        description="{'header': list[str], 'rows': list[list[str]]}",
    )

    @field_validator("structured_data")
    @classmethod
    def _check_structured_data(cls, v: dict) -> dict:
        if "header" not in v or "rows" not in v:
            msg = "TableChunk.structured_data must contain 'header' and 'rows'"
            raise ValueError(msg)
        if not isinstance(v["header"], list) or not isinstance(v["rows"], list):
            msg = "TableChunk.structured_data 'header' and 'rows' must be lists"
            raise ValueError(msg)
        return v


class CaptionChunk(_ChunkBase):
    """Figure / table caption — kept separate from prose for retrieval ranking."""

    chunk_type: Literal["caption"] = "caption"


ChunkRecord = Annotated[
    ParagraphChunk | TableChunk | CaptionChunk,
    Field(discriminator="chunk_type"),
]


class Quantity(BaseModel):
    """A measured value kept as the structured tuple that gives a number meaning.

    The number is never stored bare: it travels with its comparator, its
    verbatim unit, the machine-resolvable unit code, and any confidence
    interval or denominator. A flat float discards exactly the qualifiers that
    distinguish "< 30 days" from "30 days" or "$2.2M per unit" from "$2.2M".

    Harper et al., "MeasEval: Counts and Measurements", SemEval-2021 Task 8 — a
    scientific measurement is a quantity / unit / modifier tuple plus its
    qualifiers; extracting the number alone loses the claim.
    Schadow & McDonald, "The Unified Code for Units of Measure (UCUM)",
    Regenstrief Institute — units must carry an unambiguous machine code, kept
    here as `unit_ucum` alongside the author's verbatim string, so downstream
    arithmetic never parses free-text unit names.
    """

    model_config = _STRICT

    object_kind: Literal[ObjectKind.quantity] = ObjectKind.quantity
    value: str = Field(min_length=1, description="Numeric value verbatim as written.")
    modifier: QuantityModifier = QuantityModifier.exact
    unit_verbatim: str | None = Field(
        default=None, description="Unit exactly as the source wrote it."
    )
    unit_ucum: str | None = Field(
        default=None, description="Resolved UCUM code; null if unresolved."
    )
    ci_low: str | None = None
    ci_high: str | None = None
    denominator: str | None = Field(
        default=None, description="Per-what basis, e.g. unit, customer, year."
    )
    value_normalized: float | None = Field(
        default=None,
        description=(
            "Deterministically parsed magnitude in base units — scale words and a "
            "stated table scale applied by code, never by the model; null when the "
            "verbatim value has no single parseable number."
        ),
    )
    currency_iso: str | None = Field(
        default=None,
        description="ISO 4217 code resolved from the verbatim unit; null if unresolved.",
    )


class EntityObject(BaseModel):
    """A fact whose object is a named entity, optionally a coded one.

    Some claims assert a thing, not a number — the category a product belongs
    to, the technology behind an approval. The entity is stored with an
    optional vocabulary code so equal entities written differently still
    resolve to one node.

    Sainz et al., "GoLLIE", ICLR 2024 — the schema's tagged union lets the
    extractor return an entity where an entity belongs rather than coercing it
    into a measurement slot.
    """

    model_config = _STRICT

    object_kind: Literal[ObjectKind.entity] = ObjectKind.entity
    name: str = Field(min_length=1, description="Entity surface form as written.")
    code_system: str | None = Field(
        default=None, description="Vocabulary the code is from, e.g. a classification scheme."
    )
    code: str | None = Field(default=None, description="Concept id within `code_system`.")


class StatusObject(BaseModel):
    """A fact whose object is a discrete state, e.g. approved, withdrawn, discontinued.

    A status is neither a number nor a free entity but a label the source
    asserts of its subject. Held as its own kind so a lifecycle state is never
    smuggled into a free-text span and lost to filtering.

    Sainz et al., "GoLLIE", ICLR 2024 — closed-schema typing keeps categorical
    assertions as first-class typed values, not prose.
    """

    model_config = _STRICT

    object_kind: Literal[ObjectKind.status] = ObjectKind.status
    label: str = Field(min_length=1, description="State asserted of the subject, lower-snake.")


class TextObject(BaseModel):
    """A fact whose object resists typing — a verbatim clause kept intact.

    The deliberate escape hatch: a claim that is neither quantity, entity, nor
    status is preserved as the source's own words rather than force-fit or
    silently dropped, honouring the loud-failure rule.

    Tam et al., "Let Me Speak Freely?", EMNLP 2024 (Industry) — over-rigid
    output schemas degrade extraction; an explicit free-text object kind is the
    safety valve that keeps the rest of the schema strict without data loss.
    """

    model_config = _STRICT

    object_kind: Literal[ObjectKind.text] = ObjectKind.text
    text: str = Field(min_length=1, description="The claim in the source's own words.")


FactObject = Annotated[
    Quantity | EntityObject | StatusObject | TextObject,
    Field(discriminator="object_kind"),
]


class TemporalContext(BaseModel):
    """When a fact holds in the world — its valid time, distinct from system time.

    Valid time (when the claim is true of the world) is modelled here; system
    time (when this run observed it) is the run/event provenance and is not
    duplicated. Separating the two is what lets a re-run ask both "what is true
    now" and "what did we know, and as of when".

    Snodgrass, "Developing Time-Oriented Database Applications in SQL", Morgan
    Kaufmann 1999 — a fact carries two orthogonal time axes, valid time and
    transaction/system time; conflating them forfeits time-aware querying.
    Only the valid-time axis lives here (this model is not bitemporal by
    itself); `point` sets `event_date`, `interval` sets `valid_from` /
    `valid_to`, `atemporal` sets neither.
    """

    model_config = _STRICT

    temporal_kind: TemporalKind = TemporalKind.atemporal
    event_date: str | None = Field(default=None, description="Instant the fact holds; ISO.")
    valid_from: str | None = Field(default=None, description="Interval start; ISO.")
    valid_to: str | None = Field(default=None, description="Interval end; ISO, null if open.")

    @model_validator(mode="after")
    def _check_kind_dates(self) -> TemporalContext:
        if self.temporal_kind is TemporalKind.atemporal and (
            self.event_date or self.valid_from or self.valid_to
        ):
            msg = "atemporal fact must carry no dates"
            raise ValueError(msg)
        if self.temporal_kind is TemporalKind.point and not self.event_date:
            msg = "point fact must carry event_date"
            raise ValueError(msg)
        if self.temporal_kind is TemporalKind.interval and not (self.valid_from or self.valid_to):
            msg = "interval fact must carry valid_from or valid_to"
            raise ValueError(msg)
        return self


class FactRecord(BaseModel):
    """Atomic typed fact: a subject, a typed object, its context, and when it holds.

    Shape: `subject` (what the fact is about) asserts a `FactObject` (the typed
    value — quantity, entity, status, or text) under a `context` of qualifier
    slots and a `time` of validity. `subject_entity` is a normalised named
    entity; `subject_topic` is a free-form descriptor when no clean entity
    exists; at least one is non-null.

    Design, with the claim each choice rests on:
    - Typed-object union, not a flat value — the object discriminates over
      quantity / entity / status / text so non-numeric claims are first-class
      (Sainz et al., "GoLLIE", ICLR 2024: closed tagged-union schemas beat
      open extraction and prevent type coercion).
    - `evidence_rationale` precedes the typed fields — an optional free-text
      slot ahead of the constrained object, motivated by (not measured in)
      Tam et al., "Let Me Speak Freely?", EMNLP 2024 Industry: format
      restriction hurt reasoning tasks there while constrained labels helped
      classification; extraction was not among their tasks, so the leading
      free field is an untested transfer of that finding.
    - `source_quote` + `char_start` / `char_end` ground every fact to a
      verbatim span of its paragraph; a fact whose span cannot be re-located
      is rejected, never stored. The emitted quote is a search key aligned
      back to source offsets, so the stored citation is provably a substring
      of the source — auditable, not asserted.
    - Per-type `context` is validated against `REQUIRED_CONTEXT[type]`; a
      missing required qualifier halts the run.
    - `time` is a valid-time block (Snodgrass 1999's valid/system distinction;
      system time is the run provenance).

    Provenance chain to source bytes:
        fact_id → (source_quote, char_start, char_end), a verbatim span
        → paragraph_id == chunks.chunk_id
        → doc_id → the acquired document's requested URL
    """

    model_config = _STRICT

    fact_id: str
    doc_id: str
    paragraph_id: str
    type: FactType
    evidence_rationale: str | None = Field(
        default=None, description="Free-text reasoning, emitted before the typed object."
    )
    subject_entity: str | None = None
    subject_topic: str | None = None
    object: FactObject
    context: dict = Field(default_factory=dict)
    time: TemporalContext = Field(default_factory=TemporalContext)
    source_quote: str = Field(min_length=1)
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    evidence_grade: str | None = None
    verifier_outcome: VerifierOutcome = VerifierOutcome.not_verified
    extract_model: str | None = Field(
        default=None, description="Registry name of the model that emitted this fact."
    )
    extract_run_id: str | None = Field(
        default=None, description="Run whose distill stage produced this fact."
    )
    extract_at: datetime | None = Field(
        default=None, description="When the producing distill stage started."
    )
    verified_by: str | None = Field(
        default=None,
        description="Reviewer identity (model or agent tier) that cross-checked the fact.",
    )

    @model_validator(mode="after")
    def _check_invariants(self) -> FactRecord:
        if not self.subject_entity and not self.subject_topic:
            msg = f"FactRecord must carry subject_entity or subject_topic (fact_id={self.fact_id})"
            raise ValueError(msg)
        allowed = OBJECT_KINDS_BY_TYPE.get(self.type, ())
        if self.object.object_kind not in allowed:
            msg = (
                f"FactRecord.type={self.type!r} forbids object_kind="
                f"{self.object.object_kind!r}; allowed: {allowed}"
            )
            raise ValueError(msg)
        missing = tuple(k for k in REQUIRED_CONTEXT.get(self.type, ()) if not self.context.get(k))
        if missing:
            msg = f"FactRecord.type={self.type!r} missing required context: {missing}"
            raise ValueError(msg)
        if self.char_end <= self.char_start:
            msg = f"FactRecord char span must be non-empty (fact_id={self.fact_id})"
            raise ValueError(msg)
        return self

    def verify_quote_in(self, paragraph_text: str) -> None:
        """Halt-on-mismatch span check; the offsets must re-extract the quote verbatim."""
        if paragraph_text[self.char_start : self.char_end] != self.source_quote:
            msg = f"FactRecord span does not re-extract source_quote (fact_id={self.fact_id})"
            raise ValueError(msg)


RelationType = Literal[
    "supports",
    "contradicts_genuine",
    "contradicts_context",
    "same_entity",
    "supersedes",
    "derived_from",
]
RelationClassifier = Literal["rules", "nli", "llm", "rule_same_entity", "value_pass"]


class FactRelationRecord(BaseModel):
    """One directed edge between two facts, with the classifier that produced it.

    `relation_type` is the semantic edge label; `classifier` records which
    inference method produced it: a generic rule, an NLI model, an LLM
    adjudicator, or a dedicated same-entity rule. NLI-classified edges must
    carry `nli_probs` as the three probabilities for entailment, neutral, and
    contradiction; an LLM-adjudicated contradiction may carry the seeding NLI
    probabilities too, since the two layers produced the edge together.
    """

    model_config = _STRICT

    src_fact_id: str
    dst_fact_id: str
    relation_type: RelationType
    classifier: RelationClassifier
    confidence: float = Field(ge=0.0, le=1.0)
    nli_probs: tuple[float, float, float] | None = None

    @model_validator(mode="after")
    def _check_classifier_combo(self) -> FactRelationRecord:
        if self.classifier == "nli" and self.nli_probs is None:
            msg = "FactRelationRecord with classifier='nli' must carry nli_probs of length 3"
            raise ValueError(msg)
        if self.classifier not in ("nli", "llm") and self.nli_probs is not None:
            msg = "FactRelationRecord.nli_probs is only allowed when classifier='nli' or 'llm'"
            raise ValueError(msg)
        if self.nli_probs is not None and not all(0.0 <= p <= 1.0 for p in self.nli_probs):
            msg = "FactRelationRecord.nli_probs entries must each be in [0, 1]"
            raise ValueError(msg)
        if self.classifier == "rule_same_entity" and self.relation_type != "same_entity":
            msg = "classifier='rule_same_entity' requires relation_type='same_entity'"
            raise ValueError(msg)
        if (self.classifier == "value_pass") != (self.relation_type == "derived_from"):
            msg = "classifier='value_pass' and relation_type='derived_from' imply each other"
            raise ValueError(msg)
        return self


class ChunkEdge(BaseModel):
    """One directed structural edge between two chunks of the same document."""

    model_config = _STRICT

    doc_id: str
    src_chunk_id: str
    dst_chunk_id: str
    kind: EdgeKind


class FetchStatus(StrEnum):
    """Lifecycle of a source's fetch attempt."""

    pending = "pending"
    fetched = "fetched"
    failed = "failed"


class NormalizeStatus(StrEnum):
    """Lifecycle of a source's normalize attempt."""

    pending = "pending"
    done = "done"
    failed = "failed"
    skipped = "skipped"


class SourceDecision(StrEnum):
    """Durable per-source index outcome, folded from the run's index artifacts.

    Distinguishes a source that feeds the corpus (`chunked`) from one whose
    every chunk the topic scope rejected (`scoped_out`) and from one whose
    normalized text was too thin to chunk at all (`stub`) — so the projection
    itself answers "why does this source have no chunks" without consulting
    ephemeral run artifacts.
    """

    chunked = "chunked"
    scoped_out = "scoped_out"
    stub = "stub"


class ExternalIdKind(StrEnum):
    """Closed set of external identifier systems used for id-level dedup."""

    doi = "doi"
    arxiv = "arxiv"


class SourceRow(BaseModel):
    """One source in the corpus store: identity, cross-run dedup keys, pipeline status.

    The record the `CorpusStore` port reads and writes; the projection folds it
    from the immutable run events. `discovered_at` carries the event's value,
    not the clock, so a rebuild is deterministic.
    """

    model_config = _STRICT

    source_id: str = Field(description="Stable corpus id — the derived canonical id.")
    url: str = Field(description="URL the source was requested from.")
    title: str | None = Field(default=None, description="Human title of the source document.")
    source_type: SourceType = Field(description="Which kind of source it is.")
    discovered_by: str = Field(description="Search adapter that surfaced it.")
    url_canonical: str | None = Field(default=None, description="Normalised URL — URL dedup key.")
    external_id_kind: ExternalIdKind | None = Field(
        default=None, description="External id system — part of the id dedup key."
    )
    external_id: str | None = Field(
        default=None, description="External id value — part of the id dedup key."
    )
    content_sha256: str | None = Field(
        default=None,
        description="Hash of the fetched bytes — content dedup key; null until fetched.",
    )
    extension: str | None = Field(default=None, description="Artifact file extension.")
    discovered_at: str | None = Field(
        default=None,
        description="Event timestamp in ISO form, not the clock — keeps rebuilds deterministic.",
    )
    fetch_status: FetchStatus = Field(
        default=FetchStatus.pending, description="Fetch lifecycle state."
    )
    normalize_status: NormalizeStatus = Field(
        default=NormalizeStatus.pending, description="Normalize lifecycle state."
    )
    decision: SourceDecision | None = Field(
        default=None,
        description="Index outcome — why this source does or does not feed the corpus.",
    )
    decision_by: str | None = Field(
        default=None, description="Which flow recorded the decision."
    )
    decision_reason: str | None = Field(
        default=None, description="Human-readable ground for the decision."
    )


class RepresentationRow(BaseModel):
    """One stored form of a source (pdf / html / xml), keyed by (source_id, repr_kind)."""

    model_config = _STRICT

    source_id: str = Field(description="Owning source.")
    repr_kind: SourceKind = Field(description="Which stored form this is.")
    artifact_key: str = Field(description="Content-addressed store key; already carries the sha.")
    byte_size: int | None = Field(default=None, description="Artifact size in bytes; diagnostic.")


class ChunkReadRow(BaseModel):
    """A chunk as the read side sees it — the flat fields retrieval and synthesis need.

    Distinct from the ingest `ChunkRecord` union: the read side wants one plain
    row to rank and cite, not the typed write-time variants.
    """

    model_config = _STRICT

    doc_id: str = Field(description="Source the chunk belongs to.")
    chunk_id: str = Field(description="Chunk identity within its source.")
    chunk_type: str = Field(description="paragraph / table / caption.")
    heading_str: str | None = Field(default=None, description="Section heading, when known.")
    text: str = Field(description="Chunk prose — the unit ranked and quoted.")
    order_idx: int | None = Field(
        default=None, description="Position within the document; None on pre-context rows."
    )
    structured_data: dict | None = Field(
        default=None, description="Table header + rows, present only for table chunks."
    )
    doc_title: str | None = Field(
        default=None, description="Owning document's human title, when known."
    )


class FactReadRow(BaseModel):
    """A fact as the read side sees it — identity, subject, typed value, when it holds.

    Carries the typed `object` (the number/name/status), the per-type `context`
    (region, year, product …), and the dated `event_date` so an answerer can
    attribute and date a claim from source data rather than re-parsing them out
    of the quote — the read side never blends or computes them.
    """

    model_config = _STRICT

    fact_id: str = Field(description="Fact identity.")
    doc_id: str = Field(description="Source the fact was extracted from.")
    paragraph_id: str = Field(description="Chunk the fact's quote lives in.")
    type: str = Field(description="Fact type label.")
    subject_entity: str | None = Field(default=None, description="Named subject, when typed.")
    subject_topic: str | None = Field(default=None, description="Topical subject, when typed.")
    source_quote: str = Field(description="Verbatim evidence span.")
    evidence_grade: str | None = Field(default=None, description="Source-tier grade, when set.")
    object: FactObject = Field(description="The fact's typed value — quantity, entity, or status.")
    context: dict = Field(default_factory=dict, description="Per-type qualifier slots.")
    event_date: str | None = Field(default=None, description="Instant the fact holds, when dated.")


class EmbeddingRow(BaseModel):
    """One retrieval vector for a chunk or a fact's generated questions.

    The reference is polymorphic: `ref_kind` names the retrieval unit and
    `ref_id` is its chunk_id or fact_id. Holding both units in one table lets a
    question match facts and paragraphs through the same vector space.
    """

    model_config = _STRICT

    ref_kind: Literal["chunk", "fact_question"] = Field(description="Which retrieval unit.")
    doc_id: str = Field(description="Source the referenced unit belongs to.")
    ref_id: str = Field(description="chunk_id or fact_id of the referenced unit.")
    encoder: str = Field(description="Encoder identity the vector was produced under.")
    dim: int = Field(description="Vector dimensionality.")
    vector: tuple[float, ...] = Field(description="The embedding.")
