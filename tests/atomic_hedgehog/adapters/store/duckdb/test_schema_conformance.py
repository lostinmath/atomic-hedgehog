"""Guard the hand-written DDL against the entity classes it projects.

The schema is maintained by hand, not generated, so the entity models and the
table columns are two sources of truth that can silently drift. Each projected
entity field is mapped here to the column(s) that carry it; the test fails loud
when a field has no mapping (a new field nobody added a column for) or when a
mapped column is missing from the live schema. Database-only columns — run
provenance, surrogate keys — are allowed to exist without an entity field.
"""

from __future__ import annotations

import duckdb
import pytest

from atomic_hedgehog.adapters.store.duckdb.schema import apply_schema
from atomic_hedgehog.core.entities import (
    CaptionChunk,
    ChunkEdge,
    FactRecord,
    FactRelationRecord,
    ParagraphChunk,
    TableChunk,
)

_CHUNK_FIELDS = (
    set(ParagraphChunk.model_fields)
    | set(TableChunk.model_fields)
    | set(CaptionChunk.model_fields)
)

_PROJECTIONS: dict[str, tuple[set[str], dict[str, tuple[str, ...]]]] = {
    "chunks": (
        _CHUNK_FIELDS,
        {
            "doc_id": ("source_id",),
            "chunk_id": ("chunk_id",),
            "order_idx": ("order_idx",),
            "heading_str": ("heading_str",),
            "text": ("text",),
            "char_count": ("char_count",),
            "chunk_type": ("chunk_type",),
            "structured_data": ("structured_data",),
        },
    ),
    "chunk_edges": (
        set(ChunkEdge.model_fields),
        {
            "doc_id": ("doc_id",),
            "src_chunk_id": ("src_chunk_id",),
            "dst_chunk_id": ("dst_chunk_id",),
            "kind": ("kind",),
        },
    ),
    "facts": (
        set(FactRecord.model_fields),
        {
            "fact_id": ("fact_id",),
            "doc_id": ("source_id",),
            "paragraph_id": ("paragraph_id",),
            "type": ("type",),
            "evidence_rationale": ("evidence_rationale",),
            "subject_entity": ("subject_entity",),
            "subject_topic": ("subject_topic",),
            "object": ("object_kind", "object"),
            "context": ("context",),
            "time": ("temporal_kind", "event_date", "valid_from", "valid_to"),
            "source_quote": ("source_quote",),
            "char_start": ("char_start",),
            "char_end": ("char_end",),
            "evidence_grade": ("evidence_grade",),
            "verifier_outcome": ("verifier_outcome",),
            "extract_model": ("extract_model",),
            "extract_run_id": ("extract_run_id",),
            "extract_at": ("extract_at",),
            "verified_by": ("verified_by",),
        },
    ),
    "relations": (
        set(FactRelationRecord.model_fields),
        {
            "src_fact_id": ("src_fact_id",),
            "dst_fact_id": ("dst_fact_id",),
            "relation_type": ("relation_type",),
            "classifier": ("classifier",),
            "confidence": ("confidence",),
            "nli_probs": ("nli_probs",),
        },
    ),
}
"""table -> (entity fields, {entity field: columns that carry it}). A field whose
value is split across several columns (a union object, a bitemporal interval)
lists them all."""


def _columns(conn: duckdb.DuckDBPyConnection, table: str) -> set[str]:
    rows = conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = ?",
        [table],
    ).fetchall()
    return {name for (name,) in rows}


@pytest.fixture
def schema_conn() -> duckdb.DuckDBPyConnection:
    conn = duckdb.connect(":memory:")
    apply_schema(conn)
    return conn


@pytest.mark.parametrize("table", sorted(_PROJECTIONS))
def test_every_entity_field_is_mapped(table: str) -> None:
    fields, mapping = _PROJECTIONS[table]
    unmapped = fields - set(mapping)
    assert not unmapped, f"{table}: entity fields with no column mapping: {sorted(unmapped)}"


@pytest.mark.parametrize("table", sorted(_PROJECTIONS))
def test_mapped_columns_exist(
    table: str, schema_conn: duckdb.DuckDBPyConnection
) -> None:
    _fields, mapping = _PROJECTIONS[table]
    live = _columns(schema_conn, table)
    expected = {col for cols in mapping.values() for col in cols}
    missing = expected - live
    assert not missing, f"{table}: mapped columns absent from schema: {sorted(missing)}"
