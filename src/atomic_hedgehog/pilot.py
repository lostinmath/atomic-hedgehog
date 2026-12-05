"""Run a QASPER pilot: python -m atomic_hedgehog.pilot SPLIT.json MODEL NEW_DIR --limit 5."""

import argparse
import hashlib
import json
from itertools import islice
from pathlib import Path
from urllib.error import URLError

from pydantic import BaseModel, ValidationError

from atomic_hedgehog.core.algorithms import bm25, tokenize
from atomic_hedgehog.paired import Case, run_pair


class Section(BaseModel):
    paragraphs: list[str]


class Question(BaseModel):
    question_id: str
    question: str
    answers: list[dict]


class Paper(BaseModel):
    full_text: list[Section]
    qas: list[Question]


def prepare(papers: dict[str, Paper], depth: int):
    for paper_id, paper in papers.items():
        paragraphs = {
            f"s{s}p{p}": text
            for s, section in enumerate(paper.full_text)
            for p, text in enumerate(section.paragraphs)
            if text.strip()
        }
        keys = list(paragraphs)
        corpus = [tokenize(paragraphs[key]) for key in keys]
        for question in paper.qas:
            scores = bm25(tokenize(question.question), corpus)
            indices = sorted(range(len(keys)), key=scores.__getitem__, reverse=True)[:depth]
            yield paper_id, question, {keys[i]: paragraphs[keys[i]] for i in indices}


def run(dataset: Path, model: str, output: Path, depth: int, limit: int | None) -> int:
    if depth < 1 or (limit is not None and limit < 1):
        raise ValueError("depth and limit must be positive")
    data = dataset.read_bytes()
    papers = {k: Paper.model_validate(v) for k, v in json.loads(data).items()}
    output.mkdir()
    failures = 0
    config = {
        "dataset": dataset.name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "model": model,
        "depth": depth,
        "limit": limit,
    }
    (output / "config.json").write_text(json.dumps(config))
    with (output / "cases.jsonl").open("x") as ledger:
        for index, (paper, question, paragraphs) in enumerate(
            islice(prepare(papers, depth), limit)
        ):
            archive = f"{index:06d}.zip"
            row = {
                "paper": paper,
                "question_id": question.question_id,
                "references": question.answers,
                "paragraph_ids": list(paragraphs),
            }
            try:
                case = Case(question=question.question, paragraphs=paragraphs)
                run_pair(case, model, output / archive)
                row.update(status="complete", archive=archive)
            except (
                ValidationError,
                URLError,
                TimeoutError,
                KeyError,
                json.JSONDecodeError,
            ) as exc:
                failures += 1
                row.update(status="failed", error=str(exc))
            ledger.write(json.dumps(row) + "\n")
            ledger.flush()
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("model")
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--depth", type=int, required=True, help="retrieved paragraphs per question"
    )
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    raise SystemExit(int(bool(run(args.dataset, args.model, args.output, args.depth, args.limit))))
