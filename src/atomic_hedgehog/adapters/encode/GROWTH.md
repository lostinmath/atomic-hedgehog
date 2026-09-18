# Growth — adapters/encode (embedding encoders)

**What belongs here** (optional, late): `Encoder` port implementations behind a
registry of pinned model specs (weights id + revision + dimension + device);
refuse to load unpinned weights; one corpus = one encoder, enforced by the
store's `corpus_meta` check.

**Guiding evidence (source project's ledger)**: embeddings are ONE extra index
over the typed store, never the primary retrieval lane. Single-vector dense
retrieval was disproved for the money/pricing half of the workload (H3:
relevant facts scored below the background p99 inside a 0.796 cosine cone;
whitening rejected — it flattened the cone and worsened the gap). The
supported lane (H10) used zero embeddings.

**Do NOT rebuild**: a dense-first retrieval stack, or encoder swaps folded into
an existing corpus — vectors from different encoders never coexist; changing
encoder means a new topic folder and a re-fold.
