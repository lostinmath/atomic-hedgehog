"""Closed domain vocabularies — the single authoritative home for the
enumerations that entity validators reference.

Adding a value here is the only edit needed: validators import these
tuples and enums directly. The fact-type set below is a deliberately
generic starter vocabulary; a domain stands up its own closed set the
same way (see the growth note on per-topic object kinds).
"""

from __future__ import annotations

from enum import StrEnum


class FactType(StrEnum):
    """Closed taxonomy of typed atomic facts the extract step produces.

    A closed, pre-declared label set is used rather than open relation
    discovery because guideline-conditioned closed-schema extraction
    raises zero-shot F1 and generalises to unseen inputs without retraining.

    Sainz et al., "GoLLIE: Annotation Guidelines improve Zero-Shot
    Information-Extraction", ICLR 2024 — conditioning an LLM on an explicit,
    code-defined label schema beats open-ended extraction and transfers to
    labels unseen at training time.

    `proposition` is the proposition-primary fact model (Dense-X, Chen et al.
    EMNLP 2024): a self-contained factual SENTENCE drawn from the text, carrying
    its own context — no qualifier slots. Dense-X evidences the RETRIEVAL gain
    of proposition-grained indexing; that it also captures claims a slot schema
    under-fires on is the source project's own observation, not the paper's.
    The primary unit of the write side.
    """

    approval_fact = "approval_fact"
    status_fact = "status_fact"
    category_fact = "category_fact"
    list_price_fact = "list_price_fact"
    market_size_fact = "market_size_fact"
    revenue_fact = "revenue_fact"
    proposition = "proposition"


class TemporalKind(StrEnum):
    """Whether a fact holds timelessly, at an instant, or across an interval.

    A storage discriminator only: it selects which date slots a fact fills
    (none, `event_date`, or `valid_from`/`valid_to`). No interval algebra or
    temporal-graph reasoning is built on it.
    """

    atemporal = "atemporal"
    point = "point"
    interval = "interval"


class ObjectKind(StrEnum):
    """Discriminator for the typed value a fact asserts about its subject.

    A fact's object is not always a number — a claim may name an entity
    (the category a product belongs to), assert a status (approved,
    withdrawn), or resist typing (a verbatim clause). A discriminated union
    over these kinds lets one schema carry numeric and textual facts without a
    nullable-column-per-shape sprawl.

    Sainz et al., "GoLLIE", ICLR 2024 — a code-defined schema, here a tagged
    union, is what the extractor is conditioned on; the tag selects the
    required sub-fields, so the model never emits a number where an entity
    belongs.
    """

    quantity = "quantity"
    entity = "entity"
    status = "status"
    text = "text"


class QuantityModifier(StrEnum):
    """Comparator that qualifies a measured value, kept beside the number.

    A bare number is meaningless without its comparator and unit: "< 30 days"
    and "30 days" are different claims. The modifier is stored as a first-class
    field, never folded into the value string.

    Harper et al., "MeasEval: Counts and Measurements", SemEval-2021 Task 8 —
    a scientific measurement is a structured tuple of quantity, unit, and
    modifier extracted as its own slot; this enum's comparator values are our
    own closed set, not the paper's label inventory.
    """

    exact = "exact"
    approximate = "approximate"
    greater_than = "greater_than"
    less_than = "less_than"
    greater_equal = "greater_equal"
    less_equal = "less_equal"


OBJECT_KINDS_BY_TYPE: dict[FactType, tuple[ObjectKind, ...]] = {
    FactType.approval_fact: (ObjectKind.status, ObjectKind.entity),
    FactType.status_fact: (ObjectKind.status, ObjectKind.text),
    FactType.category_fact: (ObjectKind.entity, ObjectKind.text),
    FactType.list_price_fact: (ObjectKind.quantity,),
    FactType.market_size_fact: (ObjectKind.quantity,),
    FactType.revenue_fact: (ObjectKind.quantity,),
    FactType.proposition: (ObjectKind.text,),
}
"""The object kinds each fact type is permitted to assert. The extractor and the
record validator both consult this so a price fact cannot resolve to a bare
entity, nor a category fact to a bare number."""


REQUIRED_CONTEXT: dict[FactType, tuple[str, ...]] = {
    FactType.approval_fact: ("product", "agency"),
    FactType.status_fact: ("subject",),
    FactType.category_fact: ("category",),
    FactType.list_price_fact: ("product", "region", "as_of_year"),
    FactType.market_size_fact: ("market", "region", "as_of_year"),
    FactType.revenue_fact: ("entity", "region", "as_of_year"),
    FactType.proposition: (),
}
"""Required context qualifiers per fact type. Validated against
`FactRecord.context`; a missing key halts the run so a fact is never stored
stripped of the qualifier that gives it meaning.

Geography must never be blended across jurisdictions and every monetary or
market number must carry its year, so `region` and `as_of_year` are required
slots on every business fact. To avoid the failure mode where forcing a value
makes the model fabricate one, each slot accepts the literal `not_stated` — an
honest gap, surfaced as such, never silently merged into some jurisdiction's
figure. A proposition carries its context inside the sentence, so it requires
no slots."""


class SourceKind(StrEnum):
    """Normalised-form provenance: which source format produced the markdown."""

    html = "html"
    text = "text"
    pdf = "pdf"
    json = "json"
    docx = "docx"
    pptx = "pptx"
    xml = "xml"


class EdgeKind(StrEnum):
    """Structural edge between two chunks of the same document.

    `next` / `previous` are reading-order neighbours; `sibling` links chunks
    that share a subsection heading; `references` links a chunk to a table or
    figure it names.
    """

    next = "next"
    previous = "previous"
    sibling = "sibling"
    references = "references"
