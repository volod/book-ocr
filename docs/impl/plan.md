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

The Stage 1 capabilities, `scanned-book-recovery` and `pdf-source-ontology`, are shipped: every
fix the Obsidian checklists routed has landed. Before the final release, Stage 4 moves the
source-agnostic ontology core into the separate `kn-ontology` library
([design](../design/kn-ontology.md)). The owner chose this order so each consumer re-pins once.
The human-assisted task `book-ocr-release-finalization` then cuts the final release and moves
both consumers onto it. KN
Event Horizon's staged import passed against the release candidate `v1.0.0rc1` at KN revision
`1ab0e55`, and loc-lm-bench's mounted check passed at the same tag. Since then the package schema
moved to `1.1.0` with the scan-condition record
([record 0061](records/0061-kn-event-horizon-integration-book-package-scan-defects.md)), and the
library was regrouped into recovery and knowledge domains with no alias kept for an old import
path or command form. The package now uses schema `2.0.0` with the migrated ontology contracts
([record 0069](records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md)). See the
[changes since the candidate](../releases/unreleased.md). Prerequisites in
another repository are named in `Dependencies`; the cross-project order is the
[KN Event Horizon integration design](../design/kn-event-horizon.md#mutual-dependencies).

## Agent Implementation Tasks

### Stage 4 kn-ontology library extraction -- `kn-ontology-extraction`

#### book-ocr-kn-ontology-adoption

book-ocr still carries its staging copy of the core. It switches to the library and removes
that copy.

1. Declare kn-ontology as a PEP 508 git reference pinned at the extracted commit, and update
   `uv.lock`.
2. Import `kn_ontology` wherever the core was used, and delete `src/book_ocr/knowledge/core/` and
   its tests.
3. Keep the book adapters and the end-to-end tests. Relocate
   `test_inverted_index_names_are_excluded_with_their_claims` to the printed-index adapter tests
   before deleting the staging core tests.
4. Add a Make target that installs a local kn-ontology checkout editable into `.venv`, from a
   directory given in an environment variable, without changing the lock.
5. Write the migration rows for every moved import path.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Requires: `kn-ontology-library-extraction`
- Dependencies: the extracted kn-ontology commit, reachable from GitHub.
- User-visible outcome: book-ocr behaves as before, and a consumer gets kn-ontology by installing
  book-ocr. The docs say which imports moved and how a consumer that imports kn-ontology pins it.
- Scope boundary:
  - In scope: the dependency and lock, the import switch, the deletion, the development target,
    the library interface and current-state docs, and the unreleased notes with the migration
    table.
  - Out of scope: re-rendering the target scan's vaults and the Obsidian harness, which run
    under `book-ocr-release-finalization`; the tags; and any consumer repository.
- Data and artifact paths: `pyproject.toml`, `uv.lock`, `Makefile` or `make/`, `src/book_ocr/`,
  `tests/`, `docs/impl/current/book-recovery/`, `docs/releases/unreleased.md`, and a task record.
- Execution path:
  1. Switch, rerun the captured outputs, and run `make ci` and `make quality`.
  2. Make a clean-venv wheel run of ontology, profiles, and packaging.
  3. Run a scratch consumer test: a project depending only on book-ocr's git reference resolves
     kn-ontology, and a project that also pins kn-ontology at another reference fails to
     resolve.
- Acceptance gates:
  - No module below `src/book_ocr/` defines what kn-ontology exports. The layout test now
    refuses a `book_ocr.knowledge.core` package.
  - Every captured output is byte-identical to the post-migration capture in
    [record 0069](records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md).
  - The wheel run passes. Both scratch-consumer cases behave as stated, with the uv version
    recorded.
  - The migration table covers every moved path.
- Documentation target: [Library interface](current/book-recovery/library-interface.md) and
  [Source ontology](current/book-recovery/source-ontology.md).

#### stage-4-implementation-audit (optional)

Each Stage 4 task proves its own step. The seams between them still need checking as a whole:
the port, the catalog composition, the package manifest's contract list, and the transitive
install.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Requires: `book-ocr-kn-ontology-adoption`
- Dependencies: none.
- User-visible outcome: Every Stage 4 promise maps to a test, and every seam has an integration
  test that fails when the seam is broken.
- Scope boundary:
  - In scope: a property-to-test map of the Stage 4 section and its registry row, a logic review
    of the seams, and an integration test for each unpinned seam, shown once to fail with the
    seam broken on purpose.
  - Every finding is fixed here or in kn-ontology, or routed to a task.
  - Out of scope: new capability.
- Data and artifact paths: `tests/`, the kn-ontology checkout where a finding lands there, and a
  task record.
- Execution path: the
  [closing implementation audit](../guide/planning-workflow.md#closing-implementation-audit).
- Acceptance gates: the map covers every property of the Stage 4 section and registry row. Each
  new seam test is shown failing with the seam broken. `make ci` passes here and in kn-ontology.
- Documentation target: [Book recovery](current/book-recovery.md).

## Human-Assisted Tasks

### Stage 4 kn-ontology library extraction -- `kn-ontology-extraction`

#### kn-ontology-library-extraction

Verify the standalone library at the pushed Git ref so book-ocr can adopt it. The
[extraction record](records/0071-kn-ontology-extraction-kn-ontology-library-extraction.md)
preserves the migration, local evidence, and test mapping.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: BLOCKED BY HUMAN
- Dependencies: the owner publishes the kn-ontology Git release and provides its ref.
- User-visible outcome: A clean environment installs the typed library from a reachable Git ref
  and builds an ontology from the shipped synthetic fixture.
- Scope boundary: Verify the published extraction and its schema digests. Book-ocr's import
  switch and the removal of its staging core belong to `book-ocr-kn-ontology-adoption`.
- Data and artifact paths: the kn-ontology Git ref, its CI run, and the extraction record.
- Execution path: Check green CI for the published commit. Install the Git ref into a fresh
  environment and build a planted ontology using `kn_ontology.testing`.
- Acceptance gates: Pushed CI passes. The clean Git installation uses the three runtime
  dependencies and produces the expected concepts. The installed catalog exports the five
  baseline schemas byte for byte.
- Documentation target: [Source ontology](current/book-recovery/source-ontology.md).

### Stage 3 KN Event Horizon integration -- `kn-event-horizon-integration`

#### book-ocr-release-finalization

Stage 1 is qualified by the agent's audit
([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md)) and closes with
one final release whose build holds both Obsidian checklists: the app checklist of
[record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md) and the
ontology views of [record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md).
The [Obsidian app check](current/book-recovery/structure-and-rendering.md#obsidian-app-check)
([record 0064](records/0064-scanned-book-recovery-book-obsidian-app-harness.md)) works both
checklists in the pinned Obsidian with the network off. On the release build its verdicts
replace the structural ones, and a re-render needs no owner app session.

The tag identifies the standalone command, library, export contracts, knowledge package, and
fixtures that passed. Since the candidate, several things changed:

- the corpus projection's documents and node ids
  ([record 0059](records/0059-scanned-book-recovery-book-note-boundary-continuity.md),
  [record 0060](records/0060-scanned-book-recovery-book-chapter-heading-recovery.md));
- the package schema, `1.1.0`
  ([record 0061](records/0061-kn-event-horizon-integration-book-package-scan-defects.md)),
  then `2.0.0` with the `kn-ontology.*` contracts
  ([record 0069](records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md));
- the library's module paths, moved by the package layout, and one command form, removed, with no
  alias kept; Stage 4 moves the source-agnostic ontology core to `kn_ontology`.

The release is therefore a breaking change for both consumers. Both pin `v1.0.0rc1`:

- A consumer that imports any module below `book_ocr` outside the stable surface
  (`project_info`, `cli`, `contracts`, `testing`, `support`) fails, because the module moved into
  the recovery or knowledge domain.
- loc-lm-bench's `book-ocr-review-queue` target called `review-queue <run-dir>`; the queue is now
  `review-queue build <run-dir>`.
- KN's reader pins package schema `1.0.0` and the candidate's digests, so it refuses the
  release's `2.0.0` package with its `kn-ontology.*` members.

The release notes carry the migration they need. Until both consumers move, the release serves
neither, and `kn-event-horizon-integration` cannot ship. The agent commits here, and changes or
opens a pull request against a consumer repository, only when the owner asks.

1. Agent: fold the limits the fix tasks recorded into record 0049's map as a regression fixture
   or a stated non-goal, and run `make ci`. The routed fixes have landed: anchor placement
   ([record 0065](records/0065-scanned-book-recovery-book-vault-block-anchors.md)), locator
   navigation ([record 0066](records/0066-pdf-source-ontology-book-concept-locator-navigation.md)),
   and index attribution
   ([record 0067](records/0067-pdf-source-ontology-book-index-entry-attribution.md)). The last
   re-render passes both checklists in the app on the current digests. A code change before the
   tag re-renders the vaults and reruns `make book-obsidian-harness`.
2. Agent: prepare the release -- the version bump, the release notes drawn from the
   [changes since the candidate](../releases/unreleased.md) with a migration table from every
   moved import path and removed command form to its replacement (including the paths that
   moved to `kn_ontology` and the `kn-ontology.*` contracts), the release checklist,
   `make quality`, and the clean-venv wheel run of recovery, ontology, profiles, and packaging
   with the knowledge package.
3. Owner: review the checklist -- every acceptance on the same build, schemas and contracts
   frozen, the wheel run green -- and choose the version. Push a kn-ontology tag first; the agent
   then moves book-ocr's kn-ontology reference from the commit to that tag and reruns `make ci`.
   Merge into `main`, and push the book-ocr tag there.
4. Agent, in each consumer when the owner asks: re-pin to the tag, list every `book_ocr` import
   and `book-ocr` command form against the release notes' migration table, move them, and run
   the consumer's checks. A consumer gets kn-ontology through book-ocr and pins it itself only at
   the reference the release names
   ([pinning rule](../design/kn-ontology.md#dependency-and-pinning)).
   - loc-lm-bench: its book seam tests, the mounted CLI parity test, `make ci`, and record 0052's
     run on the six frozen-pilot pages of the target scan -- `make book-ocr` through the mount on
     the GPU, then the standalone `book-ocr` with `--reuse-from`, then both knowledge packages.
   - KN: compare every contract digest with the release notes, run `tests/books/` and `make ci`,
     and repeat both staged imports (the fixture package and the `local-only` pilot package).
5. Agent: update the consumer-verification section and the KN integration design, mark
   `kn-event-horizon-integration` shipped with its current-state link, and close this task with
   its record.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: HUMAN-GATED
- Requires: `book-ocr-kn-ontology-adoption`
- Dependencies:
  - Agent support is ready: the four ontology-profile vaults and a corpus vault of the handbook
    and the planted companion book, re-rendered after record 0067; both checklists with verdicts
    and their local companions under `$DATA_DIR/book-ocr/`; the content and assertion audits; the
    cross-check flag measurement (9 of 33 confirmed, the check stays opt-in,
    [record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md)); the accepted
    pilot comparison ([record 0050](records/0050-scanned-book-recovery-book-pilot-reference-transcription.md));
    and the changelog since the candidate.
  - In KN, its plan tasks
    [`book-ocr-release-repin`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-ocr-release-repin)
    and
    [`book-package-scan-condition`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-package-scan-condition)
    (which waits on KN's `book-package-archive-load`).
  - In loc-lm-bench, a re-pin task in its own plan, as record 0052's handoff names it
    ([record 0052](records/0052-loc-lm-bench-integration-book-contract-namespace.md)).
  - Human steps that gate completion: the owner's review, merge, and tag of step 3, and the
    owner's request before the agent changes a consumer repository in step 4.
- User-visible outcome: one tagged release whose wheel, package schema, ontology contracts,
  fixture package, vault, ontology views, and exports hold on both checklists, and whose notes
  tell a consumer what moved and where. loc-lm-bench and KN each lock that tag, import and call
  only what the [library interface](current/book-recovery/library-interface.md#python-api) and
  the command list offer, and pass their book checks against its fixtures; KN reads the `2.0.0`
  package with its scan-condition record and `kn-ontology.*` members.
- Scope boundary: in scope -- the steps above and the folding of their findings into the Stage 1
  map; the version in `pyproject.toml`, the release and installation notes, and the tag; each
  consumer's pin and lock, every `book_ocr` import and `book-ocr` command form it uses moved onto
  the final interface, and KN's pinned package version and contract digests; on this side the
  consumer-verification section, the KN integration design, and the registry. Out of scope --
  KN's archive load and export exclusion (KN tasks), any new capability for book-ocr or a
  consumer, and any alias or shim in book-ocr for a moved path or removed form: a consumer that
  needs something the library interface lacks routes it through the specification as an
  interface change.
- Data and artifact paths: here, `pyproject.toml`, the release notes under `docs/releases/` (the
  final notes replace `unreleased.md`), the git tag, the two checklists and
  `pilot-acceptance.json` under `samples/aerospace-engineering/`, record 0049 and the named
  tasks' records, `docs/impl/current/book-recovery/library-interface.md`,
  `docs/design/kn-event-horizon.md`, the registry, and a task record. In loc-lm-bench,
  `pyproject.toml`, `uv.lock`, the `llb book-ocr` mount, `make/data-prep/book.mk`, and its book
  tests. In KN, `pyproject.toml`, `uv.lock`, `src/kn/books/contract.py`, and `tests/books/`.
- Execution path: steps 1-5 above.
- Human step: the owner's review, merge, and tag of step 3, and the owner's request for each
  consumer change in step 4.
- Acceptance gates:
  - Release: `book-vault-obsidian-acceptance` (record 0058) and `book-ontology-vault-review`
    (record 0063) hold on the release build in the app check; every limitation they record is a
    regression fixture or a stated non-goal in record 0049's map; `make quality` passes on the
    tagged commit; the wheel writes a fixture package whose hashes verify and whose schema
    matches the committed one; every acceptance names the same build, and each change since the
    candidate is listed with the checks it re-ran and, for a moved interface, its replacement.
  - Consumers: each consumer's lock names the final tag and its `make ci` passes; no consumer
    imports a path outside the library interface or calls a removed command form;
    loc-lm-bench's standalone run reuses every stage of the mounted run, the corpus is
    byte-identical, and the two packages agree in every member but the run's metadata; KN's
    digests equal the release notes, its reader verifies the `2.0.0` package, its
    scan-condition member, and its `kn-ontology.*` members, and both imports reproduce with a
    repeat reported `not_modified`; a result that differs from the candidate's is explained in the record.
  - The registry marks `kn-event-horizon-integration` shipped with its current-state link.
- Documentation target: [Book recovery](current/book-recovery.md),
  [library interface](current/book-recovery/library-interface.md), and its
  [consumer verification](current/book-recovery/library-interface.md#consumer-verification).
