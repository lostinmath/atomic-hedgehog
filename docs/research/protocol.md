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

## P.2 Experimental design — thresholds pending

### P.2.1 Task and conditions

Use QASPER within-paper QA. Develop on the training and development splits;
reserve the official test split for the frozen protocol. Preserve all references per
question, including disagreements about answerability. Keep table/figure-dependent
cases identifiable and report exclusions and reasons for the text-only evaluation.
Use one BM25 paragraph ranking per question, shared verbatim across both arms.
Choose retrieval depth and context limit on development data; freeze before testing.
The model sees the question and ordered paragraphs only. Reference answers and
annotated evidence are for evaluation. An oracle-evidence replay is diagnostic.

### P.2.2 Evaluation

- Blind reviewers to condition. Split responses into independently checkable claims.
  Label each supported, contradicted, or insufficiently supported by its cited text.
  Missing citations count as insufficient support. Record omitted qualifiers and
  incorrect generalizations separately; omissions can lower completeness even when
  every stated claim is supported.
- Primary error rate: total contradicted plus insufficient claims divided by total
  factual claims. Report denominators; zero claims yield an undefined rate.
  Report answer correctness and completeness against all available reference answers.
- Report answered questions divided by all assigned questions per arm, plus separate
  counts for abstentions and execution failures. Never drop failed pairs silently.
  Show joint-answer results as a sensitivity analysis; they describe a selected subset.
- Compute paired uncertainty by resampling whole papers. Freeze the coverage
  tolerance, meaningful effect, sample size and handling of ambiguous references
  under §2.3 using development data. If coverage equivalence cannot be established,
  report results descriptively without declaring H1 supported.

## P.3 Scientific reproducibility — agreed requirement

### P.3.1 Environment and inputs

- Pin Python/dependencies, model revisions, quantization, datasets, splits, and hashes.
- Record hardware/runtime libraries. Observed 2026-10-18: i7-13700H, 31 GiB RAM,
  RTX 4070 Laptop (8,188 MiB VRAM), 184 GiB free disk; availability varies.
- Candidate execution: one quantized 3–4B model, CPU retrieval, cached embeddings,
  bounded contexts, sequential GPU work; 7–8B feasibility requires measurement.

#### First-study execution record (§2.2)

Each evaluated run must identify the exact model digest and quantization, local
runtime version, device and driver, code revision, dependency lock or environment
snapshot, dataset archive hash, split and case IDs. Record the ordered paragraph
IDs, prompts, decoding options, context limit and generated outputs. Preserve a
manifest for failed attempts as well as successful pairs.

Use the same model for all three calls in a pair. Report end-to-end wall time for
each arm including evidence selection. Record cold-start versus warm execution;
record device peak memory only when instrumentation is available, otherwise mark
it unmeasured. Verify the 8 GiB target on the intended GPU before making feasibility
claims. The current pair archive supplies prompts and outputs; full run provenance
and failure accounting are implementation work for §4.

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
