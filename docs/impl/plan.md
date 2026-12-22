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

### Shared key scheme -- `shared-key-scheme`

#### shared-key-release

KN Event Horizon and other consumers need a tagged release with the new package contract digests,
proven on a real book.

- Serves: `shared-key-scheme` -- [Shared key scheme](../design/spec.md#shared-key-scheme)
- Agent status: RUN NEEDED
- Dependencies: The accepted
  [key adoption](records/0091-shared-key-scheme-adopt-kn-ontology-keys.md). The owner's local
  full-merged run under `DATA_DIR`. The owner reviews the prepared release and pushes the `v3.0.0`
  tag.
- User-visible outcome: Release `3.0.0` with notes that name the document ID, file name and history
  changes, the package and export contract versions, and the contract and registry digests a
  consumer pins. The notes say that no earlier package or record is read.
- Scope boundary: The version, release notes, wheel build, installed smoke, and a package of the
  local full-merged run that records only counts. No page image or recovered text is committed, and
  nothing reads data from an earlier version.
- Data and artifact paths: `pyproject.toml`, `docs/releases/3.0.0.md`, `schemas/`,
  `$DATA_DIR/release-3.0.0/<run-id>/`.
- Execution path: Rebuild the review queue of the local full-merged run, and package it twice as a
  first publication and once more continuing that history. Count documents, publications and
  evidence spans. Move the unreleased notes to the release notes. Build the wheel from a clean
  copy of the tree, since an old `build/lib` adds removed modules to it. Install it in a clean
  environment, and run the public API and standalone CLI tests.
- Acceptance gates: The local package verifies at `3.0.0`, all three builds have the same package
  SHA-256, and the record gives the counts. The reviewed production vectors are published. The
  installed wheel reports `3.0.0` and verifies the synthetic package. The notes list the digests KN
  Event Horizon pins. `make ci` and `make quality` pass.
- Documentation target: [Knowledge package](current/book-recovery/knowledge-package.md) and the
  release notes.

## Human-Assisted Tasks

No open tasks.
