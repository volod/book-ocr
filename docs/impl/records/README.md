# Task Records

Task records preserve the work contract and acceptance evidence after a task leaves the
[forward plan](../plan.md). The [current-state index](../current.md) describes available behavior.

Copy the [template](template.md) using the
[record file naming rules](../../guide/planning-workflow.md#record-file-naming). For planned work,
open the record before editing. Task IDs are stable and globally unique. Keep the original task
text and explain any later scope changes in the record. If a task spans multiple sessions, keep
the record open and name the remaining gate and the next action.

For direct requests, use a record when findings, tradeoffs, or verification evidence need a
durable handoff. Link records from the owning current-state page when they explain a durable
decision. A record can name a plan task by ID because plan headings disappear on acceptance.

Records `0002` to `0029` were written while the library lived in
[loc-lm-bench](https://github.com/volod/loc-lm-bench), and are kept in their original order. They
name its paths and commands as they were then: `src/llb/prep/book/` is now `src/book_ocr/`,
`src/llb/core/contracts/data_prep/book_*.py` is `src/book_ocr/contracts/`, `tests/llb/prep/book/`
is `tests/recovery/`, and `llb book-ocr <command>` is `book-ocr <command>`. Links into the parts of
that repository that stayed there point at its `main` branch.

| Sequence | Task | Record |
| --- | --- | --- |
| 0001 | `personalize-template-project` | [0001-project-identity-personalize-template-project](0001-project-identity-personalize-template-project.md) |
| 0002 | `book-ocr-run-ledger-and-resume` | [0002-scanned-book-recovery-book-ocr-run-ledger-and-resume](0002-scanned-book-recovery-book-ocr-run-ledger-and-resume.md) |
| 0003 | `book-recovery-tool-survey` | [0003-scanned-book-recovery-book-recovery-tool-survey](0003-scanned-book-recovery-book-recovery-tool-survey.md) |
| 0004 | `container-toolkit-and-vllm-candidates` | [0004-adhoc-container-toolkit-and-vllm-candidates](0004-adhoc-container-toolkit-and-vllm-candidates.md) |
| 0005 | `book-block-ledger-and-engine-adapters` | [0005-scanned-book-recovery-book-block-ledger-and-engine-adapters](0005-scanned-book-recovery-book-block-ledger-and-engine-adapters.md) |
| 0006 | `book-page-signals-and-variants` | [0006-scanned-book-recovery-book-page-signals-and-variants](0006-scanned-book-recovery-book-page-signals-and-variants.md) |
| 0007 | `book-recovery-quality-metrics` | [0007-scanned-book-recovery-book-recovery-quality-metrics](0007-scanned-book-recovery-book-recovery-quality-metrics.md) |
| 0008 | `book-pilot-page-selection` | [0008-scanned-book-recovery-book-pilot-page-selection](0008-scanned-book-recovery-book-pilot-page-selection.md) |
| 0009 | `book-reading-resolution-and-correction-overlay` | [0009-scanned-book-recovery-book-reading-resolution-and-correction-overlay](0009-scanned-book-recovery-book-reading-resolution-and-correction-overlay.md) |
| 0010 | `book-uncertainty-markers-and-review-queue` | [0010-scanned-book-recovery-book-uncertainty-markers-and-review-queue](0010-scanned-book-recovery-book-uncertainty-markers-and-review-queue.md) |
| 0011 | `book-structure-inference` | [0011-scanned-book-recovery-book-structure-inference](0011-scanned-book-recovery-book-structure-inference.md) |
| 0012 | `book-vault-rendering-and-navigation` | [0012-scanned-book-recovery-book-vault-rendering-and-navigation](0012-scanned-book-recovery-book-vault-rendering-and-navigation.md) |
| 0013 | `book-vault-validation-and-report` | [0013-scanned-book-recovery-book-vault-validation-and-report](0013-scanned-book-recovery-book-vault-validation-and-report.md) |
| 0014 | `book-cross-reference-linking` | [0014-scanned-book-recovery-book-cross-reference-linking](0014-scanned-book-recovery-book-cross-reference-linking.md) |
| 0015 | `scanned-book-quality-audit` | [0015-adhoc-scanned-book-quality-audit](0015-adhoc-scanned-book-quality-audit.md) |
| 0016 | `book-corpus-projection` | [0016-scanned-book-recovery-book-corpus-projection](0016-scanned-book-recovery-book-corpus-projection.md) |
| 0017 | `book-resolved-pipeline-scoring` | [0017-scanned-book-recovery-book-resolved-pipeline-scoring](0017-scanned-book-recovery-book-resolved-pipeline-scoring.md) |
| 0018 | `book-input-and-pilot-audit` | [0018-scanned-book-recovery-book-input-and-pilot-audit](0018-scanned-book-recovery-book-input-and-pilot-audit.md) |
| 0019 | `book-pilot-pipeline-comparison` | [0019-scanned-book-recovery-book-pilot-pipeline-comparison](0019-scanned-book-recovery-book-pilot-pipeline-comparison.md) |
| 0020 | `book-paragraph-reading-recovery` | [0020-scanned-book-recovery-book-paragraph-reading-recovery](0020-scanned-book-recovery-book-paragraph-reading-recovery.md) |
| 0021 | `book-missing-region-accounting` | [0021-scanned-book-recovery-book-missing-region-accounting](0021-scanned-book-recovery-book-missing-region-accounting.md) |
| 0022 | `book-formula-and-table-recovery` | [0022-scanned-book-recovery-book-formula-and-table-recovery](0022-scanned-book-recovery-book-formula-and-table-recovery.md) |
| 0023 | `book-figure-and-caption-assets` | [0023-scanned-book-recovery-book-figure-and-caption-assets](0023-scanned-book-recovery-book-figure-and-caption-assets.md) |
| 0024 | `book-evidence-constrained-correction` | [0024-scanned-book-recovery-book-evidence-constrained-correction](0024-scanned-book-recovery-book-evidence-constrained-correction.md) |
| 0025 | `book-projection-reference-sidecar` | [0025-scanned-book-recovery-book-projection-reference-sidecar](0025-scanned-book-recovery-book-projection-reference-sidecar.md) |
| 0026 | `book-technical-content-audit` | [0026-scanned-book-recovery-book-technical-content-audit](0026-scanned-book-recovery-book-technical-content-audit.md) |
| 0027 | `book-synthetic-book-end-to-end` | [0027-scanned-book-recovery-book-synthetic-book-end-to-end](0027-scanned-book-recovery-book-synthetic-book-end-to-end.md) |
| 0028 | `book-publication-and-resume-audit` | [0028-scanned-book-recovery-book-publication-and-resume-audit](0028-scanned-book-recovery-book-publication-and-resume-audit.md) |
| 0029 | `book-full-run-on-the-target-scan` | [0029-scanned-book-recovery-book-full-run-on-the-target-scan](0029-scanned-book-recovery-book-full-run-on-the-target-scan.md) |
| 0030 | `book-recovery-library-extraction` | [0030-scanned-book-recovery-book-recovery-library-extraction](0030-scanned-book-recovery-book-recovery-library-extraction.md) |
| 0031 | `book-ocr-library-extraction-audit` | [0031-scanned-book-recovery-book-ocr-library-extraction-audit](0031-scanned-book-recovery-book-ocr-library-extraction-audit.md) |
| 0032 | `book-contract-namespace` | [0032-scanned-book-recovery-book-contract-namespace](0032-scanned-book-recovery-book-contract-namespace.md) |
| 0033 | `book-local-pdf-recognition-evaluation` | [0033-scanned-book-recovery-book-local-pdf-recognition-evaluation](0033-scanned-book-recovery-book-local-pdf-recognition-evaluation.md) |
| 0034 | `book-hybrid-pdf-recovery` | [0034-scanned-book-recovery-book-hybrid-pdf-recovery](0034-scanned-book-recovery-book-hybrid-pdf-recovery.md) |
| 0035 | `book-review-queue-worksheet` | [0035-scanned-book-recovery-book-review-queue-worksheet](0035-scanned-book-recovery-book-review-queue-worksheet.md) |
| 0036 | `scanned-book-recovery-implementation-audit` | [0036-scanned-book-recovery-scanned-book-recovery-implementation-audit](0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md) |
| 0037 | `gpu-run-requirement` | [0037-adhoc-gpu-run-requirement](0037-adhoc-gpu-run-requirement.md) |
| 0038 | `book-hybrid-scan-visual-precision` | [0038-scanned-book-recovery-book-hybrid-scan-visual-precision](0038-scanned-book-recovery-book-hybrid-scan-visual-precision.md) |
| 0039 | `book-logical-content-flow` | [0039-scanned-book-recovery-book-logical-content-flow](0039-scanned-book-recovery-book-logical-content-flow.md) |
| 0040 | `book-pilot-flow-reference` | [0040-scanned-book-recovery-book-pilot-flow-reference](0040-scanned-book-recovery-book-pilot-flow-reference.md) |
| 0041 | `book-pilot-agent-block-check` | [0041-scanned-book-recovery-book-pilot-agent-block-check](0041-scanned-book-recovery-book-pilot-agent-block-check.md) |
| 0042 | `book-source-ontology` | [0042-pdf-source-ontology-book-source-ontology](0042-pdf-source-ontology-book-source-ontology.md) |
| 0043 | `book-term-candidates` | [0043-pdf-source-ontology-book-term-candidates](0043-pdf-source-ontology-book-term-candidates.md) |
| 0044 | `book-reference-taxonomy-alignment` | [0044-pdf-source-ontology-book-reference-taxonomy-alignment](0044-pdf-source-ontology-book-reference-taxonomy-alignment.md) |
| 0045 | `book-ontology-recognition-cross-check` | [0045-pdf-source-ontology-book-ontology-recognition-cross-check](0045-pdf-source-ontology-book-ontology-recognition-cross-check.md) |
| 0046 | `book-knowledge-graph-export` | [0046-pdf-source-ontology-book-knowledge-graph-export](0046-pdf-source-ontology-book-knowledge-graph-export.md) |
| 0047 | `book-ontology-obsidian-profiles` | [0047-pdf-source-ontology-book-ontology-obsidian-profiles](0047-pdf-source-ontology-book-ontology-obsidian-profiles.md) |
| 0048 | `book-corpus-knowledge-graph` | [0048-pdf-source-ontology-book-corpus-knowledge-graph](0048-pdf-source-ontology-book-corpus-knowledge-graph.md) |
| 0049 | `stage-1-implementation-audit` | [0049-pdf-source-ontology-stage-1-implementation-audit](0049-pdf-source-ontology-stage-1-implementation-audit.md) |
| 0050 | `book-pilot-reference-transcription` | [0050-scanned-book-recovery-book-pilot-reference-transcription](0050-scanned-book-recovery-book-pilot-reference-transcription.md) |
| 0051 | `book-review-queue-resolution` | [0051-scanned-book-recovery-book-review-queue-resolution](0051-scanned-book-recovery-book-review-queue-resolution.md) |
| 0052 | `book-contract-namespace` | [0052-loc-lm-bench-integration-book-contract-namespace](0052-loc-lm-bench-integration-book-contract-namespace.md) |
| 0053 | `stage-2-implementation-audit` | [0053-loc-lm-bench-integration-stage-2-implementation-audit](0053-loc-lm-bench-integration-stage-2-implementation-audit.md) |
| 0054 | `book-kn-knowledge-package` | [0054-kn-event-horizon-integration-book-kn-knowledge-package](0054-kn-event-horizon-integration-book-kn-knowledge-package.md) |
| 0055 | `book-ocr-release-candidate` | [0055-scanned-book-recovery-book-ocr-release-candidate](0055-scanned-book-recovery-book-ocr-release-candidate.md) |
| 0056 | `book-kn-consumer-acceptance` | [0056-kn-event-horizon-integration-book-kn-consumer-acceptance](0056-kn-event-horizon-integration-book-kn-consumer-acceptance.md) |
| 0057 | `stage-3-implementation-audit` | [0057-kn-event-horizon-integration-stage-3-implementation-audit](0057-kn-event-horizon-integration-stage-3-implementation-audit.md) |
| 0058 | `book-vault-obsidian-acceptance` | [0058-scanned-book-recovery-book-vault-obsidian-acceptance](0058-scanned-book-recovery-book-vault-obsidian-acceptance.md) |
| 0059 | `book-note-boundary-continuity` | [0059-scanned-book-recovery-book-note-boundary-continuity](0059-scanned-book-recovery-book-note-boundary-continuity.md) |
| 0060 | `book-chapter-heading-recovery` | [0060-scanned-book-recovery-book-chapter-heading-recovery](0060-scanned-book-recovery-book-chapter-heading-recovery.md) |
| 0061 | `book-package-scan-defects` | [0061-kn-event-horizon-integration-book-package-scan-defects](0061-kn-event-horizon-integration-book-package-scan-defects.md) |
| 0062 | `book-silent-misreading-routing` | [0062-scanned-book-recovery-book-silent-misreading-routing](0062-scanned-book-recovery-book-silent-misreading-routing.md) |
| 0063 | `book-ontology-vault-review` | [0063-pdf-source-ontology-book-ontology-vault-review](0063-pdf-source-ontology-book-ontology-vault-review.md) |
| 0064 | `book-obsidian-app-harness` | [0064-scanned-book-recovery-book-obsidian-app-harness](0064-scanned-book-recovery-book-obsidian-app-harness.md) |
| 0065 | `book-vault-block-anchors` | [0065-scanned-book-recovery-book-vault-block-anchors](0065-scanned-book-recovery-book-vault-block-anchors.md) |
| 0066 | `book-concept-locator-navigation` | [0066-pdf-source-ontology-book-concept-locator-navigation](0066-pdf-source-ontology-book-concept-locator-navigation.md) |
| 0067 | `book-index-entry-attribution` | [0067-pdf-source-ontology-book-index-entry-attribution](0067-pdf-source-ontology-book-index-entry-attribution.md) |
| 0068 | `kn-ontology-core-isolation` | [0068-kn-ontology-extraction-kn-ontology-core-isolation](0068-kn-ontology-extraction-kn-ontology-core-isolation.md) |
| 0069 | `kn-ontology-record-contracts` | [0069-kn-ontology-extraction-kn-ontology-record-contracts](0069-kn-ontology-extraction-kn-ontology-record-contracts.md) |
| 0070 | `kn-ontology-repository` | [0070-kn-ontology-extraction-kn-ontology-repository](0070-kn-ontology-extraction-kn-ontology-repository.md) |
| 0071 | `kn-ontology-library-extraction` | [0071-kn-ontology-extraction-kn-ontology-library-extraction](0071-kn-ontology-extraction-kn-ontology-library-extraction.md) |
| 0072 | `book-ocr-kn-ontology-adoption` | [0072-kn-ontology-extraction-book-ocr-kn-ontology-adoption](0072-kn-ontology-extraction-book-ocr-kn-ontology-adoption.md) |
| 0073 | `stage-4-implementation-audit` | [0073-kn-ontology-extraction-stage-4-implementation-audit](0073-kn-ontology-extraction-stage-4-implementation-audit.md) |
| 0074 | `book-ocr-release-finalization` | [0074-kn-event-horizon-integration-book-ocr-release-finalization](0074-kn-event-horizon-integration-book-ocr-release-finalization.md) |
| 0075 | `multi-scan-compare` | [0075-multi-scan-recovery-multi-scan-compare](0075-multi-scan-recovery-multi-scan-compare.md) |
| 0076 | `multi-scan-merge` | [0076-multi-scan-recovery-multi-scan-merge](0076-multi-scan-recovery-multi-scan-merge.md) |
| 0077 | `multi-scan-approval` | [0077-multi-scan-recovery-multi-scan-approval](0077-multi-scan-recovery-multi-scan-approval.md) |
| 0078 | `document-citation-content` | [0078-document-citation-document-citation-content](0078-document-citation-document-citation-content.md) |
| 0079 | `document-citation-bibliographic` | [0079-document-citation-document-citation-bibliographic](0079-document-citation-document-citation-bibliographic.md) |
| 0080 | `document-citation-assisted` | [0080-document-citation-document-citation-assisted](0080-document-citation-document-citation-assisted.md) |
| 0081 | `document-citation-artifacts` | [0081-document-citation-document-citation-artifacts](0081-document-citation-document-citation-artifacts.md) |
| 0082 | `document-citation-multiscan` | [0082-document-citation-document-citation-multiscan](0082-document-citation-document-citation-multiscan.md) |
| 0083 | `document-citation-knowledge-views` | [0083-document-citation-document-citation-knowledge-views](0083-document-citation-document-citation-knowledge-views.md) |
| 0084 | `multi-scan-target-run` | [0084-multi-scan-recovery-multi-scan-target-run](0084-multi-scan-recovery-multi-scan-target-run.md) |
| 0085 | `stage-5-implementation-audit` | [0085-multi-scan-recovery-stage-5-implementation-audit](0085-multi-scan-recovery-stage-5-implementation-audit.md) |
| 0086 | `opening-folio` | [0086-adhoc-opening-folio](0086-adhoc-opening-folio.md) |
| 0087 | `cuda-setup` | [0087-adhoc-cuda-setup](0087-adhoc-cuda-setup.md) |
| 0088 | `agent-recheck` | [0088-multi-scan-recovery-agent-recheck](0088-multi-scan-recovery-agent-recheck.md) |
| 0089 | `recovery-release` | [0089-multi-scan-recovery-recovery-release](0089-multi-scan-recovery-recovery-release.md) |
| 0090 | `adhoc` shared key scheme specification | [0090-adhoc-shared-key-scheme-specification](0090-adhoc-shared-key-scheme-specification.md) |
| 0091 | `adopt-kn-ontology-keys` | [0091-shared-key-scheme-adopt-kn-ontology-keys](0091-shared-key-scheme-adopt-kn-ontology-keys.md) |
| 0092 | `shared-key-release` | [0092-shared-key-scheme-shared-key-release](0092-shared-key-scheme-shared-key-release.md) |

Next unused sequence is `0093`.
