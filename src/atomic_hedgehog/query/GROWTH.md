# Growth — query (the ask lane)

**What belongs here** (P3): retrieval as SQL/FTS typed lookup over the DuckDB
projection (typed/entity/period keys + lexical scan), driven by a strong model;
code-side factuality gates on every drafted answer — digit-run grounding,
verbatim-quote check, citation completeness — emitting `QuestionReport`. In the
source project this was the one lane the evidence supported: it grounded nearly
every question with byte-verified citations while using zero embeddings.

**Guiding evidence (source project's ledger)**: retrieval quality is decided by
the store's keys, not by ranking cleverness — every measured retrieval fix moved
less than fixing the typed layer would have.

**Do NOT rebuild**:
- Single-vector dense retrieval as the primary lane: measured on labeled
  citations, relevant facts scored below the top background percentiles — on one
  question below the background MEAN — inside a tight cosine cone. Whitening was
  tested and rejected (flattens the cone, worsens the gap). A modern instruction
  embedder removed the cone and separated one more question, but most stayed
  non-separable: encoder choice is necessary, not sufficient. Embeddings enter
  only as one extra optional index.
- BM25 as the exact-figure rescue: the wanted figure shared zero tokens with the
  question — that vocabulary mismatch is semantic, not lexical. The BM25/RRF/
  cosine implementations themselves are correct and live in `core/algorithms.py`.
- Agentic/iterative retrieval (rejected in the source project: replay-only
  reproducibility).
