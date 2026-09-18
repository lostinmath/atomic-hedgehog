"""Per-run write facade — narrow frozen value object bound to one run.

`RunRecorder` knows the run's identity (`run_id`, `topic_id`) and the
artefact store; its only responsibility is constructing the
canonical per-run keys and delegating the write to the store.
Stages depend on `RunRecorder`, never on `ArtifactStore` directly.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime

from pydantic import BaseModel

from atomic_hedgehog.core.ports import ArtifactStore
from atomic_hedgehog.core.stages import StageName


def utc_run_id() -> str:
    """Sortable ISO-8601-UTC run identifier safe for filesystem paths."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")


@dataclass(frozen=True)
class RunSource:
    """Read-only view of a past run — provides fallthrough reads for RunRecorder.

    When a RunRecorder is given a source, stages that already exist in the source
    run are skipped and their artifacts are read back from here instead of being
    recomputed.  The source run is never written to.
    """

    store: ArtifactStore
    run_id: str
    topic_id: str

    def question_exists(self, stage: StageName, question_id: str) -> bool:
        return self.store.exists(self._stage_key(stage, f"{question_id}.json"))

    def read_question_bytes(self, stage: StageName, question_id: str) -> bytes:
        return self.store.read_bytes(self._stage_key(stage, f"{question_id}.json"))

    def run_artifact_exists(self, name: str) -> bool:
        """Whether a run-level artifact (e.g. `provenance.json`) is present in the source."""
        return self.store.exists(self._run_key(name))

    def read_run_bytes(self, name: str) -> bytes:
        """Read a run-level artifact's raw bytes from the source run."""
        return self.store.read_bytes(self._run_key(name))

    def _run_key(self, name: str) -> str:
        return f"{self.topic_id}/runs/{self.run_id}/{name}"

    def _stage_key(self, stage: StageName, name: str) -> str:
        return f"{self.topic_id}/runs/{self.run_id}/{stage.value}/{name}"


@dataclass(frozen=True)
class RunRecorder:
    """Frozen value object — run identity + store + canonical key construction.

    `reused` accumulates every per-question artifact this run served from its
    source instead of recomputing, so a replayed deliverable records exactly
    which stage outputs came from the older run — the identity of the run stays
    frozen; only this audit list grows.
    """

    store: ArtifactStore
    run_id: str
    topic_id: str
    source: RunSource | None = None
    reused: list[tuple[StageName, str]] = field(default_factory=list)

    def write_stage_jsonl(self, *, stage: StageName, name: str, rows: Iterable[BaseModel]) -> None:
        """Stream typed `rows` to `<stage>/<name>` under the run dir."""
        self.store.write_jsonl(self._stage_key(stage, name), rows)

    def write_stage_manifest(self, *, stage: StageName, manifest: BaseModel) -> None:
        """Persist a stage manifest to `<stage>/manifest.json` under the run dir."""
        self.store.write_json(self._stage_key(stage, "manifest.json"), manifest)

    def write_run_json(self, *, name: str, model: BaseModel) -> None:
        """Persist a run-level typed model under the run dir (e.g. `provenance.json`)."""
        self.store.write_json(self._run_key(name), model)

    def write_run_text(self, *, name: str, text: str) -> None:
        """Persist raw text under the run dir (e.g. `git_diff.patch`, config snapshots)."""
        self.store.write_text(self._run_key(name), text)

    def write_run_jsonl(self, *, name: str, rows: Iterable[BaseModel]) -> None:
        """Stream typed `rows` to a run-level JSONL artefact (e.g. `events.jsonl`)."""
        self.store.write_jsonl(self._run_key(name), rows)

    def write_stage_json(self, *, stage: StageName, name: str, model: BaseModel) -> None:
        """Persist a typed model to `<stage>/<name>` under the run dir."""
        self.store.write_json(self._stage_key(stage, name), model)

    def write_stage_bytes(
        self,
        *,
        stage: StageName,
        name: str,
        content: bytes,
    ) -> None:
        """Persist raw `content` bytes to `<stage>/<name>` under the run dir."""
        self.store.write_bytes(self._stage_key(stage, name), content)

    def write_question_json(self, *, stage: StageName, question_id: str, model: BaseModel) -> None:
        """Persist a per-question typed model to `<stage>/<question_id>.json`."""
        self.store.write_json(self._stage_key(stage, f"{question_id}.json"), model)

    def question_exists(
        self, *, stage: StageName, question_id: str, here_only: bool = False
    ) -> bool:
        """True if the stage artifact is present in this run or its source.

        `here_only` restricts the check to this run's own store: once an
        upstream stage of a question has been recomputed fresh, a downstream
        artifact from the source belongs to the OLD upstream output — serving
        it would silently mix two computation chains in one deliverable.
        """
        if self.store.exists(self._stage_key(stage, f"{question_id}.json")):
            return True
        if here_only:
            return False
        return self.source is not None and self.source.question_exists(stage, question_id)

    def read_question_bytes(self, *, stage: StageName, question_id: str) -> bytes:
        """Read from this run; fall through to source when not written here yet.

        A fall-through read is recorded in `reused`, so the run's manifest can
        state which artifacts were replayed rather than recomputed. With no
        source and nothing written here, the final read raises naturally.
        """
        key = self._stage_key(stage, f"{question_id}.json")
        if self.store.exists(key):
            return self.store.read_bytes(key)
        if self.source is not None:
            self.reused.append((stage, question_id))
            return self.source.read_question_bytes(stage, question_id)
        return self.store.read_bytes(key)

    def read_stage_bytes(self, *, stage: StageName, name: str) -> bytes:
        """Read raw bytes back from `<stage>/<name>` under the run dir."""
        return self.store.read_bytes(self._stage_key(stage, name))

    def read_stage_jsonl[T: BaseModel](
        self,
        *,
        stage: StageName,
        name: str,
        row_type: type[T],
    ) -> Iterator[T]:
        """Stream typed rows back from `<stage>/<name>` under the run dir."""
        return self.store.read_jsonl(self._stage_key(stage, name), row_type)

    def stage_artifact_exists(self, *, stage: StageName, name: str) -> bool:
        """Whether `<stage>/<name>` is present under the run dir."""
        return self.store.exists(self._stage_key(stage, name))

    def write_content_bytes(self, *, content: bytes, extension: str) -> str:
        """Write content-addressed bytes under this topic; return the CAS key."""
        return self.store.write_bytes_content_addressed(
            topic_id=self.topic_id,
            content=content,
            extension=extension,
        )

    def write_content_text(self, *, text: str, extension: str) -> str:
        """Write content-addressed text under this topic; return the CAS key."""
        return self.store.write_text_content_addressed(
            topic_id=self.topic_id,
            text=text,
            extension=extension,
        )

    def read_content_text(self, key: str) -> str:
        """Read back content-addressed text by its CAS key."""
        return self.store.read_bytes(key).decode("utf-8")

    def _run_key(self, name: str) -> str:
        return f"{self.topic_id}/runs/{self.run_id}/{name}"

    def _stage_key(self, stage: StageName, name: str) -> str:
        return f"{self.topic_id}/runs/{self.run_id}/{stage.value}/{name}"
