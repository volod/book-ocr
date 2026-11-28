# book-ocr Specification

## Purpose

An operator often holds the reference literature a workload depends on -- an engineering handbook,
a design textbook -- only as a poor scan: a PDF of page photographs with no text layer, no outline,
and no page labels. book-ocr recovers such a book into something a person can read and audit and a
retrieval project can ingest with page-level provenance. It is a Python library and a standalone
command, `book-ocr`. A consuming project installs it, mounts its
commands, and ingests its exported corpus through published contracts.

The specification is living. A product need discovered during implementation expands this document
through [Extending This Specification](#extending-this-specification). It is not a fixed scope
fence, but behavior that has no specification, boundary, or evaluation is outside the product until
those are declared.

## Design principles

The trust chain is:

```text
domain problem -> bounded capability -> evaluation -> forward task
               -> code and tests -> current-state documentation
```

The product specification answers what and why. The plan answers what remains. Current-state pages
answer what exists. CI checks the joins so completion is a state transition, not a status note.

Recovery adds one principle of its own: the page-and-block ledger is the source of truth, and every
output is a rendering of it. A field any consumer needs is added to the ledger and rendered, never
patched into one output.

## Scope

The repository provides:

- the `book_ocr` package: a resumable per-page, per-stage recovery run, its record contracts, the
  reading-vault and corpus renderings, validation, the review queue, pilot selection and review,
  quality scoring, the pilot comparison, and the recovery-tool survey;
- the `book-ocr` command over all of it, and Make targets for the operator workflows;
- the export contracts and JSON Schemas a consumer reads, and synthetic fixtures with known ground
  truth (`book_ocr.testing`) a consumer can test its ingestion against;
- locked `uv` dependency management, deterministic tests, and the governance checks below.

It does not choose a consumer's retrieval stack, gold-set process, or egress policy; those are the
consuming project's. It ships no OCR model and installs none.

## Architecture

```text
Make and GitHub Actions
        |
        +-> src/book_ocr/cli/          the `book-ocr` Typer app (mountable by a consumer)
        +-> src/book_ocr/runner.py     run, resume, batches, the stage cache
        |     stages/ preprocess/ engines/ ledger/ resolve/ correct/ review/
        |     structure/ render/ validate/ project/ metrics/ compare/ survey/ pilot_review/
        +-> src/book_ocr/contracts/    record families, export contracts, schema catalog
        +-> src/book_ocr/support/      paths, files, PDF diagnostics, host probes
        +-> src/book_ocr/testing/      synthetic scans and runs for tests and consumers
        +-> src/book_ocr/quality/      documentation and plan checks
        `-> schemas/                   committed JSON Schemas of every record family
```

Production behavior belongs below `src/book_ocr/`. CLI parsing stays at the boundary and domain
logic lives in focused modules. Runtime artifacts resolve from caller paths or `DATA_DIR` and never
enter source packages.

## Reproducible environment

The environment is created from `pyproject.toml` and committed `uv.lock`. Local development and
GitHub Actions both call Make targets and use the same locked development extra. Tool caches follow
`DATA_DIR`; the shared environment helper chooses `UV_LINK_MODE=copy` only when uv's cache and the
checkout live on different filesystems.

Boundary: the skeleton controls Python dependencies and checks. It does not install system packages,
provision external services, or guarantee reproducibility for undeclared tools. Recognition engines
are installed into isolated environments by the survey, never into `.venv`.

Evaluation: a fresh copy reaches `make bootstrap` and `make ci` without manual repair. A negative
result names the missing command, stale lock, unsupported interpreter, or failing gate rather than
silently changing the environment contract.

## Project identity

The package exposes typed distribution, import-package, and version metadata (`book_ocr.project_info`),
and `book-ocr info` reports the same identity from the installed command.

Boundary: the identity command reports identity only. It does not report run health or engine
availability; `book-ocr engines` and the dry run do.

Evaluation: package import and CLI tests verify the same identity, while the build target produces
both source and wheel distributions.

## Scanned Book Recovery

The first target is a 1,067-page English technical handbook whose every page is a greyscale JPEG at
roughly 150 dpi, with lines curving toward the gutter, uneven grey backgrounds, shadowed and blurred
regions, landscape pages, the neighbouring page bleeding into the margin, two-column layout, dense
formulas with indices and Greek symbols, ruled tables, labelled graphs, and cross-references by
printed page, figure, table, section, and equation number. Its printed page numbers are offset from
its PDF page numbers, and nothing in the file records the offset.

A born-digital PDF lane answers a different question. It turns a PDF into ONE flat document with
page-level citation spans, which is enough to chunk and retrieve, but a person can neither read nor
audit it: formulas come out as character soup, figures are dropped, tables lose their structure, a
misread digit is indistinguishable from a correct one, and nothing separates an unreadable passage
from an absent one. A retrieval hit grounded in such text cannot be checked against the scan, and a
gold item drawn from it can carry an OCR error as its reference answer. That lane -- Docling over
the same PDF, the **baseline PDF lane** -- is still the comparison every recovery pipeline must beat.

This capability recovers such a book into two renderings of ONE page-and-block ledger:

- a **reading vault**: a self-contained, Obsidian-compatible Markdown book directory split by
  chapter and section, with navigation at both ends of every file, a reconstructed table of
  contents, figure and formula assets in reading order, the book's own cross-references resolved to
  links, and every passage one click from the scanned page it came from;
- a **corpus projection**: the same content rendered into the shape a retrieval project already
  ingests from a PDF text lane -- content-only Markdown with a page-citation sidecar -- so the book
  enters a consumer's retrieval, drafting, and gold verification like any other document, and a
  chunk resolves back to its PDF page, its block, and its place in the vault.

The corpus projection also carries the book's printed REFERENCES as data. A technical book is a
graph its author already drew. A sentence cites a table, an equation, a figure, a section, or a
page by number, and the index maps the book's own terms to the pages that treat them. The vault
turns those references into links for a reader. The projection records each one for a retrieval
lane: the citation's span in its document and the span of the block it names in that block's
document, an index line's term and the PDF pages its printed pages map to, and each document's
place in the hierarchy. The projection records only a reference that resolved to one target. An
ambiguous number or a mapping gap stays the words the page printed and is recorded as unresolved,
never settled by proximity. Whether following them retrieves evidence a vector lane misses is a
consumer's reading, on its own verified items.

The load-bearing properties:

- **Every block traces to its page.** The unit of recovery is a block: a page region with a kind
  (body text, heading, formula, table, figure, caption, footnote, running header, page number,
  ornament, neighbour-page bleed), a position in reading order, and the PDF page and region it came
  from. No text reaches either rendering without one. Furniture, ornaments, and bleed are classified
  and kept in the ledger rather than silently dropped, so what was excluded stays auditable.
- **Raw recognition is immutable; correction is an overlay.** Each block retains the raw output of
  every engine and image variant that read it, with engine, model, and parameter identity. A
  correction -- by agreement across variants, by a model, or by a reviewer -- is a recorded edit over
  that raw text together with its evidence. Both renderings show the corrected text; the ledger
  keeps the diff.
- **Model-assisted correction is evidence-constrained.** A language or vision model may propose
  replacing a probable misreading where the scan and the surrounding text support it. It may not
  rewrite, summarise, modernise, reorder, complete, or translate, and it may not supply a value,
  symbol, caption, reference, or table cell the scan does not show. An edit that changes a digit, a
  sign, a decimal point, a unit, an index, or a Latin/Greek letter is admitted only on visual
  evidence from the page region, never on linguistic plausibility alone. A rewrite is detected
  mechanically -- an edit outside the admitted substitution classes, or past a per-block edit budget
  -- and refused, not reviewed after the fact.
- **Uncertainty is shown, never concealed.** A passage the pipeline cannot read reliably is rendered
  as an explicit uncertainty marker with a link to its PDF page and, where useful, a crop of the
  region; it enters a page-level quality manifest and a review queue. A recognition confidence is
  diagnostic evidence for routing to review, never reported as a probability of correctness.
- **Hierarchy only where evidence holds.** Parts, chapters, sections, and subsections are inferred
  globally after page-level recovery, from the printed table of contents, heading typography,
  section numbering, running headers, and page sequence. Where the evidence does not support a
  hierarchy, the vault falls back to clearly labelled page-range files rather than inventing one.
  Printed page numbers are reconstructed as a monotone mapping from PDF pages, with gaps and
  unnumbered pages recorded rather than interpolated silently, because the book's own
  cross-references and index cite printed pages.
- **Stable identity and resumability.** File names, asset names (PDF page, in-page ordinal in
  reading order, and a slug only when one derives reliably), block ids, and link anchors are
  functions of the ledger, so a rerun with the same inputs and parameters reproduces the book
  directory byte for byte, and a parameter change re-renders only what it touches. Expensive stages
  are cached per page under a key of the page-image digest, the stage parameters, and the tool and
  model identity; an interrupted job resumes without repeating a completed stage, and one failed
  page fails its own status rather than the job.
- **The source is never modified.** The PDF is identified by its checksum and copied, linked, or
  referenced into the book directory by configuration, and under whichever deployment is chosen
  every page link in the vault resolves. The page-link form is the one the recorded target Obsidian
  version actually honours, verified rather than assumed, with a rendered-page fallback.

Tool selection is a MEASURED decision, not a property of this specification. Dewarping,
illumination correction, layout and reading-order analysis, OCR, formula recognition, table
reconstruction, and model-assisted correction are each served by several maintained local
candidates whose relative quality on a given scan is not knowable from their documentation. A pilot
set of 20-30 difficult pages -- chosen from measured page signals to cover curvature, gutter and
corner text, shadowed backgrounds, dense formulas, irregular tables, multi-column layout, labelled
diagrams, footnotes, and ordinary pages as a control -- carries a human-verified reference
transcription. Candidate pipelines, including different pipelines per page class, are compared on
it against the baseline PDF lane, and the selection plus its rationale are recorded in the
configuration every run echoes. Pilot numbers are selection-set numbers and are labelled as such;
the review-queue rate of a full run is the out-of-sample reading. Preprocessing is adaptive per page
and conservative: the original rendering is always retained, and no variant may erase the thin
strokes that carry a minus sign, a decimal point, an index, or a drawing line.

Recovery feeds a consumer's trust chain at its first link and bypasses none of the later ones. A
gold item drafted over a recovered book is a draft like any other; the projection makes the
refusal possible by writing every unresolved span as a machine marker a consumer can match, and a
consumer refuses a source span that overlaps one. The book's language is a recorded parameter of
the run and of every projected document.

### Library interface and export contracts

A RAG project needs to recover its own scans without taking a dependency on any one consumer, its
model roster, or its stores. The package owns page recovery, the stage and evidence contracts,
vault and corpus export, and the recovery commands, and it exposes them three ways:

- a Python API: `runner.start_run` and `resume_run`, `review.build.build_review_queue`,
  `review.io.queue_path` and `read_queue`, `review.decide.apply_review_decision`,
  `structure.build.build_structure`,
  `render.build.build_vault`, `validate.check.validate_book`, and `project.build.project_corpus`;
- the standalone `book-ocr` command, whose Typer app `book_ocr.cli.book_app` a consumer mounts
  under its own CLI; the mount may set the data root and must add nothing else;
- the export contracts a consumer reads: `contracts.projection` (sidecar names, the page-citation
  record, the parser identifier, and redistribution classes), `contracts.references`,
  `contracts.structure.ITEM_KINDS`, `contracts.markers`, and the JSON Schemas
  `contracts.catalog` exports for every record family.

A consumer may also call the API unattended, as the OCR fallback of its own PDF ingestion lane
for scanned books. The caller names the run directory, the profile,
and the declared redistribution class, and reuses or resumes the run on a later ingest. That use
uses the API above. Mounted CLI tests inject a stage registry for the invocation through
`cli.context.set_stage_registry`.

OCR backends remain selectable: each engine runs from an isolated environment or an optional
extra, and installing the library fetches no model weights. The library accepts caller-owned
source and output paths; a default falls back to `DATA_DIR`, resolved against the working
directory. It preserves the scan provenance, licence, and uncertainty records at the exported
artifact boundary. Record and token identifiers keep the `llb.` namespace the first consumer
registered them under until a coordinated rename lands.

Evaluation: the wheel installs into a clean environment with no consumer present and runs the API
and the CLI on a synthetic scan; `book_ocr.testing` and the export contracts are enough for an
independent consumer to recover, resume, validate, and ingest a projected book; the mounted
command and the standalone command produce byte-identical runs, vaults, and corpora from the same
inputs except for run identity and wall-clock fields; and the committed schemas match the models
byte for byte. A wheel that needs a consumer checkout, or an output change without a contract
decision, fails.

### Reusable library and release gates

Implementation and agent-run qualification precede release. Agents exercise the whole pipeline on
planted fixtures, retain candidate ledgers on the frozen pilot, and qualify a provisional full-book
run for coverage, publication, and resume. During qualification, layout geometry and reading order
are checked separately from transcription. Recognition must keep paragraphs and their continuations
in source order across columns, distinguish captions and tables from body text, and retain unread
or disputed regions for review. An omitted column, an ungrounded join, and an altered table value
are separate failures.

Human sign-off binds to the library build, source checksum, pilot selection, and release
artifacts. The reviewer validates the frozen reference, exercises a sampled review queue, and
audits the release vault in Obsidian. The library uses the accepted reference for tool selection
and correction adoption. If selection changes the provisional profile, produce the release vault
and corpus with the selected profile before reviewing them. A change to an artifact invalidates
any acceptance that covers the changed content. Candidate outputs and synthetic gold exercise the
tools. Release claims require the human verification they depend on. Unresolved spans outside the
queue sample remain visible. A consumer's gold verification over the release corpus is the
consumer's gate, and it reads the release artifacts these gates pin.

### Boundary

This capability does not acquire, purchase, or redistribute books, and it makes no licence
determination: the operator DECLARES the redistribution class when projecting a book, and the class
is recorded on every projected document for a consumer's egress gate to enforce. Recovery is local:
no stage sends a page image or recovered text to an external service. It produces no searchable
PDF, re-typeset edition, or visual imitation of the scan. It writes no description, interpretation,
or invented caption for an illustration -- a figure is the image region the scan shows, with the
caption the page prints. It does not translate, summarise, or annotate the book's content, and it
adds no semantic or concept links beyond the references the book itself prints. It does not
replace a PDF text lane for born-digital PDFs, and it does not read handwriting. It never commits a
page image or recovered text of a copyrighted book to this repository: CI exercises the pipeline on
synthetic pages with known ground truth. Ingestion, chunking, indexing, retrieval and graph
evaluation, and gold sets belong to the consuming project.

## Documentation and planning integrity

`AGENTS.md` defines contributor policy. The specification owns product promises, the plan owns
remaining work, and current pages describe available behavior. Task records preserve the work
contract and acceptance evidence after a task leaves the plan.

The closed-research register, `docs/impl/future-research.md`, owns research questions that were
investigated to a decision and then stopped. Each section is headed by the task id the question
carried in the plan and gives the question, the answer with links to its evidence, a reopening
condition, and the directions not to re-run. A reopening condition states what must become true,
such as a measured threshold or a change in available inputs, rather than further effort. When
reopening waits on an authorization or input, an open plan task can own that path and the section
names it. The register is not a backlog, a changelog, or a second copy of the evidence: open work
stays in the plan, available behavior in current pages, and measurements in task records.

An optional `Requires` field declares open task prerequisites across either lane. Plan summaries
skip tasks waiting on these prerequisites and rank the remaining tasks by required status, then
registry and document order. Contributors verify external or manual prerequisites from the task.

Boundary. The checks establish structural agreement. Product value, the strength of acceptance
criteria, completion evidence, and external prerequisites require contributor judgment. The
register check sees section headings, parts, and task references. Whether a reopening condition is
a number or a change in the world, and whether a direction is closed by measurement rather than by
budget, stay reviewer judgment. The register is history by design, so the plan's forward-language
check does not apply to it.

Evaluation. Fixtures exercise broken links, unknown capabilities, missing fields, wrong lanes,
invalid order, unknown and cyclic prerequisites, and scheduling across lanes. A malformed plan
fails with actionable diagnostics and the summary withholds scheduling suggestions. A valid plan
can report that every task in a lane is waiting. Register fixtures reject malformed headings,
closed questions that are still open tasks, missing or empty parts, and reopening tasks that are
not open. An empty register and a complete register pass. A research task that closes negative
meets its gate when its record holds the evidence and its register section states what would
reopen the question.

## Capability Registry

Every product capability appears here exactly once. Status is `planned` when the capability is
specified and has open plan work, or `shipped` when current-state documentation describes its
available implementation. Capabilities that the template provides are described in the
[contributor guide](../guide/README.md). A shipped capability may still have optional extension
work.

Row order is the implementation line. Hard dependencies come first, then work that changes another
capability's evaluation inputs, then required work before capabilities with only optional work, then
upstream before downstream.

| # | Capability | Status | How it is evaluated | Implementation |
| --- | --- | --- | --- | --- |
| 1 | `reproducible-environment` | shipped | A fresh locked environment reaches the complete CI gate without manual repair | [Development guide](../guide/development.md) |
| 2 | `project-identity` | shipped | Import, CLI, and distribution-build tests agree on the book-ocr identity | [Product core](../impl/current/product-core.md) |
| 3 | `scanned-book-recovery` | planned | On a frozen pilot set of 20-30 difficult pages with a human-verified reference transcription: character and word error, missing and duplicated text, reading-order agreement, formula fidelity after LaTeX normalization with every rendered formula parsing, table-structure similarity, figure-boundary overlap and caption association, and printed-page mapping accuracy, each reported per page class beside the baseline PDF lane on the same pages, with the dangerous-substitution rate (digit/letter, minus/dash, decimal point, Latin/Greek, index, unit, bracket, equation number) reported separately and never folded into an average; model-assisted correction adopted only when it lowers error on the pilot without raising the dangerous-substitution rate, with the correct raw tokens it made wrong counted apart from the errors it fixed; a full run accounts for every input page, reaches every content file from the table of contents, keeps every previous/next link reciprocal, resolves every link, anchor, and embed, renders no uncertain span without its marker and review-queue entry, and re-renders byte-identically after resuming from an interruption; the corpus projection cites a PDF page for every character, writes every unresolved span as a marker token, and carries exactly the printed references the vault links with every ambiguous or unresolved citation recorded as such and no reference the book does not print; a pipeline that beats the baseline PDF lane on no page class is recorded as buying nothing there, and that lane stays the recovery engine; the independently installed wheel passes the public API, CLI, and consumer-mount parity fixture with committed schemas matching the models, and the required reviewer verdicts bind to the same release artifacts | [Scanned book recovery](../impl/current/book-recovery.md) |
| 4 | `documentation-integrity` | shipped | Link, registry-plan, task-lane, metadata, ordering, prerequisites, forward-language, and closed-research register checks pass over fixtures and the repository tree | [Documentation checks](../guide/development.md#documentation-checks) |

## Extending This Specification

A capability gap is a product discovery, not an automatic refusal and not permission for silent
scope growth. Use this lifecycle in order:

1. State the problem in operator or domain terms.
2. Amend the owning section of this specification, including what the capability does not do.
3. Declare the measurement, acceptance signal, and valid negative result before implementation.
4. Add a `planned` registry row with that evaluation.
5. Put tasks under the capability in the implementation line; every task declares `Serves`.
6. Build and evaluate, document available behavior under current state, remove finished plan scope,
   and change the registry row to `shipped` with its implementation link. Follow the
   [completion workflow](../guide/planning-workflow.md#completion-transition) for the evidence and
   dependency handoff.

When implementation reveals that an existing capability has the wrong boundary, update its section
instead of creating an implementation workaround that the specification cannot explain.

## Specification and plan integrity

The registry and [implementation plan](../impl/plan.md) are two views of one product. The executable
contract requires:

- every task serves a registered capability and sits in its capability group;
- every capability declares an evaluation;
- every planned capability has at least one open task;
- every shipped capability links to its current-state documentation, or to the contributor guide
  when the template provides it;
- groups follow registry order in each task lane;
- every task declares the required outcome, boundary, execution, and acceptance fields;
- lane statuses match whether an agent can finish independently or a human action gates acceptance;
- required tasks precede optional refinements within a capability;
- explicit task prerequisites identify open tasks, form no cycles, and keep required work
  independent of optional refinements;
- every closed-research section names a task that is no longer open, carries its four parts in
  order, and names only open tasks as reopening paths.

The check is structural by design. Product priority changes are made by editing the registry order,
not by adding heuristics to the checker.

## Success criteria

The product succeeds when an operator can turn a scanned technical book into a vault they can read
and audit against the scan, and a consuming project can ingest the same book with page provenance
and visible uncertainty, both from an installed wheel with no other checkout present. A maintainer
can determine what the product promises, what work remains, which research questions were closed
and what would reopen them, which task is next in each lane, what behavior exists, and how every
capability is evaluated from repository files alone.
