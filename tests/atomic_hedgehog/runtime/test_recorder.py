"""Cover `RunRecorder` — canonical key construction + delegation to the store."""

from __future__ import annotations

import hashlib

from pydantic import BaseModel, ConfigDict

from atomic_hedgehog.core.stages import StageName
from atomic_hedgehog.runtime.recorder import RunRecorder, RunSource
from tests.atomic_hedgehog.conftest import RecordingArtifactStore

_STRICT = ConfigDict(frozen=True, extra="forbid")


class _Row(BaseModel):
    model_config = _STRICT
    value: int


class _Manifest(BaseModel):
    model_config = _STRICT
    count: int


def test_write_stage_jsonl_uses_stage_value_in_key(recorder, recording_store) -> None:
    """`<topic>/runs/<run_id>/<stage.value>/<name>` is the canonical stage-JSONL key."""
    rows = [_Row(value=1), _Row(value=2)]
    recorder.write_stage_jsonl(stage=StageName.discover, name="candidates.jsonl", rows=rows)
    assert recording_store.jsonl_writes == {"widgets/runs/r1/discover/candidates.jsonl": rows}


def test_write_stage_manifest_writes_manifest_json(recorder, recording_store) -> None:
    """Manifest writes always land at `<stage>/manifest.json`."""
    manifest = _Manifest(count=42)
    recorder.write_stage_manifest(stage=StageName.discover, manifest=manifest)
    assert recording_store.json_writes == {"widgets/runs/r1/discover/manifest.json": manifest}


def test_write_run_json_lands_directly_under_run_dir(recorder, recording_store) -> None:
    """Run-level pydantic writes skip the stage segment."""
    manifest = _Manifest(count=1)
    recorder.write_run_json(name="provenance.json", model=manifest)
    assert recording_store.json_writes == {"widgets/runs/r1/provenance.json": manifest}


def test_write_run_text_lands_directly_under_run_dir(recorder, recording_store) -> None:
    """Run-level text writes skip the stage segment."""
    recorder.write_run_text(name="git_diff.patch", text="diff body")
    assert recording_store.text_writes == {"widgets/runs/r1/git_diff.patch": "diff body"}


def test_write_run_jsonl_streams_to_run_level_artefact(recorder, recording_store) -> None:
    """Run-level JSONL writes skip the stage segment (used for `events.jsonl`)."""
    rows = [_Row(value=7)]
    recorder.write_run_jsonl(name="events.jsonl", rows=rows)
    assert recording_store.jsonl_writes == {"widgets/runs/r1/events.jsonl": rows}


def test_write_content_bytes_uses_topic_scoped_cas_key(recorder, recording_store) -> None:
    """`write_content_bytes` returns the `<topic>/content/<sha>.<ext>` key."""
    key = recorder.write_content_bytes(content=b"hello", extension="bin")
    digest = hashlib.sha256(b"hello").hexdigest()
    assert key == f"widgets/content/{digest}.bin"
    assert recording_store.bytes_writes[key] == b"hello"


def test_write_content_text_encodes_then_cas(recorder, recording_store) -> None:
    """`write_content_text` encodes UTF-8 then content-addresses."""
    key = recorder.write_content_text(text="hi", extension="txt")
    digest = hashlib.sha256(b"hi").hexdigest()
    assert key == f"widgets/content/{digest}.txt"


def test_read_stage_jsonl_round_trips_pydantic_rows(recorder, recording_store) -> None:
    """`read_stage_jsonl` round-trips pydantic rows previously written under the same key."""
    rows = [_Row(value=1), _Row(value=2)]
    recorder.write_stage_jsonl(stage=StageName.discover, name="candidates.jsonl", rows=rows)
    streamed = list(
        recorder.read_stage_jsonl(
            stage=StageName.discover,
            name="candidates.jsonl",
            row_type=_Row,
        ),
    )
    assert [row.value for row in streamed] == [1, 2]


def _replay_pair(recording_store):
    source_store = RecordingArtifactStore()
    source = RunSource(store=source_store, run_id="r0", topic_id="widgets")
    replay = RunRecorder(store=recording_store, run_id="r1", topic_id="widgets", source=source)
    return source_store, replay


def test_source_fallthrough_read_is_recorded_as_reused(recording_store) -> None:
    """An artifact served from the source run leaves an audit entry."""
    source_store, replay = _replay_pair(recording_store)
    source_store.json_writes["widgets/runs/r0/verify/Q1.json"] = _Row(value=7)
    raw = replay.read_question_bytes(stage=StageName.verify, question_id="Q1")
    assert b'"value":7' in raw.replace(b" ", b"")
    assert replay.reused == [(StageName.verify, "Q1")]


def test_read_from_own_store_records_nothing(recorder, recording_store) -> None:
    recording_store.json_writes["widgets/runs/r1/verify/Q1.json"] = _Row(value=7)
    recorder.read_question_bytes(stage=StageName.verify, question_id="Q1")
    assert recorder.reused == []


def test_here_only_exists_ignores_the_source_run(recording_store) -> None:
    """Once upstream is fresh, a downstream source artifact must not count as
    cached — serving it would mix two computation chains in one deliverable."""
    source_store, replay = _replay_pair(recording_store)
    source_store.json_writes["widgets/runs/r0/verify/Q1.json"] = _Row(value=7)
    assert replay.question_exists(stage=StageName.verify, question_id="Q1")
    assert not replay.question_exists(
        stage=StageName.verify, question_id="Q1", here_only=True
    )
