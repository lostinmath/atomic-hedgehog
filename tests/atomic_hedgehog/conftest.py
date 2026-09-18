"""Shared fakes + fixtures for atomic_hedgehog tests."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Iterator

import pytest
from pydantic import BaseModel

from atomic_hedgehog.runtime.recorder import RunRecorder


class RecordingArtifactStore:
    """In-memory `ArtifactStore` double that captures every write keyed by logical path."""

    def __init__(self) -> None:
        self.jsonl_writes: dict[str, list[BaseModel]] = {}
        self.json_writes: dict[str, BaseModel] = {}
        self.text_writes: dict[str, str] = {}
        self.bytes_writes: dict[str, bytes] = {}

    def write_jsonl(self, key: str, rows: Iterable[BaseModel]) -> None:
        self.jsonl_writes[key] = list(rows)

    def write_json(self, key: str, model: BaseModel) -> None:
        self.json_writes[key] = model

    def write_text(self, key: str, text: str) -> None:
        self.text_writes[key] = text

    def write_bytes(self, key: str, content: bytes) -> None:
        self.bytes_writes[key] = content

    def write_bytes_content_addressed(
        self,
        *,
        topic_id: str,
        content: bytes,
        extension: str,
    ) -> str:
        digest = hashlib.sha256(content).hexdigest()
        key = f"{topic_id}/content/{digest}.{extension}"
        self.bytes_writes[key] = content
        return key

    def write_text_content_addressed(
        self,
        *,
        topic_id: str,
        text: str,
        extension: str,
    ) -> str:
        return self.write_bytes_content_addressed(
            topic_id=topic_id,
            content=text.encode("utf-8"),
            extension=extension,
        )

    def read_jsonl[T: BaseModel](self, key: str, row_type: type[T]) -> Iterator[T]:
        if key not in self.jsonl_writes:
            raise FileNotFoundError(key)
        for stored in self.jsonl_writes[key]:
            yield row_type.model_validate_json(stored.model_dump_json())

    def exists(self, key: str) -> bool:
        return key in self.json_writes or key in self.bytes_writes or key in self.text_writes

    def read_bytes(self, key: str) -> bytes:
        if key in self.bytes_writes:
            return self.bytes_writes[key]
        if key in self.json_writes:
            return self.json_writes[key].model_dump_json().encode("utf-8")
        raise FileNotFoundError(key)


@pytest.fixture
def recording_store() -> RecordingArtifactStore:
    """Fresh in-memory store for one test."""
    return RecordingArtifactStore()


@pytest.fixture
def recorder(recording_store: RecordingArtifactStore) -> RunRecorder:
    """`RunRecorder` over the in-memory store with deterministic run + topic ids."""
    return RunRecorder(store=recording_store, run_id="r1", topic_id="widgets")
