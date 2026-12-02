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
remains of it. Stage 3 publishes the knowledge package, and a release candidate tagged after it
is what Stage 2 verifies loc-lm-bench against and Stage 3 verifies KN Event Horizon's import
against. One final release follows the owner's Obsidian checks and both consumer verifications.
Prerequisites in another repository are named in `Dependencies`; the cross-project order is the
[KN Event Horizon integration design](../design/kn-event-horizon.md#mutual-dependencies).

## Agent Implementation Tasks

### Stage 2 loc-lm-bench integration -- `loc-lm-bench-integration`

#### book-contract-namespace

Verify the namespace adoption and mounted workflow against the release candidate. The consumer's
adoption branch, its parity and contract tests, and a mounted run on the target scan pass against
`main` ([consumer record](records/0052-loc-lm-bench-integration-book-contract-namespace.md)); what
remains is the release-candidate pin and a repeat of those checks.
[Namespace record](records/0032-scanned-book-recovery-book-contract-namespace.md)

- Serves: `loc-lm-bench-integration` -- [Stage 2 loc-lm-bench integration](../design/spec.md#stage-2-loc-lm-bench-integration)
- Agent status: CLEAR
- Requires: `book-ocr-release-candidate`
- Dependencies: The loc-lm-bench owner merges the adoption branch the consumer record names and
  moves its `book-ocr` source from `main` to the release-candidate tag (and later to the final
  release); the consumer's comparison fixture moves onto `write_projected_document(source=...,
  source_sha256=...)` at that pin.
- User-visible outcome: loc-lm-bench can recover a scan through its mounted command and ingest a
  projected corpus from the pinned release.
- Scope boundary: verify the pin, mounted parity, and the consumer's contract tests. loc-lm-bench
  owns its implementation, lockfile, and human gold verification against the release corpus.
- Data and artifact paths: the standalone release wheel and the consumer's synthetic fixtures
  and dependency lock.
- Execution path: run the consumer's mounted CLI parity and contract tests against the pinned
  release and record the consumer revision, library tag, and fixture results.
- Acceptance gates: both CLIs produce identical artifacts from the same inputs apart from run
  identity and wall-clock fields. The consumer reads shared PDF citations and renamed references
  and markers. The fixture verifies page provenance and the consumer's gold-span and egress rules.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).

#### stage-2-implementation-audit (optional)

The [closing audit](../guide/planning-workflow.md#closing-implementation-audit) of Stage 2. The
namespace verification proves that the consumer's mounted command and readers pass against the
pinned release. It cannot show which Stage 1 promise the consumer relies on without a test on
either side: a field a reader requires that the export contract leaves optional, a mounted
option whose default differs from the standalone command, or a marker, citation, or reference
form the consumer fixture never plants.

- Serves: `loc-lm-bench-integration` -- [Stage 2 loc-lm-bench integration](../design/spec.md#stage-2-loc-lm-bench-integration)
- Agent status: CLEAR
- Requires: `book-contract-namespace`
- Dependencies: The consumer revision, library tag, and fixture results the namespace record pins.
  The clause map, seam findings, and contract tests at the `main` pin are in the
  [audit record](records/0053-loc-lm-bench-integration-stage-2-implementation-audit.md); repeat its
  consumer tests at the release-candidate pin. A finding inside loc-lm-bench is reported to its
  owner and recorded, never patched here.
- User-visible outcome: every clause of the Stage 2 evaluation and registry row 5 names the
  book-ocr or consumer test that pins it, and each consumer-visible export field and mounted
  option the consumer reads is covered by a book-ocr contract test.
- Scope boundary: in scope -- the clause-to-test map; a logic review of the mounted-command
  parity, the export-contract readers for citations, references, and markers, schema versions
  and refusal of unknown ids, page provenance, and the redistribution class at the consumer
  boundary; book-ocr contract tests and fixtures for each unpinned seam. Out of scope -- the
  consumer's implementation, lockfile, and gold verification, and any contract change, which
  goes through the spec first.
- Data and artifact paths: `src/book_ocr/contracts/`, `src/book_ocr/testing/`, `tests/`, and the
  audit's task record.
- Execution path: CPU-only inside `make ci`, plus the consumer's parity and contract tests against
  the pinned release.
- Acceptance gates: `make ci` green; the map covers every Stage 2 clause; each new contract test
  is shown once in the record to fail with its seam broken on purpose; every finding is fixed,
  reported to the consumer owner, or sent through the spec lifecycle, and listed in the record.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).

### Stage 3 KN Event Horizon integration -- `kn-event-horizon-integration`

#### book-kn-knowledge-package

KN Event Horizon imports owner-supplied datasets as checksummed packages with a declared profile.
A recovered book has a corpus, an ontology, mappings, and a graph, but nothing bundles them with
the identity, rights, and digests KN's evidence model and snapshot identity need.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Dependencies: The [per-book graph and Turtle exports](current/book-recovery/source-ontology.md#knowledge-graph-export),
  the [package contract](../design/kn-event-horizon.md#package-contract) and KN's
  prefetched-dataset package profile as its specification states it (KN task
  `prefetched-dataset-method`, open in that repository). No KN checkout is read.
- User-visible outcome: `book-ocr package <run-dir> --out <path> --licence <class>` and the
  Python API write one deterministic knowledge package with its manifest, and
  `book_ocr.testing` publishes a fixture package a consumer tests its import against.
- Scope boundary: in scope -- the manifest and package contract registered in
  `contracts/catalog.py`, the corpus and ontology members, the review summary, deterministic ZIP
  and directory forms, refusal of an unknown class, and the fixture. Out of scope -- KN's source
  configuration, mapping, and reconciliation, and any upload or network transfer.
- Data and artifact paths: `src/book_ocr/package/`, `src/book_ocr/contracts/`, regenerated
  `schemas/`, `src/book_ocr/testing/`, and packages under `$DATA_DIR/book-ocr/packages/`.
- Execution path: package the synthetic book, verify the manifest hashes, interrupt and resume,
  republish, and read the package through its public models only.
- Acceptance gates: `make ci` green. The package validates against its schema; every member
  hash verifies; republishing and resuming give the same package SHA-256; a `local-only` package
  records that class in the manifest and every member -- each projected document and the
  ontology, graph, SKOS, and mapping members, which carry printed labels and definitions but no
  class of their own today; markers stay marker tokens; the fixture reads without private names.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).

#### book-kn-consumer-acceptance

The package contract is only proven when KN Event Horizon imports it through its own reviewed
source path at a pinned release, and that check belongs to neither repository alone.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Requires: `book-kn-knowledge-package`, `book-ocr-release-candidate`
- Dependencies: The KN owner supplies a revision that pins the release candidate in its lockfile
  and lands the KN tasks proposed in the
  [integration design](../design/kn-event-horizon.md#tasks-proposed-for-the-kn-event-horizon-plan):
  `book-package-source`, `book-scheme-proposal-import`, and `book-evidence-locators`, with
  `approve-book-source` recorded for any real book.
- User-visible outcome: KN imports the fixture package and a recovered book package from the
  pinned release with page-and-span evidence, classified concept and mapping proposals, and its
  rights intact.
- Scope boundary: in scope -- verifying the pin, the fixture import, the reconciliation report,
  the rights exclusion, and the `not_modified` re-import, and recording the KN revision and
  book-ocr tag. Out of scope -- KN's implementation, lockfile, review decisions, and any book
  content in either repository.
- Data and artifact paths: the release candidate wheel, the fixture package, and the KN revision's
  test results.
- Execution path: run KN's package import tests against the pinned release and the fixture; import
  a `local-only` package of the target scan on the owner's host; repeat the import.
- Acceptance gates: every fixture document resolves to a PDF page and character span; every
  proposed concept and mapping is classified with a reason; no `local-only` content reaches KN's
  dashboards, Obsidian export, or interchange packages; the repeated import is `not_modified`. A
  KN failure keeps this task open and leaves the Stage 1 verdicts on their own evidence.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).

#### stage-3-implementation-audit (optional)

The [closing audit](../guide/planning-workflow.md#closing-implementation-audit) of Stage 3. The
package task proves its own determinism and the consumer acceptance proves one import at a pinned
release. Neither sees the knowledge package against the Stage 1 artifacts it bundles: a member
digest that a re-projection or ontology rebuild changes without a new package, a concept id or
evidence locator that resolves in the package but not in the vault, or a `local-only` class that
one member path drops.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Requires: `book-kn-consumer-acceptance`
- Dependencies: The release candidate, the fixture package, and the KN revision results the
  consumer acceptance records. A finding inside KN Event Horizon is reported to its owner and
  recorded, never patched here.
- User-visible outcome: every clause of the Stage 3 evaluation and registry row 6 names the test
  or human gate that pins it, and every member of the package traces to the Stage 1 artifact,
  page, and span it came from.
- Scope boundary: in scope -- the clause-to-test map; a logic review of the seams: manifest
  digests against their members across resume, re-projection, and ontology rebuild; package
  identity against KN's `not_modified` rule; concept ids, mappings, and evidence locators
  against the vault and corpus; and the redistribution class on every member and the manifest;
  integration tests for each unpinned seam, extending the fixture package. Out of scope -- KN's
  implementation and review decisions, any book content in either repository, and new capability.
- Data and artifact paths: `src/book_ocr/package/`, `src/book_ocr/contracts/`,
  `src/book_ocr/testing/`, `tests/`, and the audit's task record.
- Execution path: CPU-only inside `make ci`, plus KN's package import tests against the pinned
  release candidate.
- Acceptance gates: `make ci` green; the map covers every Stage 3 clause; each new integration test
  is shown once in the record to fail with its seam broken on purpose; every finding is fixed,
  routed to a task in this group, reported to the KN owner, or sent through the spec lifecycle,
  and listed in the record.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).

## Human-Assisted Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

Verify the pilot to select the release profile, then exercise the review queue on the release
candidate. The Obsidian gate uses the resulting pinned vault, and the release tag identifies the
standalone build those gates accept.

#### book-vault-obsidian-acceptance

The validator proves links resolve on disk. Only the operator's Obsidian shows whether a PDF
page link opens the right page, whether LaTeX and HTML tables render, and whether the navigation
works; that installation is the operator's. Whether a passage, formula, table, or figure says
what the scan says is a transcription judgment the agent makes beforehand.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Dependencies: Agent support: publish the release vault and a mixed-PDF sample with synthetic or
  operator-supplied source material; audit a seeded sample of passages, formulas, tables,
  figures, and on the mixed sample the native and OCR text continuity, visual placement, and
  ontology anchors against their source pages; write the app checklist bound to the vault digest.
  Human step that gates completion: the operator works the app checklist in their recorded
  Obsidian version -- PDF page links and their fallback, embeds, display and inline math,
  Markdown and HTML tables, previous/next and contents navigation, resolved cross-references,
  and uncertainty markers.
- User-visible outcome: a recorded verdict that the vault works as a reading and auditing tool in
  the operator's Obsidian, with each failed check turned into a fix under its owning task or a new
  task in this group.
- Scope boundary: in scope -- the app checklist, the agent's content audit, and the recorded
  verdicts. Out of scope -- resolving the review queue, and restyling the vault beyond what a
  failed check requires.
- Data and artifact paths: the published vault; the checklist and verdicts committed under
  `samples/<book-slug>/` without page content.
- Execution path: the agent draws the seeded samples, audits the content, and writes the
  checklist; the operator works the app checklist in Obsidian.
- Human step: work the app checklist and record a verdict per item.
- Acceptance gates: every item carries a verdict bound to the release vault digest; confirm the
  PDF page-link form or its fallback in the recorded Obsidian version; the content audit reports
  paragraph continuity, table captions and cell values, formulas, and figures against the
  source, and on the mixed-PDF sample OCR and native text continuity, visual placement, and
  ontology assertions against their spans. Route failures to fixes and rerun affected checks.
- Documentation target: `docs/impl/current/book-recovery/full-run-evidence.md` and the usage guide
  `docs/guide/usage.md`.

#### book-ocr-release-candidate

Stage 2 and Stage 3 consumers each verify against a tagged build they pin, and the owner's
Obsidian checks come at the end. A release candidate tagged once the knowledge package exists
gives both consumers that build now; the final release `book-ocr-release` follows the checks.

- Serves: `scanned-book-recovery` -- [Reusable library and release gates](../design/spec.md#reusable-library-and-release-gates)
- Agent status: HUMAN-GATED
- Requires: `book-kn-knowledge-package`
- Dependencies: Agent support: the candidate version (`1.0.0rc1`) in `pyproject.toml`, draft
  release notes, `make quality`, and the clean-venv wheel smoke including the knowledge-package
  fixture; the agent commits and opens a pull request only when the owner asks. Human step that
  gates completion: the owner merges into `main` and pushes the candidate tag there.
- User-visible outcome: a tagged release candidate whose wheel, export contracts, package
  schema, and fixtures loc-lm-bench and KN Event Horizon can pin.
- Scope boundary: the candidate version, notes, and tag. Out of scope -- the owner's Obsidian
  checks and the final release, which come later; a candidate carries no reviewer verdict.
- Data and artifact paths: `pyproject.toml`, the release notes, and the git tag.
- Execution path: `make quality` and the clean-venv wheel run through the CLI and public Python
  API on the candidate commit, then the owner's tag.
- Human step: merge and push the candidate tag.
- Acceptance gates: `make quality` passes on the tagged commit. The wheel built from it passes
  independent API and CLI recovery, resume, vault validation, projection, ontology publication,
  and knowledge packaging on native, scanned, and mixed fixtures. Its schemas and public export
  readers agree, and the library interface documents how to install the candidate.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.

#### book-silent-misreading-routing (optional)

MinerU reports no confidence, so a word it misreads reaches the vault and the corpus with no
marker. On the 25 pilot pages the improved reading still printed `velocity` for `vehicle`,
`altitude` for `attitude`, and wrong digits in index locators -- about two silent misreadings
per thousand words ([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md)).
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

1. Agent (`book-kn-knowledge-package`, Stage 3): build the knowledge package and its fixture.
2. Agent, then owner (`book-ocr-release-candidate`): the agent prepares `1.0.0rc1` -- version,
   draft notes, `make quality`, the wheel smoke; the owner merges into `main` and pushes the tag.
3. Consumers (`book-contract-namespace`, `book-kn-consumer-acceptance`): loc-lm-bench and KN pin
   the candidate and run their checks; their owners supply the revisions.
4. Owner: install Obsidian from the AppImage or the `.deb` (a Snap or Flatpak install cannot
   follow the vault's symlinked PDF; then the agent re-renders the vault with a copied PDF and
   redraws the checklist) and note its version.
5. Owner (`book-vault-obsidian-acceptance`): open the release vault, work the 19 items of
   `samples/aerospace-engineering/obsidian-app-checklist.json` through the local companion's
   links, and write `pass` or `fail`, a note, and the Obsidian version into that file.
6. Owner (`book-ontology-vault-review`): install the four plugins of the
   [Obsidian review guide](../guide/obsidian-review.md) without their network features, open the
   four profile vaults and the corpus vault, work the 11 items of
   `samples/aerospace-engineering/ontology-view-checklist.json`, and record the verdicts, the
   Obsidian version, and each plugin's version. Agent, in parallel: check a seeded sample of
   recognition cross-check flags against the scan and decide the check's default.
7. Agent: fix every failed item or route it to a task in its group. A fix that changes the vault
   re-renders it and redraws the checklist; the owner re-checks only the items it touched.
8. Agent: fold every limitation steps 3-7 found into record 0049's map as a regression fixture
   or a stated non-goal, run `make ci`, and close the two review tasks with their records.
9. Agent, then owner (`book-ocr-release`): the agent prepares the final version, notes, and
   checks; the owner chooses the version, merges into `main`, and pushes the tag; the consumers
   re-pin it.
10. Agent: mark `scanned-book-recovery`, `pdf-source-ontology`, and the integrations whose
    consumers re-pinned shipped, and close this task.

- Serves: `pdf-source-ontology` -- [Source-grounded ontology](../design/spec.md#source-grounded-ontology)
- Agent status: HUMAN-GATED
- Requires: `book-vault-obsidian-acceptance`, `book-ontology-vault-review`, `book-ocr-release`
- Dependencies: Agent support is ready: the release vault, the four ontology-profile vaults, a
  corpus vault of the handbook and the planted companion book, the content and assertion audits,
  both checklists with their local companions under `$DATA_DIR/book-ocr/`, and the accepted pilot
  comparison ([record 0050](records/0050-scanned-book-recovery-book-pilot-reference-transcription.md)).
  The consumers' revisions for step 3 come from their owners.
- User-visible outcome: one tagged release whose vault, ontology views, and exports the owner has
  checked in their own Obsidian and both consumers pin, and the Stage 1 capabilities shipped.
- Scope boundary: in scope -- the order of the steps above and the folding of their findings into
  the Stage 1 map. Out of scope -- the work each named task owns, the optional
  `book-silent-misreading-routing`, and any new capability.
- Data and artifact paths: the two checklists and `pilot-acceptance.json` under
  `samples/aerospace-engineering/`; record 0049 and the review tasks' records.
- Execution path: steps 1-10 above.
- Human step: the merges and tags of steps 2 and 9, and steps 4, 5, and 6.
- Acceptance gates: `book-vault-obsidian-acceptance`, `book-ontology-vault-review`, and
  `book-ocr-release` accepted on one build; every limitation they record is a regression
  fixture or a stated non-goal in record 0049's map; `make ci` green; the registry marks
  `scanned-book-recovery` and `pdf-source-ontology` shipped with their current-state links.
- Documentation target: [Book recovery](current/book-recovery.md).

### Stage 3 KN Event Horizon integration -- `kn-event-horizon-integration`

#### book-ocr-release

The final release tag identifies the standalone command, library, export contracts, knowledge
package, and fixtures that passed qualification, the owner's Obsidian checks, and both consumer
verifications. Operators install that build, and loc-lm-bench and KN re-pin it.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: HUMAN-GATED
- Requires: `book-vault-obsidian-acceptance`, `book-ontology-vault-review`,
  `book-contract-namespace`, `book-kn-consumer-acceptance`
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
