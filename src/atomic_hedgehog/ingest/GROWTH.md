# Growth — ingest (discover → acquire → normalize → chunk → fold)

**What belongs here** (P2): the discover/acquire flows over the search + http
adapters; normalize to anchored markdown; chunking; `corpus_fold.py` (JSONL run
artifacts → DuckDB projection, incremental skip); the checkpointed-batch runner
with sentinel soft-stop + resume (proven in the source project — runs survived
kills and resumed from the checkpoint; the helpers live interwoven with the LLM
extract steps there, so they arrive with the flows, not before).

**Guiding evidence (source project's ledger)**:
- Extraction: typed-first extraction fired on ~9% of chunks (H1 DISPROVED);
  proposition-first reached ~89% yield. Extract propositions first; type in a
  second pass — but H2 (value-pass re-typing) was DISPROVED as built: 97.9% of
  facts stayed untyped and every price-typed row was a mis-typed expense cell.
  A second pass needs joint-key cell typing (row·column·caption·scale) and a
  period/region normalizer, with null+gap over guess.
- Normalize must verify body text is present: a TOC-only ingest silently lost a
  report body, and a key vendor page was ingested EMPTY (0 chunks) unnoticed
  (H9) — an empty or thin normalize result is a loud failure, not a stored doc.

**Do NOT rebuild**:
- Column-guess cell typing and any canonicalizer that rewrites a verbatim quote
  (both caused stored falsehoods in the source project; a linker must abstain).
- The relations/graph step as built (H8): 1,627 edges covered 4% of facts,
  51/437 cited facts were in the graph, and 0/5,013 same-question pairs were
  connected within ≤6 hops — build edges only from clean typed facts, or not
  at all.
