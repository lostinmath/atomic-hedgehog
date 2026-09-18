"""Run provenance — frozen snapshot of code + env state at run start.

Captures the minimum bundle that lets a future reader reproduce a run:
git commit + dirty flag, lockfile hash, python + platform + host, and the
execution-environment fingerprint that governs model reproducibility —
library versions, accelerator (GPU + driver), and the pinned models the run
loads (weights id + revision, and decoding parameters for generative ones).

The environment fingerprint exists because greedy decoding alone does not
make local model inference reproducible: numerical results depend on the
library + accelerator stack and on how the model is decoded and batched.
Recording that surface makes what produced a run explicit, so a reader can
always tell what stack + weights the artefact came from.

Stored alongside the per-run artefacts as `provenance.json`. Probes degrade
gracefully: an absent library or accelerator is recorded as null, never an
error.
"""

from __future__ import annotations

import hashlib
import platform
import re
import socket
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from atomic_hedgehog.runtime.recorder import RunRecorder

_STRICT = ConfigDict(frozen=True, extra="forbid")

_TRACKED_DISTRIBUTIONS = ("torch", "transformers", "tokenizers", "numpy", "vllm")
"""Library distributions whose version change can move model outputs; recorded every run."""


class DecodeParams(BaseModel):
    """The decoding settings under which a model produced its output."""

    model_config = _STRICT

    do_sample: bool
    temperature: float | None = None
    top_p: float | None = None
    seed: int | None = None
    max_new_tokens: int | None = None


class ModelFingerprint(BaseModel):
    """Identity of one model the run loads: which weights (`name` + pinned `revision`),
    in what precision, and — for a generative model — decoded how.

    `revision` is the immutable commit the weights are pinned to, the primary
    reproducibility identity (a hash of the weight bytes would be equivalent but is
    not computed). `decode` is present only for generative models; an encoder, NLI,
    or reranker has none. `batch_mode` records whether batching was static
    (reproducible) or dynamic (batch-composition-dependent, hence not bit-reproducible).
    `device` records where a locally placed model runs — derived from the same
    probe the adapter uses, because vectors are not bit-identical across devices
    and one corpus must stay on one device; null where an engine owns placement.
    """

    model_config = _STRICT

    name: str
    revision: str | None = None
    weights_sha256: str | None = None
    dtype: str | None = None
    decode: DecodeParams | None = None
    batch_mode: str | None = None
    batch_size: int | None = None
    device: str | None = None


class EnvironmentFingerprint(BaseModel):
    """The reproducibility-critical execution surface, hashed into `provenance.json`.

    Deliberately excludes host-identity fields (hostname): the same stack on a
    different host should reproduce, so it must not change the fingerprint. The
    GPU model and driver DO change it, because they change numerical results.
    `models` lists every model the run's pipeline pins and can load.
    """

    model_config = _STRICT

    library_versions: dict[str, str | None]
    cuda_version: str | None
    driver_version: str | None
    gpu_name: str | None
    models: tuple[ModelFingerprint, ...] = ()

    def fingerprint(self) -> str:
        """Deterministic hex digest over the whole surface."""
        return hashlib.sha256(self.model_dump_json().encode("utf-8")).hexdigest()


class Provenance(BaseModel):
    """Frozen run-provenance bundle written to `<topic>/runs/<run_id>/provenance.json`."""

    model_config = _STRICT

    git_commit: str | None
    git_branch: str | None
    git_dirty: bool
    uv_lock_sha256: str | None
    python_version: str
    platform: str
    hostname: str
    environment: EnvironmentFingerprint


def _run_git(repo_root: Path, *args: str) -> str | None:
    """Return `git ...` stdout stripped, or `None` if git is unavailable / repo absent."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _sha256_or_none(path: Path) -> str | None:
    """Return hex SHA-256 of `path` content, or `None` if the file does not exist."""
    if not path.is_file():
        return None
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest


def _dist_version(name: str) -> str | None:
    """Installed version of a distribution, or `None` if it is not installed."""
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _nvidia_smi(*query: str) -> list[str] | None:
    """Run an `nvidia-smi` CSV query, returning the first row's fields, or `None`."""
    try:
        result = subprocess.run(
            ["nvidia-smi", f"--query-gpu={','.join(query)}", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    if result.returncode != 0 or not result.stdout.strip():
        return None
    first_row = result.stdout.strip().splitlines()[0]
    return [field.strip() for field in first_row.split(",")]


def _cuda_version() -> str | None:
    """Driver-reported GPU compute version, or `None` if unavailable."""
    try:
        result = subprocess.run(["nvidia-smi"], capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    if result.returncode != 0:
        return None
    match = re.search(r"CUDA Version:\s*([\d.]+)", result.stdout)
    return match.group(1) if match else None


def collect_environment(
    *, models: tuple[ModelFingerprint, ...] = ()
) -> EnvironmentFingerprint:
    """Probe the local stack into an `EnvironmentFingerprint`; absent parts are null."""
    accelerator = _nvidia_smi("name", "driver_version")
    gpu_name = accelerator[0] if accelerator else None
    driver_version = accelerator[1] if accelerator and len(accelerator) > 1 else None
    return EnvironmentFingerprint(
        library_versions={name: _dist_version(name) for name in _TRACKED_DISTRIBUTIONS},
        cuda_version=_cuda_version(),
        driver_version=driver_version,
        gpu_name=gpu_name,
        models=models,
    )


def collect_provenance(
    *, repo_root: Path, models: tuple[ModelFingerprint, ...] = ()
) -> Provenance:
    """Assemble a `Provenance` snapshot from the repo, interpreter, host, and stack."""
    return Provenance(
        git_commit=_run_git(repo_root, "rev-parse", "HEAD"),
        git_branch=_run_git(repo_root, "rev-parse", "--abbrev-ref", "HEAD"),
        git_dirty=bool(_run_git(repo_root, "status", "--porcelain")),
        uv_lock_sha256=_sha256_or_none(repo_root / "uv.lock"),
        python_version=sys.version.split()[0],
        platform=platform.platform(),
        hostname=socket.gethostname(),
        environment=collect_environment(models=models),
    )


def collect_git_diff(*, repo_root: Path) -> str:
    """Return the working-tree git diff as a single string; empty string if clean."""
    diff = _run_git(repo_root, "diff", "HEAD")
    return diff or ""


def record_provenance(
    recorder: RunRecorder, *, repo_root: Path, models: tuple[ModelFingerprint, ...] = ()
) -> None:
    """Persist a fresh provenance snapshot; also write the lock and `git_diff.patch` if dirty.

    The full `uv.lock` is copied into the run so the exact resolved environment
    is recoverable from the run alone, not only by its hash plus surviving git
    history; `provenance.json`'s `uv_lock_sha256` lets a reader verify the copy.
    """
    provenance = collect_provenance(repo_root=repo_root, models=models)
    recorder.write_run_json(name="provenance.json", model=provenance)
    lock_path = repo_root / "uv.lock"
    if lock_path.is_file():
        recorder.write_run_text(name="uv.lock", text=lock_path.read_text(encoding="utf-8"))
    if provenance.git_dirty:
        recorder.write_run_text(
            name="git_diff.patch",
            text=collect_git_diff(repo_root=repo_root),
        )


def record_config_snapshot(recorder: RunRecorder, *, name: str, text: str) -> None:
    """Persist a verbatim copy of one config file used by the run."""
    recorder.write_run_text(name=f"configs/{name}", text=text)
