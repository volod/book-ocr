# book-ocr Implementation Plan

Forward-only: this file describes work that remains. Available behavior and durable results belong
in [current-state documentation](current.md). Product behavior and evaluation belong in the
[specification](../design/spec.md). Research questions that stopped, with what would reopen them,
belong in the [closed-research register](future-research.md).

Every task serves a capability from the
[capability registry](../design/spec.md#capability-registry). Capability groups follow registry
order in both lanes. Prefer required work whose start prerequisites are satisfied.

Task fields, statuses, ordering, and the capability-gap lifecycle are defined in the
[planning workflow](../guide/planning-workflow.md). Run `make plan-status` to view lane counts and
the highest-priority candidate in each lane after filtering open task prerequisites. Check its
external and manual dependencies before starting.

## Agent Implementation Tasks

### Document citation -- `document-citation`

#### document-citation-assisted

When a scan's text cannot settle a field, the operator has no recorded way to ask an agent or
to declare the value.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Dependencies: The identity record and the local fields are
  [document citation](current/book-recovery/citation.md).
- User-visible outcome: `book-ocr identify --assist` writes a prompt for Claude Code or another
  model that reads images. `--proposal FILE` folds its answer in. `make identify-scan RESULT`
  walks the operator through every field and records the decisions.
- Scope boundary: The `book-ocr.identity-proposal` contract, the candidate-page set and its
  digest, the prompt, proposal checks, the interactive session, `identity/declared.json`, and
  the Make target. Nothing is sent by the product.
- Data and artifact paths: `<run>/identity/prompt.md`, `<run>/identity/pages/`,
  `<run>/identity/agent-proposal.json`, `<run>/identity/declared.json`.
- Execution path: `src/book_ocr/recovery/identity/assist/`, reusing the approval session's
  asker protocol, `make/multiscan.mk`, and tests with scripted answers.
- Acceptance gates: A proposal for another candidate set, a bad checksum, or a page outside the
  set is refused. A value confirmed by recovered text enters as `agent`. A value read only from
  the image enters only after the operator accepts it. An operator declaration survives
  recomputation after a review decision changes the title page.
- Documentation target: [Scanned book recovery](current/book-recovery.md).

#### document-citation-artifacts

Published artifacts name a book by its PDF file name, so a vault, corpus, or package cannot be
found by what the book is, and a corpus document does not say which book it belongs to.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Dependencies: Consumers that read the package manifest or the metadata sidecar adopt the
  additive fields at the next book-ocr minor release.
- User-visible outcome: Every corpus document opens with its extended name. Every vault note,
  report, corpus sidecar, scan-condition record, and package carries the result's citation, the
  vault folder is named from it, and quick-start prints it.
- Scope boundary: Corpus front matter and `diagnostics.text_start`, metadata sidecar fields,
  scan-condition 1.1.0, vault properties, the contents note, processing report, validation
  record and its consistency check, the vault folder name, package manifest 2.1.0 with the
  identity members, identify-on-publish when no current identity exists, and the quick-start
  step and summary. The `llb.pdf-citations` and `kn-ontology` contracts do not change.
- Data and artifact paths: `<run>/vault/<citation folder name>/`, the corpus directory, the
  package.
- Execution path: `src/book_ocr/recovery/publication/`, `src/book_ocr/knowledge_package/`,
  `scripts/quick-start/`, the contracts and regenerated schemas, and the publication tests.
- Acceptance gates: The synthetic book's vault, corpus, and package carry one citation
  throughout. Every corpus document opens with its extended name, and its text and offsets
  after `text_start` equal the projection without front matter. The vault check refuses a note
  whose citation differs. The vault re-renders byte for byte. The package verifies at 2.1.0,
  and a 2.0.0 package still verifies.
- Documentation target: [Scanned book recovery](current/book-recovery.md).

#### document-citation-multiscan

The multi-scan comparison guesses whether two scans are one edition from shared pages alone,
and a merged result does not say what it was made from.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Requires: `document-citation-artifacts`
- Dependencies: none.
- User-visible outcome: `make compare-scan` prints each pair's relation and every scan's
  citation, and `make merge-scan` refuses a pair the identity records read as `other-edition`
  or `conflict` unless overridden. The merged result names its inputs' citations, and approval
  shows the identity as a check.
- Scope boundary: The comparison, merge plan, and approval records and their reports; the merge
  refusal and its override; `derived_from`; the approval identity check and its question. The
  page ranking and slot alignment do not change.
- Data and artifact paths: the comparison, merge, and approval outputs named in
  [multi-scan recovery](current/book-recovery/multi-scan.md).
- Execution path: `src/book_ocr/recovery/multiscan/`, the multi-scan contracts, and their tests
  on the worn and clean synthetic scans, with a title page planted on the worn scan.
- Acceptance gates: The worn and clean synthetic scans read `same-edition`. A planted second
  edition is refused by the merge without the override. The merged result carries the worn
  scan's citation and both inputs in `derived_from`. An approval of the merged result
  lists the identity check.
- Documentation target: [Multi-scan recovery](current/book-recovery/multi-scan.md).

### Multi-scan recovery -- `multi-scan-recovery`

#### multi-scan-target-run

The two development scans of the target handbook have not been identified, compared, merged,
or approved.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: RUN NEEDED
- Requires: `document-citation-multiscan`, `document-citation-assisted`
- Dependencies: Two full quick-start runs on the GPU host, one per development scan, under
  `$DATA_DIR/book-ocr/`; the commands are
  [multi-scan recovery](current/book-recovery/multi-scan.md).
- User-visible outcome: A recorded comparison of the two scans, a merged result, and an approval
  record for the result the operator keeps.
- Scope boundary: Running the shipped commands on the two development scans and recording the
  evidence. No change to selection rules unless the evidence shows a wrong choice.
- Data and artifact paths: `$DATA_DIR/book-ocr/quick-start-*/` and the merge output directory.
- Execution path: `make quick-start` per scan, `make compare-scan`, `make merge-scan`,
  `make identify-scan` on the merged result when a field stays open, `make approve-scan`.
- Acceptance gates: The record names the GPU, the stages that used it, and the local model used
  for identification. It gives each scan's citation with its identification level, and the
  pair's relation with the shared tokens and anchor Jaccard. It also gives the reuse count of
  the merge, the recommendation with its statistics, the merged result's full citation, and the
  approval verdict with its reviewers. A wrong relation or a missing field that a page of either
  scan shows is a finding to fix before acceptance.
- Documentation target: [Scanned book recovery](current/book-recovery.md).

## Human-Assisted Tasks

No open human-assisted tasks.
