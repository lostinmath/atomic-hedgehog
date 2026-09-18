# Growth — adapters/search (discovery providers)

**What belongs here** (P2): `Search` port implementations, one per provider,
each a factory `build_<provider>_search(config)`; first up is an arXiv adapter
(id-stable, public). A provider failure becomes a typed failed-search row and
discovery continues under a stage failure budget.

**Guiding evidence (source project's ledger)**: hard answer gaps were
acquisition gaps — no retrieval or structure fix ever compensated for a source
that was never ingested (H9: for a defined question subset, acquisition was the
only fix). Discovery breadth is the cheapest recall lever.

**Do NOT rebuild**: anonymous search closures — every search carries its
provider + query descriptor so a failure names which query died.
