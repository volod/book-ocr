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

### Multi-scan recovery -- `multi-scan-recovery`

#### multi-scan-target-run

The two development scans of the target handbook have not been identified, compared, merged,
or approved.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: RUN NEEDED
- Dependencies: Two full quick-start runs on the GPU host, one per development scan, under
  `$DATA_DIR/book-ocr/`; the commands are
  [multi-scan recovery](current/book-recovery/multi-scan.md). Use the published
  [citation views](current/book-recovery/citation.md#published-citation).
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

#### stage-5-implementation-audit (optional)

Document citation and multi-scan recovery were accepted task by task. No review has checked
their seams as a whole: identification, publication, the kn-ontology views, and the multi-scan
records.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: CLEAR
- Requires: `multi-scan-target-run`
- Dependencies: none.
- User-visible outcome: A property-to-test map of the document-citation and multi-scan
  specification sections and registry rows, with every seam pinned by an integration test or
  recorded as a finding.
- Scope boundary: The [closing audit](../guide/planning-workflow.md#closing-implementation-audit)
  over `document-citation` and `multi-scan-recovery`. It covers the map, a logic review of the
  seams, and an integration test for each unpinned seam. The seams are identity currency on
  publish, front-matter offsets, package 2.1.0 verification, the citation in knowledge views,
  reuse across runs, and approval binding. Each finding is fixed or routed. No new capability.
- Data and artifact paths: The task record under `docs/impl/records/` and tests under `tests/`.
- Execution path: Read both specification sections, records 0075-0081 and their successors,
  and the tests; write the map into the task record.
- Acceptance gates: Every evaluation bullet of both sections maps to a test or a finding. Each
  new seam test fails once against a deliberately broken seam. Every finding is fixed, routed to
  a task, or sent through the capability lifecycle. `make ci` passes.
- Documentation target: [Scanned book recovery](current/book-recovery.md).

## Human-Assisted Tasks

### Document citation -- `document-citation`

#### book-ocr-2-release-finalization

Book-ocr 2.0.0 changes the vault, the corpus filenames and offsets, and the package schema that
both consumers read. The Obsidian acceptance of 1.0.0 covers notes that have changed since.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: HUMAN-GATED
- Requires: `multi-scan-target-run`
- Dependencies: The owner's release tag. An agent changes loc-lm-bench or KN Event Horizon only
  when the owner asks; it prepares the build evidence, the harness run, and the migration notes.
- User-visible outcome: The `v2.0.0` tag identifies a wheel, contracts, and package digests that
  passed the clean-install smoke, both Obsidian checklists on re-rendered vaults, and both
  consumers' checks.
- Scope boundary: `make quality` and the wheel smoke in a clean environment, the four profile
  vaults and the release vault rendered again, `make book-obsidian-harness` over them, the
  release notes' final digests, and the consumer checks the notes list. No new behavior.
- Data and artifact paths: `docs/releases/2.0.0.md`, harness evidence under `$DATA_DIR/book-ocr/`,
  and the task record.
- Execution path: `make quality`, `make book-obsidian-harness`, and the
  [consumer checks](../releases/2.0.0.md#consumer-checks).
- Acceptance gates: The clean wheel reports `2.0.0` and passes the API and CLI smoke. Both
  checklists pass on the release build. The release notes' digests equal `schemas/` on the
  tagged tree. KN imports a 2.1.0 package and its repeat reports `not_modified`. loc-lm-bench
  passes mounted parity at the new pin. The owner tags the commit whose `pyproject.toml` reads
  `2.0.0`.
- Documentation target: [Library interface](current/book-recovery/library-interface.md#consumer-verification).
