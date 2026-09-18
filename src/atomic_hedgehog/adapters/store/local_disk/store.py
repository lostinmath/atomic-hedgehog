"""Local-disk artifact store — implements `ArtifactStore` against a filesystem root.

Swappable with other storage adapters without touching stage flows: the port
`ArtifactStore` is the contract and this adapter is one concrete plug. Logical
keys with `/` separators map to paths under the configured `data_root`.

Every write is atomic — content lands in a sibling temp file and replaces the
target in one rename — so a killed process can never leave a truncated
artifact behind, and the presence of an artifact means it is complete. Resume
logic (distill checkpoints, assemble-tail reuse) rests on that guarantee.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from atomic_hedgehog.core.ports import ArtifactStore


def _replace_with(path: Path, write: Callable[[Path], object]) -> None:
    """Run `write` against a sibling temp path, then atomically replace `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    write(tmp)
    os.replace(tmp, path)


@dataclass(frozen=True)
class LocalDiskArtifactStore:
    """Filesystem-backed artifact store rooted at `data_root`."""

    data_root: Path

    def write_jsonl(self, key: str, rows: Iterable[BaseModel]) -> None:
        """Stream `rows` as JSONL to `<data_root>/<key>`; create parent dirs as needed."""

        def write(tmp: Path) -> None:
            with tmp.open("w", encoding="utf-8") as fh:
                for row in rows:
                    fh.write(row.model_dump_json() + "\n")

        _replace_with(self._resolve(key), write)

    def write_json(self, key: str, model: BaseModel) -> None:
        """Write `model` as pretty-printed JSON to `<data_root>/<key>`; create parents."""
        _replace_with(
            self._resolve(key),
            lambda tmp: tmp.write_text(model.model_dump_json(indent=2), encoding="utf-8"),
        )

    def write_text(self, key: str, text: str) -> None:
        """Write raw `text` to `<data_root>/<key>`; create parents."""
        _replace_with(self._resolve(key), lambda tmp: tmp.write_text(text, encoding="utf-8"))

    def write_bytes(self, key: str, content: bytes) -> None:
        """Write raw `content` bytes to `<data_root>/<key>`; create parents."""
        _replace_with(self._resolve(key), lambda tmp: tmp.write_bytes(content))

    def write_bytes_content_addressed(
        self,
        *,
        topic_id: str,
        content: bytes,
        extension: str,
    ) -> str:
        """Write `content` under `<topic_id>/content/<sha256>.<extension>`; idempotent."""
        content_hash = hashlib.sha256(content).hexdigest()
        key = f"{topic_id}/content/{content_hash}.{extension}"
        path = self._resolve(key)
        if not path.exists():
            _replace_with(path, lambda tmp: tmp.write_bytes(content))
        return key

    def write_text_content_addressed(
        self,
        *,
        topic_id: str,
        text: str,
        extension: str,
    ) -> str:
        """Encode `text` as UTF-8 and write content-addressed."""
        return self.write_bytes_content_addressed(
            topic_id=topic_id,
            content=text.encode("utf-8"),
            extension=extension,
        )

    def read_jsonl[T: BaseModel](self, key: str, row_type: type[T]) -> Iterator[T]:
        """Stream typed rows back from `<data_root>/<key>`; halts if the file is absent."""
        path = self._resolve(key)
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if not stripped:
                    continue
                yield row_type.model_validate_json(stripped)

    def read_bytes(self, key: str) -> bytes:
        """Read back the raw bytes at `<data_root>/<key>`; halts if the file is absent."""
        return self._resolve(key).read_bytes()

    def exists(self, key: str) -> bool:
        """Whether `<data_root>/<key>` is a present file."""
        return self._resolve(key).is_file()

    def list_run_ids(self, *, topic_id: str) -> list[str]:
        """The run directories under a topic, sorted ascending (ids sort chronologically)."""
        runs_dir = self.data_root / topic_id / "runs"
        if not runs_dir.is_dir():
            return []
        return sorted(child.name for child in runs_dir.iterdir() if child.is_dir())

    def _resolve(self, key: str) -> Path:
        return self.data_root / key


def build_local_disk_artifact_store(*, data_root: Path) -> ArtifactStore:
    """Construct a `LocalDiskArtifactStore` rooted at `data_root`."""
    return LocalDiskArtifactStore(data_root=data_root)
