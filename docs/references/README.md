# Research References

Original PDFs downloaded on 2026-10-18. Versions are pinned below; integrity hashes
are in [SHA256SUMS](SHA256SUMS). These third-party publications retain their own
copyrights and licences; the repository's MIT licence does not relicense them.

## REF.1 Publications

| Work | Local copy | Primary source |
|---|---|---|
| Gao et al., ALCE: Enabling Large Language Models to Generate Text with Citations (EMNLP 2023) | [PDF](alce-2023.pdf) | [ACL](https://aclanthology.org/2023.emnlp-main.398/) |
| Ru et al., RAGChecker (2024, v2) | [PDF](ragchecker-2024-v2.pdf) | [arXiv](https://arxiv.org/abs/2408.08067v2) |
| Joren et al., Sufficient Context (ICLR 2025, v3) | [PDF](sufficient-context-2025-v3.pdf) | [arXiv](https://arxiv.org/abs/2411.06037v3) |
| Asai et al., OpenScholar: Synthesizing Scientific Literature with Retrieval-Augmented Language Models (Nature 2026) | [PDF](openscholar-2026.pdf) | [Nature](https://www.nature.com/articles/s41586-025-10072-4) |
| Skarlinski et al., Language Agents Achieve Superhuman Synthesis of Scientific Knowledge / PaperQA2 (2024, v2) | [PDF](paperqa2-2024-v2.pdf) | [arXiv](https://arxiv.org/abs/2409.13740v2) |
| Bragg et al., AstaBench (ICLR 2026, v2) | [PDF](astabench-2026-v2.pdf) | [arXiv](https://arxiv.org/abs/2510.21652v2) |

OpenScholar's PDF is distributed unchanged under
[CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/).
Separate publisher supplements are not included.

## REF.2 Reading and use

Reviewed the six main papers and their experimental methods, with selected
evaluation appendices. This is a methodological review, not an independent
replication or an exhaustive review of every supplementary prompt and result table.
See the [experimental protocol](../research/protocol.md).

Reporting reference: [NeurIPS Paper Checklist](https://neurips.cc/public/guides/PaperChecklist).
Dataset candidates: [QASPER](https://aclanthology.org/2021.naacl-main.365/),
[SciFact](https://github.com/allenai/scifact),
[PubMedQA](https://pubmedqa.github.io/).

## REF.3 Methodological lessons

| Work | Useful methodology | Boundary or limitation |
|---|---|---|
| [ALCE](https://aclanthology.org/2023.emnlp-main.398/), §§3–6 | Separate answer correctness, citation support, and utility; validate automatic grading against humans. | Copying retrieved text can score well on citations while answering poorly; NLI grading is imperfect. |
| [RAGChecker](https://arxiv.org/abs/2408.08067v2), §§3–4, appendices A/C/H | Diagnose retrieval coverage separately from generation errors using claims. | Reference answers can be incomplete; neutral and contradictory claims are merged. Human raters saw model-generated critiques, limiting independence. |
| [Sufficient Context](https://arxiv.org/abs/2411.06037v3), §§3–5 | Distinguish relevant context from sufficient evidence; evaluate accuracy against answer coverage. | Sufficiency does not establish truth. Appendix C.2 prints reversed label descriptions: verify implementation before reusing prompts. |
| [OpenScholar](https://www.nature.com/articles/s41586-025-10072-4), Methods and Limitations | Compare matched retrieval sources, ablate components, assess answer coverage and citation accuracy separately. | Human preference can reward length/style; rubric weights and temporal cutoffs matter. |
| [PaperQA2](https://arxiv.org/abs/2409.13740v2), §§3/8 | Component ablations, repeated runs, blinded citation assessment, and explicit abstention accounting. | Full-text access differs across systems; public benchmark answers contaminated some human searches. |
| [AstaBench](https://arxiv.org/abs/2510.21652v2), appendices A/B/E.3 | Control tools, corpus dates, and compute; report quality–cost trade-offs. | System-derived rubrics exhibit inclusion bias; citation scoring does not itself verify quote provenance. |

