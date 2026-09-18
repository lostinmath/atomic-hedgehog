# Growth — query (the ask lane)

**What belongs here** (P3): retrieval as SQL/FTS typed lookup over the DuckDB
projection (typed/entity/period keys + lexical scan), driven by a strong model;
code-side factuality gates on every drafted answer — digit-run grounding,
verbatim-quote check, citation completeness — emitting `QuestionReport`. This is
the H12 design: the one lane the source project's evidence supports (H10:
20/21 questions grounded, 437 byte-verified citations, zero embeddings used).

**Guiding evidence (source project's ledger)**: retrieval quality is decided by
the store's keys, not by ranking cleverness — every measured retrieval fix moved
less than fixing the typed layer would have.

**Do NOT rebuild**:
- Single-vector dense retrieval as the primary lane (H3 DISPROVED for the
  financial half): relevant facts scored below the background p99 — on one
  question below the background MEAN — inside a cosine cone of 0.796; whitening
  was tested and rejected (flattens the cone, worsens the gap). Embeddings enter
  only as one extra optional index.
- BM25 as the pin-rescue (H4): the wanted figure shared zero tokens with the
  question — that vocabulary mismatch is semantic, not lexical. The BM25/RRF/
  cosine implementations themselves are correct and live in `core/algorithms.py`.
- Agentic/iterative retrieval (rejected in the source project: replay-only
  reproducibility).
