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
path or command form ([changes since the candidate](../releases/unreleased.md)). Prerequisites in
another repository are named in `Dependencies`; the cross-project order is the
[KN Event Horizon integration design](../design/kn-event-horizon.md#mutual-dependencies).

## Agent Implementation Tasks

### Stage 4 kn-ontology library extraction -- `kn-ontology-extraction`

#### kn-ontology-core-isolation

The knowledge domain cannot move as it stands. 25 of its 58 modules import recovery internals:
vault constants and names, the citation grammar, folio page labels, projection locations,
validation types, the review lock, and the OCR confusion classes. Recovery also imports knowledge
modules directly in 8 places. This task draws the line inside book-ocr first, so the move later
is a relocation, not a redesign.

1. Gather the modules that the [design's split](../design/kn-ontology.md#what-moves-and-what-stays)
   moves into one subpackage, `src/book_ocr/knowledge/core/`, grouped along the same seams
   (ontology, candidates, taxonomy, graph, corpus, vault, lexicon).
2. Replace each of their recovery imports with the [port](../design/kn-ontology.md#the-port).
   That is an evidence source, vault conventions, and a review store, defined as typed protocols
   in the core. The OCR confusion classes are injected.
3. Implement the three protocols in the book adapters that stay in `knowledge/`.
4. Route recovery's 8 call sites through the knowledge domain's public entry points.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Dependencies: none. The contracts do not change here.
- User-visible outcome: Nothing changes for an operator or consumer. A maintainer can see the
  future library as one subpackage, and a test proves that it is self-contained.
- Scope boundary:
  - In scope: the module moves, the port protocols and their book implementations, the call
    sites, a layout test, and tests that move with their modules.
  - Out of scope: any contract, schema, record, or vault change, the new repository, and any new
    behavior.
  - The core may still import the five ontology-family contract modules and `contracts.base`,
    which the next task moves.
- Data and artifact paths: `src/book_ocr/knowledge/`, the recovery call sites under
  `src/book_ocr/recovery/publication/` and `src/book_ocr/recovery/review/`, `tests/knowledge/`,
  `tests/test_package_layout.py`, and a task record.
- Execution path:
  1. Capture the synthetic book's outputs (reading vault, four profile vaults, corpus vault,
     ontology, candidates, mappings, graph, Turtle, and knowledge package) from the pre-change
     tree with the `book_ocr.testing` fixtures.
  2. Move the modules and add the port.
  3. Extend the layout test, rerun the outputs, and run `make ci`.
- Acceptance gates:
  - The layout test fails if `book_ocr.knowledge.core` imports anything but the standard
    library, `pydantic`, `rdflib`, `yaml`, itself, `book_ocr.contracts.base`, or the five
    ontology-family contract modules. It is shown failing once with a recovery import planted.
  - Recovery imports the knowledge domain only through its public entry points.
  - Every captured output is byte-identical after the change, and the existing knowledge tests
    pass unchanged in what they assert.
  - Negative result: a recovery import that cannot leave the core without a book-specific type
    in a protocol is recorded in the task record with the reason. If no reworking removes it,
    the extraction stops as the specification states.
- Documentation target: [Source ontology](current/book-recovery/source-ontology.md) and the
  architecture note of [Book recovery](current/book-recovery.md).

#### kn-ontology-record-contracts

The ontology family's records belong to book-ocr's namespace and carry book-only evidence fields
on every span. Another producer could not write them, and KN pins them as book-ocr's.

1. Move the five contracts (ontology, term candidates, taxonomy mappings, knowledge graph, and
   corpus graph) into the core under the `kn-ontology` namespace, as the
   [design's contracts](../design/kn-ontology.md#contracts) set out: the required span core, the
   closed `page` and `note` locators, and the index locator's printed page kept on the `index`
   source.
2. Define the rights class and the scheme verification vocabulary once in the core. The
   projection imports the rights class. The SKOS verification predicate becomes a named
   constant, replacing the string suffix in the scheme loader.
3. Give the core its own schema catalog, which book-ocr's catalog includes.
4. Move the knowledge package to schema `2.0.0`, with its manifest naming the `kn-ontology`
   contracts and the library version.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Requires: `kn-ontology-core-isolation`
- Dependencies: none.
- User-visible outcome: The ontology, mapping, graph, candidate, and corpus records have a
  producer-neutral identity and evidence shape. The package declares the new contracts.
- Scope boundary:
  - In scope: the five contracts, the rights class and verification vocabulary, the catalog
    composition, the package manifest and version, the regenerated `schemas/`, and the records'
    readers and writers.
  - Out of scope: the projection, references, markers, scan condition, and recognition-review
    contracts, which keep their bytes; any vault change; and the new repository.
- Data and artifact paths: `src/book_ocr/knowledge/core/`, `src/book_ocr/contracts/`,
  `src/book_ocr/knowledge_package/`, `schemas/`, `src/book_ocr/testing/`, the
  [unreleased changes](../releases/unreleased.md), and a task record.
- Execution path:
  1. Change the contracts and run `make generate-contracts`.
  2. Rerun the captured outputs.
  3. Add a normalizing comparison test that maps the old span fields to the new locators and
     compares every record.
  4. Run `make ci`.
- Acceptance gates:
  - The drift check passes with `schemas/kn-ontology.*` present and the five `book-ocr.*`
    ontology-family schema folders removed.
  - The projection, references, markers, scan-condition, and recognition-review schema bytes are
    unchanged.
  - Every vault output is byte-identical. Every record differs only in schema identity and
    locator shape, which the normalizing test proves.
  - The package verifies at `2.0.0`, and the unreleased notes list each moved contract with its
    old and new identity and digest.
- Documentation target: [Knowledge package](current/book-recovery/knowledge-package.md) and
  [Source ontology](current/book-recovery/source-ontology.md).

#### kn-ontology-library-extraction

The core leaves book-ocr: the isolated subpackage and its contracts become `kn_ontology` in the
`volod/kn-ontology` repository, with tests that need no recovery run.

1. Move the core with its git history where the template allows, and its tests and catalog.
2. Write `kn_ontology.testing`, an in-memory evidence source over synthetic Markdown documents
   with planted glossary terms, aliases, relationships, near-misses, a planted reference scheme,
   and a second source sharing concepts.
3. Port each moved test to that fixture, and commit the schemas.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Requires: `kn-ontology-record-contracts`, `kn-ontology-repository`
- Dependencies: none. Commits and pushes in `volod/kn-ontology` happen when the owner asks, as in
  any repository.
- User-visible outcome: kn-ontology installs from git without book-ocr. It is a typed library with
  committed schemas and synthetic fixtures that another project can test against.
- Scope boundary:
  - In scope: the code, tests, fixtures, schemas, and current-state docs in kn-ontology, and its
    plan entry closing the intake.
  - Out of scope: any behavior change, a command-line interface, a package-index release, the
    tag (the release task pins one), and book-ocr's own changes.
- Data and artifact paths: the kn-ontology checkout (`src/kn_ontology/`, `tests/`, `schemas/`,
  `docs/`). Here, a task record.
- Execution path: move and port in kn-ontology, run its `make ci`, then install it into a clean
  venv from its git commit and run a smoke import that builds an ontology from
  `kn_ontology.testing`.
- Acceptance gates:
  - kn-ontology's `make ci` passes on a pushed commit.
  - A clean venv with no book-ocr installs it with only `pydantic`, `rdflib`, and `pyyaml` as
    runtime dependencies.
  - Every assertion of a moved book-ocr test has a counterpart in kn-ontology, or stays in
    book-ocr as an adapter or end-to-end test. The record lists the mapping.
  - Its schemas equal the ones `kn-ontology-record-contracts` generated, byte for byte.
- Documentation target: kn-ontology's current-state docs. Here,
  [Source ontology](current/book-recovery/source-ontology.md) links to them.

#### book-ocr-kn-ontology-adoption

book-ocr still carries its staging copy of the core. It switches to the library and removes
that copy.

1. Declare kn-ontology as a PEP 508 git reference pinned at the extracted commit, and update
   `uv.lock`.
2. Import `kn_ontology` wherever the core was used, and delete `src/book_ocr/knowledge/core/` and
   its tests.
3. Keep the book adapters and the end-to-end tests.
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
  - Every captured output is byte-identical to its state after `kn-ontology-record-contracts`.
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

#### kn-ontology-repository

The library needs its own repository before code can move. The owner creates `volod/kn-ontology`
from the `agent-py` template. The agent then personalizes it as
[record 0001](records/0001-project-identity-personalize-template-project.md) did for this
repository. It writes kn-ontology's specification and capability registry from the
[library's scope](../design/kn-ontology.md#the-librarys-scope), and plans the code intake as a
task that this repository's `kn-ontology-library-extraction` carries out.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: BLOCKED BY HUMAN
- Dependencies: the owner creates the repository from the template and gives the agent a
  checkout. The agent can prepare the specification text and the registry now, from the
  design page.
- User-visible outcome: kn-ontology exists with its identity, its governance and CI, a
  specification whose registry lists the library's capabilities, and a plan for the intake.
  Knowledge ordering for linear artifacts is listed as a planned research capability.
- Scope boundary:
  - In scope: the identity, the README, the specification, the registry, the plan, and green CI
    on the template's skeleton.
  - Out of scope: the code, which comes with `kn-ontology-library-extraction`; any tag; and any
    other repository.
- Data and artifact paths: the kn-ontology checkout. Here, a task record.
- Execution path: the owner creates the repository. The agent personalizes it, writes the
  specification and the plan, and runs `make ci` and `make plan-status` there.
- Human step: creating `volod/kn-ontology` from the template, and asking for each commit and
  push.
- Acceptance gates:
  - The repository exists and its `make ci` passes.
  - Its registry names every capability in the library's scope, each with an evaluation, and
    its plan holds the intake task.
  - Nothing in it names a book-ocr type.
- Documentation target: [kn-ontology design](../design/kn-ontology.md), with a link to the
  repository's specification.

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
  then `2.0.0` with the `kn-ontology.*` contracts once Stage 4 lands;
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
