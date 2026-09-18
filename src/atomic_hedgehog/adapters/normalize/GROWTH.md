# Growth — adapters/normalize (format → anchored markdown)

**What belongs here** (P2): per-format converters (html/pdf/xml/text → markdown)
behind closed parser taxonomies, all through one anchored-markdown spine that
preserves source anchors (page number, line range, paragraph id) — provenance
metadata is never discarded at a boundary.

**Guiding evidence (source project's ledger)**: table semantics decide fact
quality downstream — a stated global table scale ("in thousands") must be
stamped as chunk context or every folded number is off by x1000; and a
normalize result must be checked for actual body text (H9: a TOC-only parse
silently lost the entire report body).

**Do NOT rebuild**: a "best-effort" normalize that emits whatever it got —
thin or structure-free output is a typed skip/gap row, and a declared parser
`none` is a deliberate, visible skip, never a crash or a silent drop.
