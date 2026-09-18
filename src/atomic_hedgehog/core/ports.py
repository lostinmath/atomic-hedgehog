"""Port protocols — contracts adapters must implement.

Stages depend on these protocols, never on concrete adapter classes.
Hex-arch idiom: an application "port" is a contract; an adapter is a
concrete implementation that plugs into it.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

from atomic_hedgehog.core.entities import (
    ChunkEdge,
    ChunkReadRow,
    ChunkRecord,
    EmbeddingRow,
    ExternalIdKind,
    FactReadRow,
    FactRecord,
    FactRelationRecord,
    FetchStatus,
    RepresentationRow,
    SourceRow,
)


@runtime_checkable
class ArtifactStore(Protocol):
    """Persist and read back stage artifacts, decoupling stage flows from where bytes land.

    The `key` is a logical path with `/` separators; the adapter maps it
    onto whatever storage it owns. Stage flows never address storage directly.
    """

    def write_jsonl(self, key: str, rows: Iterable[BaseModel]) -> None:
        """Stream typed rows to a JSONL artifact identified by `key`."""
        ...

    def write_json(self, key: str, model: BaseModel) -> None:
        """Write a single typed model as a JSON artifact identified by `key`."""
        ...

    def write_text(self, key: str, text: str) -> None:
        """Write a raw text artifact identified by `key`."""
        ...

    def write_bytes(self, key: str, content: bytes) -> None:
        """Write raw bytes identified by `key`."""
        ...

    def write_bytes_content_addressed(
        self,
        *,
        topic_id: str,
        content: bytes,
        extension: str,
    ) -> str:
        """Write bytes addressed by their content hash; return the stable key.

        Idempotent: identical content writes only once, so the key is reusable
        across candidates within a run and across runs of the same topic.
        """
        ...

    def write_text_content_addressed(
        self,
        *,
        topic_id: str,
        text: str,
        extension: str,
    ) -> str:
        """Write text addressed by its content hash; same contract as the bytes variant."""
        ...

    def read_jsonl[T: BaseModel](self, key: str, row_type: type[T]) -> Iterator[T]:
        """Stream typed rows back from a JSONL artifact identified by `key`."""
        ...

    def read_bytes(self, key: str) -> bytes:
        """Read back the raw bytes of an artifact identified by `key`."""
        ...

    def exists(self, key: str) -> bool:
        """Whether an artifact identified by `key` is present."""
        ...

    def list_run_ids(self, *, topic_id: str) -> list[str]:
        """The run ids recorded for a topic, sorted ascending (ids sort chronologically)."""
        ...


@runtime_checkable
class CorpusStore(Protocol):
    """Write and query one topic's corpus of sources and representations."""

    def assert_encoder(self, name: str) -> None:
        """Assert the corpus encoder matches `name`; write it on first fold, raise on conflict."""
        ...

    def upsert_source(self, source: SourceRow) -> bool:
        """Insert source; return True if inserted, False if a unique key was already present."""
        ...

    def get_source(self, source_id: str) -> SourceRow | None:
        """The stored source for an id, or nothing when absent."""
        ...

    def list_sources(self, *, fetch_status: FetchStatus | None = None) -> list[SourceRow]:
        """Sources in the corpus, optionally narrowed to a fetch status."""
        ...

    def seen(
        self,
        *,
        content_sha256: str | None = None,
        url_canonical: str | None = None,
        external_id_kind: ExternalIdKind | None = None,
        external_id: str | None = None,
    ) -> bool:
        """Whether the corpus already holds a source matching a given dedup key."""
        ...

    def upsert_representation(self, representation: RepresentationRow) -> None:
        """Persist one stored form of a source; a re-folded duplicate is ignored."""
        ...

    def list_representations(self, source_id: str) -> list[RepresentationRow]:
        """The stored forms held for a source."""
        ...

    def upsert_chunk(self, chunk: ChunkRecord) -> None:
        """Project one chunk into the corpus; a re-folded duplicate is ignored."""
        ...

    def upsert_chunk_edge(self, edge: ChunkEdge) -> None:
        """Project one structural chunk-to-chunk edge; a re-folded duplicate is ignored."""
        ...

    def upsert_fact(self, fact: FactRecord) -> None:
        """Project one fact into the corpus; a re-folded duplicate is ignored."""
        ...

    def delete_facts_for_docs(self, doc_ids: Collection[str]) -> None:
        """Drop the given documents' facts and every row derived from them.

        Lets a re-distill fold as a replace rather than an append: superseded
        facts and their derived rows are cleared before the new ones land.
        """
        ...

    def delete_facts_for_chunks(self, chunk_keys: Collection[tuple[str, str]]) -> None:
        """Drop the given (doc_id, chunk_id) chunks' facts and their derived rows.

        The chunk-grained counterpart of `delete_facts_for_docs`: a targeted
        re-distill re-extracts a few chunks of a large document and must replace
        only those, leaving the document's other facts intact.
        """
        ...

    def upsert_relation(self, relation: FactRelationRecord) -> None:
        """Project one fact-to-fact edge; a re-folded duplicate is ignored."""
        ...

    def flush(self) -> None:
        """Make pending writes durable; must end every write session.

        Stores may batch row writes for throughput; a write-through store
        implements this as a no-op.
        """
        ...

    def upsert_embedding(self, embedding: EmbeddingRow) -> None:
        """Project one retrieval vector; a re-folded duplicate is ignored."""
        ...

    def list_embeddings(self, *, ref_kind: str, encoder: str) -> list[EmbeddingRow]:
        """Every stored vector of one unit kind under one encoder — the retrieval index."""
        ...

    def list_chunks(self) -> list[ChunkReadRow]:
        """Every chunk as a flat read row — the candidates retrieval ranks."""
        ...

    def list_facts(self) -> list[FactReadRow]:
        """Every fact as a flat read row — identity, subject, quote, grade for citation."""
        ...

    def list_chunk_edges(self, *, doc_chunk_pairs: list[tuple[str, str]]) -> list[ChunkEdge]:
        """Structural edges whose source is any of the given (doc_id, src_chunk_id) pairs."""
        ...
