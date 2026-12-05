import json
from zipfile import ZipFile

import pytest

from atomic_hedgehog.paired import Answer, Case, Selection, Span, run_pair


def test_exact_quote_allows_unsupported_claim_to_reach_blind_review(tmp_path):
    quote = "With frozen embeddings, A beat B on X."
    case = Case(question="Under what conditions?", paragraphs={"p": quote})
    span = Span(paragraph="p", start=0, end=len(quote), quote=quote)
    calls = []

    def generate(model, prompt, schema):
        assert case.model_dump_json() in prompt
        calls.append(schema)
        if schema is Selection:
            return Selection(spans=[span]).model_dump_json()
        return Answer(
            text="A beats B across datasets.", spans=[span], abstained=False
        ).model_dump_json()

    path = tmp_path / "pair.zip"
    run_pair(case, "fixture", path, generate)
    assert calls == [Answer, Selection, Answer]
    with ZipFile(path) as archive:
        review = json.loads(archive.read("review.json"))
        audit = json.loads(archive.read("audit.json"))
    assert set(audit["condition_key"].values()) == {"direct", "evidence_first"}
    for answer in review["answers"].values():
        assert answer["exact_matches"] == [True]
        assert answer["claim_reviews"] == []
        assert answer["text"] == "A beats B across datasets."
    with pytest.raises(FileExistsError):
        run_pair(case, "fixture", path, generate)


@pytest.mark.parametrize(
    "start,end,quote", [(-1, 1, "雪"), (0, 3, "雪林"), (0, 1, "林"), (1, 1, "")]
)
def test_bad_offsets_or_text_fail_correspondence(start, end, quote):
    case = Case(question="q", paragraphs={"p": "雪林"})
    assert not Span(paragraph="p", start=start, end=end, quote=quote).matches(case)
