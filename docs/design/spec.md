# book-ocr Specification

## Purpose

An operator may hold reference literature as a poor scan, a born-digital PDF, or a file combining
both. A page may contain native text, a scanned table, and a vector diagram together. book-ocr
recovers the text and visuals into an auditable Obsidian vault, with a page-cited corpus and a
source-grounded ontology. Stage 1 qualifies the standalone command, `book-ocr`, and the Python
library, including their published export contracts. Stage 2 qualifies installation, command
mounting, and corpus ingestion in loc-lm-bench using the standalone release. Stage 3 qualifies
the knowledge package that [KN Event Horizon](https://github.com/volod/kn-event-horizon) imports:
the corpus, the book's ontology and knowledge graph, and its proposed mappings to domain
taxonomies, under the operator's declared redistribution class. Stage 4 moves the
source-agnostic ontology and knowledge-graph engine into a separate library,
[kn-ontology](https://github.com/volod/kn-ontology). book-ocr then depends on it, and the
consumers install it through book-ocr.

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
  reading-vault and corpus renderings, a source-grounded ontology with its knowledge graph and
  domain-taxonomy proposals, the knowledge package a consumer imports, validation, the review queue,
  pilot selection and review, quality scoring, the pilot comparison, and the recovery-tool survey;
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
        +-> src/book_ocr/cli/          the `book-ocr` Typer app, commands grouped by domain
        +-> src/book_ocr/recovery/     book recovery
        |     pipeline/ stages/ preprocess/ recognition/ ledger/ correct/ resolve/
        |     document/ (structure, flow, assets)  review/
        |     evaluation/ (metrics, compare, survey, pilot)
        |     publication/ (vault, validate, projection, citations)
        +-> src/book_ocr/knowledge/    ontology and knowledge graphs
        |     ontology/ apparatus/ candidates/ taxonomy/ graph/ recognition/ vault/ corpus/
        +-> src/book_ocr/knowledge_package/  the knowledge package: both domains' outputs, verified
        +-> src/book_ocr/contracts/    record families, export contracts, schema catalog
        +-> src/book_ocr/support/      paths, files, PDF diagnostics, host probes
        +-> src/book_ocr/testing/      synthetic scans and runs for tests and consumers
        +-> src/book_ocr/devtools/     documentation and plan checks
        `-> schemas/                   committed JSON Schemas of every record family
```

Production behavior belongs below `src/book_ocr/`. CLI parsing stays at the boundary and domain
logic lives in focused modules. Recovery publishes the projection and its sidecars through the
export contracts; the knowledge domain reads that projection as its evidence boundary, and its
recognition cross-check returns advisory evidence to recovery review. `contracts` and `support`
import neither domain, and no product module imports `devtools`
(`tests/test_package_layout.py`). Runtime artifacts resolve from caller paths or `DATA_DIR` and never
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

The first scanned target is a 1,067-page English technical handbook whose pages are greyscale JPEGs at
roughly 150 dpi, with lines curving toward the gutter, uneven grey backgrounds, shadowed and blurred
regions, landscape pages, the neighbouring page bleeding into the margin, two-column layout, dense
formulas with indices and Greek symbols, ruled tables, labelled graphs, and cross-references by
printed page, figure, table, section, and equation number. Its printed page numbers are offset from
its PDF page numbers, and nothing in the file records the offset.

The **baseline PDF lane** runs the existing Docling conversion over the same scan and exports
per-page Markdown. It is the comparison every recovery pipeline must beat. The baseline can lose
table structure, misread formula symbols, and omit regions without marking them. The recovery
ledger makes those errors and omissions auditable at the page region.

This capability recovers such a book into two renderings of ONE page-and-block ledger:

- a **reading vault**: a self-contained, Obsidian-compatible Markdown book directory split by
  chapter and section, with navigation at both ends of every file, a reconstructed table of
  contents, figures, tables, and formulas beside the passage that cites them, the book's own
  cross-references resolved to links, and every passage one click from the scanned page it came
  from;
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
place in the hierarchy. The projection records only a reference that resolved to one target. A
printed page resolves when exactly one page of the scan carries it; a folio the structure fitted
between read neighbours rather than read resolves and is marked fitted. An ambiguous number, a
printed page the scan lacks or holds twice, or a mapping gap stays the words the page printed and
is recorded as unresolved, never settled by proximity. Whether following them retrieves evidence
a vector lane misses is a consumer's reading, on its own verified items.

The load-bearing properties:

- **Every block traces to its page.** The unit of recovery is a block: a page region with a kind
  (body text, heading, formula, table, figure, caption, footnote, running header, page number,
  ornament, neighbour-page bleed), a position in reading order, and the PDF page and region it came
  from. No text reaches either rendering without one. Furniture, ornaments, and bleed are classified
  and kept in the ledger rather than silently dropped, so what was excluded stays auditable.
- **Reading order is the book's logical flow.** Both renderings read as continuous text in the
  order the author wrote it, not in page geometry. Line-level blocks, column fragments, and a
  paragraph broken by a column, a page, a figure, or a boxed aside join into one passage, and the
  passage keeps the page and region of every fragment. A table, figure, or formula, with its
  caption, follows the passage that first cites it on its own or a preceding page; an uncited one
  follows the passage it sits beside. Page layout and picture placement are not reproduced: the
  page link and the fragment regions keep them one click away. A join or a placement the evidence
  does not support stays separate and is flagged for review, never guessed.
- **Raw recognition is immutable; correction is an overlay.** Each block retains the raw output of
  every engine and image variant that read it, with engine, model, and parameter identity. A
  correction -- by agreement across variants, by a model, or by a reviewer -- is a recorded edit over
  that raw text together with its evidence. Both renderings show the corrected text; the ledger
  keeps the diff. A typo verified on the page is part of the transcription. A bound errata section
  stays citable on its own page, with links to amended pages when the printed-page
  map settles them.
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

Tool selection is a MEASURED decision, not a property of this specification. Dewarping, illumination
correction, layout and reading-order analysis, OCR, formula recognition, table reconstruction, and
model-assisted correction are each served by several maintained local candidates whose relative
quality on a given scan is not knowable from their documentation. A pilot set of 20-30 difficult
pages -- chosen from measured page signals to cover curvature, gutter and corner text, shadowed
backgrounds, dense formulas, irregular tables, multi-column layout, labelled diagrams, footnotes,
and ordinary pages as a control -- carries a reference transcription in that logical flow. An agent
checks every block of it against the scan -- text, formula, table, figure box, caption, flow
position, and printed page number -- and records its verdict and every correction apart from the
blind draft. A reviewer then reads each page as continuous content against the scan and accepts it,
so the reference is never a candidate's draft accepted unread. The reviewer is the owner or an
independent model the owner designates, from another model family than the checking agent, and
the acceptance names it. A seeded sample of the agent's confirmed items, re-checked independently
by the reviewer, measures the reference's own error; a candidate margin smaller than that error
is not evidence for a selection. Candidate pipelines, including different pipelines per page
class, are compared on it against the baseline PDF lane, and the selection plus its rationale are
recorded in the configuration every run echoes. Pilot numbers are selection-set numbers and are
labelled as such; the review-queue rate of a full run is the out-of-sample reading. Preprocessing is
adaptive per page and conservative: the original rendering is always retained, and no variant may
erase the thin strokes that carry a minus sign, a decimal point, an index, or a drawing line.

**A GPU engine fails instead of falling back.** Development and evaluation hosts carry an NVIDIA
GPU. An engine whose model runs on the GPU is declared as such, and so is any engine a profile
gives a VRAM budget, and a local correction model. A run that names one refuses to start when
`nvidia-smi` cannot report a usable GPU: no driver, a driver error, no device listed, or less
free memory than a declared budget because another process holds it. The same check runs
before every batch. An engine call during which none of the engine's processes held GPU memory,
or an Ollama model placed without VRAM, stops the run as a CPU fallback. A stopped run keeps
its committed stages and resumes once the GPU is usable. It never records a CPU reading under a
GPU profile.

The projection writes every unresolved span as a machine marker so a consumer can refuse to use
that span as evidence. The book's language is recorded in the run and every projected document.

The projection also carries the **scan condition**: one record per projection of the defects the
vault tells its reader about, found once by the same detectors. It names each page the scan
holds twice with its first copy, each run of printed pages the scan lacks with the pages either
side and the contents chapters inside it, printed numbers the printer skipped, pages out of
order, repeated printed numbers, headings out of the book's section order, and blank, dark,
partial, and turned pages, each with whether it loses or misplaces content or only informs. The
projection keeps what the scan holds: a repeated page's text stays in the corpus, and the record
lets a consumer count it once and send a citation of a missing printed page to "not in the scan"
rather than to nothing. A record naming a page outside the source is refused.

### Mixed PDF recovery and visual assets

The same CLI and API process born-digital, image-only, and mixed PDFs, including mixed content
on one page. Select a recovery route automatically by page and region. Extract native
text with its positions and use it where it represents the rendered page. Send raster text, text
drawn as outlines, and missing or suspect native regions to local OCR. Check invisible, stale,
and misencoded text layers against visible content. A page with a readable native heading can
still need OCR for its scanned body or table.

Map native text, OCR, and visual regions into the same page coordinate frame, including rotation
and crop transforms. Reconcile overlapping readings using geometry and text. Preserve raw
readings and conflicts in the ledger, emit each agreed passage once in reading order, and send
unresolved regions to review. Report readings that the installed language or recognition engine
cannot supply. A supported PDF with a failed or unreadable page still gets a page entry and a
source link. Password-protected or structurally unreadable files get a clear input diagnostic
when opening them fails.

Preserve figures, diagrams, photos, and other content-bearing images in reading order. A native
image may be reused when it matches its visible appearance. Render a source-region crop for
scanned illustrations, vector graphics, and composited or clipped images. Preserve the printed
caption and its association when supported by the page. Reused assets still carry each placement's
source page and region. Uncertain boundaries or associations stay visible in the vault and queue.
The original page or its rendered fallback remains available through the source link.

Evaluation uses synthetic PDFs with exact text, layout, captions, and visual placements, plus a
reviewed mixed-PDF sample. Cover raster-only, native-only, mixed-page and mixed-document inputs,
hidden or corrupt native text, overlaps, rotation, and intentionally blank pages. Require correct
text and order on the fixtures, no duplicate native and OCR passages, an entry for every page,
matching crops and captions, and valid Obsidian links and embeds. Compare text errors, omissions,
and visual boundaries on reviewed pages. Repeated publication after resume must preserve the
vault and sidecar bytes apart from documented run fields.

### Source-grounded ontology

An operator should be able to browse a recovered PDF by concepts as well as by chapter and
printed reference. The library produces a machine-readable ontology with an Obsidian view. Start
from terms, aliases, definitions, and relationships expressed in the recovered source. Use
the glossary, index, headings, and resolved body as evidence. Every published concept and
relationship carries a PDF page, source span, and vault anchor that a reader can inspect.
Distinguish the document hierarchy and printed cross-references from domain statements. Preserve
separate meanings for ambiguous terms. Keep ambiguous or unsupported proposals in review and
exclude unresolved OCR spans from accepted ontology evidence.

Evaluate a planted glossary and passages containing explicit relationships, aliases, ambiguous
terms, and ungrounded proposals. Check intended concept and relationship coverage, refusal of
unsupported assertions, exact anchors, and deterministic output on repeat publication. On the
reviewed PDF sample, check assertions against their cited text. A source with no support for a
relationship yields no accepted relationship. Ontology generation stays local and uses resolved
recovery output as its evidence boundary.

### Book knowledge graph and domain taxonomies

A reader studying one technical book, or a shelf of them, needs its terms, acronyms, symbols,
and named things placed in a domain taxonomy the reader already uses, linked across the books,
and navigable with Obsidian's graph and ontology tools. The same term inventory is evidence
about recognition: an index term absent from the page it cites, or a token one edit away from a
term the book defines, marks a place where OCR or the printed-page mapping may have failed. The
design analysis, plugin conventions, and profile rules are in the
[knowledge graph design](knowledge-graph.md).

This extends the [source-grounded ontology](#source-grounded-ontology) and keeps its evidence
rules. It covers books recovered by this library only.

- **Term and entity candidates.** Read the book's own apparatus first: the index with its *see*
  and *see also* lines, the glossary, lists of acronyms and symbols, headings, and defined-term
  patterns such as an expansion followed by its acronym. Then scan the resolved body with local
  deterministic patterns and, optionally, a local named-entity proposer run from an isolated
  environment. A candidate carries its span, PDF page, block, method, and a type from a closed,
  configurable set (for example concept, parameter, unit, symbol, acronym, organization,
  mission, spacecraft, system, and standard). Person names are not typed or linked. A candidate
  is a proposal: only source evidence makes it a concept, alias, or relationship.
- **Domain taxonomy alignment.** The operator supplies reference schemes as SKOS Turtle or a
  documented table profile with publisher, edition, and checksum. Examples are the space
  schemes KN Event Horizon reviews, such as the ESA Generic Product Tree, the ESA Technology
  Tree, and the NASA Technology Taxonomy, or a vertical taxonomy. The library proposes
  `exactMatch`, `closeMatch`, `broadMatch`, `narrowMatch`, or `relatedMatch` mappings from book
  concepts to scheme concepts, each with method, score, and evidence. Proposals stay in review
  until a person accepts them. A scheme never adds a concept, definition, or relationship to the
  book's accepted ontology, and its labels never replace the book's printed terms. A scheme
  keeps its own verification state, and its file stays operator-supplied under `DATA_DIR`
  unless its licence permits committing it.
- **Recognition cross-check.** The book lexicon -- index, glossary, acronyms, symbols, headings
  -- plus accepted reference labels drive review flags: an index locator whose mapped PDF pages
  lack the term, a recovered token within a small edit distance of a lexicon term, an acronym
  the book defines but a page uses inconsistently, and a symbol or unit that disagrees with the
  book's nomenclature. A flag is an advisory review-queue entry with its evidence. Confirm and
  reject record the flag verdict. A text correction requires a separate reviewer edit.
- **Knowledge graph.** Nodes are concepts, typed entities, structure nodes, and pages. Edges are
  typed and carry evidence. Source relationships, structural edges (hierarchy, printed
  cross-references, index locators), mention edges, and accepted taxonomy mappings stay
  distinguishable. No inferred edge is published as a source statement. Across processed books,
  a corpus view groups concepts only through accepted mappings to the same reference concept or
  a recorded reviewer decision, never by label alone, and each book keeps its concept ids.
- **Obsidian views.** The renderer writes one selectable metadata profile per vault: `core`
  (wikilinks, aliases, nested tags, and flat properties for the core graph and Bases),
  `tag-ontology` (nested tags plus a Tag Ontology dictionary), `open-ontologies` (typed links,
  inline relation fields, and a Turtle file), or `ontomark` (class, individual, and property
  front matter). Plugins that read the same keys differently stay in separate profiles.
  Profiles add concept, taxonomy, and corpus notes and properties. They never change content
  text, block anchors, or file names. A plugin's inferred edges and analysis are views, not
  ontology assertions. The library installs and configures no plugin.
- **Exports.** The ontology record contract, SKOS Turtle (a `native` scheme in the `unverified`
  state), the mapping proposals with their review state, and a node-and-edge graph record.

Boundary. Recovery stays local, and no plugin feature that sends note text to a service applies
to `local-only` content. The library writes no definitions, summaries, or descriptions. It
publishes no relationship from a reference scheme or a model without source evidence, and it
merges no concepts across books automatically. It performs no OWL reasoning, offers no taxonomy
editing interface, and redistributes no reference scheme.

Evaluation uses a synthetic book with a planted glossary, an index with *see* and *see also*
lines and page locators, acronym and symbol lists, defined terms, typed entities, and planted
near-miss misreadings. Add a planted reference scheme with exact, close, broad, and no-match
cases and a second synthetic book that shares concepts. Report candidate precision and recall
per type and mapping proposals against planted gold, with no mapping accepted without review
and none proposed for a planted non-match. Report cross-check recall on planted misreadings
and mapping gaps with no text edits. Check corpus grouping only through accepted mappings and
profile validity: YAML parses, Tag Ontology dictionary entries carry descriptions and existing
targets without cycles, Ontomark links are quoted lists, and Turtle parses and round-trips its
labels. Output stays byte-stable after resume. On the reviewed PDF sample, report flags raised,
confirmed, and rejected. Negative result: when fewer than one flag in ten on the reviewed
sample is a confirmed recognition or mapping error, the cross-check stays off by default.
When the named-entity proposer adds no planted-term recall beyond the book's apparatus and
deterministic patterns, it is not adopted. Each closure goes to the closed-research register.

### Local PDF recognition evaluation

Evaluate these libraries on image-only and mixed pages before changing the recovery profile.
The existing Docling baseline and current standalone recovery profile are the controls. Use
synthetic PDFs with native, raster, and mixed text, then run eligible OCR candidates on the same
frozen technical handbook pilot. Evaluate against its accepted reference before selecting
a release profile.

| Library | Role and evidence |
| --- | --- |
| `docling[rapidocr]>=2.0` | First candidate. The existing optional extra installs RapidOCR support, while the baseline tries Tesseract first. Compare explicit full-page RapidOCR and Tesseract with the same Docling build, layout, and table settings. Test PDF-aware region OCR on mixed pages if the pinned version supports it. Record the effective OCR backend, language, and model. Check structured output through the existing block adapter. [Docling OCR options](https://docling-project.github.io/docling/reference/pipeline_options/) |
| `unstructured[pdf]>=0.18` | Challenger for page layout and tables. Compare local `hi_res` with table inference and local Tesseract `ocr_only` on the same pages. Check element coordinates, column order, and the inferred table grid and cell values. Record the actual strategy and required Poppler and Tesseract versions. [Unstructured PDF partitioner](https://github.com/Unstructured-IO/unstructured/blob/main/unstructured/partition/pdf.py) |
| `markitdown[pdf]>=0.1` | Text-layer control. The built-in converter extracts embedded text through PDFMiner and pdfplumber. The separate vision OCR plugin requires an LLM client and falls outside this evaluation. [PDF converter](https://github.com/microsoft/markitdown/blob/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py) [OCR plugin](https://github.com/microsoft/markitdown/blob/main/packages/markitdown-ocr/README.md) |

Pin package, model, render settings, and runtime versions for each scored candidate. Run engines in
isolated local environments or through the existing optional extra. Record empty pages, failed
pages, fallbacks, wall time, and peak memory. A fallback receives its own result, distinct from the
requested configuration. Score paired per-class margins and intervals for transcription, reading
order, and structural fidelity. Review dangerous substitutions and coverage separately. A lower
text error rate is insufficient to adopt a lane if it drops regions, misreads technical values, or
breaks source geometry or resume behavior. Keep the current profile where evidence shows no safe
gain. Preserve raw readings and existing contracts when adopting a candidate.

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
  `contracts.scan_condition`, `contracts.structure.ITEM_KINDS`, `contracts.markers`, and the
  JSON Schemas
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
artifact boundary. Recovery record IDs, JSON Schema URNs, and uncertainty markers use the
`book-ocr` namespace. The page-citation sidecar uses the shared `llb.pdf-citations` 1.0.0 record
so PDF text extraction and scanned-book recovery feed the same citation reader. Stage keys
include the stage-record family identity, which invalidates caches from the extraction-era
namespace.

Stage 1 evaluation installs the wheel in a clean environment and runs the Python API and
standalone CLI on native, raster, and mixed fixtures. Exercise preflight, recovery, interruption
and resume, review, vault validation, projection, and ontology through the installed interface.
Read the exports through their public models and regex using `book_ocr.testing` fixtures.
The committed schemas must match the models byte for byte. Stage 1 acceptance uses the
standalone environment and its own test data.

### Reusable library and release gates

Implementation and agent-run qualification precede release. Agents exercise the whole pipeline on
planted fixtures, retain candidate ledgers on the frozen pilot, and qualify a provisional full-book
run for coverage, publication, and resume. During qualification, layout geometry and reading order
are checked separately from transcription. Recognition must keep paragraphs and their continuations
in source order across columns, place tables and figures beside the passage that cites them,
distinguish captions and tables from body text, and retain unread or disputed regions for review. An
omitted column, an ungrounded join, and an altered table value are separate failures.

Sign-off binds to the library build, source checksum, pilot selection, and release artifacts. A
reviewer validates the frozen reference, exercises a sampled review queue, and audits the release
vault. The owner may delegate a transcription or content judgment -- the pilot reference, queue
decisions, the passage audit -- to an independent model, and the record names who decided. What
needs the operator's own installation or authority stays with the owner: the rendering and
navigation of the vault in the recorded Obsidian version and plugins, and the release tag. The
library uses the accepted reference for tool selection and correction adoption. If selection changes
the provisional profile, produce the release vault and corpus with the selected profile before
reviewing them. A change to an artifact invalidates any acceptance that covers the changed content.
Candidate outputs and synthetic gold exercise the tools. Release claims require the reviewer
verification they depend on. Unresolved spans outside the queue sample remain visible. A release
candidate tag, taken once the knowledge package exists, is what the Stage 2 and Stage 3 consumers
verify against; it carries no reviewer verdict. One final release follows the owner's checks and
both consumer verifications, and the consumers re-pin it. The release tag identifies the wheel,
contracts, and artifact digests on which the standalone verdicts were based.

### Stage 2 loc-lm-bench integration

loc-lm-bench pins a tagged build -- the release candidate, then the final release -- mounts
`book_app`, and reads its export contracts. Verify that the mounted and standalone commands produce
byte-identical runs, vaults, and corpora under the same inputs apart from run identity and
wall-clock fields. Exercise PDF page citations, renamed reference IDs and markers, and the
consumer's provenance, gold-span, and egress checks against synthetic outputs. The consumer owns its
code, lockfile, and gold-set verification over any release corpus it adopts. Failures in Stage 2
keep consumer acceptance open and leave the standalone verdict based on its own evidence.

### Stage 3 KN Event Horizon integration

[KN Event Horizon](https://github.com/volod/kn-event-horizon) aggregates domain knowledge under
an explicit ontology and taxonomy, with claim-level provenance, rights, and read-only Obsidian
exports. Its `space` domain uses reference books such as the target handbook. KN imports a
recovered book as an owner-supplied package through its own reviewed source configuration,
first as a staged import and later through its prefetched-dataset method. It does not run
recovery inside its ingestion engine. The contract and the
dependencies between the two projects are in the
[KN Event Horizon integration design](kn-event-horizon.md).

The library writes a **knowledge package**: one deterministic directory or ZIP holding the
projected corpus with its sidecars and its scan-condition record, the ontology record, the SKOS
Turtle, the taxonomy mapping proposals with their review state, the knowledge-graph record, a
review summary of queued spans and open markers per page, and a manifest. The manifest names
the package schema and version, the book-ocr version and contract schema digests, the source
checksum and page count, the declared redistribution class, the language, the run id, the
capture time, the projection options, and a SHA-256 for every member. Every member is built
from one projection of the run, so each evidence span opens in the package's own corpus. The
declared class is on the manifest and on every member that can carry it: each document's
metadata, the ontology, mapping, graph, scan-condition, and summary records, and the SKOS
scheme. The same inputs give the same bytes, so KN's snapshot identity stays stable across
re-publication and resume. A ZIP holds no link, directory entry, or
path outside the package, the rules KN's unpacking enforces.

Each package member maps to a KN dataset without loss:

- a projected document is a document whose evidence locator is a PDF page and character span,
  with origin `urn:sha256:<source>`, the capture time, and the book-ocr version and contract
  digests as parser and contract identity;
- the book's ontology is a concept scheme with origin `native` in the `unverified` state, and it
  enters KN as seed proposals that KN's reviewed import classifies;
- a taxonomy mapping is a mapping candidate with method and evidence, never accepted on import;
- a source relationship is a reported relation assertion awaiting KN review, never a canonical
  fact;
- `local-only` takes KN's most restrictive rights class, so nothing from it reaches dashboards,
  Obsidian exports, or interchange packages without the owner's opt-in. `redistributable` still
  needs KN's own rights review and approval;
- the scan-condition record is a quality result about the source: a repeated page's evidence
  names its first copy and is not counted as independent support, and a printed page the scan
  lacks is reported as missing, never searched for;
- a book-ocr review decision is a transcription decision. KN must not derive a human
  verification of a fact from it.

Book text keeps its original language. Book concept ids are stable functions of the source
checksum and the concept key. KN mints its own ids and records book ids as source-qualified
identifiers. book-ocr owns the package format, its schema, and the `book_ocr.testing` fixtures.
KN owns its source configuration, package profile, mapping, reconciliation, and acceptance.
Neither CI reads the other's checkout. The shared boundary is a tagged wheel, the package
schema, and the fixtures.

Evaluation: a synthetic book yields a package that validates against its schema, whose manifest
hashes verify, and whose bytes repeat after resume. A synthetic book with a planted repeated run and
a folio gap yields a scan-condition record that names each repeated page with its first copy and the
gap with its printed range and contents chapter, as the vault's callouts do. At a pinned book-ocr
release, a committed KN revision imports the fixture package and a `local-only` package of the
target scan through its staged book import (`kn book import`), which admits the package under a
reviewed, enabled source configuration. Every document gets page-and-span evidence, KN's
reconciliation report classifies every proposed concept and mapping, a `local-only` package binds to
KN's most restrictive export policy with no export audience, and a repeated import of the same
package is `not_modified`. Carrying the package through KN's prefetched-dataset method into its raw
archive and evidence store, and checking each KN export against the export audience, are KN's own
work: they belong to KN's plan and do not gate this stage. Failures keep Stage 3 open and leave
Stage 1 verdicts on their own evidence.

### Stage 4 kn-ontology library extraction

Several of the owner's projects need the same thing: source-grounded concepts, reviewable
mappings to reference schemes, a typed knowledge graph, and an Obsidian view of them. KN Event
Horizon re-parses book-ocr's ontology, mapping, and graph records with its own code. The two
projects share a verification vocabulary only as a matched string. loc-lm-bench carries the same
evidence-span shape in its own graph. Inside book-ocr, the knowledge domain reaches into recovery
internals rather than reading only the projection it names as its evidence boundary. The
analysis, the split, and the consumer assessment are in the
[kn-ontology design](kn-ontology.md).

The source-agnostic half of the knowledge domain moves to a library, `kn-ontology` (import
package `kn_ontology`). It covers:

- the claim and acceptance rules of the ontology;
- term-candidate patterns;
- reference-scheme loading with verification state, and mapping proposals with their decisions;
- the term subgraph and its SKOS export;
- cross-source grouping;
- the Obsidian metadata profiles with their validation;
- the lexicon cross-checks.

The library also owns the ontology-family record contracts under the `kn-ontology` namespace,
the rights class, and the scheme verification vocabulary. It reads evidence through a port that
a producer implements: an evidence source, vault conventions, and a review store. No book-ocr
type crosses that port.

book-ocr keeps everything that knows a book: the apparatus readers, its evidence source over the
projection, structure and printed cross-reference edges, printed-page locators, the bridges into
the vault render and the review queue, the corpus of nested book vaults, the knowledge package,
and every command. book-ocr declares kn-ontology as a git dependency that installs
transitively. A consumer that imports kn-ontology itself pins the reference that book-ocr's
release names. The knowledge package moves to schema `2.0.0` and names the `kn-ontology`
contract digests. The extraction lands before the final release, so each consumer re-pins once.

Boundary. kn-ontology is no general data-contract framework (ss-common owns ODCS contracts), no
reasoner, editor, or service, and it makes no model call. The extraction changes no behavior:
the same inputs give the same vault bytes, accepted concepts, mappings, edges, flags, and
package members, apart from the contract identities. Integrating kn-ontology into KN, loc-lm-bench,
or another repository is planned in that repository after the release. Ordering knowledge for
a linear artifact is a later capability of kn-ontology's own specification.

Evaluation. The synthetic book, the ontology fixtures, and the four profile vaults are compared
before and after each step:

- the vaults stay byte-identical;
- the records differ only in schema identity and evidence locators, which a normalizing test
  compares;
- the knowledge package verifies at `2.0.0`.

The layout test guards against a copy of the core in book-ocr. The library passes its own
tests against an in-memory evidence source in an environment that only installs the standalone
library and its dependencies. A scratch consumer that depends only on book-ocr's git reference
resolves kn-ontology. A consumer that pins a conflicting kn-ontology reference fails resolution.

Negative result. If the core cannot drop its book-ocr imports without a book-specific type in
its public interface, the extraction stops. It also stops if byte identity cannot hold. In
either case the isolated core stays in book-ocr, and the question goes to the closed-research
register.

### Boundary

This capability does not acquire, purchase, or redistribute books, and it makes no licence
determination: the operator DECLARES the redistribution class when projecting a book, and the class
is recorded on every projected document for a consumer's egress gate to enforce. Recovery is local:
no stage sends a page image or recovered text to an external service, in development or after
release. The development target scan is example data the owner shares with the development
agent: the agent's session may read its pages and every artifact recovered from it, to build the
pilot reference and to check results. That is development, not a stage of the product, and it
never extends to a book an operator processes with a release. It produces no searchable
PDF, re-typeset edition, or visual imitation of the scan. It writes no description, interpretation,
or invented caption for an illustration -- a figure is the image region the scan shows, with the
caption the page prints. It does not translate, summarise, or rewrite the source. Its ontology
is an evidence-linked view kept alongside the recovered content. Its Obsidian metadata
profiles target named plugins, but it installs, configures, and depends on none of them.
The supported path covers PDF
text and printed text visible on the page. It never commits a page image or recovered text of a
copyrighted book to this repository. CI exercises the pipeline on synthetic pages with known
ground truth. Ingestion, chunking, indexing, retrieval and graph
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
| 3 | `scanned-book-recovery` | shipped | On a frozen pilot set of 20-30 difficult pages with a reference transcription checked against the scan block by block and accepted as continuous content by the owner or an independent model the owner designates: character and word error, missing and duplicated text, logical-flow order agreement with wrongly split and wrongly joined passages counted apart, formula fidelity after LaTeX normalization with every rendered formula parsing, table-structure similarity, figure-boundary overlap and caption association, and printed-page mapping accuracy, each reported per page class beside the baseline PDF lane on the same pages, with the dangerous-substitution rate (digit/letter, minus/dash, decimal point, Latin/Greek, index, unit, bracket, equation number) reported separately and never folded into an average; model-assisted correction adopted only when it lowers error on the pilot without raising the dangerous-substitution rate, with the correct raw tokens it made wrong counted apart from the errors it fixed; a full run accounts for every input page, reaches every content file from the table of contents, keeps every previous/next link reciprocal, resolves every link, anchor, and embed, renders no uncertain span without its marker and review-queue entry, and re-renders byte-identically after resuming from an interruption; the corpus projection cites a PDF page for every character, writes every unresolved span as a marker token, and carries exactly the printed references the vault links with every ambiguous or unresolved citation recorded as such and no reference the book does not print; candidate improvements are selected per page class under the [local PDF recognition evaluation](#local-pdf-recognition-evaluation); [mixed PDF fixtures](#mixed-pdf-recovery-and-visual-assets) preserve native text, recover OCR regions, and link source-backed visuals with exact provenance; a candidate without a safe gain leaves the current profile in place; a run that names a GPU engine is refused, or stops, when the GPU is unusable or an engine call held no GPU memory, and resumes without repeating committed stages; the independently installed wheel passes the public API and standalone CLI tests with committed schemas matching the models, and the required reviewer verdicts bind to the same release artifacts | [Scanned book recovery](../impl/current/book-recovery.md) |
| 4 | `pdf-source-ontology` | shipped | Planted concepts and relationships are recovered with exact evidence anchors, unresolved spans and unsupported assertions stay out of accepted output, and the Obsidian view and machine-readable export agree after resume; planted terms and typed entities are proposed with their spans, reference-taxonomy mappings match planted gold and none is accepted without review, the recognition cross-check flags planted misreadings and mapping gaps without editing text and stays off when the reviewed sample shows fewer than one confirmed error per ten flags, books group only through accepted mappings, every Obsidian profile validates mechanically, and the SKOS and graph exports parse and repeat byte for byte | [Source ontology](../impl/current/book-recovery/source-ontology.md) and [knowledge graph export](../impl/current/book-recovery/source-ontology.md#knowledge-graph-export) |
| 5 | `loc-lm-bench-integration` | shipped | The consumer pins a standalone release, passes mounted CLI parity, and reads the published citations, references, and markers with its provenance, gold-span, and egress checks | [Consumer verification](../impl/current/book-recovery/library-interface.md#consumer-verification) |
| 6 | `kn-ontology-extraction` | shipped | The source-agnostic ontology core imports nothing from book-ocr and moves to kn-ontology, which passes its own tests against an in-memory evidence source; the synthetic book's vaults stay byte-identical, its records differ only in contract identity and locators, and the knowledge package verifies at `2.0.0`; a consumer that depends only on book-ocr resolves kn-ontology transitively, and a conflicting kn-ontology pin fails resolution | [Source ontology](../impl/current/book-recovery/source-ontology.md#the-ontology-core-and-its-port) |
| 7 | `kn-event-horizon-integration` | shipped | The knowledge package validates against its schema, verifies its manifest hashes, and repeats byte for byte after resume, and its scan-condition record names each repeated page with its first copy and each folio gap with its printed range and contents chapters; at a pinned release a committed KN revision's staged import gives every document page-and-span evidence, classifies every proposed concept and mapping, binds a `local-only` package to no export audience, and reports an unchanged re-import as `not_modified` | [Consumer verification](../impl/current/book-recovery/library-interface.md#consumer-verification) |
| 8 | `documentation-integrity` | shipped | Link, registry-plan, task-lane, metadata, ordering, prerequisites, forward-language, and closed-research register checks pass over fixtures and the repository tree | [Documentation checks](../guide/development.md#documentation-checks) |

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
