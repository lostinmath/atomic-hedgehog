# Growth — core (fact/value layer, per-topic vocabularies)

**What belongs here**: frozen pydantic configs mapping 1:1 to topic YAML blocks;
per-topic closed vocabularies (fact types, required context) loaded from config
rather than hardcoded, behind the same closed-union, halt-on-read discipline the
starter set in `vocabularies.py` demonstrates.

**Guiding evidence (source project's ledger)**: required-context gates with an
honest `not_stated` escape prevented fabricated jurisdictions/years; conversely,
facts stored without period/region context were the single biggest usability
loss (H2: 97.9% of 76,646 facts remained untyped propositions, and the typed
ones mostly carried `not_stated` context).

**P4 design decision — pluggable value shapes**: the fact VALUE representation
must be pluggable per domain. The `Quantity`(+context slots) shape fits monetary
figures; game-stat facts need level-indexed curves / multiplier arrays; ML-literature
facts need benchmark tuples (model × dataset × metric × value × paper-version).
Do NOT hardcode the current typed-object union as the only shape — per-topic
object kinds, each a closed discriminated union, are the intended extension.
