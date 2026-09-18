"""Corpus-store connection helper — opens the file-backed store and applies the schema.

Foreign-key constraints are enforced at insert time, so rows must be written
in dependency order: sources → chunks → facts → relations.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import duckdb

from atomic_hedgehog.adapters.store.duckdb.schema import apply_schema, require_current_schema

if TYPE_CHECKING:
    from duckdb import DuckDBPyConnection


def open_store(path: Path) -> DuckDBPyConnection:
    """Open the file-backed store at `path`, applying the schema if absent.

    Foreign-key enforcement is turned on for this connection. After schema
    application the stored schema version is checked against the package's
    `SCHEMA_VERSION` and a mismatch halts.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(path))
    apply_schema(conn)
    require_current_schema(conn)
    return conn


def topic_store_path(*, topic_id: str, data_root: Path) -> Path:
    """Resolve the corpus DB path for one topic, derived solely from its id.

    One DB per topic so distinct corpora never mix; the path is a deterministic
    function of `topic_id` so the same topic always selects the same DB and the
    wrong one cannot be opened by accident.
    """
    return data_root / topic_id / "corpus.duckdb"


def open_topic_store(*, topic_id: str, data_root: Path) -> DuckDBPyConnection:
    """Open the corpus store for one topic (the config-selected `topic_id`)."""
    return open_store(topic_store_path(topic_id=topic_id, data_root=data_root))
