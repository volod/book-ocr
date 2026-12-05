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

Stage 1 qualifies the standalone command and Python library; `stage-1-finalization` orders what
remains of it. KN Event Horizon's staged import passed against the release candidate
`v1.0.0rc1` at KN revision `1ab0e55`; the package schema has since moved to `1.1.0` with the
scan-condition record ([record 0061](records/0061-kn-event-horizon-integration-book-package-scan-defects.md)),
so KN's check runs again on the final build. One final release follows the anchor fix the app
check found and the two ontology fixes the Obsidian checklists routed, and both consumers
re-pin it.
Prerequisites in another repository are named in `Dependencies`; the cross-project order is the
[KN Event Horizon integration design](../design/kn-event-horizon.md#mutual-dependencies).

## Agent Implementation Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

#### book-vault-block-anchors

Obsidian does not keep two kinds of the vault's block anchors where the renderer writes them
([record 0064](records/0064-scanned-book-recovery-book-obsidian-app-harness.md)). The app files a
block id written on a line of its own under the block before it, and keeps one id per block. The
renderer writes a page anchor before the page's text. On the target scan's core vault, 1,830 of
1,847 page anchors belong to the previous page's last block. A page link, an index locator, or a
concept's evidence link therefore highlights the end of the previous page, and checklist items
A17 and V01 fail in the app. Where a figure, table, or subsection anchor is followed directly by
another anchor line, the app keeps only the last. 392 of 3,897 ids are missing from its block
index, and 729 links (313 table, 252 figure, 108 subsection, 38 page, 18 section) open their note
without reaching the cited item. File checks pass both, because the ids are in the text.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: CLEAR
- Dependencies: the [Obsidian app check](current/book-recovery/structure-and-rendering.md#obsidian-app-check)
  (`make book-obsidian-harness`) and its planted shadowed-anchor case.
- User-visible outcome: in Obsidian, a link to a page anchor lands on that page's first block,
  and every id the renderer writes is in the app's block index, so each printed cross-reference
  reaches its item.
- Scope boundary: in scope -- where the renderer writes page, figure, table, equation, section,
  and subsection ids, and a vault validation check for the two placements Obsidian cannot index.
  Out of scope -- anchor names, which the projection and package cite and which stay stable, and
  Obsidian's own rule.
- Data and artifact paths: `src/book_ocr/render/`, `src/book_ocr/validate/`; tests under
  `tests/recovery/`; the re-rendered profile vaults under `$DATA_DIR`.
- Execution path: plant pages that open with a paragraph, a heading, a table, and a figure, and
  a figure or table that ends a page; write each id where Obsidian files it on its intended
  block; add the validation check; re-render the target scan's profile vaults; run
  `make book-obsidian-harness`.
- Acceptance gates: under Obsidian's rule, every planted id attaches to its intended block, and
  validation flags a planted misplacement; each new test fails on the current tree. On the
  re-rendered target vaults, the harness's anchor audit reports no id missing from the block
  index and no page anchor on the previous page's block, A17 and V01 pass in the app, and the
  projection's anchor citations still resolve. The change is listed in the release notes.
- Documentation target: [Structure and the reading vault](current/book-recovery/structure-and-rendering.md#reading-vault).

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
- Requires: `book-vault-block-anchors`
- Dependencies: none beyond the required task, whose page anchors the locators target.
- User-visible outcome: every index locator whose printed page the scan holds once links that
  page's vault anchor (`^pNNNN`) beside its PDF page, a fitted folio says so, and the core graph
  connects a concept to the passages the index cites.
- Scope boundary: in scope -- the printed-page catalog and the projection's page locations for
  split pages, locator mapping through fitted folios marked as fitted, the concept note's
  locator link, and the same lookup for printed page references. Out of scope -- pages the scan
  lacks or repeats (they stay unmapped, worded as the scan-condition layer words them), and
  index attribution (`book-index-entry-attribution`).
- Data and artifact paths: `src/book_ocr/render/catalog.py`, `src/book_ocr/project/`,
  `src/book_ocr/ontology/`; tests under `tests/recovery/`; the re-rendered profile vaults under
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
- Data and artifact paths: `src/book_ocr/ontology/index.py`; tests under `tests/recovery/`.
- Execution path: plant the three shapes in the synthetic index; fix the grouping; rebuild the
  target scan's ontology and re-render its profile vaults.
- Acceptance gates: the planted shapes give the expected headings, sub-entries, and locators,
  and each new test fails on the current tree; the ontology ids of unaffected concepts do not
  change. On the target scan, a fresh seeded sample of 20 concepts with sub-entries has none
  misattributed, read against the index lines; rerun V11.
- Documentation target: [Source ontology](current/book-recovery/source-ontology.md).

## Human-Assisted Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

#### stage-1-finalization

Stage 1 is qualified by the agent's audit ([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md))
and closes when the final release is in and both Obsidian checklists hold on its build. Both
checklists are worked: the app checklist in
[record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md), and the
ontology views in [record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md).
The owner reviewed in Obsidian (1.15.1 for the app checklist) as far as their setup
allowed, and the agent re-checked every item against the files and the plugins' own parsing
rules. The order of work that remains follows; each step names the task that owns its
evidence. The agent commits and opens pull requests only when the owner asks.

1. Agent (`book-vault-block-anchors`, `book-concept-locator-navigation`,
   `book-index-entry-attribution`): fix the anchor placement the app check found and the two
   routed V11 failures, re-render the release and profile vaults, and rerun both checklists in
   the app with `make book-obsidian-harness` on the new digests.
2. Agent: fold what those reruns find into record 0049's map as a regression fixture or a stated
   non-goal, run `make ci`, and close the two fix tasks with their records.
3. Agent, then owner (`book-ocr-release`): the agent prepares the final version, notes, and
   checks; the owner chooses the version, merges into `main`, and pushes the tag; the consumers
   re-pin it.
4. Agent: mark `scanned-book-recovery`, `pdf-source-ontology`, and `kn-event-horizon-integration`
   shipped once their consumers re-pinned, and close this task.

The [Obsidian app check](current/book-recovery/structure-and-rendering.md#obsidian-app-check)
([record 0064](records/0064-scanned-book-recovery-book-obsidian-app-harness.md)) works both
checklists in the pinned Obsidian with the network off. On the release build its verdicts
replace the structural ones, and the owner's app session is no longer needed to re-check a
re-render.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-ocr-release`
- Dependencies: Agent support is ready: the four ontology-profile vaults and a corpus vault of
  the handbook and the planted companion book, re-rendered after records 0059-0061; both
  checklists with verdicts and their local companions under `$DATA_DIR/book-ocr/`; the content
  and assertion audits; the cross-check flag measurement (9 of 33 confirmed, the check stays
  opt-in, [record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md)); and the
  accepted pilot comparison ([record 0050](records/0050-scanned-book-recovery-book-pilot-reference-transcription.md)).
  KN's consumer check passed at its revision `1ab0e55`
  ([record 0056](records/0056-kn-event-horizon-integration-book-kn-consumer-acceptance.md)) and
  reopens on the final build for the package schema `1.1.0` of
  [record 0061](records/0061-kn-event-horizon-integration-book-package-scan-defects.md).
- User-visible outcome: one tagged release whose vault, ontology views, and exports hold on both
  checklists and both consumers pin, and the Stage 1 capabilities shipped.
- Scope boundary: in scope -- the order of the steps above and the folding of their findings into
  the Stage 1 map. Out of scope -- the work each named task owns and any new capability.
- Data and artifact paths: the two checklists and `pilot-acceptance.json` under
  `samples/aerospace-engineering/`; record 0049 and the named tasks' records.
- Execution path: steps 1-4 above.
- Human step: the merge and tag of step 3.
- Acceptance gates: `book-vault-obsidian-acceptance` (record 0058) and
  `book-ontology-vault-review` (record 0063) hold on the release build in the app check, and
  `book-ocr-release` is accepted on that build; every limitation they record is a
  regression fixture or a stated non-goal in record 0049's map; `make ci` green; the registry
  marks `scanned-book-recovery` and `pdf-source-ontology` shipped with their current-state links.
- Documentation target: [Book recovery](current/book-recovery.md).

### Stage 3 KN Event Horizon integration -- `kn-event-horizon-integration`

#### book-ocr-release

The final release tag identifies the standalone command, library, export contracts, knowledge
package, and fixtures that passed qualification, both Obsidian checklists, and both consumer
verifications. Operators install that build, and loc-lm-bench and KN re-pin it.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: HUMAN-GATED
- Requires: `book-vault-block-anchors`, `book-concept-locator-navigation`,
  `book-index-entry-attribution`
- Dependencies: Agent support: the changelog since the candidate, the version bump, the release
  checklist, and the clean-venv wheel run with the knowledge package; the agent commits and
  opens a pull request only when the owner asks. Human step that gates completion: the owner
  reviews the checklist -- every acceptance on the same build, schemas and contracts frozen,
  the wheel run green -- merges into `main`, and pushes the tag there. The corpus projection's
  documents and node ids changed after the candidate
  ([record 0059](records/0059-scanned-book-recovery-book-note-boundary-continuity.md),
  [record 0060](records/0060-scanned-book-recovery-book-chapter-heading-recovery.md)), and the
  package schema moved to `1.1.0` with the scan-condition member
  ([record 0061](records/0061-kn-event-horizon-integration-book-package-scan-defects.md)), so
  KN's consumer check runs again on the final build, through its plan task
  [`book-package-scan-condition`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-package-scan-condition).
  The release notes start from the [changes since the candidate](../releases/unreleased.md).
- User-visible outcome: a tagged version whose wheel, package schema, ontology contracts, and
  fixture package operators install and both consumers pin.
- Scope boundary: the version in `pyproject.toml`, release notes, tag, and installation notes.
  The consumers' re-pin is theirs; a re-pin whose results differ from the candidate's reopens
  that consumer's task.
- Data and artifact paths: `pyproject.toml`, the release notes, and the git tag.
- Execution path: `make quality` and the clean-venv wheel run of recovery, ontology, profiles,
  and packaging on the release commit, then the owner's tag.
- Human step: approve and push the release tag.
- Acceptance gates: `make quality` passes on the tagged commit; the wheel writes a fixture package
  whose hashes verify and whose schema matches the committed one; every acceptance it relies on
  names the same build, and any change since the candidate is listed with the checks it re-ran.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.
