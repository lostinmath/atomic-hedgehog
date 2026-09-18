"""Corpus-store adapter implementing the CorpusStore port for one topic.

A rebuildable read model over the immutable run events: writes are idempotent
so the whole store rebuilds by replaying them. Tables are created by the
connection opener, never here — this adapter only reads and writes rows.
"""

from __future__ import annotations

import json
from collections.abc import Collection
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from atomic_hedgehog.adapters.store.duckdb.connection import open_topic_store
from atomic_hedgehog.adapters.store.duckdb.schema import write_corpus_encoder
from atomic_hedgehog.core.entities import (
    ChunkEdge,
    ChunkReadRow,
    EmbeddingRow,
    FactReadRow,
    RepresentationRow,
    SourceRow,
)

if TYPE_CHECKING:
    from pathlib import Path

    from duckdb import DuckDBPyConnection
    from pydantic import BaseModel

    from atomic_hedgehog.core.entities import (
        ChunkRecord,
        ExternalIdKind,
        FactRecord,
        FactRelationRecord,
        FetchStatus,
    )

_SOURCE_COLS: tuple[str, ...] = (
    "source_id",
    "url",
    "title",
    "url_canonical",
    "external_id_kind",
    "external_id",
    "content_sha256",
    "source_type",
    "extension",
    "discovered_by",
    "discovered_at",
    "fetch_status",
    "normalize_status",
    "decision",
    "decision_by",
    "decision_reason",
)
"""Shared column order so read and write can never drift (shared by the write
and read tuples below)."""
_REPR_COLS: tuple[str, ...] = (
    "source_id",
    "repr_kind",
    "artifact_key",
    "byte_size",
)
_EMB_COLS: tuple[str, ...] = (
    "ref_kind",
    "doc_id",
    "ref_id",
    "encoder",
    "dim",
    "vector",
)
_CHUNK_READ_COLS: tuple[str, ...] = (
    "doc_id",
    "chunk_id",
    "chunk_type",
    "heading_str",
    "text",
    "order_idx",
    "structured_data",
    "doc_title",
)
"""Read-side projection: select order must match the read-row field order."""


_ROWS_PER_COMMIT = 10_000
"""Writes per durable batch. Per-row autocommit pays a WAL flush on every
insert (~120 rows/s on a large fold); batching amortizes it to <0.1% overhead
while keeping crash loss bounded to one batch — the fold is idempotent, so a
re-fold resumes from the committed rows."""


class DuckDbCorpusStore:
    """Corpus store for one topic, backed by its per-topic read model.

    Row writes accumulate into transactions of `_ROWS_PER_COMMIT`; `flush`
    makes the open batch durable and must end every write session. Reads on
    this connection see the open batch, so read-after-write within a fold
    behaves as if unbatched.
    """

    def __init__(self, conn: DuckDBPyConnection) -> None:
        self._conn = conn
        self._batch_open = False
        self._pending = 0
        self._list_cache: dict[tuple, list] = {}
        """Whole-table read results, keyed by (method, args) and cleared on any
        write or delete. The read side asks for the same full projections once
        per question; the corpus is static for the life of a report run, so the
        first scan can serve them all. Callers receive a fresh shallow copy so
        a caller-side sort or append can never corrupt the cache."""

    def flush(self) -> None:
        """Commit the open write batch, making every pending row durable."""
        if self._batch_open:
            self._conn.execute("COMMIT;")
            self._batch_open = False
            self._pending = 0

    def _open_batch(self) -> None:
        if not self._batch_open:
            self._conn.execute("BEGIN TRANSACTION;")
            self._batch_open = True

    def _close_write(self) -> None:
        self._pending += 1
        if self._pending >= _ROWS_PER_COMMIT:
            self.flush()

    def assert_encoder(self, name: str) -> None:
        """Assert the corpus was built with `name`; write it if this is the first fold.

        Raises `CorpusEncoderMismatchError` when the stored encoder differs — vectors
        from different encoders cannot coexist in one corpus.
        """
        write_corpus_encoder(self._conn, name)

    def upsert_source(self, source: SourceRow) -> bool:
        """Insert source; return True if inserted, False if any unique key was already present."""
        params = [_bind(getattr(source, n)) for n in _SOURCE_COLS]
        placeholders = ", ".join(["?"] * len(_SOURCE_COLS))
        self._list_cache.clear()
        self._open_batch()
        result = self._conn.execute(
            f"INSERT INTO sources ({', '.join(_SOURCE_COLS)}) VALUES ({placeholders}) "
            f"ON CONFLICT DO NOTHING RETURNING source_id;",
            params,
        )
        inserted = result.fetchone() is not None
        self._close_write()
        return inserted

    def get_source(self, source_id: str) -> SourceRow | None:
        """The stored source for an id, or nothing when absent."""
        cols = ", ".join(_SOURCE_COLS)
        row = self._conn.execute(
            f"SELECT {cols} FROM sources WHERE source_id = ?;", [source_id]
        ).fetchone()
        return None if row is None else SourceRow(**_zip(_SOURCE_COLS, row))

    def list_sources(self, *, fetch_status: FetchStatus | None = None) -> list[SourceRow]:
        """Sources in the corpus, optionally narrowed to a fetch status."""
        key = ("sources", None if fetch_status is None else fetch_status.value)
        if key in self._list_cache:
            return list(self._list_cache[key])
        cols = ", ".join(_SOURCE_COLS)
        if fetch_status is None:
            rows = self._conn.execute(f"SELECT {cols} FROM sources ORDER BY source_id;").fetchall()
        else:
            rows = self._conn.execute(
                f"SELECT {cols} FROM sources WHERE fetch_status = ? ORDER BY source_id;",
                [fetch_status.value],
            ).fetchall()
        sources = [SourceRow(**_zip(_SOURCE_COLS, r)) for r in rows]
        self._list_cache[key] = sources
        return list(sources)

    def seen(
        self,
        *,
        content_sha256: str | None = None,
        url_canonical: str | None = None,
        external_id_kind: ExternalIdKind | None = None,
        external_id: str | None = None,
    ) -> bool:
        """Whether the corpus already holds a source matching a given dedup key."""
        clauses: list[str] = []
        params: list[str] = []
        if content_sha256 is not None:
            clauses.append("content_sha256 = ?")
            params.append(content_sha256)
        if url_canonical is not None:
            clauses.append("url_canonical = ?")
            params.append(url_canonical)
        if external_id is not None:
            clauses.append("(external_id_kind = ? AND external_id = ?)")
            params.extend([external_id_kind.value if external_id_kind else "", external_id])
        if not clauses:
            msg = "CorpusStore.seen needs at least one dedup key"
            raise ValueError(msg)
        where = " OR ".join(clauses)
        row = self._conn.execute(
            f"SELECT 1 FROM sources WHERE {where} LIMIT 1;", params
        ).fetchone()
        return row is not None

    def upsert_representation(self, representation: RepresentationRow) -> None:
        """Persist one stored form of a source; a re-folded duplicate is ignored."""
        self._upsert(
            "representations", _REPR_COLS, representation, conflict="source_id, repr_kind"
        )

    def list_representations(self, source_id: str) -> list[RepresentationRow]:
        """The stored forms held for a source."""
        cols = ", ".join(_REPR_COLS)
        rows = self._conn.execute(
            f"SELECT {cols} FROM representations WHERE source_id = ? ORDER BY repr_kind;",
            [source_id],
        ).fetchall()
        return [RepresentationRow(**_zip(_REPR_COLS, r)) for r in rows]

    def upsert_chunk(self, chunk: ChunkRecord) -> None:
        """Project one chunk into the corpus; a re-folded duplicate is ignored."""
        self._upsert_values("chunks", _project_chunk(chunk), conflict="source_id, chunk_id")

    def upsert_chunk_edge(self, edge: ChunkEdge) -> None:
        """Project one structural chunk-to-chunk edge; a re-folded duplicate is ignored."""
        self._upsert_values(
            "chunk_edges",
            _project_chunk_edge(edge),
            conflict="doc_id, src_chunk_id, dst_chunk_id, kind",
        )

    def upsert_fact(self, fact: FactRecord) -> None:
        """Project one fact into the corpus; a re-folded duplicate is ignored."""
        self._upsert_values("facts", _project_fact(fact), conflict="fact_id")

    def delete_facts_for_docs(self, doc_ids: Collection[str]) -> None:
        """Drop the given documents' facts and every row derived from them.

        Re-distilling a document mints fresh fact ids (the id hashes the fact
        type, so a re-typed fact is a new row); clearing the document's prior
        facts first turns the fold into a replace, so a superseded fact cannot
        linger beside its replacement. Children fall in foreign-key order —
        relations and the fact vectors before the facts. Chunk vectors are
        untouched; only fact-derived rows are cleared.
        """
        ids = list(doc_ids)
        if not ids:
            return
        self._list_cache.clear()
        marks = ", ".join(["?"] * len(ids))
        owned = f"SELECT fact_id FROM facts WHERE source_id IN ({marks})"
        self._conn.execute(
            f"DELETE FROM relations WHERE src_fact_id IN ({owned}) "
            f"OR dst_fact_id IN ({owned});",
            [*ids, *ids],
        )
        self._conn.execute(
            "DELETE FROM embeddings WHERE ref_kind IN ('fact', 'fact_question') "
            f"AND doc_id IN ({marks});",
            ids,
        )
        self._conn.execute(f"DELETE FROM facts WHERE source_id IN ({marks});", ids)

    def delete_facts_for_chunks(self, chunk_keys: Collection[tuple[str, str]]) -> None:
        """Chunk-grained counterpart of `delete_facts_for_docs`.

        Clears facts whose (source_id, paragraph_id) is in the given set plus
        their derived rows, so a targeted re-distill of a few chunks replaces
        only those — the document's other facts stay. Children fall in
        foreign-key order; only fact-derived vectors are cleared.
        """
        keys = list(chunk_keys)
        if not keys:
            return
        self._list_cache.clear()
        pairs = " OR ".join(["(source_id = ? AND paragraph_id = ?)"] * len(keys))
        flat = [v for key in keys for v in key]
        owned = f"SELECT fact_id FROM facts WHERE {pairs}"
        self._conn.execute(
            f"DELETE FROM relations WHERE src_fact_id IN ({owned}) "
            f"OR dst_fact_id IN ({owned});",
            [*flat, *flat],
        )
        self._conn.execute(
            "DELETE FROM embeddings WHERE ref_kind IN ('fact', 'fact_question') "
            f"AND ref_id IN ({owned});",
            flat,
        )
        self._conn.execute(f"DELETE FROM facts WHERE {pairs};", flat)

    def upsert_relation(self, relation: FactRelationRecord) -> None:
        """Project one fact-to-fact edge; a re-folded duplicate is ignored."""
        self._upsert_values(
            "relations",
            _project_relation(relation),
            conflict="src_fact_id, dst_fact_id, relation_type",
        )

    def upsert_embedding(self, embedding: EmbeddingRow) -> None:
        """Project one retrieval vector; a re-folded duplicate is ignored."""
        self._upsert(
            "embeddings", _EMB_COLS, embedding, conflict="ref_kind, doc_id, ref_id, encoder"
        )

    def list_embeddings(self, *, ref_kind: str, encoder: str) -> list[EmbeddingRow]:
        """Every stored vector of one unit kind under one encoder — the retrieval index."""
        key = ("embeddings", ref_kind, encoder)
        if key in self._list_cache:
            return list(self._list_cache[key])
        cols = ", ".join(_EMB_COLS)
        rows = self._conn.execute(
            f"SELECT {cols} FROM embeddings WHERE ref_kind = ? AND encoder = ? ORDER BY ref_id;",
            [ref_kind, encoder],
        ).fetchall()
        embeddings = [EmbeddingRow(**_zip(_EMB_COLS, r)) for r in rows]
        self._list_cache[key] = embeddings
        return list(embeddings)

    def list_chunks(self) -> list[ChunkReadRow]:
        """Every chunk in the corpus as a flat read row — the candidates retrieval ranks.

        Carries the chunk's structural context too — document position, table
        grid, owning title — so a distill over the corpus sees the same shape a
        first-pass distill saw, not a flattened paragraph.
        """
        key = ("chunks",)
        if key in self._list_cache:
            return list(self._list_cache[key])
        rows = self._conn.execute(
            "SELECT c.source_id, c.chunk_id, c.chunk_type, c.heading_str, c.text, "
            "c.order_idx, c.structured_data, s.title "
            "FROM chunks c LEFT JOIN sources s ON s.source_id = c.source_id "
            "ORDER BY c.source_id, c.chunk_id;"
        ).fetchall()
        chunks = [_chunk_read_row(r) for r in rows]
        self._list_cache[key] = chunks
        return list(chunks)

    def list_facts(self) -> list[FactReadRow]:
        """Every fact as a read row — identity, subject, quote, grade, value, context, date."""
        key = ("facts",)
        if key in self._list_cache:
            return list(self._list_cache[key])
        rows = self._conn.execute(
            "SELECT fact_id, source_id, paragraph_id, type, subject_entity, subject_topic, "
            "source_quote, evidence_grade, object, context, event_date "
            "FROM facts ORDER BY fact_id;"
        ).fetchall()
        facts = [_fact_read_row(r) for r in rows]
        self._list_cache[key] = facts
        return list(facts)

    def list_chunk_edges(self, *, doc_chunk_pairs: list[tuple[str, str]]) -> list[ChunkEdge]:
        """Structural edges from the given (doc_id, src_chunk_id) seed pairs."""
        if not doc_chunk_pairs:
            return []
        seeds_sql = " UNION ALL ".join(
            "SELECT ? AS doc_id, ? AS src_chunk_id" for _ in doc_chunk_pairs
        )
        params = [v for pair in doc_chunk_pairs for v in pair]
        rows = self._conn.execute(
            f"SELECT e.doc_id, e.src_chunk_id, e.dst_chunk_id, e.kind "
            f"FROM chunk_edges e "
            f"JOIN ({seeds_sql}) seeds USING (doc_id, src_chunk_id) "
            f"ORDER BY e.doc_id, e.src_chunk_id, e.kind;",
            params,
        ).fetchall()
        return [
            ChunkEdge(doc_id=r[0], src_chunk_id=r[1], dst_chunk_id=r[2], kind=r[3]) for r in rows
        ]

    def _upsert_values(self, table: str, values: dict, *, conflict: str) -> None:
        self._insert_or_ignore(table, tuple(values), [_bind(v) for v in values.values()], conflict)

    def _upsert(self, table: str, cols: tuple[str, ...], row: BaseModel, *, conflict: str) -> None:
        self._insert_or_ignore(table, cols, [_bind(getattr(row, n)) for n in cols], conflict)

    def _insert_or_ignore(
        self, table: str, cols: tuple[str, ...], params: list, conflict: str | None
    ) -> None:
        """Insert a row, ignoring it when its key is already present (first-write-wins).

        `conflict=None` catches any unique constraint violation (e.g. sources has
        both a source_id PK and a content_sha256 unique constraint). DuckDB forbids
        updating a row referenced by a foreign key, so the projection accumulates
        rather than mutates in place.
        """
        placeholders = ", ".join(["?"] * len(cols))
        on_conflict = f"({conflict})" if conflict is not None else ""
        self._list_cache.clear()
        self._open_batch()
        self._conn.execute(
            f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders}) "
            f"ON CONFLICT {on_conflict} DO NOTHING;",
            params,
        )
        self._close_write()


def _project_chunk(chunk: ChunkRecord) -> dict:
    """Flatten a chunk onto its columns; a document's id is the chunk's source id."""
    values: dict = {
        "source_id": chunk.doc_id,
        "chunk_id": chunk.chunk_id,
        "order_idx": chunk.order_idx,
        "heading_str": chunk.heading_str,
        "chunk_type": chunk.chunk_type,
        "text": chunk.text,
        "char_count": chunk.char_count,
    }
    structured = getattr(chunk, "structured_data", None)
    if structured is not None:
        values["structured_data"] = json.dumps(structured)
    return values


def _project_chunk_edge(edge: ChunkEdge) -> dict:
    return {
        "doc_id": edge.doc_id,
        "src_chunk_id": edge.src_chunk_id,
        "dst_chunk_id": edge.dst_chunk_id,
        "kind": edge.kind,
    }


def _chunk_read_row(row: tuple) -> ChunkReadRow:
    """Rebuild a chunk read row, parsing the stored table grid back from JSON."""
    values = _zip(_CHUNK_READ_COLS, row)
    raw = values["structured_data"]
    if raw is not None:
        values["structured_data"] = json.loads(raw)
    return ChunkReadRow(**values)


def _fact_read_row(row: tuple) -> FactReadRow:
    """Rebuild a read row, parsing the stored typed value and context back from JSON."""
    (fact_id, doc_id, paragraph_id, type_, subject_entity, subject_topic, source_quote,
     evidence_grade, object_json, context_json, event_date) = row
    return FactReadRow(
        fact_id=fact_id,
        doc_id=doc_id,
        paragraph_id=paragraph_id,
        type=type_,
        subject_entity=subject_entity,
        subject_topic=subject_topic,
        source_quote=source_quote,
        evidence_grade=evidence_grade,
        object=json.loads(object_json),
        context=json.loads(context_json) if context_json else {},
        event_date=event_date,
    )


def _naive_utc(value: datetime | None) -> datetime | None:
    """Normalize a timestamp to naive UTC for a TIMESTAMP column.

    The store binds a timezone-aware value through the host's local zone, so an
    aware timestamp would land shifted by whatever offset the box happens to
    run in. Converting to UTC and dropping the zone here makes the stored value
    machine-independent; the store-wide convention is that TIMESTAMP columns
    hold UTC.
    """
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def _project_fact(fact: FactRecord) -> dict:
    """Flatten a fact onto its columns: the union object and bitemporal span split out."""
    return {
        "fact_id": fact.fact_id,
        "source_id": fact.doc_id,
        "paragraph_id": fact.paragraph_id,
        "type": fact.type,
        "evidence_rationale": fact.evidence_rationale,
        "subject_entity": fact.subject_entity,
        "subject_topic": fact.subject_topic,
        "object_kind": fact.object.object_kind,
        "object": fact.object.model_dump_json(),
        "context": json.dumps(fact.context),
        "temporal_kind": fact.time.temporal_kind,
        "event_date": fact.time.event_date,
        "valid_from": fact.time.valid_from,
        "valid_to": fact.time.valid_to,
        "source_quote": fact.source_quote,
        "char_start": fact.char_start,
        "char_end": fact.char_end,
        "evidence_grade": fact.evidence_grade,
        "verifier_outcome": fact.verifier_outcome,
        "extract_run_id": fact.extract_run_id,
        "extract_at": _naive_utc(fact.extract_at),
        "extract_model": fact.extract_model,
        "verified_by": fact.verified_by,
    }


def _project_relation(relation: FactRelationRecord) -> dict:
    return {
        "src_fact_id": relation.src_fact_id,
        "dst_fact_id": relation.dst_fact_id,
        "relation_type": relation.relation_type,
        "confidence": relation.confidence,
        "classifier": relation.classifier,
        "nli_probs": None if relation.nli_probs is None else json.dumps(list(relation.nli_probs)),
    }


def _zip(cols: tuple[str, ...], row: tuple) -> dict:
    return dict(zip(cols, row, strict=True))


def _bind(value: object) -> object:
    """Coerce enum/tuple parameters into the store's scalar/array binding; else pass through."""
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, tuple):
        return list(value)
    return value


def build_duckdb_corpus_store(*, topic_id: str, data_root: Path) -> DuckDbCorpusStore:
    """The corpus store for one topic — the config-selected topic id."""
    return DuckDbCorpusStore(conn=open_topic_store(topic_id=topic_id, data_root=data_root))
