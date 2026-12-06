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

Stage 1 qualifies the standalone command and Python library; `book-ocr-release-finalization`
orders what remains of it and cuts the final release. KN Event Horizon's staged import passed
against the release candidate `v1.0.0rc1` at KN revision `1ab0e55`, and loc-lm-bench's mounted
check passed at the same tag. Since then the package schema moved to `1.1.0` with the
scan-condition record
([record 0061](records/0061-kn-event-horizon-integration-book-package-scan-defects.md)), and the
library was regrouped into recovery and knowledge domains with no alias kept for an old import
path or command form ([changes since the candidate](../releases/unreleased.md)). One final
release follows the two ontology fixes the Obsidian checklists routed; then
`book-ocr-consumer-repin` moves both consumers onto it.
Prerequisites in another repository are named in `Dependencies`; the cross-project order is the
[KN Event Horizon integration design](../design/kn-event-horizon.md#mutual-dependencies).

## Agent Implementation Tasks

### Stage 1 PDF source ontology -- `pdf-source-ontology`

#### book-concept-locator-navigation

A concept note should take a reader to the pages where the book treats the term. On the target
scan it does not do that well enough
([record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md), V11). 1,476 of
6,354 index locators say `unmapped`, and about 1,150 of those cite printed pages the scan holds,
which the page map `05_Pages.md` labels. 721 folios were fitted, not read. 121 were read, but
the page catalog targets a note by its page anchor where the projection locates none of that
page's blocks: the page is split across notes. The mapped locators open the PDF page but not the
vault note, so 1,375 of 1,382 concept notes link only the index pages and the graph never
reaches a passage. The recognition cross-check confirms these as mapping errors: 8 of the 11
sampled mapping-gap flags.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: page anchors open their page in Obsidian
  ([record 0065](records/0065-scanned-book-recovery-book-vault-block-anchors.md)), so a locator
  that links one lands on the cited page.
- User-visible outcome: every index locator whose printed page the scan holds once links that
  page's vault anchor (`^pNNNN`) beside its PDF page, a fitted folio says so, and the core graph
  connects a concept to the passages the index cites.
- Scope boundary: in scope -- the printed-page catalog and the projection's page locations for
  split pages, locator mapping through fitted folios marked as fitted, the concept note's
  locator link, and the same lookup for printed page references. Out of scope -- pages the scan
  lacks or repeats (they stay unmapped, worded as the scan-condition layer words them), and
  index attribution (`book-index-entry-attribution`).
- Data and artifact paths: `src/book_ocr/recovery/publication/citations/catalog.py`,
  `src/book_ocr/recovery/publication/projection/`, `src/book_ocr/knowledge/`; tests under
  `tests/recovery/publication/` and `tests/knowledge/`; the re-rendered profile vaults under
  `$DATA_DIR`.
- Execution path: a planted book with a page split across two notes, a fitted folio, a repeated
  and a missing page; fix the seam; re-render the target scan's profile vaults and rebuild its
  cross-check queue.
- Acceptance gates: the planted locators link their page anchors, the fitted one is marked, and
  the repeated and missing pages stay unmapped; each new test fails on the current tree. On the
  target scan, no mapping-gap flag cites a printed page the scan holds once, and the share of
  concept notes linking only index pages falls to the concepts whose every locator the scan
  lacks. Rerun V02 and V11 of `samples/aerospace-engineering/ontology-view-checklist.json` and
  the app checklist's links on the new digests with `make book-obsidian-harness`, so a followed
  locator is checked where the app lands. The projection's references change is listed in the
  release notes.
- Documentation target: [Source ontology](current/book-recovery/source-ontology.md).

#### book-index-entry-attribution

The index parser hands the sub-entries of one heading to the previous heading when that heading
has no locator of its own, or when it wraps with a hyphen. On the target scan, `Atomic time`
carries the sub-entries of `Attitude (psychological)` and of
`Attitude Determination and Control Sys-` / `tem (ADCS)`, including a sub-entry named
`tem (ADCS)`. `Radiant heat` carries sub-entries of other headings. A Payload Processing
Facility locator takes a page from the next heading's range. In record 0063's seeded sample of
20 concepts, 2 are affected
([record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md)).

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: none.
- User-visible outcome: each index sub-entry and locator belongs to the heading the book prints
  it under, and a hyphen-wrapped heading is one heading.
- Scope boundary: in scope -- index line grouping for headings without locators, hyphen-wrapped
  headings, and run-on locator ranges. Out of scope -- recognition of the index text itself.
- Data and artifact paths: `src/book_ocr/knowledge/apparatus/index.py`; tests under
  `tests/knowledge/`.
- Execution path: plant the three shapes in the synthetic index; fix the grouping; rebuild the
  target scan's ontology and re-render its profile vaults.
- Acceptance gates: the planted shapes give the expected headings, sub-entries, and locators,
  and each new test fails on the current tree; the ontology ids of unaffected concepts do not
  change. On the target scan, a fresh seeded sample of 20 concepts with sub-entries has none
  misattributed, read against the index lines; rerun V11.
- Documentation target: [Source ontology](current/book-recovery/source-ontology.md).

### Stage 3 KN Event Horizon integration -- `kn-event-horizon-integration`

#### book-ocr-consumer-repin

Both consumers pin the release candidate `v1.0.0rc1`, and the final release breaks part of what
they relied on there. The package-layout change moved every module below `book_ocr` outside the
stable surface (`project_info`, `cli`, `contracts`, `testing`, `support`) into the recovery and
knowledge domains, and keeps no alias for an old path. The mounted command lost the
`review-queue <run-dir>` form that loc-lm-bench's `book-ocr-review-queue` target called at the
candidate; the queue is now `review-queue build <run-dir>`. KN's reader pins package schema
`1.0.0` and the candidate's digests, so it refuses a `1.1.0` package. A consumer that re-pins
without its own change fails at an import, a command, or the package reader. Until both move,
the release serves neither, and `kn-event-horizon-integration` cannot ship.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: RUN NEEDED
- Requires: `book-ocr-release-finalization`
- Dependencies: the final tag and its release notes with their migration table. In KN, its plan
  tasks
  [`book-ocr-release-repin`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-ocr-release-repin)
  and
  [`book-package-scan-condition`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-package-scan-condition)
  (which waits on KN's `book-package-archive-load`). In loc-lm-bench, a re-pin task in its own
  plan, as record 0052's handoff names it
  ([record 0052](records/0052-loc-lm-bench-integration-book-contract-namespace.md)). The agent
  edits, commits in, or opens a pull request against a consumer repository only when the owner
  asks.
- User-visible outcome: loc-lm-bench and KN each lock the final tag, import and call only what
  the [library interface](current/book-recovery/library-interface.md#python-api) and the command
  list offer, and pass their book checks against its fixtures; KN reads the `1.1.0` package with
  its scan-condition record.
- Scope boundary: in scope -- each consumer's pin and lock, every `book_ocr` import and
  `book-ocr` command form it uses moved onto the final interface, KN's pinned package version and
  contract digests, and on this side the consumer-verification section, the KN integration
  design, and the registry. Out of scope -- KN's archive load and export exclusion (KN tasks),
  any new consumer capability, and any alias or shim in book-ocr for a moved path or removed
  form: a consumer that needs something the library interface lacks routes it through the
  specification as an interface change.
- Data and artifact paths: in loc-lm-bench, `pyproject.toml`, `uv.lock`, the `llb book-ocr`
  mount, `make/data-prep/book.mk`, and its book tests; in KN, `pyproject.toml`, `uv.lock`,
  `src/kn/books/contract.py`, and `tests/books/`; here,
  `docs/impl/current/book-recovery/library-interface.md`, `docs/design/kn-event-horizon.md`, the
  registry, and a task record.
- Execution path: in each consumer, re-pin, list every `book_ocr` import and `book-ocr` command
  form against the release notes' migration table, move them, and run its checks. loc-lm-bench:
  its book seam tests, the mounted CLI parity test, `make ci`, and record 0052's run on the six
  frozen-pilot pages of the target scan -- `make book-ocr` through the mount on the GPU, then the
  standalone `book-ocr` with `--reuse-from`, then both knowledge packages. KN: compare every
  contract digest with the release notes, run `tests/books/` and `make ci`, and repeat both staged
  imports (the fixture package and the `local-only` pilot package).
- Acceptance gates: each consumer's lock names the final tag and its `make ci` passes; no
  consumer imports a path outside the library interface or calls a removed command form;
  loc-lm-bench's standalone run reuses every stage of the mounted run, the corpus is
  byte-identical, and the two packages agree in every member but the run's metadata; KN's
  digests equal the release notes, its reader verifies the `1.1.0` package and its scan-condition
  member, and both imports reproduce with a repeat reported `not_modified`; a result that differs
  from the candidate's is explained in the record or reopens that consumer's task; the registry
  marks `kn-event-horizon-integration` shipped with its current-state link.
- Documentation target: [Consumer verification](current/book-recovery/library-interface.md#consumer-verification).

## Human-Assisted Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

#### book-ocr-release-finalization

Stage 1 is qualified by the agent's audit
([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md)) and closes with
one final release whose build holds both Obsidian checklists: the app checklist of
[record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md) and the
ontology views of [record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md).
The owner reviewed in Obsidian (1.15.1 for the app checklist) as far as their setup allowed, and
the agent re-checked every item against the files and the plugins' own parsing rules. The
[Obsidian app check](current/book-recovery/structure-and-rendering.md#obsidian-app-check)
([record 0064](records/0064-scanned-book-recovery-book-obsidian-app-harness.md)) works both
checklists in the pinned Obsidian with the network off; on the release build its verdicts replace
the structural ones, and a re-render needs no owner app session.

The tag identifies the standalone command, library, export contracts, knowledge package, and
fixtures that passed. Since the candidate, the corpus projection's documents and node ids changed
([record 0059](records/0059-scanned-book-recovery-book-note-boundary-continuity.md),
[record 0060](records/0060-scanned-book-recovery-book-chapter-heading-recovery.md)), the package
schema moved to `1.1.0`
([record 0061](records/0061-kn-event-horizon-integration-book-package-scan-defects.md)), and the
package layout moved the library's module paths and removed one command form, with no alias
kept. The release is therefore a breaking change for both consumers, and its notes carry the
migration they need; moving the consumers is `book-ocr-consumer-repin`. The agent commits and
opens pull requests only when the owner asks.

1. Agent (`book-concept-locator-navigation`, `book-index-entry-attribution`): fix the two
   routed V11 failures, re-render the release and profile vaults, and rerun both checklists in
   the app with `make book-obsidian-harness` on the new digests. The anchor placement the app
   check found is fixed
   ([record 0065](records/0065-scanned-book-recovery-book-vault-block-anchors.md)); its rerun
   on the re-rendered vaults passes A17 and V01.
2. Agent: fold what those reruns find into record 0049's map as a regression fixture or a stated
   non-goal, run `make ci`, and close the two fix tasks with their records.
3. Agent: prepare the release -- the version bump, the release notes drawn from the
   [changes since the candidate](../releases/unreleased.md) with a migration table from every
   moved import path and removed command form to its replacement, the release checklist,
   `make quality`, and the clean-venv wheel run of recovery, ontology, profiles, and packaging
   with the knowledge package.
4. Owner: review the checklist -- every acceptance on the same build, schemas and contracts
   frozen, the wheel run green -- choose the version, merge into `main`, and push the tag there.
5. Agent: mark `scanned-book-recovery` and `pdf-source-ontology` shipped with their current-state
   links and close this task; `kn-event-horizon-integration` ships with
   `book-ocr-consumer-repin`.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-concept-locator-navigation`, `book-index-entry-attribution`
- Dependencies: Agent support is ready: the four ontology-profile vaults and a corpus vault of
  the handbook and the planted companion book, re-rendered after records 0059-0061; both
  checklists with verdicts and their local companions under `$DATA_DIR/book-ocr/`; the content
  and assertion audits; the cross-check flag measurement (9 of 33 confirmed, the check stays
  opt-in, [record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md)); the
  accepted pilot comparison ([record 0050](records/0050-scanned-book-recovery-book-pilot-reference-transcription.md));
  and the changelog since the candidate. Human step that gates completion: the owner's review,
  merge, and tag of step 4.
- User-visible outcome: one tagged release whose wheel, package schema, ontology contracts,
  fixture package, vault, ontology views, and exports hold on both checklists, whose notes tell a
  consumer what moved and where, and the Stage 1 capabilities shipped.
- Scope boundary: in scope -- the order of the steps above, the folding of their findings into
  the Stage 1 map, the version in `pyproject.toml`, the release and installation notes, and the
  tag. Out of scope -- the work each named fix task owns, the consumers' re-pin and their own
  changes (`book-ocr-consumer-repin`), any alias for a moved path or removed form, and any new
  capability.
- Data and artifact paths: `pyproject.toml`, the release notes under `docs/releases/` (the final
  notes replace `unreleased.md`), and the git tag; the two checklists and `pilot-acceptance.json`
  under `samples/aerospace-engineering/`; record 0049 and the named tasks' records.
- Execution path: steps 1-5 above.
- Human step: the owner's review, merge, and tag of step 4.
- Acceptance gates: `book-vault-obsidian-acceptance` (record 0058) and
  `book-ontology-vault-review` (record 0063) hold on the release build in the app check; every
  limitation they record is a regression fixture or a stated non-goal in record 0049's map;
  `make quality` passes on the tagged commit; the wheel writes a fixture package whose hashes
  verify and whose schema matches the committed one; every acceptance names the same build, and
  each change since the candidate is listed with the checks it re-ran and, for a moved interface,
  its replacement; the registry marks `scanned-book-recovery` and `pdf-source-ontology` shipped
  with their current-state links.
- Documentation target: [Book recovery](current/book-recovery.md) and
  [library interface](current/book-recovery/library-interface.md).
