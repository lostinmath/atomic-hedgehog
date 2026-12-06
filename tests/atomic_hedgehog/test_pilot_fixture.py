"""Offline integration test for retrieval, paired generation, and review export."""

import json
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from atomic_hedgehog import paired, pilot


class TestPilotFixture(TestCase):
    def test_retrieved_evidence_reaches_both_review_conditions(self):
        quote = "With frozen embeddings, A beat B on X."
        question = {
            "question_id": "q1",
            "question": "Which model beat B with frozen embeddings?",
            "answers": [{"answer": "GOLD_SENTINEL"}],
        }
        paper = {"full_text": [{"paragraphs": ["DISTRACTOR", quote]}], "qas": [question]}

        def generate(model, prompt, schema):
            self.assertIn(quote, prompt)
            self.assertNotIn("DISTRACTOR", prompt)
            self.assertNotIn("GOLD_SENTINEL", prompt)
            span = paired.Span(paragraph="s0p1", start=0, end=len(quote), quote=quote)
            if schema is paired.Selection:
                return schema(spans=[span]).model_dump_json()
            return schema(text="A", spans=[span], abstained=False).model_dump_json()

        with TemporaryDirectory() as folder:
            dataset = Path(folder) / "sample.json"
            output = Path(folder) / "out"
            dataset.write_text(json.dumps({"paper": paper}))
            with patch.object(pilot, "run_pair", partial(paired.run_pair, generate=generate)):
                self.assertEqual(pilot.run(dataset, "fixture", output, 1, None), 0)

            row = json.loads((output / "cases.jsonl").read_text())
            self.assertEqual(row["status"], "complete")
            self.assertEqual(row["paragraph_ids"], ["s0p1"])
            with ZipFile(output / row["archive"]) as archive:
                answers = json.loads(archive.read("review.json"))["answers"]
                key = json.loads(archive.read("audit.json"))["condition_key"]
            self.assertCountEqual(key.values(), ["direct", "evidence_first"])
            self.assertEqual(set(answers), set(key))
            for answer in answers.values():
                self.assertEqual(answer["exact_matches"], [True])
