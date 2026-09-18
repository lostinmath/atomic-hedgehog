# Growth — adapters/llm (extraction + answering models)

**What belongs here** (P2/P3): LLM port implementations behind a registry of
pinned specs (weights id + revision, decode params recorded into provenance);
constrained/structured decode for extraction; the strong-model answerer client
for the ask lane.

**Guiding evidence (source project's ledger)**: constrained decode needs
grammar-enforced minimums AND output budgets — both failure shapes happened
live: the judge returned an empty array for every claim until the grammar
demanded one verdict per claim (H7), and 5 of 11 answer lanes died by
mid-object truncation (H5). An empty decode is an accounted event (a typed gap
row), never an absence.

**Do NOT rebuild**: a decoder-side fix for store-side falsehoods — both v1
falsehoods entered at extraction/canonicalize, not decoding (H5); and never
load unpinned weights.
