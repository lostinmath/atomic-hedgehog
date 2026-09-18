# Growth — eval (scoring against labels)

**What belongs here** (P3/P4): scoring a produced report against a gold/silver
label set (cell precision/recall, coverage tiers); every experiment logged with
commit id — positive AND negative results.

**Guiding evidence (source project's ledger)**: a silver label set produced by a
stronger method is a floor and a label set, NOT ground truth (H10's caveat: one
authored falsehood was caught only by a later independent pass) — independent
review stays part of the loop.

**Do NOT repeat**: registering a kill-gate eval and never running it (H11: the
registered test was never run, so the hypothesis stayed formally open while
adjacent evidence piled up). Register the gate WITH the run that settles it,
and never round adjacent evidence into a verdict.
