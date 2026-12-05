# Work Plan

Objective: a reproducible local experiment in source-supported answers, presented
as a rigorous portfolio project. This is the only task-ID register.

## Working agreement

- Follow Investigate → Reason → Propose → Code; stage and status are separate.
- Restate corrected proposals and obtain explicit approval before implementation,
  including documentation edits and deletions. Investigation may proceed independently.
- Approve science before architecture; expand subtasks only when needed.
- Prefer an explicit unavailable capability or rejected input to silently wrong results;
  missing functionality must never be reported as successful verification.
- After each logical part, report its task ID, result, validation, and review points.
  Let the user review while continuing the next independently approved step.
  Silence is not approval; changes dependent on unresolved feedback remain gated.
- Continuously register new findings with stable IDs, evidence, status, and a completion
  criterion. Link regression tests to their issue IDs. After validation, close the task
  and take the next approved, unblocked item; preserve completed IDs and findings.
- Delegate small, bounded tasks; the primary agent handles difficult cross-cutting
  work and reviews agents' evidence and changes before acceptance. Delegation does
  not expand implementation approval.
- Keep design in [protocol.md](docs/research/protocol.md), claims in the
  [hypothesis ledger](docs/research/hypotheses.md), and literature in
  [references](docs/references/README.md). Their labels are not task IDs.

## 1 Choose the scientific question

Reason: establish what the experiment must demonstrate.
Stage: R/P. Status: candidate questions recorded; primary question and first-study scope recorded.

- **1.1** — Approved (H1 v1). Agree on the primary attribution question and definitions — prevent
  exact quotation from being mistaken for semantic support or source truth.
- **1.2** — Complete. Bound optional graph and local-inference questions — keep one primary study.

## 2 Design the experiment

Reason: make the comparison interpretable and reproducible.
Stage: R/P. Status: provisional inputs recorded; protocol not approved.

- **2.1** — Design specified in P.2; numerical freeze under 2.3. Agree on dataset, baselines, controls, and evaluation — isolate the intervention.
- **2.2** — Contract specified in P.3.1; deployment measurements pending. Specify local resources and reproducibility — make results independently inspectable.
- **2.3** — Restate and approve the protocol; freeze hypotheses — prevent test-driven redesign.

## 3 Agree on architecture and cleanup

Reason: retain only code needed for the approved experiment.
Stage: I/R. Status: investigation authorized; implementation design pending.

- **3.1** — Review code, tests, and source-project callers — establish actual guarantees.
- **3.2** — Propose keep/fix/defer/remove decisions and module boundaries — justify each dependency.
- **3.3** — Restate the exact changes for approval — make implementation scope reviewable.
- **3.4** — Establish a concise testing standard and reference example — make delegated
  test work consistent and independently reviewable.
- **3.5** — Resolve the ranked defect queue — prevent known failures from entering
  the experimental baseline; contract decisions require explicit proposals.

### 3.1 Review record

| ID | Component | Stage / status | Finding and next decision |
|---|---|---|---|
| 3.1.1 | Removed `values.py` | I complete; removal approved | False numeric matches, range/scale edge cases, caller dependencies, infinity/precision loss; counterexamples retained below. |
| 3.1.2 | Removed `report.py` | I complete; removal approved | Unresolved/duplicate citations, inconsistent gaps, non-finite values, boolean coercion, weak table/deep-immutability checks; future contract awaits design. |
| 3.1.3 | `algorithms.py` | I complete; decisions pending | Eight tests pass; probes expose numeric instability, unchecked parameters, duplicate-key fusion, and tokenizer limitations. |
| 3.1.4 | Cross-module review | R complete for pre-cleanup code | All 38 pre-cleanup tests passed despite contract failures; removal decisions recorded under 3.3. |
| 3.1.5 | Historical ideas | I incomplete | Finish source-to-disposition mapping; do not claim every historical idea has been reconciled. |

### 3.1.3 Ranking review evidence

Reviewed implementation, all eight tests, and historical callers/tests at
`article-eater` commit `bcc341edbde0c2ae5cdf85d0e8ff09b058b9fda7` (retrieval files
are locally deleted there). No production callers exist in this repository yet.

- **3.1.3.1** — Cosine input contract: identical float32 vectors at `1e20` produce
  NaN; at `1e-30`, zero instead of one. Non-finite scores enter ranking unchecked.
- **3.1.3.2** — Ranking policy: zero vectors outrank negative similarities despite
  the docstring; tie-breaking does not guarantee cross-platform score equality.
- **3.1.3.3** — Fusion contract: duplicate keys within one list gain extra mass;
  `k0=-1` divides by zero. Source callers also filtered zero BM25 hits before fusion
  and kept cosine floors separate from RRF scores; those callers are not ported.
- **3.1.3.4** — Lexical contract: invalid BM25 parameters can divide by zero;
  tokenization drops Greek letters/signs and splits `1e-3`. Define intended behavior.

### 3.1.4 Historical review findings

Before cleanup: 38 tests passed on Python 3.13.5; targeted probes reproduced
the failures below. Removal under **3.3** supersedes the proposed repairs.

- **3.1.4.1** — Retain ranking utilities provisionally; define validated inputs,
  duplicate/zero policies, and caller filtering before integrating a retrieval baseline.
- **3.1.4.2** — Removed numeric handling accepted false support: `1`/`100`, `-5`/`5`,
  and `5 million`/`5 thousand` pass digit matching; `0.123`, `-5`, and `1e-3` fail parsing.
  Numeric matching cannot serve as a semantic-support gate.
- **3.1.4.3** — Removed report contracts accepted citations with missing source/quote
  fields and answers with nonexistent citation IDs; define a minimal evidence contract.
  Defer chart/table presentation machinery pending demonstrated experiment needs.
- **3.1.4.4** — Build the eventual baseline around source identity, resolvable spans,
  claim-to-evidence links, and explicit verification outcomes; keep generation and
  independent evaluation separate. Exact schemas await the approved protocol.

### 3.2 Proposed porting boundaries

Stage: P. Status: recorded for review; folder creation and code porting are not approved.
Paths below are relative to `src/atomic_hedgehog/`, except `tests/`.

- **3.2.1** — `core/`: evidence contracts and deterministic rules — keep source spans,
  claims, citations, gaps, numeric checks, and ranking independent of external systems.
  Review existing modules before retaining them.
- **3.2.2** — `pipeline/`: retrieval → evidence selection → generation → optional
  verification — make experimental conditions explicit and components replaceable.
- **3.2.3** — `adapters/`: dataset readers, local models, embeddings, and artifact
  storage — isolate external dependencies; add subfolders only for implemented capabilities.
- **3.2.4** — `evaluation/`: reference labels, metrics, human annotations, and statistical
  comparisons — measure independently and keep evaluation labels out of generation.
- **3.2.5** — `cli.py` and `composition.py`: commands and explicit component wiring —
  provide a reproducible entry point without a general orchestration framework.
- **3.2.6** — `tests/`: mirror the boundaries above — check contracts, adapter integration,
  and one complete experimental run.

Port behavior selectively, not the source repository's directory tree. Proposed order:
reviewed evidence contracts → complete baseline → verification intervention.
Semantic graphs remain deferred. Restate exact file changes under **3.3** before coding.

### 3.3 Approved removal scope

Stage: C. Status: complete. Approval: user `+` to the exact four-item deletion proposal.

- **3.3.1** — Delete `core/values.py` and `test_values.py` — remove unsafe numeric
  grounding and unsuitable parsing; retain counterexamples in 3.1.4.2.
- **3.3.2** — Delete `core/report.py` and `test_report.py` — remove unsupported
  grounding guarantees and presentation contracts before designing replacements.
- **3.3.3** — Retain `core/algorithms.py` provisionally — preserve isolated utilities;
  limitations in 3.1.3 still block integration approval.
- **3.3.4** — Update affected documentation and check remaining imports/tests —
  keep the repository consistent after removal. Validation: eight tests pass;
  Ruff, mypy, and whitespace checks pass; no imports of removed modules remain.

Current implementation: ranking utilities only. The user subsequently authorized
updating `AGENTS.md`; its inventory now reflects these removals.

### 3.4 Testing standard and delegation

Stage: C. Status: complete. Scope explicitly requested: guidelines, fixtures, one exemplary test file,
then delegated testing of other existing files. Production fixes are excluded.

- **3.4.1** — Update `AGENTS.md` — concise rules cover independent expectations,
  boundary/rejection cases, local fixtures, strict known-defect markers, and review.
- **3.4.2** — Establish `test_algorithms.py` and local `conftest.py` as the example —
  synthetic inputs and hand-calculated scores test behavior without model downloads.
  Final validation: 19 pass; two strict expected failures expose 3.5.1 and 3.5.2.
  Ruff, formatting checks for changed tests, and mypy pass.
- **3.4.3** — Delegate remaining-file testing and independently review the example —
  agent confirmed the only other source files are two empty package markers, so no
  additional test modules were needed. Its review identified missing BM25 saturation/
  length and non-unit-query cosine checks; both were added and validated.

### 3.5 Defect queue

All entries concern `core/algorithms.py`. Investigation evidence is in **3.1.3**.
Production fixes for **3.5.1–3.5.5, 3.5.7, and the RRF part of 3.5.9** were
explicitly approved and completed.
Other entries remain unapproved; priority is not implementation permission. Close only after the regression
passes and relevant checks succeed; remove its strict xfail when fixing it.

| ID | Kind / priority | Evidence and impact | Completion criterion | Stage / status |
|---|---|---|---|---|
| 3.5.1 | Bug / high | Identical `[1e20, 0]` vectors yield NaN through float32 overflow. | Overflow regression returns finite cosine ≈ 1. | C / complete |
| 3.5.2 | Bug / high | Identical `[1e-30, 0]` vectors yield 0 instead of 1. | Underflow regression returns cosine ≈ 1; genuine zero behavior preserved. | C / complete |
| 3.5.3 | Validation gap / high | NaN vector scores enter ranking and may precede valid results. | Approve and test explicit rejection of non-finite vectors before ranking. | C / complete |
| 3.5.4 | Contract gap / medium | A repeated key within one RRF list receives multiple contributions. | Approve unique-key handling and add a regression; repeats across lists must still accumulate. | C / complete |
| 3.5.5 | Validation gap / medium | `rrf_fuse(..., k0=-1)` divides by zero. | Define accepted damping values and explicit rejection at the boundary. | C / complete |
| 3.5.6 | Validation gap / medium | `bm25(['a'], [['a']], k1=-1)` divides by zero. | Define accepted finite `k1`/`b` ranges and test rejection. | R complete / contract proposed |
| 3.5.7 | Documentation bug / low | Cosine docstrings claim zero vectors cannot rank and imply platform-independent ranking. | Describe zero-score participation and the limited guarantee of key tie-breaking accurately. | C / complete |
| 3.5.8 | Scope decision / medium | Tokenization loses Greek letters/signs and splits `1e-3`. | Approve a supported scientific-token contract or document/exclude unsupported use; then test it. | R / pending decision |
| 3.5.9 | Arithmetic gap / medium | Finite BM25 `k1=1e308` returns infinity for `[['a','a']]`; RRF `k0=10**400` raises incidental OverflowError. | Explicitly handle or reject unsupported arithmetic; finite parameter checks alone are insufficient. | RRF: C complete; BM25: open |

Next logical part: prepare the BM25 parameter/arithmetic proposal for **3.5.6**
and the remaining BM25 part of **3.5.9**. Tokenization remains a separate scope decision.
Historical-idea investigation **3.1.5** remains independently authorized.

#### 3.5 Reviewed delegation

- Parameter agent investigated **3.5.4–3.5.6**; primary agent reproduced duplicate
  mass, valid zero parameters, empty-input validation bypass, and **3.5.9**.
  Proposed contracts: reject within-list duplicate keys; permit cross-list recurrence;
  non-boolean integer `k0 >= 0`; finite real `k1 >= 0`, `0 <= b <= 1`, excluding booleans.
  Validate parameters before empty returns; settle arithmetic limits before implementation.
- Documentation agent investigated **3.5.7**; primary agent reviewed zero-score,
  NaN-ordering, and platform claims. Correct wording was included in the cosine fix below.
- Agents made no file changes. Their findings are reviewed proposals, not completed fixes.

#### 3.5 Cosine fix — approved and complete

Scope: **3.5.1–3.5.3 and 3.5.7** only. Files: `core/algorithms.py`, its existing
test file, and task status in this register. User approved the restated proposal with `+`.
No new dependencies or modules.

- Convert supported real numeric inputs to float64 without the current float32
  narrowing. Check matrix/query dimensions, nonzero feature count, and finiteness;
  reject malformed/non-finite input explicitly with `ValueError`.
- Normalize each vector by its largest absolute component before computing its
  unit direction, preventing norm overflow/underflow. Preserve genuine zeros as zero
  scores; return finite cosine scores bounded to [-1, 1] for floating-point roundoff.
- Validate the query even with no candidates; a valid query still returns `[]`.
  Keep descending score/key ordering and zero-score eligibility. Do not claim
  platform-independent floating-point results; correct both docstrings accordingly.
- Turn the two strict xfails into passing regressions; cover direct and ranked paths,
  float64 extremes, non-finite input, shapes, empty candidates, zeros, and existing geometry.
  Run focused tests, suite, Ruff, formatting checks on changes, and mypy before closure.

Completion: stable float64 normalization and explicit validation implemented; both
xfails became passing regressions. **36 tests pass**, with no expected failures;
Ruff, changed-file formatting, mypy, and whitespace checks pass. Independent agent
review found no defects in scope, including read-only inputs and extreme-value probes;
the primary agent reviewed that evidence before closure. Other queue items stay open.

Pre-fix evidence: float64 alone still overflows at `1e300`; current float32
narrowing loses `1e100`/`1e-100`; empty candidates currently hide a NaN query.

#### 3.5 RRF fix — approved and complete

Scope: **3.5.4–3.5.5**, RRF portion of **3.5.9**. Files: `core/algorithms.py`,
its existing test file, and this register. User approved the exact proposal with `+`.
No BM25/tokenizer changes or dependencies.

- Require a non-boolean Python integer `k0 >= 0`; wrong types raise `TypeError`,
  negative values raise `ValueError`. Preserve `k0=0` and the default of 60.
- Before processing any rankings, ensure the largest denominator
  `k0 + max(len(ranking), default=0)` converts to a finite float. Translate unsupported
  arithmetic into `ValueError`; validate even when rankings are empty.
- Reject duplicate keys within each ranking with `ValueError`; preserve recurrence
  across independent rankings. Keys must be hashable and mutually orderable.
- Preserve rank-based contributions, ignored input scores, and score/key ordering;
  document the input contract and exceptions.
- Regressions: adjacent/separated duplicates, valid cross-list recurrence, zero/default
  damping, wrong types, negative/oversized damping, empty-input validation, and the
  denominator rounding boundary. Run focused/full tests, lint, formatting, and mypy;
  independently review changes before closure. Keep the BM25 part of **3.5.9** open.

Reviewed agent evidence, reproduced by the primary agent: booleans/fractions/NaN
are currently accepted; huge damping is ignored on empty inputs. More subtly,
`int(sys.float_info.max) + 2**970 - 1` converts to a finite float, but adding rank 1
overflows. Checking the largest denominator covers this case without per-item guards.

Completion: parameter preflight, duplicate rejection, and documentation implemented.
**57 tests pass**; Ruff, changed-file formatting, mypy, and whitespace checks pass.
Independent agent review checked arithmetic boundaries at ranks 1–3, recurrence,
input preservation, and explicit failures; the primary agent reviewed the findings.
Only the RRF part of **3.5.9** is closed; its BM25 overflow remains open.

## 4 Implement the approved design

Reason: build one complete, inspectable experimental path.
Stage: C. Status: gated by scientific and implementation approvals.

## 5 Evaluate and present

Reason: demonstrate quality, limitations, and resource tradeoffs with evidence.
Stage: not started. Status: depends on implementation and frozen evaluation rules.

## Current position

Protocol freeze next: **2.3**, pending a development pilot and decision thresholds. The approved §1.1 paired-run slice is implemented; held-out evaluation is pending. Next defect proposal: **3.5.6** and the BM25 part of **3.5.9**.
Documentation consolidation is complete. Code removals under **3.3** are approved;
replacement contracts and experimental implementation remain unapproved.

## Legacy task-ID migration

Old IDs are retired, not silently reused; historical references use `legacy:`.
This mapping records the explicit transition to the five-step plan.

| Retired IDs | Current destination |
|---|---|
| legacy:1.1.1–1.1.3 | 1.1–1.2 |
| legacy:1.2.1–1.2.4 | 2.1 |
| legacy:1.2.5 | 2.2 |
| legacy:1.3.1–1.3.3 | 2.3 |
| legacy:2.1, 2.1.1–2.1.4 | 3.1, 3.1.1–3.1.4 |
| legacy:2.2–2.3 | 3.2 |
| legacy:2.4 | 3.3 |
| legacy:3 | 4–5 |
