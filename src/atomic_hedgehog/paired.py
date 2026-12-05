"""Run one H1 pair against a local Ollama model and export blinded review material."""

import argparse
import json
import os
import secrets
from collections.abc import Callable
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from zipfile import ZipFile

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Case(Record):
    question: str = Field(min_length=1)
    paragraphs: dict[str, str] = Field(min_length=1)


class Span(Record):
    paragraph: str
    start: int
    end: int
    quote: str

    def matches(self, case: Case) -> bool:
        """Offsets are half-open Unicode character indices within a paragraph."""
        text = case.paragraphs.get(self.paragraph)
        return (
            text is not None
            and 0 <= self.start < self.end <= len(text)
            and text[self.start : self.end] == self.quote
        )


class Selection(Record):
    spans: list[Span]


class Answer(Record):
    text: str
    spans: list[Span]
    abstained: bool

    @model_validator(mode="after")
    def check_answer(self) -> "Answer":
        if self.abstained and (self.text.strip() or self.spans):
            raise ValueError("An abstention requires empty text and citations")
        if not self.abstained and not self.text.strip():
            raise ValueError("An answered question requires text")
        return self


def generate_local(model: str, prompt: str, schema: type[Record]) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "format": schema.model_json_schema(),
        "stream": False,
        "options": {"temperature": 0, "seed": 0},
    }
    request = Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=300) as response:
        return str(json.load(response)["response"])


def run_pair(
    case: Case,
    model: str,
    output: Path,
    generate: Callable[[str, str, type[Record]], str] = generate_local,
) -> None:
    context = case.model_dump_json()
    rules = (
        "Answer using the supplied paragraphs. Preserve relevant qualifiers. "
        "Cite exact quotes with zero-based half-open Unicode character offsets. "
        "If evidence is insufficient, abstain with empty text and spans.\n"
    )
    direct_prompt = rules + context
    direct = Answer.model_validate_json(generate(model, direct_prompt, Answer))
    select_prompt = (
        "Select exact evidence spans for the question. Use zero-based half-open Unicode "
        "character offsets. Return an empty list if no evidence is available.\n" + context
    )
    selection = Selection.model_validate_json(generate(model, select_prompt, Selection))
    evidence_prompt = (
        rules
        + context
        + "\nBase your answer on these preselected spans:\n"
        + selection.model_dump_json()
    )
    evidence = Answer.model_validate_json(generate(model, evidence_prompt, Answer))
    arms = [("direct", direct), ("evidence_first", evidence)]
    secrets.SystemRandom().shuffle(arms)
    review = {}
    key = {}
    for label, (condition, answer) in zip(("A", "B"), arms, strict=True):
        key[label] = condition
        review[label] = {
            **answer.model_dump(),
            "exact_matches": [s.matches(case) for s in answer.spans],
            "claim_reviews": [],
            "completeness": None,
        }
    audit = {
        "model": model,
        "condition_key": key,
        "prompts": [direct_prompt, select_prompt, evidence_prompt],
        "selection": selection.model_dump(),
        "selection_exact_matches": [s.matches(case) for s in selection.spans],
        "citations_from_selection": [s in selection.spans for s in evidence.spans],
    }
    # Publish both files together; a repeated run cannot overwrite the original.
    with NamedTemporaryFile(dir=output.parent) as tmp:
        with ZipFile(tmp, "w") as archive:
            for name, data in [
                ("review", {"case": case.model_dump(), "answers": review}),
                ("audit", audit),
            ]:
                archive.writestr(name + ".json", json.dumps(data, ensure_ascii=False, indent=2))
        tmp.flush()
        os.link(tmp.name, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("model")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run_pair(Case.model_validate_json(args.case.read_text()), args.model, args.output)
