# Hypotheses

Research record for the [experimental protocol](protocol.md). Agreed task instructions
belong in [todo.md](../../todo.md); hypotheses describe claims and their tests.
### H1 — Evidence selection and claim support (v1)

Approved at task 1.1. Given the same question, retrieved paragraphs, and local model,
selecting exact spans before answering reduces the proportion of unsupported factual
claims compared with generating answers and citations together at comparable answer
coverage. Report completeness and coverage alongside support. Record lost qualifiers
as a prespecified error category. Outcome pending. Sampling, thresholds and scoring
rules remain to be frozen under 2.3 before evaluating held-out data.

## H.1 IRPC lifecycle

- **Investigate:** record the observation, sources, and unresolved question as a draft.
- **Reason:** formulate a testable claim, alternatives, and possible confounders.
- **Propose:** restate the complete hypothesis, comparison, measurements, and decision rule.
- **Approve → Code:** obtain explicit approval of the corrected, restated proposal;
  freeze that version before implementing its experiment.

Use stable hypothesis IDs (`H1`, `H2`, …). Track workflow status (`draft`, `approved`,
`tested`) separately from outcome (`supported`, `contradicted`, `inconclusive`).
Leave the outcome unset until the test has been evaluated. Support is limited to the
tested conditions; adjacent evidence alone does not contradict a hypothesis.

## H.2 Entry template

Copy this template only when there is a concrete research question.

```markdown
### H<number> — <short title>

- Version: <version>
- Status: draft | approved | tested
- Observation and sources: <motivation and evidence links>
- Claim: <expected effect and conditions>
- Alternatives and confounders: <competing explanations>
- Test: <intervention, baseline, dataset/split, controlled variables>
- Decision rule: <primary metric, meaningful effect threshold, uncertainty method,
  and criteria for support, contradiction, or an inconclusive result>
- Approval: <approved version and explicit approval reference; pending until approved>
- Task: <corresponding hierarchical todo.md ID>
- Result: <measurement and artifact links; pending until tested>
- Outcome: <supported | contradicted | inconclusive; unset until tested>
- Limitations: <scope of the conclusion>
```

## H.3 Evidence and amendments

Never silently rewrite an approved hypothesis after observing results. Preserve its
version, explain the amendment, and repeat proposal and approval for the new version.
Unexpected findings become new exploratory hypotheses. Retain negative and
inconclusive results with their evidence.

Mark source-project evidence as inherited and provisional until re-measured on the
public corpus. Published measurements must come from that public evaluation; private
topics, questions, corpora, and results are not copied here.
