# atomic-hedgehog

A hexagonal evidence pipeline for atomic, cited, byte-verifiable facts: documents in,
typed fact records out, every datum carrying a verbatim quote with character offsets
back to content-addressed source bytes — so a citation is checked by comparison, never
trusted on a model's word. The domain core is dependency-free; third-party libraries
live only in adapters; stage boundaries are persistence boundaries, and the query-side
store is a rebuildable projection of append-only run artifacts.

## The architecture patterns this repo demonstrates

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

## Lineage

Extracted from a private client project; history starts clean by design. Only the
generic, evidence-supported pieces are ported — each with its mirrored tests — and the
unbuilt areas carry `GROWTH.md` notes recording what belongs there and which designs
the source project's measurements already disproved.
