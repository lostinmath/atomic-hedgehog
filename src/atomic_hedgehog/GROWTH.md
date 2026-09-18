# Growth — package root (composition seam, CLI, pipelines)

**What belongs here**: `composition.py` — the one module that knows every adapter,
binds config → adapter factory closures, and owns every lazy import (nowhere else);
`cli.py` and the per-stage `*_pipeline.py` entry points on top of it. Everything
config-driven; no ad-hoc scripts.

**Guiding evidence (source project's ledger)**: the supported answering shape is a
strong model over a typed, keyed, provenance-complete store with code-side gates
(H10: 20/21 questions grounded, 437 citations, every quote byte-verified, zero
embeddings). Composition should make that lane the default wiring; test doubles at
every seam keep smoke tests model-free.

**Do NOT rebuild**: the local-7B synthesis lane as the default read side — its v1
was disproved (H5: 5 of 11 lanes dead by output truncation) and it stays frozen in
the source repo; both v1 falsehoods entered at extraction, not decoding, so no
decoder swap fixes a dirty store.
