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
`v1.0.0rc1` at KN revision `1ab0e55`. One final release follows the owner's Obsidian checks, and
both consumers re-pin it.
Prerequisites in another repository are named in `Dependencies`; the cross-project order is the
[KN Event Horizon integration design](../design/kn-event-horizon.md#mutual-dependencies).

## Agent Implementation Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

#### book-note-boundary-continuity

A note ends at a heading or a page-range split, and a sentence that crosses a page break can end
up cut there: it stops at the bottom of one note and finishes at the top of the next, with
nothing to say so. On the target book's CUDA run, 190 of 447 mid-sentence page breaks continue
in the next note
([record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md)). A reader
of one note meets a half sentence and a fragment, the confusion the owner asked the vault to
remove before the final release.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: RUN NEEDED
- Dependencies: the target book's CUDA run of record 0058 under `$DATA_DIR` for the recount; no
  recognition rerun.
- User-visible outcome: a paragraph that crosses into the next note either reads whole in the
  note where it starts, or ends with a link to where it continues and resumes with a link back.
- Scope boundary: in scope -- the renderer's note boundaries: keep a paragraph whole in the note
  it starts in when no heading lies between its two parts, and mark the cut with continue and
  continued-from links where one does. Out of scope -- moving headings, changing page anchors or
  `#page=` targets, and the corpus projection, which must stay byte-identical.
- Data and artifact paths: `src/book_ocr/render/` (segmentation and note writing), a synthetic
  fixture in `tests/recovery/`, the re-rendered vault and its recount under `$DATA_DIR`.
- Execution path: a fixture with a sentence across a page break at a note boundary, with and
  without a heading between its parts; re-render the target vault in place; rerun the
  paragraph-continuity audit; rebind the app checklist.
- Acceptance gates: the fixture reads whole or carries both links; on the target vault no
  mid-sentence page break continues in another note without a link; the projection, anchors,
  and validation are unchanged; the checklist items whose notes changed are re-verified; `make
  ci` passes.
- Documentation target: [Structure and rendering](current/book-recovery/structure-and-rendering.md).

#### book-chapter-heading-recovery

The contents lists chapters whose headings recognition missed. On the target run chapters 16,
20, 22, and 28 have no chapter node, so their notes are named `references` after the part
before them, and chapter 30's sections are filed under chapter 29 (PDF 950-958), whose contents
entry did not match either. Chapter-opening outlines and numbered table rows become headings:
26 headings out of section order on 13 pages. The vault marks each case
([scan and book defects](current/book-recovery/scan-defects.md)); the hierarchy is still wrong.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: RUN NEEDED
- Dependencies: the target book's CUDA run of record 0058 under `$DATA_DIR`; the structure stage is
  rebuilt from its ledger, with no recognition rerun.
- User-visible outcome: every chapter the contents lists that the scan holds opens its own note
  at its printed page, its sections nest under it, and an outline or a table row is not a
  heading.
- Scope boundary: in scope -- anchoring an unmatched contents chapter at the page carrying its
  printed number and a heading-like block there, matching contents entries whose OCR differs
  from the heading, and keeping chapter-opening outlines and numbered table rows out of the
  hierarchy. Out of scope -- page identity (anchors stay PDF pages), the review queue, and the
  package record that `book-package-scan-defects` owns.
- Data and artifact paths: `src/book_ocr/structure/`, synthetic fixtures in `tests/recovery/`,
  the rebuilt structure and re-rendered vault under `$DATA_DIR`.
- Execution path: fixtures with an unrecognized chapter heading, an opening outline, and a
  numbered table; rebuild the target run's structure; re-render in place; compare the defect
  counts; rebind the app checklist.
- Acceptance gates: the fixtures give the expected hierarchy; on the target run no chapter whose
  page is in the scan is reported unrecognized, chapter 30 holds 30.1-30.6, and each heading
  still out of section order is explained in the record; validation is clean; the checklist
  items whose notes moved are re-verified; `make ci` passes.
- Documentation target: [Structure and rendering](current/book-recovery/structure-and-rendering.md)
  and [scan and book defects](current/book-recovery/scan-defects.md).

### Stage 3 KN Event Horizon integration -- `kn-event-horizon-integration`

#### book-package-scan-defects

The vault tells a reader which pages the scan holds twice, which printed pages and chapters it
lacks, and which headings are out of the book's section order. The knowledge package says none of
it. The target scan holds 56 pages twice, so their text enters KN's corpus twice, and a retrieval
lane counts one passage as two independent pieces of evidence. A consumer that cites printed
pp. 527-565 finds nothing, with no record that the scan lacks them.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Dependencies: the owner approves the specification amendment before any code changes, because
  the projection and the package are export contracts. The KN Event Horizon consumer is its plan
  task
  [`book-package-scan-condition`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-package-scan-condition).
  A package schema change reopens consumer acceptance on both sides.
- User-visible outcome: a consumer tells a repeated page from its first copy, and knows which
  printed pages and chapters the scan lacks and which pages hold a defect, without opening the
  vault.
- Scope boundary: in scope -- the specification amendment; one machine-readable scan-condition
  record built by the detectors the vault already uses
  ([scan and book defects](current/book-recovery/scan-defects.md)): each duplicate with its
  first copy, missing pages and the chapters inside them, skipped numbers, out-of-order pages,
  headings out of section order, and blank, dark, partial, and turned pages; its contract,
  schema, and place in the projection and the package manifest; the package schema version.
  Out of scope -- dropping or merging duplicate text (the projection keeps what the scan holds and
  the consumer decides), and KN's handling of the record.
- Data and artifact paths: `docs/design/spec.md`; a contract in `src/book_ocr/contracts/`
  registered in `catalog.py`, with `schemas/`; `src/book_ocr/render/scan_defects.py` and
  `sequence_defects.py` as the one source of findings; the projection and package writers.
- Execution path: amend the projection and knowledge-package paragraphs of the specification;
  move the detectors' result into a contract that the render and the projection share; write it
  once per run; `make generate-contracts`; a synthetic fixture with a planted repeated run and a
  folio gap.
- Acceptance gates: on the synthetic fixture, the package's record names each repeated page with
  its first copy and the gap with its printed range and contents chapter, matching the vault's
  callouts; the package still validates, verifies its hashes, and repeats byte for byte after
  resume; the package schema version and the release notes record the change; `make ci` passes.
- Documentation target: [Scan and book defects](current/book-recovery/scan-defects.md) and
  [library interface](current/book-recovery/library-interface.md).

## Human-Assisted Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

The owner's Obsidian gate is accepted ([record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md));
its findings are the two agent tasks above, which the final release requires.

#### book-silent-misreading-routing (optional)

MinerU reports no confidence, so a word it misreads reaches the vault and the corpus with no
marker. On the 25 pilot pages the improved reading still printed `velocity` for `vehicle`,
`altitude` for `attitude`, and wrong digits in index locators -- about two silent misreadings
per thousand words ([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md)).
The full CUDA run printed the equation numbers (25-2) and (25-3) on PDF 795 as `\tag{[5]}` and
`\tag{25}`, with no marker ([record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md)).
A second local reader can disagree there, but merged per block it is useless as it stands:
RapidOCR lines under MinerU's regions opened 2,261 unresolved spans on the 25 pilot pages,
flagging 34% of all words to catch 20 of 69 aligned word errors (0.4% precision).

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: BLOCKED BY HUMAN
- Research: yes
- Dependencies: Agent support: a profile that merges MinerU regions with a second line reader
  per block, the disagreement spans the resolver already opens, their crops, and the evaluation
  on the accepted pilot reference. Owner support that gates the adjudication arm: run candidate
  adjudicator models the agent cannot install here -- a local VLM region reader such as
  GLM-OCR or Qwen3-VL under Ollama, and, on the development scan only, frontier models as
  adjudication truth for the disagreement crops -- and hand back their verdicts per crop.
- User-visible outcome: either the queue shows MinerU's likely misreadings with useful precision,
  or a closed-research section says why it cannot yet and what would reopen it.
- Scope boundary: in scope -- per-block disagreement from a second local reader, an optional
  local adjudicator that only routes a span to review and never edits text, measurement on the
  pilot and a seeded whole-book sample. Out of scope -- any stage that sends a page out after
  release, model-written text, and changing the release profile's readings.
- Data and artifact paths: runs and crops under `$DATA_DIR/book-ocr/`; counts in the task record.
- Execution path: `make book-ocr` with the merged profile over the pilot, `book-ocr score`, and
  the queue over a seeded whole-book sample; the owner's adjudicator verdicts joined by crop id.
- Acceptance gates: on the pilot, recall of MinerU's word errors and the share of flags that are
  real errors, per page class, with the queue size per page projected to the whole book. Adopt a
  router only if at least one flag in ten is a real error and it catches at least half of the
  errors; otherwise close negative in [future research](future-research.md) with the measured
  numbers as the reopening bar.
- Documentation target: [Uncertainty and review](current/book-recovery/uncertainty-and-review.md).

### Stage 1 PDF source ontology -- `pdf-source-ontology`

#### book-ontology-vault-review

Mechanical checks prove that the profiles parse and the links resolve, and the agent checks
that each accepted assertion says what its cited text says. Only the operator working in
Obsidian with the plugins can judge whether the concept notes, taxonomy hubs, and graph help a
reader understand the book's domain and move through it.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: HUMAN-GATED
- Dependencies: Agent support: render the release vault of the target scan in each
  [ontology profile](current/book-recovery/structure-and-rendering.md#obsidian-ontology-profiles),
  prepare a [corpus vault](current/book-recovery/source-ontology.md#cross-book-corpus-graph)
  with a second processed book, audit a seeded sample of accepted concepts, aliases, and
  relationships against their cited spans, measure the
  [recognition cross-check](current/book-recovery/uncertainty-and-review.md#recognition-cross-check)
  flags on a seeded sample against the scan, and draw the plugin-view checklist. Human step that
  gates completion: the operator follows the [Obsidian review guide](../guide/obsidian-review.md)
  with the recorded plugin versions and records a verdict per checklist item.
- User-visible outcome: a recorded verdict that the ontology views work as navigation and audit
  tools in the operator's Obsidian, with each failed item turned into a fix under its owning task
  or a new task in this group.
- Scope boundary: in scope -- the plugin views named in the guide, the corpus hubs, and the
  agent's assertion audit and flag measurement. Out of scope -- deciding the whole mapping
  queue, and any plugin feature that sends note text to a service.
- Data and artifact paths: the profile vaults and corpus vault under `$DATA_DIR`; the checklist,
  plugin versions, and verdicts committed under `samples/<book-slug>/` without page content.
- Execution path: the agent prepares the vaults, audits, and checklist; the operator works the
  checklist in Obsidian.
- Human step: open each profile vault, work the checklist, and record a verdict per item.
- Acceptance gates: every item carries a verdict bound to the vault digests and plugin versions;
  sampled accepted assertions match their cited spans; the cross-check stays on by default only
  if at least one flag in ten on the sample is a confirmed recognition or mapping error;
  failures route to fixes and their checks rerun.
- Documentation target: [Book recovery](current/book-recovery.md) and the
  [Obsidian review guide](../guide/obsidian-review.md).

#### stage-1-finalization

Stage 1 is qualified by the agent's audit ([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md))
and closes when the owner's Obsidian checks and the final release are in and whatever they find
is fixed. The order of work for both of us follows; each step names the task that owns its
evidence. The agent commits and opens pull requests only when the owner asks.

1. Owner: install Obsidian from the AppImage or the `.deb` (a Snap or Flatpak install cannot
   follow the vault's symlinked PDF; then the agent re-renders the vault with a copied PDF and
   redraws the checklist) and note its version.
2. Agent (`book-note-boundary-continuity`, `book-chapter-heading-recovery`): fix what the app
   checklist of [record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md)
   found, re-render the vault, and re-verify the items whose notes changed.
3. Owner (`book-ontology-vault-review`): install the four plugins of the
   [Obsidian review guide](../guide/obsidian-review.md) without their network features, open the
   four profile vaults and the corpus vault, work the 11 items of
   `samples/aerospace-engineering/ontology-view-checklist.json`, and record the verdicts, the
   Obsidian version, and each plugin's version. Agent, in parallel: check a seeded sample of
   recognition cross-check flags against the scan and decide the check's default.
4. Agent: fix every failed item or route it to a task in its group. A fix that changes the vault
   re-renders it and redraws the checklist; the owner re-checks only the items it touched.
5. Agent: fold every limitation steps 1-4 found into record 0049's map as a regression fixture
   or a stated non-goal, run `make ci`, and close the two review tasks with their records.
6. Agent, then owner (`book-ocr-release`): the agent prepares the final version, notes, and
   checks; the owner chooses the version, merges into `main`, and pushes the tag; the consumers
   re-pin it.
7. Agent: mark `scanned-book-recovery`, `pdf-source-ontology`, and `kn-event-horizon-integration`
   shipped once their consumers re-pinned, and close this task.

- Serves: `pdf-source-ontology` -- [Source-grounded ontology](../design/spec.md#source-grounded-ontology)
- Agent status: HUMAN-GATED
- Requires: `book-ontology-vault-review`, `book-ocr-release`
- Dependencies: Agent support is ready: the release vault, the four ontology-profile vaults, a
  corpus vault of the handbook and the planted companion book, the content and assertion audits,
  both checklists with their local companions under `$DATA_DIR/book-ocr/`, and the accepted pilot
  comparison ([record 0050](records/0050-scanned-book-recovery-book-pilot-reference-transcription.md)).
  KN's consumer check passed at its revision `1ab0e55`
  ([record 0056](records/0056-kn-event-horizon-integration-book-kn-consumer-acceptance.md)).
- User-visible outcome: one tagged release whose vault, ontology views, and exports the owner has
  checked in their own Obsidian and both consumers pin, and the Stage 1 capabilities shipped.
- Scope boundary: in scope -- the order of the steps above and the folding of their findings into
  the Stage 1 map. Out of scope -- the work each named task owns, the optional
  `book-silent-misreading-routing`, and any new capability.
- Data and artifact paths: the two checklists and `pilot-acceptance.json` under
  `samples/aerospace-engineering/`; record 0049 and the review tasks' records.
- Execution path: steps 1-7 above.
- Human step: the merge and tag of step 6, and steps 1 and 3.
- Acceptance gates: `book-vault-obsidian-acceptance` (accepted in record 0058),
  `book-ontology-vault-review`, and `book-ocr-release` accepted on one build; every limitation
  they record is a regression fixture or a stated non-goal in record 0049's map; `make ci` green;
  the registry marks `scanned-book-recovery` and `pdf-source-ontology` shipped with their
  current-state links.
- Documentation target: [Book recovery](current/book-recovery.md).

### Stage 3 KN Event Horizon integration -- `kn-event-horizon-integration`

#### book-ocr-release

The final release tag identifies the standalone command, library, export contracts, knowledge
package, and fixtures that passed qualification, the owner's Obsidian checks, and both consumer
verifications. Operators install that build, and loc-lm-bench and KN re-pin it.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: HUMAN-GATED
- Requires: `book-note-boundary-continuity`, `book-chapter-heading-recovery`,
  `book-ontology-vault-review`
- Dependencies: Agent support: the changelog since the candidate, the version bump, the release
  checklist, and the clean-venv wheel run with the knowledge package; the agent commits and
  opens a pull request only when the owner asks. Human step that gates completion: the owner
  reviews the checklist -- every acceptance on the same build, schemas and contracts frozen,
  the wheel run green -- merges into `main`, and pushes the tag there.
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
