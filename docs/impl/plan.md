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

#### document-citation-multiscan

The multi-scan comparison guesses whether two scans are one edition from shared pages alone,
and a merged result does not say what it was made from.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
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

#### document-citation-knowledge-views

The knowledge notes, the SKOS scheme, and the cross-source hub notes do not name the book they
come from, although kn-ontology 2.0.0 now carries a producer's citation in its views.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Dependencies: The locked kn-ontology `v2.0.0` source citations
  ([kn-ontology record 0007](https://github.com/volod/kn-ontology/blob/v2.0.0/docs/impl/records/0007-source-citation-stage-2-carry-source-citations.md)).
  That record leaves this rollout and its package acceptance to book-ocr.
- User-visible outcome: Every ontology-profile note that has properties carries the result's
  `citation` and `extended_name`. The native SKOS scheme in the vault and the package names the
  citation as `dcterms:bibliographicCitation`, and each cross-source hub note lists its member
  books' citations.
- Scope boundary: Passing the published identity's citation to `apply_profile`, `skos_turtle`,
  `book_publication`, and the profile check's `RenderedVault`; the package check that the SKOS
  member names the manifest's citation; the current docs and the 2.0.0 release notes. No
  `kn-ontology.*` record, concept ID, locator, or grouping changes, and the concepts hub keeps
  no properties.
- Data and artifact paths: The knowledge notes and Turtle under `<run>/vault/<folder name>/`, the
  package's SKOS member, and the corpus-graph vault.
- Execution path: `src/book_ocr/knowledge/vault/publication.py`, `knowledge/vault/findings.py`,
  `knowledge/graph/build.py`, `knowledge/corpus/publication.py`, and
  `src/book_ocr/knowledge_package/`, with tests over the planted book in all four ontology
  profiles and a two-book corpus.
- Acceptance gates: In every profile each knowledge note with properties carries the citation
  and an extended name holding it, and the profile check reports a changed and a missing
  citation. The Turtle parses and names the citation in the vault and the package. The
  ontology, mapping, and graph records equal those written without a citation byte for byte, and
  the vault re-renders byte for byte. A 2.1.0 package whose SKOS citation differs from its
  identity block is refused. Two books with equal citations stay separate hubs. `make ci`
  passes.
- Documentation target: [Document citation](current/book-recovery/citation.md#published-citation).

### Multi-scan recovery -- `multi-scan-recovery`

#### multi-scan-target-run

The two development scans of the target handbook have not been identified, compared, merged,
or approved.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: RUN NEEDED
- Requires: `document-citation-multiscan`, `document-citation-knowledge-views`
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
- Requires: `document-citation-knowledge-views`, `multi-scan-target-run`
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
