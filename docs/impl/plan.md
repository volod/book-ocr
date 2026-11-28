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

Stage 1 qualifies the standalone command and Python library and pins the accepted release.
Stage 2 verifies loc-lm-bench against that release after its owner updates the consumer checkout.

## Agent Implementation Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

Establish which local PDF lanes are worth scoring, combine native and OCR readings in the vault,
and give release review its own command. The [human-assisted release gates](#human-assisted-tasks)
select the profile and pin the verified artifacts.

#### book-local-pdf-recognition-evaluation

The standalone pipeline needs comparable evidence on whether an explicit Docling RapidOCR
configuration or an Unstructured layout lane can improve scan recovery. MarkItDown's PDF
extra provides a text-layer control.

- Serves: `scanned-book-recovery` -- [Local PDF recognition evaluation](../design/spec.md#local-pdf-recognition-evaluation)
- Agent status: RUN NEEDED
- Research: yes
- Dependencies: The local handbook scan under `$DATA_DIR/books/` must match the checksum in
  `samples/aerospace-engineering/pilot_pages.json`. Use pinned local engine environments,
  including Poppler and Tesseract with English language data for Unstructured.
- User-visible outcome: a reproducible shortlist of local configurations with evidence of what
  each recovers, where it fails, and which outputs can enter the pilot comparison.
- Scope boundary: compare `docling[rapidocr]>=2.0` with explicit RapidOCR and Tesseract,
  `unstructured[pdf]>=0.18` with `hi_res` and `ocr_only`, and `markitdown[pdf]>=0.1` on paired
  synthetic PDF controls. Probe PDF-aware region OCR if the resolved Docling version offers it.
  Keep PDF processing local. Profile adoption belongs to the human-verified pilot comparison.
- Data and artifact paths: `src/book_ocr/survey/`, `src/book_ocr/compare/`, synthetic fixtures in
  `src/book_ocr/testing/`, and candidate outputs and environment freezes under `$DATA_DIR`.
- Execution path: check source checksum and pilot page IDs. Exercise native, raster, and mixed
  versions of synthetic pages. Run the eligible OCR lanes on the same frozen pilot
  pages alongside the existing Docling baseline and standalone profile. Reuse the survey and
  comparison runners where possible. Follow the
  [heavy-run evidence guide](../guide/heavy-runs-and-evidence.md).
- Acceptance gates: `make ci` is green. Record the actual backend, strategy, language, versions,
  render settings, wall time, peak memory, and per-page failures and fallbacks. Use synthetic
  ground truth to check recovery, coverage, column order, table structure, and source-region
  mapping before shortlisting. Verify which native and raster regions each converter returns on
  mixed pages, including the MarkItDown control. Preserve each shortlisted lane's output and
  parameters for scoring against the verified reference.
  A lane that cannot recover or ground the required content has a valid negative result when
  the record includes a reproducible failure and a reopening condition.
- Documentation target: [Tool selection](current/book-recovery/tool-selection.md).

#### book-hybrid-pdf-recovery

A single PDF can combine native paragraphs, scanned inserts, and visual assets. A document-wide
OCR switch can lose a scanned region as soon as some native text is present.

- Serves: `scanned-book-recovery` -- [Mixed PDF recovery and visual assets](../design/spec.md#mixed-pdf-recovery-and-visual-assets)
- Agent status: CLEAR
- Requires: `book-local-pdf-recognition-evaluation`
- Dependencies: Synthetic native, raster, and mixed fixtures, and local candidate readings from
  the recognition evaluation. Use the existing ledger, coordinate transforms, and vault asset
  paths as the integration points.
- User-visible outcome: the same standalone command and API recover mixed PDFs into ordered,
  reviewable text and visible illustrations with links to their source pages.
- Scope boundary: route native text and OCR by page and region, reconcile duplicate and disputed
  readings, and keep the original raster-only workflow covered. Publish native images and
  source-region crops for scanned, vector, and composited visuals with captions and provenance.
- Data and artifact paths: `src/book_ocr/inventory.py`, `src/book_ocr/stages/`,
  `src/book_ocr/ledger/`, `src/book_ocr/render/`, and synthetic fixtures under `tests/recovery/`.
- Execution path: run mixed pages through the normal API and CLI, interrupt and resume recovery,
  publish the vault and corpus, and check the source links and coordinates.
- Acceptance gates: `make ci` is green. Fixture text and order match ground truth, overlapping
  native and OCR text appears once, hidden corrupt text cannot displace the visible reading,
  and every page and unresolved region is accounted for. Captions and visual placements match
  ground truth, including scanned, raster, vector, and rotated cases. Links, embeds, and
  projection offsets validate, and publication after resume reproduces the clean outputs
  under the same inputs.
- Documentation target: [Pipeline and resume](current/book-recovery/pipeline-and-resume.md)
  and [Structure and rendering](current/book-recovery/structure-and-rendering.md).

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
- Requires: `book-ocr-first-release`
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

### Stage 1 PDF source ontology -- `pdf-source-ontology`

#### book-source-ontology

A vault reader can navigate the document hierarchy and printed references. Browsing by concept
requires a source-backed view of the terms and relationships in the recovered PDF.

- Serves: `pdf-source-ontology` -- [Source-grounded ontology](../design/spec.md#source-grounded-ontology)
- Agent status: CLEAR
- Requires: `book-hybrid-pdf-recovery`
- Dependencies: Resolved ledger text, printed references and vault anchors, plus a synthetic
  glossary and passages that plant terms, aliases, ambiguous uses, and explicit relationships.
- User-visible outcome: the standalone CLI and Python API publish a machine-readable ontology
  and an Obsidian view with links from each concept or relationship to its source evidence.
- Scope boundary: recover terms, definitions, aliases, and explicit source relationships locally.
  Preserve ambiguity and route uncertain proposals to review. Treat unresolved OCR as
  insufficient evidence and preserve the source text.
- Data and artifact paths: the recovery and vault output under `$DATA_DIR`, a registered
  ontology record contract, regenerated schemas, and synthetic fixtures in `tests/recovery/`.
- Execution path: publish the ontology from resolved recovery output, follow evidence anchors
  from the Obsidian view, and compare repeat publication and the public machine-readable form.
- Acceptance gates: `make ci` is green. Match planted concepts, definitions, aliases, and
  relationships. Keep unsupported or ambiguous assertions out of accepted output and verify
  every accepted source span and link. Check byte stability after resume, and verify that
  evidence touched by corrections is rechecked before publication.
- Documentation target: [Book recovery](current/book-recovery.md).

### Stage 2 loc-lm-bench integration -- `loc-lm-bench-integration`

#### book-contract-namespace

Verify the namespace adoption and mounted workflow against the Stage 1 release once loc-lm-bench
has the newer consumer checkout. [Namespace record](records/0032-scanned-book-recovery-book-contract-namespace.md)

- Serves: `loc-lm-bench-integration` -- [Stage 2 loc-lm-bench integration](../design/spec.md#stage-2-loc-lm-bench-integration)
- Agent status: CLEAR
- Requires: `book-ocr-first-release`
- Dependencies: The loc-lm-bench owner supplies a revision with a dependency pin to the standalone
  release, a `book_app` mount, updated export readers, and parity and contract fixtures.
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

## Human-Assisted Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

Verify the pilot to select the release profile, then exercise the review queue on the release
candidate. The Obsidian gate uses the resulting pinned vault, and the release tag identifies the
standalone build those gates accept.

#### book-pilot-reference-transcription

The release pipeline comparison needs an independent human reference. Every block on every pilot
page -- text, formula, table, figure box, caption, reading order, printed page number -- has to be
checked against the scan by a person, because a reference drafted by the candidates and accepted
unread would hand the pilot to whichever candidate drafted it.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-local-pdf-recognition-evaluation`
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
  the digest with the score command, score the frozen candidates including any shortlisted local
  PDF lanes, and stage the release corpus and vault through the library commands.
- Human step: correct and accept every pilot page; a page left unaccepted keeps the comparison from
  starting.
- Acceptance gates: `make ci` green; every pilot page carries an acceptance bound to the source and
  reference bytes; the scorer verifies the recorded digest. Report per-class margins and intervals
  against the baseline PDF lane, dangerous substitutions, and agreement with the unedited draft.
  Name candidates that win no class and keep the current profile where the comparison supplies
  no evidence of a safe improvement. Check specialist formula fidelity and table similarity
  against the selected pipeline, and report figure overlap and caption association. Count fixed
  errors and formerly correct tokens made wrong separately. Enable correction only if overall
  error falls and dangerous substitutions do not rise. Record negative decisions with reopening
  conditions in [future research](future-research.md). Before downstream review, pin the release
  vault, corpus and report with full page coverage, source provenance, and evidence of
  reproducible publication after resume for the selected profile.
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
  profile. Pin the resulting artifacts for the Obsidian acceptance and standalone release.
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
- Requires: `book-review-queue-resolution`, `book-source-ontology`
- Dependencies: Agent support: An agent publishes the vault, prepares a mixed-PDF sample with
  synthetic or operator-supplied source material, and draws the sample checklist. A person
  must open the vaults in the recorded Obsidian version and judge them. The operator works a
  sampled checklist in that version covering
  PDF page links and their fallback, embeds, display and inline math, Markdown and HTML tables,
  previous/next and contents navigation, resolved cross-references, uncertainty markers -- plus a
  sampled audit of passages, formulas, tables, and figures against their source pages.
  Review a mixed-PDF sample with native and scanned regions, visual assets, and ontology anchors.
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
  continuity, table captions and cell values, formulas and figures against the source. On the
  mixed-PDF sample, check OCR and native text continuity, visual placement, and ontology
  assertions against their source spans. Route failures to fixes and rerun affected checks.
- Documentation target: `docs/impl/current/book-recovery/full-run-evidence.md` and the usage guide
  `docs/guide/usage.md`.

#### book-ocr-first-release

The release tag identifies the standalone command and library that passed qualification. Operators
can install that build and reproduce the accepted workflow.

- Serves: `scanned-book-recovery` -- [Reusable library and release gates](../design/spec.md#reusable-library-and-release-gates)
- Agent status: HUMAN-GATED
- Requires: `book-vault-obsidian-acceptance`
- Dependencies: Agent support: An agent prepares the changelog, the version bump, and the release
  checklist; the owner decides to release and pushes the tag. Human step that gates completion: the
  owner reviews the checklist -- every release gate accepted on the same library build, the schemas
  and export contracts frozen, the clean-venv wheel run green -- and tags the release on `main`.
- User-visible outcome: a tagged standalone version with its wheel, export contracts, and the
  artifact digests its acceptances bind to.
- Scope boundary: the version in `pyproject.toml`, release notes, tag, and standalone installation
  instructions in the library interface. Stage 2 owns consumer qualification.
- Data and artifact paths: `pyproject.toml`, the release notes, and the git tag.
- Execution path: `make quality` and the clean-venv wheel run through the CLI and public Python API
  on the release commit, then the owner's tag.
- Human step: approve and push the release tag.
- Acceptance gates: `make quality` passes on the tagged commit. The wheel built from it passes
  independent API and CLI recovery, resume, vault validation, projection, and ontology publication
  on native, scanned, and mixed fixtures. Its schemas and public export readers agree. Every
  release acceptance names the same build, and the library interface documents how to install it.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.
