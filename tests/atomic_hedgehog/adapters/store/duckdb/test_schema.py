"""Schema apply / version / FK / unique-index tests for the DuckDB store."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from atomic_hedgehog.adapters.store.duckdb.connection import open_store
from atomic_hedgehog.adapters.store.duckdb.schema import (
    SCHEMA_VERSION,
    SchemaVersionMismatchError,
    apply_schema,
    read_schema_version,
    require_current_schema,
)


def _seed_source(conn: duckdb.DuckDBPyConnection, source_id: str = "s1") -> None:
    conn.execute(
        """
        INSERT INTO sources (source_id, url, source_type, discovered_by)
        VALUES (?, 'https://example.test/a', 'manual_url', 'test');
        """,
        [source_id],
    )


def _seed_chunk(conn: duckdb.DuckDBPyConnection, source_id: str, chunk_id: str = "c1") -> None:
    conn.execute(
        "INSERT INTO chunks (source_id, chunk_id, text) VALUES (?, ?, 'hello');",
        [source_id, chunk_id],
    )


def _seed_fact(
    conn: duckdb.DuckDBPyConnection,
    fact_id: str,
    source_id: str,
    paragraph_id: str,
) -> None:
    conn.execute(
        """
        INSERT INTO facts
            (fact_id, source_id, paragraph_id, type, object_kind, object,
             source_quote, char_start, char_end)
        VALUES (?, ?, ?, 'status_fact', 'status',
                '{"object_kind":"status","label":"approved"}', 'quote', 0, 5);
        """,
        [fact_id, source_id, paragraph_id],
    )


def test_open_store_creates_db_and_stamps_version(tmp_path: Path) -> None:
    conn = open_store(tmp_path / "store.duckdb")
    assert read_schema_version(conn) == SCHEMA_VERSION
    conn.close()


def test_apply_schema_is_idempotent(tmp_path: Path) -> None:
    conn = duckdb.connect(str(tmp_path / "store.duckdb"))
    apply_schema(conn)
    apply_schema(conn)
    assert read_schema_version(conn) == SCHEMA_VERSION
    conn.close()


def test_apply_schema_halts_on_populated_store_without_version_row(tmp_path: Path) -> None:
    conn = duckdb.connect(str(tmp_path / "store.duckdb"))
    apply_schema(conn)
    conn.execute("DELETE FROM _schema_version;")
    with pytest.raises(SchemaVersionMismatchError, match="no recorded schema version"):
        apply_schema(conn)
    conn.close()


def test_apply_schema_halts_on_stale_stored_version(tmp_path: Path) -> None:
    conn = duckdb.connect(str(tmp_path / "store.duckdb"))
    apply_schema(conn)
    conn.execute("DELETE FROM _schema_version;")
    conn.execute("INSERT INTO _schema_version (version) VALUES ('0000');")
    with pytest.raises(SchemaVersionMismatchError, match="never migrated in place"):
        apply_schema(conn)
    conn.close()


def test_require_current_schema_halts_on_mismatch(tmp_path: Path) -> None:
    conn = duckdb.connect(str(tmp_path / "store.duckdb"))
    apply_schema(conn)
    conn.execute("DELETE FROM _schema_version;")
    conn.execute("INSERT INTO _schema_version (version) VALUES ('9999');")
    with pytest.raises(SchemaVersionMismatchError, match="mismatch"):
        require_current_schema(conn)
    conn.close()


def test_chunk_fk_to_source_fires(tmp_path: Path) -> None:
    conn = open_store(tmp_path / "store.duckdb")
    with pytest.raises(duckdb.ConstraintException):
        conn.execute(
            "INSERT INTO chunks (source_id, chunk_id, text) VALUES ('missing', 'c1', 't');"
        )
    conn.close()


def test_fact_composite_fk_to_chunk_fires(tmp_path: Path) -> None:
    conn = open_store(tmp_path / "store.duckdb")
    _seed_source(conn, "s1")
    _seed_chunk(conn, "s1", "c1")
    with pytest.raises(duckdb.ConstraintException):
        conn.execute(
            """
            INSERT INTO facts
                (fact_id, source_id, paragraph_id, type, object_kind, object,
                 source_quote, char_start, char_end)
            VALUES ('f1', 's1', 'missing_chunk', 'status_fact', 'status',
                    '{"object_kind":"status","label":"approved"}', 'q', 0, 1);
            """
        )
    conn.close()


def test_relation_fk_to_fact_fires(tmp_path: Path) -> None:
    conn = open_store(tmp_path / "store.duckdb")
    _seed_source(conn, "s1")
    _seed_chunk(conn, "s1", "c1")
    _seed_fact(conn, "f1", "s1", "c1")
    with pytest.raises(duckdb.ConstraintException):
        conn.execute(
            """
            INSERT INTO relations (src_fact_id, dst_fact_id, relation_type)
            VALUES ('f1', 'missing_fact', 'supports');
            """
        )
    conn.close()


def test_unique_external_id_fires(tmp_path: Path) -> None:
    conn = open_store(tmp_path / "store.duckdb")
    conn.execute(
        """
        INSERT INTO sources (source_id, url, source_type, discovered_by,
                             external_id_kind, external_id)
        VALUES ('s1', 'https://example.test/a', 'arxiv', 'test', 'arxiv', '2401.00001');
        """
    )
    with pytest.raises(duckdb.ConstraintException):
        conn.execute(
            """
            INSERT INTO sources (source_id, url, source_type, discovered_by,
                                 external_id_kind, external_id)
            VALUES ('s2', 'https://example.test/b', 'arxiv', 'test', 'arxiv', '2401.00001');
            """
        )
    conn.close()


def test_unique_content_sha_fires(tmp_path: Path) -> None:
    conn = open_store(tmp_path / "store.duckdb")
    conn.execute(
        """
        INSERT INTO sources (source_id, url, source_type, discovered_by,
                             content_sha256)
        VALUES ('s1', 'https://example.test/a', 'manual_url', 'test', 'abc123');
        """
    )
    with pytest.raises(duckdb.ConstraintException):
        conn.execute(
            """
            INSERT INTO sources (source_id, url, source_type, discovered_by,
                                 content_sha256)
            VALUES ('s2', 'https://example.test/b', 'manual_url', 'test', 'abc123');
            """
        )
    conn.close()


def test_full_provenance_chain_inserts_in_order(tmp_path: Path) -> None:
    conn = open_store(tmp_path / "store.duckdb")
    _seed_source(conn, "s1")
    _seed_chunk(conn, "s1", "c1")
    _seed_fact(conn, "f1", "s1", "c1")
    _seed_fact(conn, "f2", "s1", "c1")
    conn.execute(
        """
        INSERT INTO relations (src_fact_id, dst_fact_id, relation_type)
        VALUES ('f1', 'f2', 'supports');
        """
    )
    row = conn.execute(
        """
        SELECT f.fact_id, c.source_id, s.url
        FROM facts f
        JOIN chunks c ON c.source_id = f.source_id AND c.chunk_id = f.paragraph_id
        JOIN sources s ON s.source_id = c.source_id
        WHERE f.fact_id = 'f1';
        """
    ).fetchone()
    assert row == ("f1", "s1", "https://example.test/a")
    conn.close()
