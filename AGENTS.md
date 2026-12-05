# Repository Guidelines

## 1 Scope and structure

Python 3.13 research project for source-supported answers. Read [todo.md](todo.md)
first; it owns task IDs, status, and approvals. Design and hypotheses live under
`docs/research/`; publications and reading notes under `docs/references/`.

Ranking utilities live in `core/algorithms.py`; `paired.py` runs the H1 comparison.
Numeric grounding and report modules were removed as unsafe. Ranking utilities
remain provisional; known limitations are recorded under task 3.1.3.
Actionable defects and completion criteria are tracked under task 3.5.
Source-project material in `../article-eater/` is evidence to review, not a porting mandate.

## 2 Commands and style

- `uv sync --group dev`: install dependencies.
- `uv run pytest`: run tests; append a file path for focused checks.
- `uv run pytest --cov=atomic_hedgehog --cov-report=term-missing`: inspect coverage.
- `uv run ruff check src tests`: lint; `uv run ruff format src tests`: format.
- `uv run mypy src`: type-check; `uv build`: build distributions.

Use four spaces, double quotes, 99-character lines, annotated functions,
`snake_case` functions/modules, and `PascalCase` classes.

## 3 Workflow

Follow Investigate → Reason → Propose → Code. Restate corrected proposals and
obtain explicit approval before implementation, including documentation edits
and deletions. Approve science before architecture; approval covers only its scope.
Report each completed logical part, then continue independently approved work
while the user reviews. Silence is not approval. Prefer explicit failure to
silently wrong results; never equate quotation or schema validity with factual support.
Continuously add findings to `todo.md` with stable IDs, evidence, status, and completion
criteria. Link regressions to those IDs; validate and close each task, then take the
next approved, unblocked item. Retain history; discovering a bug does not authorize its fix.

## 4 Testing

### 4.1 Required behavior

Mirror source modules with `test_<module>.py`; name tests by observable behavior.
Cover ordinary results, empty/boundary inputs, ordering/ties, and documented
rejections. Use independent expected values and mathematical invariants; never
calculate expectations by calling the implementation under test. Verify that
representative incorrect behavior would fail the assertion.

### 4.2 Fixtures and assertions

Use small synthetic scientific examples. Put reused, function-scoped fixtures in
the nearest `conftest.py`; keep one-off inputs in tests. Avoid private data, network,
GPU/model downloads, mutable shared state, and cross-test imports. Use `tmp_path`
for files, descriptive parameter IDs, and `pytest.approx` for floats.

### 4.3 Known defects and future boundaries

Never bless a defect with a passing regression test. A documented defect may use
`xfail(strict=True, raises=AssertionError)` with its task ID; report it separately.
Do not invent rejection policies awaiting approval. Test adapters with small local
fixtures and pipeline wiring when those modules exist; independently audit scientific
scoring. Do not test empty package markers or build speculative scaffolding.

### 4.4 Validation

Use `tests/atomic_hedgehog/core/test_algorithms.py` as the reference example.
Run focused tests, then the suite and lint for changed tests. Coverage locates gaps;
there is no numerical floor. Passing unit tests do not establish scientific validity.

## 5 Delegation and review

Apply these rules to delegated tests within the user's authorized scope. Give agents
small, bounded tasks and specific files; keep difficult cross-cutting work with the
primary agent. Review their evidence, assertions, and changes, and run relevant tests
before accepting work. Delegation never expands the approved scope.
Use `feat:`/`docs:` commit subjects as appropriate. PRs identify task IDs, changes,
evidence, validation, and remaining limitations.
