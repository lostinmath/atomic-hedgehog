"""Contract tests for FactRelationRecord."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from atomic_hedgehog.core.entities import FactRelationRecord


def _rules_edge(**overrides) -> dict:
    base = {
        "src_fact_id": "f1",
        "dst_fact_id": "f2",
        "relation_type": "supports",
        "classifier": "rules",
        "confidence": 1.0,
    }
    base.update(overrides)
    return base


def test_rules_edge_happy_path() -> None:
    e = FactRelationRecord.model_validate(_rules_edge())
    assert e.classifier == "rules"
    assert e.nli_probs is None


def test_nli_edge_requires_three_probs() -> None:
    with pytest.raises(ValidationError, match=r"length 3|tuple_size|too_short|Field required"):
        FactRelationRecord.model_validate(
            _rules_edge(classifier="nli", confidence=0.85, nli_probs=[0.9, 0.1])
        )


def test_nli_edge_with_three_probs_accepted() -> None:
    e = FactRelationRecord.model_validate(
        _rules_edge(
            classifier="nli",
            relation_type="contradicts_genuine",
            confidence=0.85,
            nli_probs=[0.9, 0.05, 0.05],
        )
    )
    assert e.nli_probs == (0.9, 0.05, 0.05)


def test_nli_probs_must_be_in_unit_interval() -> None:
    with pytest.raises(ValidationError, match="\\[0, 1\\]"):
        FactRelationRecord.model_validate(
            _rules_edge(classifier="nli", confidence=0.85, nli_probs=[1.5, 0.0, 0.0])
        )


def test_nli_probs_disallowed_when_classifier_not_nli() -> None:
    with pytest.raises(ValidationError, match="only allowed when classifier='nli'"):
        FactRelationRecord.model_validate(
            _rules_edge(classifier="rules", nli_probs=[0.5, 0.4, 0.1])
        )


def test_rule_same_entity_must_match_relation_type() -> None:
    with pytest.raises(ValidationError, match="same_entity"):
        FactRelationRecord.model_validate(
            _rules_edge(classifier="rule_same_entity", relation_type="supports")
        )


def test_unknown_relation_type_rejected() -> None:
    with pytest.raises(ValidationError):
        FactRelationRecord.model_validate(_rules_edge(relation_type="orthogonal"))


def test_unknown_classifier_rejected() -> None:
    with pytest.raises(ValidationError):
        FactRelationRecord.model_validate(_rules_edge(classifier="vibes"))


def test_confidence_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        FactRelationRecord.model_validate(_rules_edge(confidence=1.5))
