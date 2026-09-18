"""Contract tests for FactRecord — typed object union, context, span, time."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from atomic_hedgehog.core.entities import FactRecord

_QUOTE = "gadget-x was approved by the certifier in December 2023"


def _base(
    fact_type: str,
    *,
    subject_entity: str | None = "gadget-x",
    subject_topic: str | None = None,
    object: dict | None = None,
    context: dict | None = None,
    quote: str = _QUOTE,
    **extra,
) -> dict:
    payload = {
        "fact_id": "abcd1234",
        "doc_id": "test_doc",
        "paragraph_id": "p1",
        "type": fact_type,
        "subject_entity": subject_entity,
        "subject_topic": subject_topic,
        "object": object or {"object_kind": "status", "label": "approved"},
        "context": context or {},
        "source_quote": quote,
        "char_start": 0,
        "char_end": len(quote),
    }
    payload.update(extra)
    return payload


def _approval(**over) -> dict:
    base = _base("approval_fact", context={"product": "gadget-x", "agency": "certifier"})
    base.update(over)
    return base


def test_approval_fact_happy_path() -> None:
    f = FactRecord.model_validate(_approval())
    assert f.type == "approval_fact"
    assert f.subject_entity == "gadget-x"
    assert f.object.object_kind == "status"


def test_approval_fact_missing_required_context_rejected() -> None:
    with pytest.raises(ValidationError, match="missing required context"):
        FactRecord.model_validate(_base("approval_fact", context={"product": "gadget-x"}))


def test_unknown_fact_type_rejected() -> None:
    with pytest.raises(ValidationError):
        FactRecord.model_validate(_base("banana_fact"))


def test_subject_entity_or_topic_required() -> None:
    payload = _approval(subject_entity=None, subject_topic=None)
    with pytest.raises(ValidationError, match="subject_entity or subject_topic"):
        FactRecord.model_validate(payload)


def test_subject_topic_alone_is_valid() -> None:
    f = FactRecord.model_validate(
        _approval(subject_entity=None, subject_topic="product_approval")
    )
    assert f.subject_entity is None
    assert f.subject_topic == "product_approval"


def test_object_kind_forbidden_for_type_rejected() -> None:
    """A list-price fact must assert a quantity, never a bare status."""
    payload = _base(
        "list_price_fact",
        object={"object_kind": "status", "label": "expensive"},
        context={"product": "gadget-x", "region": "US", "as_of_year": "2023"},
    )
    with pytest.raises(ValidationError, match="forbids object_kind"):
        FactRecord.model_validate(payload)


def test_price_fact_quantity_happy_path() -> None:
    f = FactRecord.model_validate(
        _base(
            "list_price_fact",
            object={"object_kind": "quantity", "value": "2200000", "unit_verbatim": "USD"},
            context={"product": "gadget-x", "region": "US", "as_of_year": "2023"},
        )
    )
    assert f.object.value == "2200000"
    assert f.object.modifier == "exact"


def test_price_fact_accepts_not_stated_region_and_year() -> None:
    """`not_stated` is a valid honest gap — the model never fabricates a
    jurisdiction or year to satisfy a required slot."""
    f = FactRecord.model_validate(
        _base(
            "list_price_fact",
            object={"object_kind": "quantity", "value": "2200000"},
            context={
                "product": "gadget-x",
                "region": "not_stated",
                "as_of_year": "not_stated",
            },
        )
    )
    assert f.context["region"] == "not_stated"


def test_price_fact_missing_region_rejected() -> None:
    payload = _base(
        "list_price_fact",
        object={"object_kind": "quantity", "value": "2200000"},
        context={"product": "gadget-x", "as_of_year": "2023"},
    )
    with pytest.raises(ValidationError, match="missing required context"):
        FactRecord.model_validate(payload)


def test_price_fact_missing_product_rejected() -> None:
    payload = _base(
        "list_price_fact",
        object={"object_kind": "quantity", "value": "2200000"},
        context={"currency": "USD"},
    )
    with pytest.raises(ValidationError, match="missing required context"):
        FactRecord.model_validate(payload)


def test_category_fact_entity_object() -> None:
    f = FactRecord.model_validate(
        _base(
            "category_fact",
            subject_entity=None,
            subject_topic="product_line",
            object={
                "object_kind": "entity",
                "name": "industrial robotics",
                "code_system": "NAICS",
            },
            context={"category": "industrial robotics"},
        )
    )
    assert f.object.name == "industrial robotics"


def test_quantity_modifier_kept() -> None:
    f = FactRecord.model_validate(
        _base(
            "list_price_fact",
            object={
                "object_kind": "quantity",
                "value": "30",
                "modifier": "less_than",
                "unit_verbatim": "days",
            },
            context={"product": "gadget-x", "region": "US", "as_of_year": "2023"},
        )
    )
    assert f.object.modifier == "less_than"


def test_temporal_point_requires_event_date() -> None:
    payload = _approval(time={"temporal_kind": "point"})
    with pytest.raises(ValidationError, match="point fact must carry event_date"):
        FactRecord.model_validate(payload)


def test_temporal_point_happy_path() -> None:
    f = FactRecord.model_validate(
        _approval(time={"temporal_kind": "point", "event_date": "2023-12"})
    )
    assert f.time.event_date == "2023-12"


def test_atemporal_with_date_rejected() -> None:
    payload = _approval(time={"temporal_kind": "atemporal", "event_date": "2023-12"})
    with pytest.raises(ValidationError, match="atemporal fact must carry no dates"):
        FactRecord.model_validate(payload)


def test_empty_source_quote_rejected() -> None:
    with pytest.raises(ValidationError, match="at least 1 character"):
        FactRecord.model_validate(_approval(source_quote="", char_start=0, char_end=0))


def test_empty_char_span_rejected() -> None:
    with pytest.raises(ValidationError, match="non-empty"):
        FactRecord.model_validate(_approval(char_start=5, char_end=5))


def test_verify_quote_in_passes() -> None:
    paragraph = "ALPHA " + _QUOTE + " OMEGA"
    start = paragraph.index(_QUOTE)
    f = FactRecord.model_validate(_approval(char_start=start, char_end=start + len(_QUOTE)))
    f.verify_quote_in(paragraph)


def test_verify_quote_in_rejects_offset_mismatch() -> None:
    f = FactRecord.model_validate(_approval())
    with pytest.raises(ValueError, match="does not re-extract"):
        f.verify_quote_in("Some other text without the quote at these offsets")


def test_default_verifier_outcome_is_not_verified() -> None:
    f = FactRecord.model_validate(_approval())
    assert f.verifier_outcome == "not_verified"
