"""Generic corpus schema.

Foreign keys enforce the provenance chain, so source trace is never lost:

    facts.source_id              → sources.source_id
    facts.(source_id, paragraph_id) → chunks.(source_id, chunk_id)
    chunks.source_id             → sources.source_id
    representations.source_id    → sources.source_id
    chunk_edges.(doc_id, src_chunk_id) → chunks.(source_id, chunk_id)
    chunk_edges.(doc_id, dst_chunk_id) → chunks.(source_id, chunk_id)
    relations.src_fact_id        → facts.fact_id
    relations.dst_fact_id        → facts.fact_id

No domain-specific tables, columns, or vocabularies; per-domain vocabularies
are validated at the application layer, not in SQL.

The `embeddings` table carries both retrieval units: `ref_kind` names the unit
('chunk' or 'fact_question') and `ref_id` is the chunk_id or fact_id. That
reference is polymorphic, so no single foreign key fits — provenance is kept via
doc_id + ref_id, which join back at the application layer. `corpus_meta` is a
key→value store for invariants that must hold across every fold into the corpus
(e.g. which encoder the vectors were built with).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duckdb import DuckDBPyConnection

SCHEMA_VERSION = "0001"
"""Increment when DDL changes; connection halts on version mismatch."""


_VERSION_TABLE_DDL = """
    CREATE TABLE IF NOT EXISTS _schema_version (
        version    VARCHAR NOT NULL,
        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (version)
    );
    """
"""The version bookkeeping table, named so `apply_schema` can create it before
reading the stored version — never referenced by position in `DDL`."""


DDL: tuple[str, ...] = (
    _VERSION_TABLE_DDL,
    """
    CREATE TABLE IF NOT EXISTS sources (
        source_id              VARCHAR PRIMARY KEY,
        url                    VARCHAR NOT NULL,
        title                  VARCHAR,
        url_canonical          VARCHAR,
        external_id_kind       VARCHAR,
        external_id            VARCHAR,
        content_sha256         VARCHAR,
        source_type            VARCHAR NOT NULL,
        extension              VARCHAR,
        discovered_by          VARCHAR NOT NULL,
        discovered_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        fetch_status           VARCHAR DEFAULT 'pending',
        fetch_attempted_at     TIMESTAMP,
        fetch_bytes            INTEGER,
        fetch_error            VARCHAR,
        normalize_status       VARCHAR DEFAULT 'pending',
        normalize_attempted_at TIMESTAMP,
        normalize_version      VARCHAR,
        normalize_error        VARCHAR,
        decision               VARCHAR,
        decision_by            VARCHAR,
        decision_at            TIMESTAMP,
        decision_reason        VARCHAR,
        needs_review           BOOLEAN DEFAULT FALSE,
        review_reason          VARCHAR
    );
    """,
    (
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_sources_external_id "
        "ON sources(external_id_kind, external_id);"
    ),
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_sources_content_sha ON sources(content_sha256);",
    "CREATE INDEX IF NOT EXISTS ix_sources_url_canonical ON sources(url_canonical);",
    "CREATE INDEX IF NOT EXISTS ix_sources_fetch_status ON sources(fetch_status);",
    "CREATE INDEX IF NOT EXISTS ix_sources_source_type ON sources(source_type);",
    """
    CREATE TABLE IF NOT EXISTS representations (
        source_id           VARCHAR NOT NULL,
        repr_kind           VARCHAR NOT NULL,
        artifact_key        VARCHAR NOT NULL,
        byte_size           BIGINT,
        PRIMARY KEY (source_id, repr_kind),
        FOREIGN KEY (source_id) REFERENCES sources(source_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS chunks (
        source_id            VARCHAR NOT NULL,
        chunk_id             VARCHAR NOT NULL,
        order_idx            INTEGER,
        heading_str          VARCHAR,
        chunk_type           VARCHAR DEFAULT 'paragraph',
        text                 TEXT NOT NULL,
        char_count           INTEGER,
        structured_data      JSON,
        source_md_path       VARCHAR,
        source_md_start_line INTEGER,
        source_md_end_line   INTEGER,
        source_pdf_page      INTEGER,
        PRIMARY KEY (source_id, chunk_id),
        FOREIGN KEY (source_id) REFERENCES sources(source_id)
    );
    """,
    "CREATE INDEX IF NOT EXISTS ix_chunks_chunk_type ON chunks(chunk_type);",
    """
    CREATE TABLE IF NOT EXISTS chunk_edges (
        doc_id              VARCHAR NOT NULL,
        src_chunk_id        VARCHAR NOT NULL,
        dst_chunk_id        VARCHAR NOT NULL,
        kind                VARCHAR NOT NULL,
        PRIMARY KEY (doc_id, src_chunk_id, dst_chunk_id, kind),
        FOREIGN KEY (doc_id, src_chunk_id) REFERENCES chunks(source_id, chunk_id),
        FOREIGN KEY (doc_id, dst_chunk_id) REFERENCES chunks(source_id, chunk_id)
    );
    """,
    "CREATE INDEX IF NOT EXISTS ix_chunk_edges_dst ON chunk_edges(doc_id, dst_chunk_id);",
    "CREATE INDEX IF NOT EXISTS ix_chunk_edges_kind ON chunk_edges(kind);",
    """
    CREATE TABLE IF NOT EXISTS facts (
        fact_id              VARCHAR PRIMARY KEY,
        source_id            VARCHAR NOT NULL,
        paragraph_id         VARCHAR NOT NULL,
        type                 VARCHAR NOT NULL,
        evidence_rationale   TEXT,
        subject_entity       VARCHAR,
        subject_topic        VARCHAR,
        object_kind          VARCHAR NOT NULL,
        object               JSON NOT NULL,
        context              JSON,
        temporal_kind        VARCHAR DEFAULT 'atemporal',
        event_date           VARCHAR,
        valid_from           VARCHAR,
        valid_to             VARCHAR,
        source_quote         TEXT NOT NULL,
        char_start           INTEGER NOT NULL,
        char_end             INTEGER NOT NULL,
        evidence_grade       VARCHAR,
        verifier_outcome     VARCHAR DEFAULT 'not_verified',
        extract_run_id       VARCHAR,
        extract_at           TIMESTAMP,
        extract_model        VARCHAR,
        verified_by          VARCHAR,
        FOREIGN KEY (source_id, paragraph_id) REFERENCES chunks(source_id, chunk_id)
    );
    """,
    "CREATE INDEX IF NOT EXISTS ix_facts_type           ON facts(type);",
    "CREATE INDEX IF NOT EXISTS ix_facts_subject_entity ON facts(subject_entity);",
    "CREATE INDEX IF NOT EXISTS ix_facts_subject_topic  ON facts(subject_topic);",
    "CREATE INDEX IF NOT EXISTS ix_facts_source_id      ON facts(source_id);",
    "CREATE INDEX IF NOT EXISTS ix_facts_object_kind    ON facts(object_kind);",
    "CREATE INDEX IF NOT EXISTS ix_facts_temporal_kind  ON facts(temporal_kind);",
    """
    CREATE TABLE IF NOT EXISTS relations (
        src_fact_id         VARCHAR NOT NULL,
        dst_fact_id         VARCHAR NOT NULL,
        relation_type       VARCHAR NOT NULL,
        confidence          DOUBLE DEFAULT 1.0,
        classifier          VARCHAR,
        nli_probs           JSON,
        created_by          VARCHAR,
        PRIMARY KEY (src_fact_id, dst_fact_id, relation_type),
        FOREIGN KEY (src_fact_id) REFERENCES facts(fact_id),
        FOREIGN KEY (dst_fact_id) REFERENCES facts(fact_id)
    );
    """,
    "CREATE INDEX IF NOT EXISTS ix_relations_dst ON relations(dst_fact_id);",
    "CREATE INDEX IF NOT EXISTS ix_relations_type ON relations(relation_type);",
    """
    CREATE TABLE IF NOT EXISTS embeddings (
        ref_kind            VARCHAR NOT NULL,
        doc_id              VARCHAR NOT NULL,
        ref_id              VARCHAR NOT NULL,
        encoder             VARCHAR NOT NULL,
        dim                 INTEGER NOT NULL,
        vector              FLOAT[] NOT NULL,
        PRIMARY KEY (ref_kind, doc_id, ref_id, encoder)
    );
    """,
    "CREATE INDEX IF NOT EXISTS ix_embeddings_kind_encoder ON embeddings(ref_kind, encoder);",
    """
    CREATE TABLE IF NOT EXISTS corpus_meta (
        key   VARCHAR PRIMARY KEY,
        value VARCHAR NOT NULL
    );
    """,
)


class SchemaVersionMismatchError(RuntimeError):
    """Stored schema version differs from `SCHEMA_VERSION`; refuse to operate."""


def apply_schema(conn: DuckDBPyConnection) -> None:
    """Create the current schema on a fresh or current-version store; halt on any other.

    The version table alone is created first so the stored version can be read.
    A fresh store runs the full DDL and is stamped current; a store at the
    current version re-runs the idempotent DDL. Everything else halts: an
    out-of-date store is never altered in place — data rows are regenerated,
    not migrated — so the remedy is to delete the topic's corpus.duckdb and
    re-run the pipeline. A populated store with no version row at all halts for
    the same reason: its layout is unknowable.
    """
    conn.execute(_VERSION_TABLE_DDL)
    version = read_schema_version(conn)
    if version is None and _has_table(conn, "facts"):
        msg = (
            "DuckDB store has data tables but no recorded schema version; its "
            "layout is unknowable. Delete the topic's corpus.duckdb and re-run "
            "the pipeline."
        )
        raise SchemaVersionMismatchError(msg)
    if version is not None and version != SCHEMA_VERSION:
        msg = (
            f"DuckDB store schema version is {version!r}, current is "
            f"{SCHEMA_VERSION!r}. Stores are never migrated in place — delete "
            "the topic's corpus.duckdb and re-run the pipeline to rebuild it."
        )
        raise SchemaVersionMismatchError(msg)
    for stmt in DDL:
        conn.execute(stmt)
    conn.execute(
        "INSERT OR IGNORE INTO _schema_version (version) VALUES (?);",
        [SCHEMA_VERSION],
    )


def _has_table(conn: DuckDBPyConnection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_name = ?;", [name]
    ).fetchone()
    return row is not None


def read_schema_version(conn: DuckDBPyConnection) -> str | None:
    """Return the most-recently-applied `version`, or None if `_schema_version` is empty.

    `version DESC` breaks ties between rows stamped within one timestamp
    granularity, as a migration chain applied in a single call produces. Versions
    are zero-padded four-digit strings, so lexicographic order is chronological;
    an unpadded scheme would break this tie-break.
    """
    row = conn.execute(
        "SELECT version FROM _schema_version ORDER BY applied_at DESC, version DESC LIMIT 1;"
    ).fetchone()
    return None if row is None else row[0]


class CorpusEncoderMismatchError(ValueError):
    """Attempted to use an encoder that differs from the one the corpus was built with."""


def read_corpus_encoder(conn: DuckDBPyConnection) -> str | None:
    """The encoder name recorded in corpus_meta, or None if not yet set."""
    row = conn.execute(
        "SELECT value FROM corpus_meta WHERE key = 'encoder';"
    ).fetchone()
    return None if row is None else row[0]


def write_corpus_encoder(conn: DuckDBPyConnection, name: str) -> None:
    """Record the encoder in corpus_meta; raise if a different encoder is already stored."""
    stored = read_corpus_encoder(conn)
    if stored is None:
        conn.execute(
            "INSERT INTO corpus_meta (key, value) VALUES ('encoder', ?);", [name]
        )
    elif stored != name:
        msg = (
            f"Corpus encoder mismatch: corpus was built with {stored!r}, "
            f"attempted to use {name!r}. Vectors are incompatible — "
            "delete corpus.duckdb and re-fold from scratch to change encoder."
        )
        raise CorpusEncoderMismatchError(msg)


def require_current_schema(conn: DuckDBPyConnection) -> None:
    """Halt if the stored schema version differs from `SCHEMA_VERSION`.

    Reproducibility-strict: a DB file produced under one schema version must
    not be silently read under another. Migration must be explicit.
    """
    version = read_schema_version(conn)
    if version != SCHEMA_VERSION:
        msg = (
            f"DuckDB store schema version mismatch: stored={version!r}, "
            f"expected={SCHEMA_VERSION!r}. Refusing to operate."
        )
        raise SchemaVersionMismatchError(msg)
