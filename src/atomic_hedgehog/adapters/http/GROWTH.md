# Growth — adapters/http (fetching)

**What belongs here** (P2): a `Fetcher` port implementation — one GET to a typed
`FetchResult | FetchFailure`; the adapter owns politeness (self-identification,
per-host rate limits, transient retries); a closed failure-reason vocabulary.

**Guiding evidence (source project's ledger)**: transport failures recorded
as-is in typed manifest rows kept every miss diagnosable; the failures that
hurt were the ones that did NOT fail — a page that returns 200 with an empty
or navigation-only body (H9: a key vendor page stored with 0 chunks, unnoticed).

**Do NOT rebuild**: silent fallbacks of any kind — a fetch that yields no usable
body is a typed failure row, never a stored empty document.
