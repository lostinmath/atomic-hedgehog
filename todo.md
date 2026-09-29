# atomic-hedgehog — plan

Public home for the generic machinery of a private evidence pipeline, positioned as a
**scientific-rigor artifact**: byte-verifiable citations over scientific literature,
deterministic numeric grounding, and a hypothesis ledger that includes negative results.
It must raise research interest and be useless as a business-intelligence kit.

**Hard rules**
- Code only — never client topics, questions, gold sets, corpora, or their git history.
- Nothing market-shaped, even as demo: no price/revenue/market-size classes or question
  structures. Public fact classes are scientific-claim shapes only.
- Workflow (locked): Investigate → Reason → Propose & discuss → **approval of the exact
  diff** → only then commit. Planning is top-down: system plan → phase plan → block plan →
  diff, discussed at every level before descending. Size gate: blocks under ~50 LOC may
  bundle block plan + diff into one artifact, one approval.

## What this repo demonstrates

1. **Hexagonal (ports & adapters)** — protocols in core; third-party imports only inside
   `adapters/`, grouped by tech; the domain never sees a vendor name.
2. **Composition root** — one module knows every adapter; config → factory closures;
   lazy loading lives there and nowhere else.
3. **Pipes-and-filters with durable seams** — stage boundary = persistence boundary;
   checkpointed batches, sentinel soft-stop, resume.
4. **Rebuildable projection** — append-only JSONL run artifacts are the truth; the DuckDB
   store is a fold-produced projection, deletable and rebuildable.
5. **Content-addressed provenance** — sha-addressed originals; every fact carries a
   verbatim quote + offsets + lineage; citations are byte-checkable.
6. **Deterministic verification gates as pure functions** — digit-run grounding,
   quote-in-source checks, citation completeness; model opinions never override
   arithmetic-checkable truth.
7. **Loud failure** — no silent fallbacks; filtered/failed items become typed gap records.
8. **Typed contracts** — frozen configs 1:1 with YAML; closed unions; halt on malformed.
9. **Registry-pinned models** — refuse to load unpinned weights.
10. **Test doubles at composition seams** — fakes + golden configs; tests mirror paths.

## Port gate — evidence per piece

Only pieces whose hypothesis-ledger verdict in the source project is SUPPORTED are
eligible; each arrives by copy + strip + mirrored test, one block at a time through the
workflow above.

| Eligible piece | Verdict |
|---|---|
| digit/quote grounding (`core/values`) | SUPPORTED — the factuality workhorse; caught real falsehoods |
| typed report contract (`core/report`) | SUPPORTED — gap-explicit answer shape the gates emit into |
| content-addressed store + atomic writes | SUPPORTED — citations byte-verified against stored bytes |
| DuckDB projection + read cache | SUPPORTED — read model behind the supported SQL-lookup lane |
| run recorder / checkpoint / resume | SUPPORTED — runs survived kills and resumed |
| provenance snapshots | SUPPORTED — a run's stack + weights identity recoverable from the run alone |
| pure algorithms (BM25 · RRF · guarded cosine) | implementations verified correct; the dense LANE built on them was disproved — kept as standalone algorithms with that note |

Explicitly never ported (disproving verdict in the source ledger): the dense
retrieval/rerank lane · the relations/graph step · NLI-on-quantities policy · the
local-7B synthesis lane. Unbuilt areas carry `GROWTH.md` notes: what belongs there,
the verdict that guides it, the disproved path not to rebuild.

## State

- A P0+P1 **spike exists on branch `spike/p0-p1`** (built ahead of the locked workflow;
  152 tests green, neutralization-grep clean). It is raw material, not adopted code:
  every piece re-enters main only through block-plan + exact-diff approval. Its demo
  vocabulary is market-flavored and will NOT be adopted — replaced by the scientific
  classes below.
- `main` holds the plan.

## Phases (each phase gets its own discussed plan before any block is built)

### P0.5 — hypothesis ledger, day one
`hypotheses.md` at repo root before any code lands: the ledger method (a claim is only
DISPROVED by its own test; adjacent evidence = CHALLENGED; every verdict cites its
measurement) and an empty table — every later block grows against it.

### P1 — adopt the crown jewels from the spike, block by block
values → report contract → algorithms → local store → duckdb store → recorder →
provenance; per block: block plan (design, alternatives, contras) → exact diff → commit.
Demo fact classes for tests/fixtures: **scientific-claim shapes only** —
`benchmark_result · theoretical_guarantee · method_comparison · dataset_property ·
distillation_result` (value shapes pluggable per topic; never one hardcoded union).

### P2 — ingest, generic only
http fetch · normalize (html/xml/pdf → anchored markdown) · chunking · fold ·
checkpointed-batch runner + sentinel/resume · NEW arXiv discover adapter (id-stable).

### P3 — answering + rendering
Retrieval starts life as SQL/FTS typed lookup (the supported lane); embeddings only as
one optional index. Code-side gates → report contract → render with loud reference
bundling. Design imported only after it is proven in the source project.

### P3.5 — embedding geometry study **(HIGH PRIORITY — the scientific centerpiece)**
The source project measured a real retrieval pathology: fact embeddings collapse into
a narrow cone, typed re-encoding made the cone *tighter*, query→relevant margins sit
below the background similarity distribution, and whitening flattened the cone without
recovering the margin. Open question (source ledger H11a/b): embedder-general or
model-specific? Study = port the geometry harness (pairwise-cos cone stat ·
query→relevant margin vs background percentiles · per-label separability) and ablate
encoder families: instruction-tuned dense · asymmetric query/doc prefixes ·
learned-sparse · late-interaction · unsupervised domain adaptation. Baselines: BM25 and
the incumbent vanilla dense bi-encoder, under BEIR-style protocol. Every verdict lands
in `hypotheses.md`; **all published numbers come from the public corpus**. Study design
= its own discussed plan before any block.

### P4 — public topic
- `ml_lit` first: arXiv corpus (TSF · stochastic prediction · RL · CV · 3DGS ·
  non-convex optimization & guarantees · distillation · LLM leading works · NN math
  transforms); self-authored questions; output = living cited SOTA dossier. **The
  geometry/ledger measurements are re-run on THIS corpus for any public writeup** —
  private numbers stay private.
- Candidate later topics (user domains, all competitor-safe): mathematics literature ·
  linguistics/languages · botany. Gaming topic dropped 2026-09-28.
- **Eval & baselines (system level):** compare against runnable open SOTA, not vanilla
  RAG — OpenScholar (Nature 2026) and PaperQA2 on the AstaBench (ICLR 2026) literature
  splits: LitQA2-FullText (factoid; PaperQA2 = 85.2% precision / 66.0% accuracy) and
  ScholarQABench long-form (Cite-F1; hosted leaders ≈85% on ScholarQA-CS2). Our added
  metric: byte-level citation verification, which those systems do not enforce.
