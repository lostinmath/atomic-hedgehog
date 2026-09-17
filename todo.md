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

## Porting order

### P0 — skeleton
- [ ] pyproject (uv), ruff + mypy + pytest gates, MIT license, CI (lint+test)
- [ ] `core/` layout: ports, entities, values, report contract — empty-of-domain names
- [ ] README: what the repo is, the ten patterns above, honest lineage note

### P1 — the crown jewels (generic, tested, port first)
- [ ] `core/values` — digit runs, whole-run grounding, magnitude parsing (+ tests)
- [ ] `core/report` — typed blocks/cells/citations/gaps contract (+ tests)
- [ ] content-addressed local store + atomic writes (+ tests)
- [ ] DuckDB projection store + read cache + read-only open (+ tests)
- [ ] run recorder: run dirs, checkpoints, sentinel soft-stop, resume (+ tests)
- [ ] provenance recorder: environment fingerprint, model fingerprints, config snapshots

### P2 — ingest, generic only
- [ ] http fetch adapter + normalize (html/jats/pdf → anchored markdown) + chunking
- [ ] NEW: arXiv discover adapter (id-stable, public)
- [ ] fold (JSONL → projection), incremental skip
- [ ] extraction step scaffold (proposition-first) — prompts arrive with the topics, not here

### P3 — answering + rendering
- [ ] ask-lane (H12 design from the private repo, once proven): SQL/FTS query tools +
      code-side gates → report contract
- [ ] render (html/pdf/docx) with references bundling (loud when skipped)

### P4 — public topics
- [ ] `ml_lit`: arXiv corpus (TSF · stochastic prediction · RL · CV · 3DGS · non-convex
      optimization & guarantees · distillation · LLM leading works · NN math transforms);
      questions self-authored; output = living cited SOTA dossier
- [ ] `hsr_builds`: patch-versioned stat facts; deterministic damage-calc module
      (unit-tested formulas over cited inputs — the LLM never does arithmetic);
      team recommendations with full provenance

### Left behind, deliberately
- local-7B synthesis lane (frozen in the source repo at `qwen-pipeline-frozen-2026-09-14`)
- biomedical encoder/NLI registries, biotech fact vocabulary, relations step (measured
  dead), client topics and everything derived from them
