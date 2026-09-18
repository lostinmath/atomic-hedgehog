# atomic-hedgehog — porting plan

Public, fresh-history home for the generic pieces of a private evidence-supply pipeline.
**Hard rule**: port CODE only — never client topics, questions, gold sets, feedback files,
corpora, or their git history. Every ported file arrives by copy + strip + its mirrored test.

## What this repo demonstrates (the architecture patterns)

1. **Hexagonal (ports & adapters)** — `core/ports.py` protocols; third-party imports allowed
   ONLY inside `adapters/`, grouped by tech; the domain never sees a vendor name.
2. **Composition root** — one module knows every adapter; config → factory closures;
   lazy loading lives there and nowhere else (no in-function imports).
3. **Pipes-and-filters with durable seams** — stage boundary = persistence boundary;
   every stage reads the prior stage's artifacts; checkpointed batches + sentinel
   soft-stop + resume.
4. **Rebuildable projection** — append-only JSONL run artifacts are the source of truth;
   the DuckDB store is a fold-produced projection, deletable and rebuildable at will.
5. **Content-addressed provenance** — sha-addressed originals; every fact carries
   verbatim quote + char offsets + doc/chunk lineage; citations are byte-checkable.
6. **Deterministic verification gates as pure functions** — digit-run grounding,
   quote-in-source checks, citation-completeness; model opinions never override
   arithmetic-checkable truth.
7. **Loud failure** — no silent fallbacks; filtered/failed items become typed gap
   records; empty decode is an accounted event, not an absence.
8. **Typed contracts** — frozen pydantic configs mapping 1:1 to YAML blocks; closed
   unions and StrEnums; a malformed artifact halts on read.
9. **Registry-pinned models** — every model = (hf id, revision, placement); refuse to
   load unpinned weights.
10. **Test doubles at composition seams** — fakes + golden configs; tests mirror the
    source tree path-for-path.

## Port gate — evidence per piece

Only pieces whose hypothesis-ledger verdict is SUPPORTED get ported.

| P1 piece | Verdict |
|---|---|
| digit/quote gates (`core/values`) | SUPPORTED — caught real falsehoods; the factuality workhorse across silver + v2 |
| report contract (`core/report`) | SUPPORTED — the typed, gap-explicit answer shape the gates emit into |
| content-addressed provenance + atomic writes (local-disk store) | SUPPORTED — 437 citations byte-verified against stored bytes |
| DuckDB projection + read cache | SUPPORTED — rebuildable read model behind the supported SQL-lookup lane (H10) |
| recorder/checkpoint/resume (runtime) | SUPPORTED — runs survived kills and resumed from checkpoints |
| provenance snapshots (runtime) | SUPPORTED — every run's stack + weights identity recoverable from the run alone |
| pure algorithms (BM25 · RRF · guarded cosine) | implementations verified correct; the single-vector dense LANE built on them was DISPROVED — see `query/GROWTH.md` |

Explicitly NOT ported (disproving verdict):

- dense retrieval/rerank lane — **H3**: relevant facts scored below background p99
  (one question below background mean); whitening rejected.
- relations/graph step — **H8**: 0/5,013 same-question pairs connected; 51/437
  cited facts in the graph.
- NLI-on-quantities policy — **H6**: false-dropped TRUE numeric cells; digit
  grounding decides numeric, NLI prose only.
- local-7B synthesis lane — frozen in the source repo at
  `qwen-pipeline-frozen-2026-09-14` (H5 v1 disproved).

Unbuilt areas carry `GROWTH.md` notes: what belongs there, the ledger verdict that
guides it, and the disproved path not to rebuild.

## Porting order

### P0 — skeleton  ✅
- [x] pyproject (uv), ruff + mypy + pytest gates, MIT license, CI (lint+test)
- [x] `core/` layout: ports, entities, values, report contract — empty-of-domain names
- [x] README: what the repo is, the ten patterns above, honest lineage note

### P1 — the crown jewels (generic, tested, port first)  ✅
- [x] `core/values` — digit runs, whole-run grounding, magnitude parsing (+ tests)
- [x] `core/report` — typed blocks/cells/citations/gaps contract (+ tests)
- [x] `core/algorithms` — BM25 · RRF · guarded cosine, lane-decoupled (+ tests)
- [x] content-addressed local store + atomic writes (+ tests)
- [x] DuckDB projection store + read cache + version-gated open (+ tests)
- [x] run recorder: run dirs, RunSource fallthrough, reuse audit (+ tests) —
      checkpoint/sentinel helpers were NOT separable from the LLM steps in the
      source distill flow; they arrive in P2 with the ingest flows
- [x] provenance recorder: environment fingerprint, model fingerprints, config snapshots

### P2 — ingest, generic only (trimmed scope: no retrieve port at all)
- [ ] http fetch adapter + normalize (html/xml/pdf → anchored markdown) + chunking
- [ ] NEW: arXiv discover adapter (id-stable, public)
- [ ] fold (JSONL → projection), incremental skip
- [ ] checkpointed-batch runner + sentinel soft-stop + resume (ports with the flows)
- [ ] extraction step scaffold (proposition-first) — prompts arrive with the topics, not here

### P3 — answering + rendering
- [ ] ask-lane (H12 design, once proven in the source repo): retrieval starts life
      as SQL/FTS typed lookup — no dense retrieve; embeddings only ever an extra
      optional index; code-side gates → report contract
- [ ] render (html/pdf/docx) with references bundling (loud when skipped)

### P4 — public topics
- [ ] `ml_lit`: arXiv corpus (TSF · stochastic prediction · RL · CV · 3DGS · non-convex
      optimization & guarantees · distillation · LLM leading works · NN math transforms);
      questions self-authored; output = living cited SOTA dossier
- [ ] `hsr_builds`: patch-versioned stat facts; deterministic damage-calc module
      (unit-tested formulas over cited inputs — the LLM never does arithmetic);
      team recommendations with full provenance
- [ ] pluggable fact-VALUE shapes per topic (see `core/GROWTH.md`): benchmark tuples
      for ml_lit, level-indexed curves for hsr_builds — closed unions, never one
      hardcoded object shape

### Left behind, deliberately
- local-7B synthesis lane (frozen in the source repo at `qwen-pipeline-frozen-2026-09-14`)
- domain encoder/NLI registries, domain fact vocabulary, relations step (measured
  dead), client topics and everything derived from them
