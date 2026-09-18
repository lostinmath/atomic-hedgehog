"""Cover provenance collection + recording helpers."""

from __future__ import annotations

from pathlib import Path

from atomic_hedgehog.runtime.provenance import (
    DecodeParams,
    EnvironmentFingerprint,
    ModelFingerprint,
    Provenance,
    collect_environment,
    collect_provenance,
    record_config_snapshot,
    record_provenance,
)


def test_collect_provenance_returns_strict_pydantic(tmp_path: Path) -> None:
    """`collect_provenance` runs cleanly outside a git repo and returns a `Provenance`."""
    provenance = collect_provenance(repo_root=tmp_path)
    assert isinstance(provenance, Provenance)
    assert provenance.git_commit is None
    assert provenance.git_branch is None
    assert provenance.git_dirty is False
    assert provenance.uv_lock_sha256 is None
    assert provenance.python_version
    assert provenance.platform
    assert provenance.hostname
    assert isinstance(provenance.environment, EnvironmentFingerprint)


def test_collect_environment_degrades_gracefully() -> None:
    """Probes never raise; absent libraries/accelerator are recorded as null keys."""
    env = collect_environment()
    assert isinstance(env, EnvironmentFingerprint)
    assert set(env.library_versions) == {"torch", "transformers", "tokenizers", "numpy", "vllm"}
    assert env.models == ()
    assert env.fingerprint()
    assert len(env.fingerprint()) == 64


def test_environment_fingerprint_is_sensitive_to_model() -> None:
    """Two environments differing only in the model fingerprints must hash differently.

    Decoding params are part of the identity: greedy != sampled.
    """
    base = collect_environment()
    decode = DecodeParams(do_sample=False, seed=0)
    with_model = collect_environment(
        models=(ModelFingerprint(name="qwen3-8b", revision="abc123", decode=decode),)
    )
    assert base.fingerprint() != with_model.fingerprint()
    sampled = collect_environment(
        models=(
            ModelFingerprint(
                name="qwen3-8b",
                revision="abc123",
                decode=DecodeParams(do_sample=True, temperature=0.7, seed=0),
            ),
        )
    )
    assert with_model.fingerprint() != sampled.fingerprint()


def test_collect_provenance_hashes_uv_lock_when_present(tmp_path: Path) -> None:
    """If `uv.lock` is at the repo root, its SHA-256 is recorded."""
    (tmp_path / "uv.lock").write_bytes(b"abc")
    provenance = collect_provenance(repo_root=tmp_path)
    assert provenance.uv_lock_sha256 is not None
    assert len(provenance.uv_lock_sha256) == 64


def test_record_provenance_writes_provenance_json_at_run_root(
    recorder,
    recording_store,
    tmp_path: Path,
) -> None:
    """`record_provenance` persists the snapshot at `<run>/provenance.json`."""
    record_provenance(recorder, repo_root=tmp_path)
    assert "widgets/runs/r1/provenance.json" in recording_store.json_writes


def test_record_config_snapshot_writes_under_configs_subdir(
    recorder,
    recording_store,
) -> None:
    """Config snapshots live under `<run>/configs/<name>` as raw text."""
    record_config_snapshot(recorder, name="topic.yaml", text="search: {}")
    assert recording_store.text_writes == {"widgets/runs/r1/configs/topic.yaml": "search: {}"}
