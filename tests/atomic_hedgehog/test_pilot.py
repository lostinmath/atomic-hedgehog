import json
from urllib.error import URLError

from atomic_hedgehog import pilot


def test_pilot_records_failures_and_sends_only_retrieved_text(tmp_path, monkeypatch):
    questions = [
        {"question_id": str(i), "question": "Yield?", "answers": [{"gold": "secret"}]}
        for i in range(2)
    ]
    dataset = tmp_path / "dev.json"
    dataset.write_text(
        json.dumps(
            {"paper": {"full_text": [{"paragraphs": ["Idle.", "Yield."]}], "qas": questions}}
        )
    )
    calls = []

    def pair(case, model, path):
        calls.append(case.model_dump())
        if len(calls) == 1:
            raise URLError("unavailable")
        path.touch()

    monkeypatch.setattr(pilot, "run_pair", pair)
    output = tmp_path / "out"
    assert pilot.run(dataset, "fixture", output, 1, None) == 1
    assert calls == [{"question": "Yield?", "paragraphs": {"s0p1": "Yield."}}] * 2
    first, second = map(json.loads, (output / "cases.jsonl").read_text().splitlines())
    assert first["status"] == "failed"
    assert second["references"] == [{"gold": "secret"}]
    assert (output / second["archive"]).exists()
