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

This directory holds the records that future work still needs, whatever release they shipped in.
Finished records whose content is obsolete or stated in current docs are listed in the
[archive](archive.md), which links each original. The
[archiving rule](../../guide/planning-workflow.md#archiving-obsolete-records) says how to choose.

## Recent work

| Sequence | Task | Record |
| --- | --- | --- |
| 0086 | `opening-folio` | [0086-adhoc-opening-folio](0086-adhoc-opening-folio.md) |
| 0087 | `cuda-setup` | [0087-adhoc-cuda-setup](0087-adhoc-cuda-setup.md) |
| 0088 | `agent-recheck` | [0088-multi-scan-recovery-agent-recheck](0088-multi-scan-recovery-agent-recheck.md) |
| 0089 | `recovery-release` | [0089-multi-scan-recovery-recovery-release](0089-multi-scan-recovery-recovery-release.md) |
| 0090 | `adhoc` shared key scheme specification | [0090-adhoc-shared-key-scheme-specification](0090-adhoc-shared-key-scheme-specification.md) |
| 0091 | `adopt-kn-ontology-keys` | [0091-shared-key-scheme-adopt-kn-ontology-keys](0091-shared-key-scheme-adopt-kn-ontology-keys.md) |
| 0092 | `shared-key-release` | [0092-shared-key-scheme-shared-key-release](0092-shared-key-scheme-shared-key-release.md) |
| 0093 | `adhoc` release 3.1.0 | [0093-adhoc-release-3-1-0](0093-adhoc-release-3-1-0.md) |

Next unused sequence is `0094`.

## Earlier records still needed

| Sequence | Record | Needed for |
| --- | --- | --- |
| 0033 | [0033-scanned-book-recovery-book-local-pdf-recognition-evaluation](0033-scanned-book-recovery-book-local-pdf-recognition-evaluation.md) | Lane results and controls behind the [closed local PDF lane](../future-research.md#book-local-pdf-recognition-evaluation----a-general-purpose-local-pdf-lane) |
| 0036 | [0036-scanned-book-recovery-scanned-book-recovery-implementation-audit](0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md) | Property-to-test map of scanned book recovery, and which limits of the real runs are deliberate |
| 0043 | [0043-pdf-source-ontology-book-term-candidates](0043-pdf-source-ontology-book-term-candidates.md) | Planted scores behind the [closed named-entity proposer](../future-research.md#book-term-candidates----optional-named-entity-proposer) |
| 0049 | [0049-pdf-source-ontology-stage-1-implementation-audit](0049-pdf-source-ontology-stage-1-implementation-audit.md) | Per-class margins that selected MinerU, and the property-to-test map of the ontology and graph |
| 0062 | [0062-scanned-book-recovery-book-silent-misreading-routing](0062-scanned-book-recovery-book-silent-misreading-routing.md) | Scan-checked misreadings that a [reopened routing question](../future-research.md#book-silent-misreading-routing----routing-mineru-silent-misreadings-to-review) is measured on |
| 0073 | [0073-kn-ontology-extraction-stage-4-implementation-audit](0073-kn-ontology-extraction-stage-4-implementation-audit.md) | Property-to-test map of the split between book-ocr and kn-ontology |
| 0074 | [0074-kn-event-horizon-integration-book-ocr-release-finalization](0074-kn-event-horizon-integration-book-ocr-release-finalization.md) | Release checklist and consumer re-pin procedure, the pattern for the next re-pin |
| 0084 | [0084-multi-scan-recovery-multi-scan-target-run](0084-multi-scan-recovery-multi-scan-target-run.md) | Measurements and open quality limits of the merged development scans |
| 0085 | [0085-multi-scan-recovery-stage-5-implementation-audit](0085-multi-scan-recovery-stage-5-implementation-audit.md) | Property-to-test map of multi-scan recovery and document citation |
