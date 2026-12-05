# Experimental Protocol

Aim: source-supported answers with exact quotes, paragraph context, and identifiable
articles. Status: H1 and the paired-run slice approved; full evaluation design pending.
Tasks live only in [todo.md](../../todo.md); labels here identify research content.

## P.1 Scientific questions

### RQ1 — Source-supported answers (approved H1)

Does selecting exact evidence spans before generation reduce unsupported claims
compared with generating answers and citations together?

- **RQ1.1** Verification: does a separate support check improve results beyond
  exact-span attribution alone, at matched answer coverage?
- **RQ1.2** Inspection: do exact quotes with paragraph/article context improve
  human verification speed and accuracy over paragraph-level citations?
- Measure unsupported claims, citation support, answer correctness, and useful coverage.
- Exact quote correspondence does not establish semantic support or source truth;
  zero observed errors cannot establish universally hallucination-free answers.

### RQ2 — Evidence graph (optional)

Do supported semantic relations between passages improve answers requiring multiple
passages compared with retrieval without semantic edges?

- Measure evidence recall, answer support, edge correctness, and added compute.
- Distinguish quote → paragraph → article structure from inferred semantic relations;
  similarity and visual proximity do not establish support.

### RQ3 — Local inference (deployment constraint)

How much useful answer coverage can a fully local system retain at an agreed
support-quality target within 8 GB VRAM?

- Measure support errors, coverage, latency, and peak memory.
- Include embeddings, verification, logging, and external requests in the privacy boundary.

### First-study scope (§1.2)

Both H1 arms receive identical ordered paragraphs. Semantic graph retrieval is a
follow-up triggered by a pattern of missing multi-passage evidence in the error
analysis. Preserve paragraph and paper identifiers for inspecting such cases.
Independent model verification and timed reviewer studies are separate follow-ups.
Blind human support judgments remain part of H1 evaluation.

Run both arms with the same local model and quantization. Record runtime and memory
where measurable. An 8 GiB GPU is the deployment target; comparing hardware or
model sizes would answer a different question.

### Running one pair

With Ollama running locally and a model already installed, prepare a JSON case such as
`{"question":"Where did A win?","paragraphs":{"p1":"A beat B on X."}}`.
Run `uv run python -m atomic_hedgehog.paired case.json MODEL pair.zip` using the local
model name. Give reviewers only `review.json`. Split each answer into factual claims,
mark support against the cited passages, flag lost qualifiers, and record completeness.
Keep `audit.json` for unblinding and protocol-adherence checks. Missing or inaccurate
citations remain visible. Malformed model responses fail the run.

## P.2 Experimental choices — unapproved

### P.2.1 Task and conditions

- **Dataset:** QASPER offers scientific-paper QA with evidence and unanswerable cases;
  retrieval is within the specified paper. Figure/table exclusions change the benchmark.
- **Alternatives:** SciFact tests claim verification (official test labels hidden);
  PubMedQA supplies context, so added retrieval changes its task. See [sources](../references/README.md).
- **Comparison:** ordinary cited generation versus evidence-first generation;
  extractive quotations and a separate verification/rejection condition remain candidates.
- **Controls:** hold generator, quantization, retrieved evidence, prompt rules where
  applicable, and token budget fixed; record necessary prompt differences and added cost.
- **Earlier rejection proposal:** BM25 and compact dense baselines; choose the primary
  on development data using a predefined criterion. Compare rejection against confidence-only
  rejection at matched coverage. Question-only and gold-evidence arms are diagnostics.

### P.2.2 Evaluation

- Preserve official splits, paper grouping, answer types, and evidence annotations;
  freeze subsets, exclusions, thresholds, and failure handling before testing.
- Separate answer correctness, support, and coverage; lexical overlap is not factuality.
- Use blinded human review and a fixed rubric; the intervention's verifier cannot be
  the sole evaluator. Record disagreements and grading limitations.
- Justify sample size using desired precision/effect and development-only estimates;
  report paired, paper-clustered uncertainty and repeated-run variation where relevant.

## P.3 Scientific reproducibility — agreed requirement

### P.3.1 Environment and inputs

- Pin Python/dependencies, model revisions, quantization, datasets, splits, and hashes.
- Record hardware/runtime libraries. Observed 2026-10-18: i7-13700H, 31 GiB RAM,
  RTX 4070 Laptop (8,188 MiB VRAM), 184 GiB free disk; availability varies.
- Candidate execution: one quantized 3–4B model, CPU retrieval, cached embeddings,
  bounded contexts, sequential GPU work; 7–8B feasibility requires measurement.

### P.3.2 Runs and results

- Retain setup/run commands, code revision/local changes, configurations, prompts,
  seeds, decoding settings, outputs, and failures; validate identity before cache reuse.
- Distinguish saved-output replay from fresh inference; seeds alone do not guarantee equality.
- Freeze [hypotheses](hypotheses.md); version scoring code, review rubrics, annotations,
  and per-example results. Report uncertainty, failures, runtime, memory, and negative results.
- Reproducible local execution is required; infrastructure provisioning is outside scope.

## P.4 Architecture and inherited evidence — provisional

- Current code includes ranking utilities and the H1 paired runner. Unsafe numeric grounding and report
  contracts were removed under approved cleanup; the runner checks literal quote offsets and records model answers. Unsupported capabilities must fail explicitly.
- Candidate: a small modular application, pure core, and selective ports/adapters;
  final boundaries follow the approved experiment. No code port is approved here.
- The removed growth note prescribed strong-model SQL/FTS over typed entity/period
  keys, optional embeddings, and hard quote/digit/citation gates. This is historical
  direction, not an established winner or complete factuality guarantee.
- Recorded dense-retrieval, whitening, and lexical-mismatch failures are limited to
  their tested conditions; they do not disprove dense retrieval or BM25 generally.
- Iterative retrieval was historically rejected over reproducibility concerns;
  that is a scoped design decision, not evidence of scientific ineffectiveness.
- The earlier passage-to-proposition information-loss question remains a diagnostic
  candidate, subordinate to the user's primary attribution objective.
- Historical idea reconciliation remains incomplete. Literature lessons and reading
  limitations are centralized in [references](../references/README.md).

## P.5 Next decision

Agree on RQ1's scope, then dataset, comparisons, quality/coverage targets, annotation
capacity, and runtime budget. Restate the full scientific proposal before approval.
