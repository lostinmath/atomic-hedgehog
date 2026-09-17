"""Tests for the structured report contract — grounding invariants + block union."""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from atomic_hedgehog.core.report import (
    Cell,
    KvBlock,
    KvField,
    QuestionReport,
    ReportBlock,
    TableBlock,
    TableColumn,
    TableRow,
    TextBlock,
)

_BLOCK = TypeAdapter(ReportBlock)


def test_non_gap_cell_requires_value_and_citation() -> None:
    with pytest.raises(ValidationError):
        Cell(value=None)
    with pytest.raises(ValidationError):
        Cell(value=42, cite_ids=())


def test_gap_cell_needs_neither() -> None:
    cell = Cell(is_gap=True, gap_reason="paywalled")
    assert cell.is_gap and cell.value is None


def test_cell_carries_unit_and_year() -> None:
    cell = Cell(value=3.7e9, unit="USD", as_of="2031", cite_ids=("c1",))
    assert (cell.unit, cell.as_of) == ("USD", "2031")


def test_block_union_discriminates_by_type() -> None:
    table = _BLOCK.validate_python(
        {
            "block_id": "b1",
            "block_type": "table",
            "title": "Certified suppliers",
            "columns": [{"id": "agency", "label": "Agency", "data_type": "string"}],
            "rows": [
                {"row_id": "r1", "cells": {"agency": {"value": "Acme", "cite_ids": ["c1"]}}}
            ],
        }
    )
    assert isinstance(table, TableBlock)
    assert table.rows[0].cells["agency"].value == "Acme"


def test_kv_and_text_blocks() -> None:
    kv = KvBlock(
        block_id="b2",
        title="Market",
        fields=(
            KvField(key="tam", label="TAM", cell=Cell(value=6.8e9, unit="USD", cite_ids=("c1",))),
        ),
    )
    assert kv.fields[0].cell.value == 6.8e9
    text = TextBlock(block_id="b3", title="Note", value="short", cite_ids=("c1",))
    assert text.block_type == "text"


def test_question_report_assembles() -> None:
    report = QuestionReport(
        question_id="Q_002",
        blocks=(
            TableBlock(
                block_id="b1",
                title="Pricing",
                columns=(TableColumn(id="price", label="List price", data_type="currency_usd"),),
                rows=(
                    TableRow(
                        row_id="widget_max",
                        cells={
                            "price": Cell(
                                value=2200000, unit="USD", as_of="2024", cite_ids=("c1",)
                            )
                        },
                    ),
                ),
            ),
        ),
    )
    assert report.blocks[0].rows[0].cells["price"].as_of == "2024"
