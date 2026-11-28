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

### Scanned book recovery -- `scanned-book-recovery`

The library is extracted and provisional. Settle what the move left behind, fix the identifiers a
release will freeze, and give release review its own command before the
[human release gates](#human-assisted-tasks) build pinned artifacts. The optional closing audit
follows the required gates.

#### book-ocr-library-extraction-audit

The library arrived from its first consumer in one move. What a move leaves behind -- prose and
messages that name the old repository, fixtures reached through private names, a deprecated
import path, an unmeasured coverage floor -- is invisible to the tests that moved with it.

- Serves: `scanned-book-recovery` -- [Library interface and export contracts](../design/spec.md#library-interface-and-export-contracts)
- Agent status: CLEAR
- Dependencies: Agent support: Static review, the full suite, `make quality`, and a clean-venv wheel
  run. The extracted tree on `main` after the owner's review; the [extraction
  evidence](current/book-recovery/library-interface.md#extraction-evidence) is the baseline a
  finding is measured against.
- User-visible outcome: a library whose code, messages, and current docs describe only itself and
  its declared consumer seam, whose public fixtures are reachable without private names, and whose
  coverage, wheel contents, and extras are measured rather than assumed.
- Scope boundary: in scope -- every reference to the old repository in code, CLI messages, and
  current docs (an operator-facing hint such as `make book-survey-install` is right in a checkout
  and wrong for an installed wheel); names imported across `book_ocr.testing` modules with a
  leading underscore, and re-exports that exist only to serve tests; the `fitz` import path that
  PyMuPDF 1.28 already warns about, migrated to `pymupdf` with the render-stage cache-key
  consequence stated; `make quality` coverage, with any engine runner that only executes inside an
  isolated environment excluded by name and reason; the sdist and wheel contents; files over the
  soft size limit; and what the first consumer still reaches past the interface for, each either
  exported and listed on the interface page or replaced -- the projection's citation `parser` id
  (`project.constants.PARSER`), the technical reference kinds (`contracts.structure.ITEM_KINDS`),
  the queue path, reader, and decision verbs a review UI needs (`review.io`, `review.constants`), a
  supported way to inject a stage registry under the CLI (consumers monkeypatch
  `runner.default_registry`), and `book_ocr.testing` helpers that plant a projected document from
  page fragments and produce an orphaned reviewer decision (consumers call `project.spans`,
  `project.write`, and `resolve.*`). Out of scope -- renaming record identifiers
  (`book-contract-namespace`) and new recovery behavior.
- Data and artifact paths: `src/book_ocr/`, `tests/`, `pyproject.toml`, `docs/impl/current/`, and
  the audit's task record.
- Execution path: CPU-only; `make ci`, `make quality`, and the clean-venv consumer run that the
  extraction evidence describes, repeated on the audited tree.
- Acceptance gates: `make ci` and `make quality` green; the clean-venv wheel run passes; every
  finding is fixed, routed to a task in this group, or recorded as a stated non-goal in the record.
  A cache-key change is reported, never silent.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.

#### book-contract-namespace

Record ids, the marker token, the schema URN, and the stage tool identities still carry the `llb.`
namespace of the first consumer. A release freezes them: once release artifacts are pinned, a
rename invalidates every cache key and every acceptance bound to those bytes.

- Serves: `scanned-book-recovery` -- [Library interface and export contracts](../design/spec.md#library-interface-and-export-contracts)
- Agent status: CLEAR
- Requires: `book-ocr-library-extraction-audit`
- Dependencies: Agent support: Fixtures, the schema drift check, and the consumer parity fixture.
  The consuming project updates its reads in the same window, because neither side keeps a
  compatibility alias before release; loc-lm-bench owns its side in its own plan.
- User-visible outcome: identifiers that name this library, and one recorded decision per
  identifier that stays a consumer's -- the page-citation sidecar written in a PDF text lane's
  record shape is the expected one.
- Scope boundary: in scope -- the record-family ids and their `schemas/` paths, the schema URN, the
  marker token and its regex, the stage tool identities that enter cache keys, the survey freeze
  file and container prefix, and every current doc that names them. Out of scope -- a compatibility
  reader for the old ids (no release has shipped them), and the consumer's code.
- Data and artifact paths: `src/book_ocr/contracts/`, `schemas/`, `src/book_ocr/stages/`,
  `src/book_ocr/survey/`, and the current docs.
- Execution path: change in place, `make generate-contracts`, `make ci`, then the consumer's parity
  and contract tests against this branch before either side merges.
- Acceptance gates: `make ci` green with regenerated schemas; no `llb` identifier left outside the
  decisions the record lists; the consumer's parity and contract tests pass against the renamed
  library; the record states that every earlier run's cache keys are invalidated.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.

#### book-review-queue-worksheet

A release reviewer decides queue entries -- accept the raw reading, accept the candidate, enter the
text, or mark it illegible -- against the crop and the scanned page. The library writes those
decisions (`apply_review_decision`) but ships no screen to make them on, so standalone release
review depends on a consumer's workbench.

- Serves: `scanned-book-recovery` -- [Reusable library and release gates](../design/spec.md#reusable-library-and-release-gates)
- Agent status: CLEAR
- Dependencies: Agent support: A local worksheet driven from tests through its HTTP endpoints. The
  queue and decision contracts in [uncertainty and
  review](current/book-recovery/uncertainty-and-review.md); the pilot worksheet in
  `src/book_ocr/pilot_review/` is the pattern to reuse.
- User-visible outcome: `book-ocr review-queue open <run-dir>` serves a local worksheet that shows
  each pending entry with its crop, its raw and candidate readings, and a link to its scanned page,
  writes each decision through `apply_review_decision`, and reopens at the first pending entry.
- Scope boundary: in scope -- the worksheet, its command and Make target, resuming at the first
  pending entry, a sampled-subset mode for the release sample, and byte-for-byte agreement with
  the decision writer. Out of scope -- editing the ledger, bulk acceptance, and any network
  exposure beyond localhost.
- Data and artifact paths: `src/book_ocr/review/`, `src/book_ocr/cli/review_queue.py`,
  `make/recovery.mk`, and `review/decisions.json` inside a run.
- Execution path: a planted run's queue driven through the worksheet endpoints in tests.
- Acceptance gates: `make ci` green; a decision made in the worksheet writes the same queue and
  decision bytes as `apply_review_decision`; reopening lands on the first pending entry; a stale
  queue is refused.
- Documentation target: `docs/impl/current/book-recovery/uncertainty-and-review.md` and the usage
  guide `docs/guide/usage.md`.

#### scanned-book-recovery-implementation-audit (optional)

The [closing audit](../guide/planning-workflow.md#closing-implementation-audit) of this
capability. The tasks in both lanes each prove their own stage, and the synthetic book rehearses
the chain once; what none of them can see is the whole against its spec -- a property two tasks
each assumed the other owned, a stage that resolves a value from the page without returning it
from `effective_params`, a seam whose fixture agreed with itself but not with what the full run,
the Obsidian acceptance, and the queue review found.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: CLEAR
- Requires: `book-vault-obsidian-acceptance`
- Dependencies: Agent support: fixtures and injected fakes; a finding that needs a GPU run becomes a
  task in this group. The prerequisite chain reaches every required task of this capability; the
  limitations the full run, the Obsidian checklist, and the queue review recorded are this audit's
  input.
- User-visible outcome: every load-bearing property of the spec section and every clause of the
  registry evaluation names the test that pins it; each limitation the real runs recorded is a
  regression fixture or a stated non-goal; the seams below are integration-tested.
- Scope boundary: in scope -- the property-to-test map; a logic review of the seams: cache-key
  completeness of every stage, the coordinate frame from variant to ledger to crop, overlay
  anchoring across ledger rebuilds, id and anchor stability under a parameter or engine change,
  document revisions across re-projections, the projected reference sidecar against the vault's
  links, the export-contract boundary a consumer reads, page-class routing and the engine lease,
  and the redistribution class on every export path; integration tests for each unpinned seam,
  extending the synthetic book; synthetic regression fixtures for the real-run limitations (never
  page content); shared helpers and module splits inside `src/book_ocr/`. Out of scope --
  re-running the pilot, committing any page image or recovered text, and new recovery capability.
- Data and artifact paths: `src/book_ocr/`, `tests/recovery/`, and the audit's task record.
- Execution path: CPU-only inside `make ci`.
- Acceptance gates: `make ci` green; the map covers every property and evaluation clause; each new
  integration test is shown once in the record to fail with its seam broken on purpose; every
  finding is fixed, routed to a task in this group, or sent through the spec lifecycle, and listed
  in the record.
- Documentation target: the [book recovery](current/book-recovery.md) area page and the topic
  pages whose behavior changed.

## Human-Assisted Tasks

### Scanned book recovery -- `scanned-book-recovery`

These are the release gates. First verify the pilot to select the release profile, then exercise
the review queue on the release candidate. The Obsidian gate uses the resulting pinned vault, and
the first release tag binds the build those gates accepted. A consumer's gold-set verification
reads the same pinned corpus and is that consumer's gate.

#### book-pilot-reference-transcription

The release pipeline comparison needs an independent human reference. Every block on every pilot
page -- text, formula, table, figure box, caption, reading order, printed page number -- has to be
checked against the scan by a person, because a reference drafted by the candidates and accepted
unread would hand the pilot to whichever candidate drafted it.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-contract-namespace`
- Dependencies: Agent support: An agent pre-drafts every pilot page in the reference format as a
  merge of at least two shortlisted engines, with every disagreement flagged and no engine named,
  keeps the unedited pre-draft, and prepares a side-by-side worksheet per page; a person must
  correct and accept each page against the scan. The reference format is [quality
  metrics](current/book-recovery/quality-metrics.md). The pilot list is [page
  classes](current/book-recovery/tool-selection.md#page-classes). Human step that gates completion:
  a reviewer reads every pilot page against its scan and corrects text, LaTeX, table structure,
  figure boxes, caption links, reading order, and the printed page number, then records an accept
  per page.
- User-visible outcome: a verified reference transcription of the frozen pilot, a scored and
  selected release profile, and a mechanically validated vault and corpus from the library using
  that profile.
- Scope boundary: check every block against the source scan. Preserve the blind pre-draft and
  review history. Count an existing page acceptance only if its scan and exact accepted
  transcription still match. Use the verified reference for the frozen comparison and the
  optional-correction decision. Republish if the selected profile differs from the provisional
  one. Keep recovered page content under `DATA_DIR`.
- Data and artifact paths: reference and run artifacts under `$DATA_DIR/book-ocr/`; checksum,
  reviewer record, library build, and selected profile beside
  `samples/<book-slug>/pilot_pages.json`.
- Execution path: review every page in the pilot worksheet (`make book-ocr-pilot-review`), validate
  the digest with the score command, replay frozen candidates, and stage the release corpus and
  vault through the library commands.
- Human step: correct and accept every pilot page; a page left unaccepted keeps the comparison from
  starting.
- Acceptance gates: `make ci` green; every pilot page carries an acceptance bound to the source and
  reference bytes; the scorer verifies the recorded digest. Report per-class margins and intervals
  against the baseline PDF lane, dangerous substitutions, and agreement with the unedited draft.
  Name candidates that win no class and keep the baseline where the interval supplies no evidence
  of improvement. Check specialist formula fidelity and table similarity against the selected
  pipeline, and report figure overlap and caption association. Count fixed errors and formerly
  correct tokens made wrong separately. Enable correction only if overall error falls and
  dangerous substitutions do not rise. Record negative decisions with reopening conditions in
  [future research](future-research.md). Before downstream review, pin the release vault, corpus
  and report with full page coverage, source provenance, and evidence of reproducible publication
  after resume for the selected profile.
- Documentation target: `docs/impl/current/book-recovery/tool-selection.md`.

#### book-review-queue-resolution

Exercise human queue decisions on a seeded sample of the release vault. The review must show
that a correction follows its source region and that remaining uncertainty stays visible.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-pilot-reference-transcription`, `book-review-queue-worksheet`
- Dependencies: Agent support: Every decision is a person reading the scan. Human step that gates
  completion: review the seeded entries in the queue worksheet against their crops and source pages.
  Sample chapter and page classes and include unresolved technical content and missing regions where
  present.
- User-visible outcome: an operator can resume decisions and see the reviewed text and remaining
  markers in the republished vault and corpus.
- Scope boundary: resolve the release sample through the queue worksheet and republish from the
  overlay. Remaining uncertainty stays visible, with chapter-by-chapter cleanup at the operator's
  discretion.
- Data and artifact paths: the overlay and review queue inside the run directory.
- Execution path: use the library's review, render, project, and validate commands on the selected
  profile. Pin the resulting artifacts for the Obsidian acceptance and for consumers.
- Human step: decide each queue entry: accept raw, accept the candidate, enter the text, or mark it
  illegible.
- Acceptance gates: every sampled item carries a human verdict; the refreshed outputs validate,
  preserve provenance, and report queue size before and after. Remaining markers and scan links
  resolve in both exports. Record the new output digests if decisions change them.
- Documentation target: `docs/impl/current/book-recovery/full-run-evidence.md`.

#### book-vault-obsidian-acceptance

The validator proves links resolve on disk; only the Obsidian app shows whether a PDF page link
opens the right page, whether LaTeX and HTML tables render, and whether the book reads naturally.
Those are judgments about the deliverable itself, and they belong to the person who will use it.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-review-queue-resolution`
- Dependencies: Agent support: An agent publishes the vault and draws the sample checklist; a person
  must open it in the recorded Obsidian version and judge it. Human step that gates completion: the
  operator opens the published vault in Obsidian (version recorded) and works a sampled checklist --
  PDF page links and their fallback, embeds, display and inline math, Markdown and HTML tables,
  previous/next and contents navigation, resolved cross-references, uncertainty markers -- plus a
  sampled audit of passages, formulas, tables, and figures against their scanned pages.
- User-visible outcome: a recorded verdict that the vault works as a reading and auditing tool in
  the operator's Obsidian, with each failed check turned into a fix under its owning task or a new
  task in this group.
- Scope boundary: in scope -- the sampled checklist, the passage audit, and the recorded verdicts.
  Out of scope -- resolving the review queue, and restyling the vault beyond what a failed check
  requires.
- Data and artifact paths: the published vault; the checklist and verdicts committed under
  `samples/<book-slug>/` without page content.
- Execution path: the agent draws a seeded sample across chapters and page classes and writes the
  checklist; the operator works it in Obsidian.
- Human step: work the checklist and the passage audit, and record a verdict per item.
- Acceptance gates: every item carries a verdict bound to the release vault digest; confirm the PDF
  page-link form or its fallback in the recorded Obsidian version; check sampled paragraph
  continuity, table captions and cell values, formulas and figures against the scan; route failures
  to fixes and repeat every check affected by a fix before release.
- Documentation target: `docs/impl/current/book-recovery/full-run-evidence.md` and the usage guide
  `docs/guide/usage.md`.

#### book-ocr-first-release

Consumers track the default branch until a release exists, so every lock refresh can move the
recovery code under them. A tag binds the build the release gates accepted, and lets a consumer
pin it.

- Serves: `scanned-book-recovery` -- [Reusable library and release gates](../design/spec.md#reusable-library-and-release-gates)
- Agent status: HUMAN-GATED
- Requires: `book-vault-obsidian-acceptance`
- Dependencies: Agent support: An agent prepares the changelog, the version bump, and the release
  checklist; the owner decides to release and pushes the tag. Human step that gates completion: the
  owner reviews the checklist -- every release gate accepted on the same library build, the schemas
  and export contracts frozen, the clean-venv wheel run green -- and tags the release on `main`.
- User-visible outcome: a tagged version that a consumer pins in its dependency source, with its
  wheel, its export contracts, and the release artifacts its acceptances bind to.
- Scope boundary: in scope -- the version in `pyproject.toml`, the changelog, the tag, and the
  consumer pin note in the library interface page. Out of scope -- publishing to a package index,
  and changing a consumer's lockfile (each consumer owns its pin).
- Data and artifact paths: `pyproject.toml`, the release notes, and the git tag.
- Execution path: `make quality`, the clean-venv wheel run, and the consumer parity fixture on the
  release commit, then the owner's tag.
- Human step: approve and push the release tag.
- Acceptance gates: the tag names a commit whose `make quality` is green; the wheel built from it
  passes the clean-venv run; every release acceptance names the same build; the library interface
  page names the tag a consumer pins.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.
