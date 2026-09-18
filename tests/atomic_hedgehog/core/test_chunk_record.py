"""Contract tests for ChunkRecord discriminated union."""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from atomic_hedgehog.core.entities import CaptionChunk, ChunkRecord, ParagraphChunk, TableChunk

ChunkAdapter = TypeAdapter(ChunkRecord)


def _base() -> dict:
    return {
        "doc_id": "test_doc",
        "chunk_id": "p1",
        "order_idx": 0,
        "heading_str": "Methods",
        "text": "First paragraph of methods.",
        "char_count": 27,
    }


def test_paragraph_chunk_round_trips() -> None:
    obj = ChunkAdapter.validate_python({**_base(), "chunk_type": "paragraph"})
    assert isinstance(obj, ParagraphChunk)
    assert obj.text == "First paragraph of methods."


def test_table_chunk_requires_structured_data() -> None:
    payload = {**_base(), "chunk_id": "t1", "chunk_type": "table"}
    with pytest.raises(ValidationError, match="structured_data"):
        ChunkAdapter.validate_python(payload)


def test_table_chunk_structured_data_must_have_header_and_rows() -> None:
    payload = {
        **_base(),
        "chunk_id": "t1",
        "chunk_type": "table",
        "structured_data": {"rows": [["a"]]},
    }
    with pytest.raises(ValidationError, match="header"):
        ChunkAdapter.validate_python(payload)


def test_table_chunk_accepts_well_formed_payload() -> None:
    payload = {
        **_base(),
        "chunk_id": "t1",
        "chunk_type": "table",
        "structured_data": {"header": ["Product", "Price"], "rows": [["gadget-x", "2.2M"]]},
    }
    obj = ChunkAdapter.validate_python(payload)
    assert isinstance(obj, TableChunk)
    assert obj.structured_data["header"] == ["Product", "Price"]


def test_caption_chunk() -> None:
    payload = {
        **_base(),
        "chunk_id": "c1",
        "chunk_type": "caption",
        "text": "Schematic of the assembly workflow.",
    }
    obj = ChunkAdapter.validate_python(payload)
    assert isinstance(obj, CaptionChunk)


def test_unknown_chunk_type_rejected() -> None:
    with pytest.raises(ValidationError):
        ChunkAdapter.validate_python({**_base(), "chunk_type": "footnote"})


def test_empty_text_rejected() -> None:
    with pytest.raises(ValidationError, match="at least 1 character"):
        ChunkAdapter.validate_python({**_base(), "chunk_type": "paragraph", "text": ""})


def test_extra_fields_rejected() -> None:
    with pytest.raises(ValidationError, match=r"[Ee]xtra"):
        ChunkAdapter.validate_python({**_base(), "chunk_type": "paragraph", "stowaway": "x"})
