"""Contract tests for the DuckDB corpus store + the CorpusStore port."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest

from atomic_hedgehog.adapters.store.duckdb.connection import topic_store_path
from atomic_hedgehog.adapters.store.duckdb.store import build_duckdb_corpus_store
from atomic_hedgehog.core.entities import (
    ChunkEdge,
    ChunkReadRow,
    EmbeddingRow,
    ExternalIdKind,
    FactReadRow,
    FactRecord,
    FactRelationRecord,
    FetchStatus,
    ParagraphChunk,
    RepresentationRow,
    SourceKind,
    SourceRow,
    StatusObject,
    TableChunk,
)
from atomic_hedgehog.core.ports import CorpusStore


def _source(source_id: str, **over: object) -> SourceRow:
    base = {
        "source_id": source_id,
        "url": f"https://example.org/{source_id}",
        "source_type": "manual_url",
        "discovered_by": "manual_url_list",
    }
    return SourceRow(**{**base, **over})


def _chunk(source_id: str, chunk_id: str, *, text: str = "a passage") -> ParagraphChunk:
    return ParagraphChunk(
        doc_id=source_id, chunk_id=chunk_id, order_idx=0, text=text, char_count=len(text)
    )


def _fact(fact_id: str, source_id: str, chunk_id: str, *, subject: str = "gadget-x") -> FactRecord:
    quote = "a grounded claim"
    return FactRecord(
        fact_id=fact_id,
        doc_id=source_id,
        paragraph_id=chunk_id,
        type="status_fact",
        subject_entity=subject,
        object=StatusObject(label="approved"),
        context={"subject": subject},
        source_quote=quote,
        char_start=0,
        char_end=len(quote),
    )


class FakeCorpusStore:
    """In-memory CorpusStore for flow tests — no DuckDB."""

    def __init__(self) -> None:
        self._sources: dict[str, SourceRow] = {}
        self._reps: dict[tuple[str, str], RepresentationRow] = {}
        self._chunks: dict[tuple[str, str], object] = {}
        self._chunk_edges: dict[tuple[str, str, str, str], ChunkEdge] = {}
        self._facts: dict[str, FactRecord] = {}
        self._relations: dict[tuple[str, str, str], FactRelationRecord] = {}
        self._embeddings: dict[tuple[str, str, str, str], EmbeddingRow] = {}

    def assert_encoder(self, name: str) -> None: ...

    def flush(self) -> None: ...

    def upsert_source(self, source: SourceRow) -> bool:
        already = source.source_id in self._sources
        self._sources[source.source_id] = source
        return not already

    def get_source(self, source_id: str) -> SourceRow | None:
        return self._sources.get(source_id)

    def list_sources(self, *, fetch_status: FetchStatus | None = None) -> list[SourceRow]:
        rows = [self._sources[k] for k in sorted(self._sources)]
        return [r for r in rows if fetch_status is None or r.fetch_status == fetch_status]

    def seen(
        self, *, content_sha256=None, url_canonical=None, external_id_kind=None, external_id=None
    ) -> bool:
        if content_sha256 is None and url_canonical is None and external_id is None:
            msg = "CorpusStore.seen needs at least one dedup key"
            raise ValueError(msg)
        for s in self._sources.values():
            if content_sha256 is not None and s.content_sha256 == content_sha256:
                return True
            if url_canonical is not None and s.url_canonical == url_canonical:
                return True
            if external_id is not None and (s.external_id_kind, s.external_id) == (
                external_id_kind,
                external_id,
            ):
                return True
        return False

    def upsert_representation(self, representation: RepresentationRow) -> None:
        self._reps[representation.source_id, representation.repr_kind] = representation

    def list_representations(self, source_id: str) -> list[RepresentationRow]:
        return [r for (sid, _), r in sorted(self._reps.items()) if sid == source_id]

    def upsert_chunk(self, chunk: object) -> None:
        self._chunks[chunk.doc_id, chunk.chunk_id] = chunk

    def upsert_chunk_edge(self, edge: ChunkEdge) -> None:
        self._chunk_edges[edge.doc_id, edge.src_chunk_id, edge.dst_chunk_id, edge.kind] = edge

    def upsert_fact(self, fact: FactRecord) -> None:
        self._facts[fact.fact_id] = fact

    def delete_facts_for_docs(self, doc_ids) -> None:
        docs = set(doc_ids)
        gone = {fid for fid, f in self._facts.items() if f.doc_id in docs}
        self._facts = {fid: f for fid, f in self._facts.items() if fid not in gone}
        self._relations = {
            k: r for k, r in self._relations.items()
            if r.src_fact_id not in gone and r.dst_fact_id not in gone
        }
        self._embeddings = {
            k: e for k, e in self._embeddings.items()
            if not (e.ref_kind in ("fact", "fact_question") and e.doc_id in docs)
        }

    def delete_facts_for_chunks(self, chunk_keys) -> None:
        keys = set(chunk_keys)
        gone = {fid for fid, f in self._facts.items() if (f.doc_id, f.paragraph_id) in keys}
        self._facts = {fid: f for fid, f in self._facts.items() if fid not in gone}
        self._relations = {
            k: r for k, r in self._relations.items()
            if r.src_fact_id not in gone and r.dst_fact_id not in gone
        }
        self._embeddings = {
            k: e for k, e in self._embeddings.items()
            if not (e.ref_kind in ("fact", "fact_question") and e.ref_id in gone)
        }

    def upsert_relation(self, relation: FactRelationRecord) -> None:
        self._relations[
            relation.src_fact_id, relation.dst_fact_id, relation.relation_type
        ] = relation

    def upsert_embedding(self, embedding: EmbeddingRow) -> None:
        key = (embedding.ref_kind, embedding.doc_id, embedding.ref_id, embedding.encoder)
        self._embeddings.setdefault(key, embedding)

    def list_embeddings(self, *, ref_kind: str, encoder: str) -> list[EmbeddingRow]:
        return [
            e
            for (rk, _, _, enc), e in sorted(self._embeddings.items())
            if rk == ref_kind and enc == encoder
        ]

    def list_chunks(self) -> list[ChunkReadRow]:
        return [
            ChunkReadRow(
                doc_id=c.doc_id,
                chunk_id=c.chunk_id,
                chunk_type=c.chunk_type,
                heading_str=c.heading_str,
                text=c.text,
                order_idx=c.order_idx,
                structured_data=getattr(c, "structured_data", None),
                doc_title=None,
            )
            for _, c in sorted(self._chunks.items())
        ]

    def list_facts(self) -> list[FactReadRow]:
        return [
            FactReadRow(
                fact_id=f.fact_id,
                doc_id=f.doc_id,
                paragraph_id=f.paragraph_id,
                type=f.type,
                subject_entity=f.subject_entity,
                subject_topic=f.subject_topic,
                source_quote=f.source_quote,
                evidence_grade=f.evidence_grade,
                object=f.object,
                context=f.context,
                event_date=f.time.event_date,
            )
            for _, f in sorted(self._facts.items())
        ]

    def list_chunk_edges(self, *, doc_chunk_pairs: list[tuple[str, str]]) -> list[ChunkEdge]:
        pairs_set = set(doc_chunk_pairs)
        return [
            edge
            for (doc_id, src, _dst, _kind), edge in sorted(self._chunk_edges.items())
            if (doc_id, src) in pairs_set
        ]


def test_topic_store_path_is_per_topic(tmp_path: Path) -> None:
    """Distinct topics resolve to distinct DB files."""
    assert topic_store_path(topic_id="beta", data_root=tmp_path) != topic_store_path(
        topic_id="alpha", data_root=tmp_path
    )


def test_both_stores_satisfy_the_port(tmp_path: Path) -> None:
    """The DuckDB adapter and the in-memory fake both implement CorpusStore."""
    assert isinstance(build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path), CorpusStore)
    assert isinstance(FakeCorpusStore(), CorpusStore)


def test_upsert_then_get_roundtrips(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1", content_sha256="a" * 64, fetch_status=FetchStatus.fetched))
    got = store.get_source("S1")
    assert got is not None
    assert got.fetch_status is FetchStatus.fetched
    assert store.get_source("missing") is None


def test_upsert_is_first_write_wins(tmp_path: Path) -> None:
    """Accumulate / insert-or-ignore: a re-folded source keeps the first record."""
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1", fetch_status=FetchStatus.pending))
    store.upsert_source(_source("S1", fetch_status=FetchStatus.fetched))
    assert len(store.list_sources()) == 1
    assert store.get_source("S1").fetch_status is FetchStatus.pending


def test_topics_are_isolated(tmp_path: Path) -> None:
    build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path).upsert_source(_source("S1"))
    beta = build_duckdb_corpus_store(topic_id="beta", data_root=tmp_path)
    assert beta.get_source("S1") is None
    assert beta.list_sources() == []


def test_seen_dedup_by_each_tier(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(
        _source(
            "S1",
            content_sha256="a" * 64,
            url_canonical="https://example.org/s1",
            external_id_kind=ExternalIdKind.doi,
            external_id="10.1000/x123",
        )
    )
    assert store.seen(content_sha256="a" * 64)
    assert store.seen(url_canonical="https://example.org/s1")
    assert store.seen(external_id_kind=ExternalIdKind.doi, external_id="10.1000/x123")
    assert not store.seen(content_sha256="b" * 64)
    assert not store.seen(external_id_kind=ExternalIdKind.doi, external_id="10.1000/x999")


def test_seen_without_a_key_raises(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    with pytest.raises(ValueError, match="at least one dedup key"):
        store.seen()


def test_list_sources_filters_by_fetch_status(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1", fetch_status=FetchStatus.fetched))
    store.upsert_source(_source("S2", fetch_status=FetchStatus.pending))
    fetched = store.list_sources(fetch_status=FetchStatus.fetched)
    assert [s.source_id for s in fetched] == ["S1"]
    assert len(store.list_sources()) == 2


def test_representations_upsert_and_list(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_representation(
        RepresentationRow(source_id="S1", repr_kind=SourceKind.pdf, artifact_key="k/pdf")
    )
    store.upsert_representation(
        RepresentationRow(source_id="S1", repr_kind=SourceKind.html, artifact_key="k/html")
    )
    reps = store.list_representations("S1")
    assert {r.repr_kind for r in reps} == {SourceKind.pdf, SourceKind.html}


def test_chunk_upsert_roundtrips(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1", text="hello world"))
    row = store._conn.execute(
        "SELECT source_id, chunk_type, text FROM chunks WHERE chunk_id = 'c1';"
    ).fetchone()
    assert row == ("S1", "paragraph", "hello world")


def test_list_chunks_carries_structure_and_title(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1", title="Widget Co FY2025 annual report"))
    grid = {"header": ["Product", "Revenue"], "rows": [["Widget", "115,800"]]}
    store.upsert_chunk(
        TableChunk(
            doc_id="S1",
            chunk_id="c1",
            order_idx=3,
            text="Widget | 115,800",
            char_count=16,
            structured_data=grid,
        )
    )
    row = store.list_chunks()[0]
    assert row.chunk_type == "table"
    assert row.order_idx == 3
    assert row.structured_data == grid
    assert row.doc_title == "Widget Co FY2025 annual report"


def test_chunk_edge_upsert_roundtrips(tmp_path: Path) -> None:
    """Edge writes are idempotent on the full-PK row."""
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_chunk(_chunk("S1", "c2"))
    edge = ChunkEdge(doc_id="S1", src_chunk_id="c1", dst_chunk_id="c2", kind="next")
    store.upsert_chunk_edge(edge)
    store.upsert_chunk_edge(edge)
    (count,) = store._conn.execute("SELECT count(*) FROM chunk_edges;").fetchone()
    assert count == 1


def test_list_chunk_edges_returns_matching_seeds(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    for cid in ("c1", "c2", "c3"):
        store.upsert_chunk(_chunk("S1", cid))
    store.upsert_chunk_edge(
        ChunkEdge(doc_id="S1", src_chunk_id="c1", dst_chunk_id="c2", kind="next")
    )
    store.upsert_chunk_edge(
        ChunkEdge(doc_id="S1", src_chunk_id="c2", dst_chunk_id="c3", kind="sibling")
    )

    edges = store.list_chunk_edges(doc_chunk_pairs=[("S1", "c1")])
    assert len(edges) == 1
    assert edges[0].dst_chunk_id == "c2"
    assert edges[0].kind == "next"

    all_edges = store.list_chunk_edges(doc_chunk_pairs=[("S1", "c1"), ("S1", "c2")])
    assert len(all_edges) == 2

    assert store.list_chunk_edges(doc_chunk_pairs=[]) == []
    assert store.list_chunk_edges(doc_chunk_pairs=[("S1", "c3")]) == []


def test_fake_corpus_store_list_chunk_edges() -> None:
    fake = FakeCorpusStore()
    fake.upsert_chunk_edge(
        ChunkEdge(doc_id="D1", src_chunk_id="c1", dst_chunk_id="c2", kind="next")
    )
    fake.upsert_chunk_edge(
        ChunkEdge(doc_id="D1", src_chunk_id="c2", dst_chunk_id="c3", kind="sibling")
    )

    edges = fake.list_chunk_edges(doc_chunk_pairs=[("D1", "c1")])
    assert len(edges) == 1 and edges[0].dst_chunk_id == "c2"
    assert fake.list_chunk_edges(doc_chunk_pairs=[]) == []


def test_fact_upsert_splits_object_and_time(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    row = store._conn.execute(
        "SELECT source_id, object_kind, temporal_kind, object->>'label' "
        "FROM facts WHERE fact_id = 'f1';"
    ).fetchone()
    assert row == ("S1", "status", "atemporal", "approved")


def test_fact_upsert_keeps_provenance_stamp(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    stamped = _fact("f1", "S1", "c1").model_copy(
        update={
            "extract_model": "qwen2_5_7b_instruct_awq",
            "extract_run_id": "run-42",
            "extract_at": datetime(2026, 8, 30, 12, 0, tzinfo=UTC),
            "verified_by": "agent_tier2",
        }
    )
    store.upsert_fact(stamped)
    row = store._conn.execute(
        "SELECT extract_model, extract_run_id, extract_at, verified_by "
        "FROM facts WHERE fact_id = 'f1';"
    ).fetchone()
    assert row[0] == "qwen2_5_7b_instruct_awq"
    assert row[1] == "run-42"
    assert row[2] == datetime(2026, 8, 30, 12, 0)
    assert row[3] == "agent_tier2"


def test_relation_upsert_keeps_nli_probs(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    store.upsert_fact(_fact("f2", "S1", "c1"))
    store.upsert_relation(
        FactRelationRecord(
            src_fact_id="f1",
            dst_fact_id="f2",
            relation_type="supports",
            classifier="nli",
            confidence=0.9,
            nli_probs=(0.9, 0.05, 0.05),
        )
    )
    (probs,) = store._conn.execute("SELECT nli_probs FROM relations;").fetchone()
    assert json.loads(probs) == [0.9, 0.05, 0.05]


def test_delete_facts_for_docs_clears_facts_and_derived_rows(tmp_path: Path) -> None:
    """A re-distilled doc's facts plus their relations and vectors go; another
    doc's facts and the doc's own chunk vectors stay."""
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    for sid in ("S1", "S2"):
        store.upsert_source(_source(sid))
        store.upsert_chunk(_chunk(sid, "c1"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    store.upsert_fact(_fact("f2", "S1", "c1"))
    store.upsert_fact(_fact("g1", "S2", "c1"))
    store.upsert_relation(
        FactRelationRecord(src_fact_id="f1", dst_fact_id="f2", relation_type="supports",
                           classifier="nli", confidence=0.9, nli_probs=(0.9, 0.05, 0.05))
    )
    store.upsert_embedding(
        EmbeddingRow(ref_kind="fact_question", doc_id="S1", ref_id="f1", encoder="bge_m3",
                     dim=2, vector=(0.1, 0.2))
    )
    store.upsert_embedding(
        EmbeddingRow(ref_kind="chunk", doc_id="S1", ref_id="c1", encoder="bge_m3",
                     dim=2, vector=(0.3, 0.4))
    )

    store.delete_facts_for_docs(["S1"])

    assert {f.fact_id for f in store.list_facts()} == {"g1"}
    (relations,) = store._conn.execute("SELECT count(*) FROM relations;").fetchone()
    assert relations == 0
    assert store.list_embeddings(ref_kind="fact_question", encoder="bge_m3") == []
    assert [e.ref_id for e in store.list_embeddings(ref_kind="chunk", encoder="bge_m3")] == ["c1"]


def test_delete_facts_for_docs_empty_is_a_noop(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    store.delete_facts_for_docs([])
    assert {f.fact_id for f in store.list_facts()} == {"f1"}


def test_delete_facts_for_chunks_clears_only_named_chunks(tmp_path: Path) -> None:
    """A surgical re-distill of one chunk clears only that chunk's facts and their
    derived rows; a sibling chunk's facts in the SAME doc, and chunk vectors, stay."""
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_chunk(_chunk("S1", "c2"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    store.upsert_fact(_fact("f2", "S1", "c2"))
    store.upsert_embedding(
        EmbeddingRow(ref_kind="fact_question", doc_id="S1", ref_id="f1", encoder="bge_m3",
                     dim=2, vector=(0.1, 0.2))
    )
    store.upsert_embedding(
        EmbeddingRow(ref_kind="chunk", doc_id="S1", ref_id="c1", encoder="bge_m3",
                     dim=2, vector=(0.3, 0.4))
    )

    store.delete_facts_for_chunks([("S1", "c1")])

    assert {f.fact_id for f in store.list_facts()} == {"f2"}
    assert store.list_embeddings(ref_kind="fact_question", encoder="bge_m3") == []
    assert [e.ref_id for e in store.list_embeddings(ref_kind="chunk", encoder="bge_m3")] == ["c1"]


def test_delete_facts_for_chunks_empty_is_a_noop(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    store.delete_facts_for_chunks([])
    assert {f.fact_id for f in store.list_facts()} == {"f1"}


def test_fact_fk_to_chunk_fires(tmp_path: Path) -> None:
    """A fact whose paragraph has no chunk row halts on the foreign key (loud failure)."""
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    with pytest.raises(duckdb.ConstraintException):
        store.upsert_fact(_fact("f1", "S1", "missing"))


def test_embedding_upsert_and_list_by_kind_and_encoder(tmp_path: Path) -> None:
    """FLOAT[] storage is 32-bit, so vectors compare approximately."""
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_embedding(
        EmbeddingRow(ref_kind="chunk", doc_id="S1", ref_id="c1", encoder="bge_m3",
                     dim=3, vector=(0.1, 0.2, 0.3))
    )
    store.upsert_embedding(
        EmbeddingRow(ref_kind="fact_question", doc_id="S1", ref_id="f1", encoder="bge_m3",
                     dim=3, vector=(0.4, 0.5, 0.6))
    )
    store.upsert_embedding(
        EmbeddingRow(ref_kind="chunk", doc_id="S1", ref_id="c2", encoder="other",
                     dim=3, vector=(0.7, 0.8, 0.9))
    )
    chunks = store.list_embeddings(ref_kind="chunk", encoder="bge_m3")
    assert [e.ref_id for e in chunks] == ["c1"]
    assert chunks[0].vector == pytest.approx((0.1, 0.2, 0.3))
    facts = store.list_embeddings(ref_kind="fact_question", encoder="bge_m3")
    assert [e.ref_id for e in facts] == ["f1"]


def test_embedding_upsert_is_first_write_wins(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    key = {"ref_kind": "chunk", "doc_id": "S1", "ref_id": "c1", "encoder": "bge_m3", "dim": 2}
    store.upsert_embedding(EmbeddingRow(**key, vector=(1.0, 0.0)))
    store.upsert_embedding(EmbeddingRow(**key, vector=(0.0, 1.0)))
    (count,) = store._conn.execute("SELECT count(*) FROM embeddings;").fetchone()
    assert count == 1
    assert store.list_embeddings(ref_kind="chunk", encoder="bge_m3")[0].vector == (1.0, 0.0)


def test_list_chunks_returns_flat_read_rows(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1", text="Widget revenue grew."))
    rows = store.list_chunks()
    assert [(r.doc_id, r.chunk_id, r.chunk_type, r.text) for r in rows] == [
        ("S1", "c1", "paragraph", "Widget revenue grew."),
    ]


def test_list_facts_returns_flat_read_rows(tmp_path: Path) -> None:
    """The typed value and per-type context survive the JSON round-trip."""
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    rows = store.list_facts()
    assert [(r.fact_id, r.doc_id, r.paragraph_id) for r in rows] == [("f1", "S1", "c1")]
    assert rows[0].source_quote
    assert isinstance(rows[0].object, StatusObject)
    assert rows[0].object.label == "approved"
    assert rows[0].context == {"subject": "gadget-x"}


def test_store_rebuilds_identically(tmp_path: Path) -> None:
    """Replaying the same sources into a fresh DB yields the same rows."""
    rows = [
        _source("S1", content_sha256="a" * 64),
        _source("S2", fetch_status=FetchStatus.fetched),
    ]
    a = build_duckdb_corpus_store(topic_id="a", data_root=tmp_path)
    b = build_duckdb_corpus_store(topic_id="b", data_root=tmp_path)
    for r in rows:
        a.upsert_source(r)
        b.upsert_source(r)
    assert a.list_sources() == b.list_sources()


def test_writes_batch_into_durable_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Full batches survive a crash without flush; the unflushed tail rolls back."""
    monkeypatch.setattr("atomic_hedgehog.adapters.store.duckdb.store._ROWS_PER_COMMIT", 3)
    store = build_duckdb_corpus_store(topic_id="t", data_root=tmp_path)
    for i in range(4):
        store.upsert_source(_source(f"S{i}"))
    store._conn.close()
    reopened = build_duckdb_corpus_store(topic_id="t", data_root=tmp_path)
    assert [s.source_id for s in reopened.list_sources()] == ["S0", "S1", "S2"]


def test_flush_makes_the_open_batch_durable(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="t", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.flush()
    store._conn.close()
    reopened = build_duckdb_corpus_store(topic_id="t", data_root=tmp_path)
    assert [s.source_id for s in reopened.list_sources()] == ["S1"]


def test_reads_see_the_open_batch(tmp_path: Path) -> None:
    """Read-after-write within a fold behaves as if unbatched."""
    store = build_duckdb_corpus_store(topic_id="t", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    assert store.get_source("S1") is not None


def test_repeated_list_reads_serve_from_cache_without_requerying(tmp_path: Path) -> None:
    """One full scan serves the whole run; caller mutation can't poison the cache."""
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    first = store.list_facts()
    first.clear()
    store._conn.execute("DELETE FROM facts;")
    assert [f.fact_id for f in store.list_facts()] == ["f1"]


def test_writes_and_deletes_invalidate_the_list_cache(tmp_path: Path) -> None:
    store = build_duckdb_corpus_store(topic_id="alpha", data_root=tmp_path)
    store.upsert_source(_source("S1"))
    store.upsert_chunk(_chunk("S1", "c1"))
    store.upsert_fact(_fact("f1", "S1", "c1"))
    assert [f.fact_id for f in store.list_facts()] == ["f1"]
    store.upsert_fact(_fact("f2", "S1", "c1"))
    assert [f.fact_id for f in store.list_facts()] == ["f1", "f2"]
    store.delete_facts_for_docs(["S1"])
    assert store.list_facts() == []
