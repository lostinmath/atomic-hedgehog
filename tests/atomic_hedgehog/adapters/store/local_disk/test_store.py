"""Cover the local-disk artifact store — round-trip JSONL + JSON on a tmp filesystem root."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import BaseModel, ConfigDict

from atomic_hedgehog.adapters.store.local_disk.store import build_local_disk_artifact_store

_STRICT = ConfigDict(frozen=True, extra="forbid")


class _Row(BaseModel):
    """Minimal pydantic row used to validate the store's JSONL writer."""

    model_config = _STRICT

    canonical_id: str
    title: str


class _Manifest(BaseModel):
    """Minimal pydantic manifest used to validate the store's JSON writer."""

    model_config = _STRICT

    run_id: str
    candidate_count: int


def test_write_jsonl_streams_rows_under_data_root(tmp_path: Path) -> None:
    """`write_jsonl` materialises one JSON-encoded row per line at `<data_root>/<key>`."""
    store = build_local_disk_artifact_store(data_root=tmp_path)
    rows = [_Row(canonical_id="a", title="A"), _Row(canonical_id="b", title="B")]

    store.write_jsonl("widgets/runs/r1/discover/candidates.jsonl", rows)

    written = (tmp_path / "widgets/runs/r1/discover/candidates.jsonl").read_text(encoding="utf-8")
    parsed = [json.loads(line) for line in written.splitlines() if line]
    assert parsed == [
        {"canonical_id": "a", "title": "A"},
        {"canonical_id": "b", "title": "B"},
    ]


def test_write_json_persists_single_model(tmp_path: Path) -> None:
    """`write_json` writes a pydantic model as pretty-printed JSON at `<data_root>/<key>`."""
    store = build_local_disk_artifact_store(data_root=tmp_path)
    manifest = _Manifest(run_id="r1", candidate_count=42)

    store.write_json("widgets/runs/r1/discover/manifest.json", manifest)

    written = (tmp_path / "widgets/runs/r1/discover/manifest.json").read_text(encoding="utf-8")
    assert json.loads(written) == {"run_id": "r1", "candidate_count": 42}


def test_writes_create_missing_parent_directories(tmp_path: Path) -> None:
    """Both writers create intermediate directories under `data_root` on demand."""
    store = build_local_disk_artifact_store(data_root=tmp_path)

    store.write_jsonl("deep/nested/key.jsonl", [_Row(canonical_id="x", title="X")])
    store.write_json("deep/other/manifest.json", _Manifest(run_id="r", candidate_count=0))

    assert (tmp_path / "deep/nested/key.jsonl").exists()
    assert (tmp_path / "deep/other/manifest.json").exists()


def test_write_jsonl_with_empty_iterable_creates_empty_file(tmp_path: Path) -> None:
    """Zero rows → empty file written (so downstream readers see a well-defined artifact)."""
    store = build_local_disk_artifact_store(data_root=tmp_path)

    store.write_jsonl("empty/candidates.jsonl", [])

    path = tmp_path / "empty/candidates.jsonl"
    assert path.exists()
    assert path.read_text(encoding="utf-8") == ""


def test_write_bytes_lands_under_data_root(tmp_path: Path) -> None:
    """`write_bytes` materialises the exact byte payload at `<data_root>/<key>`."""
    store = build_local_disk_artifact_store(data_root=tmp_path)
    store.write_bytes("acquire/raw/x.pdf", b"%PDF-1.7 stub")
    assert (tmp_path / "acquire/raw/x.pdf").read_bytes() == b"%PDF-1.7 stub"


def test_write_bytes_content_addressed_is_idempotent(tmp_path: Path) -> None:
    """Repeated CAS writes of the same bytes return the same key and do not re-write."""
    store = build_local_disk_artifact_store(data_root=tmp_path)
    payload = b"hello"
    digest = hashlib.sha256(payload).hexdigest()

    key1 = store.write_bytes_content_addressed(
        topic_id="widgets",
        content=payload,
        extension="bin",
    )
    key2 = store.write_bytes_content_addressed(
        topic_id="widgets",
        content=payload,
        extension="bin",
    )

    assert key1 == key2 == f"widgets/content/{digest}.bin"
    assert (tmp_path / key1).read_bytes() == payload


def test_write_text_content_addressed_encodes_utf8_then_cas(tmp_path: Path) -> None:
    """`write_text_content_addressed` matches the sha256 of UTF-8-encoded bytes."""
    store = build_local_disk_artifact_store(data_root=tmp_path)
    text = "hello, world"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()

    key = store.write_text_content_addressed(
        topic_id="widgets",
        text=text,
        extension="txt",
    )

    assert key == f"widgets/content/{digest}.txt"
    assert (tmp_path / key).read_text(encoding="utf-8") == text


def test_read_jsonl_round_trips_pydantic_rows(tmp_path: Path) -> None:
    """`read_jsonl` re-emits rows in write order; validates each against `row_type`."""
    store = build_local_disk_artifact_store(data_root=tmp_path)
    rows = [_Row(canonical_id="a", title="A"), _Row(canonical_id="b", title="B")]
    store.write_jsonl("widgets/runs/r1/discover/candidates.jsonl", rows)

    streamed = list(
        store.read_jsonl("widgets/runs/r1/discover/candidates.jsonl", _Row),
    )

    assert streamed == rows


def _rows_then_boom() -> Iterator[_Row]:
    yield _Row(canonical_id="a", title="A")
    msg = "boom mid-stream"
    raise RuntimeError(msg)


def test_interrupted_write_never_leaves_a_partial_artifact(tmp_path: Path) -> None:
    """Resume logic rests on atomicity: presence of an artifact must mean it is complete."""
    store = build_local_disk_artifact_store(data_root=tmp_path)
    key = "widgets/runs/r1/distill/facts.jsonl"
    store.write_jsonl(key, [_Row(canonical_id="old", title="Old")])

    with pytest.raises(RuntimeError, match="boom"):
        store.write_jsonl(key, _rows_then_boom())

    kept = list(store.read_jsonl(key, _Row))
    assert kept == [_Row(canonical_id="old", title="Old")]
