# Growth — adapters/nli (entailment verification)

**What belongs here** (P3, prose-only): an `NliClassifier` port implementation —
batched (entailment, neutral, contradiction) triples — used to verify PROSE
claims in the answer gate; label order verified against the registry before a
model is selectable.

**Guiding evidence (source project's ledger)**: H6 — NLI on quantities
false-dropped TRUE numeric cells (a bare-number hypothesis scored contradicted
against the very quote stating it), and claim-level NLI was blind to
label/period errors. The fixed policy is load-bearing: deterministic digit
grounding decides numeric cells; NLI applies to prose only.

**Do NOT rebuild**: NLI as the arbiter of numeric truth, or any gate where a
model opinion can override an arithmetic-checkable comparison.
