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
Stage 3 extends the source ontology into a book knowledge graph with domain-taxonomy proposals,
publishes the knowledge package, and verifies KN Event Horizon's import against a later release.
Prerequisites in another repository are named in `Dependencies`; the cross-project order is the
[KN Event Horizon integration design](../design/kn-event-horizon.md#mutual-dependencies).

## Agent Implementation Tasks

### Stage 1 standalone PDF recovery -- `scanned-book-recovery`

The [human-assisted release gates](#human-assisted-tasks) select the profile, review the queue,
and pin the verified artifacts. The tasks below make the pilot reference readable as content
and check it against the scan before the reviewer reads it.

#### book-logical-content-flow

On multi-column pages with tables, figures, and boxed asides, recognized blocks arrive as
micro-blocks in page geometry. The vault joins body lines into paragraphs and stitches a word
broken at a column edge, but a paragraph that a figure, a table, or an aside interrupts stays
split, and a table or figure sits where it was printed rather than beside the passage that cites
it. The pilot pre-draft uses none of these joins, so its reviewer reorders fragments by hand.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: CLEAR
- Dependencies: The paragraph and column joins in `src/book_ocr/render/join.py`, the ledger's
  [reading order](current/book-recovery/block-ledger.md#reading-order-and-paragraph-boundaries),
  the printed-reference grammar of [structure](current/book-recovery/structure-and-rendering.md),
  and synthetic pages that plant each failure shape.
- User-visible outcome: one flow builder turns a run's resolved blocks into ordered flow items --
  passages, headings, lists, formulas, tables, and figures with their captions -- and the vault,
  the corpus, and the pilot pre-draft all read it. A passage reads as one paragraph across
  columns, pages, and interruptions, and a table or figure follows the passage that first cites
  it.
- Scope boundary: in scope -- moving the existing joins into the builder; joining a paragraph
  across an interrupting figure, table, or aside and across a page; an aside, footnote, or
  sidebar as its own item after the passage it interrupts; placement of tables, figures, and
  numbered formulas after their first citation on the same or a preceding page; an uncited asset
  beside its passage; a flagged separate item where a join or placement is uncertain; every item
  listing its fragments' block ids, pages, and regions. Out of scope -- reproducing page layout or
  picture placement, a new recognition engine or layout model, and rewriting any text.
- Data and artifact paths: `src/book_ocr/flow/`, `src/book_ocr/render/`, `src/book_ocr/project/`,
  synthetic pages in `src/book_ocr/testing/`, `tests/recovery/`, and re-renders under
  `$DATA_DIR/book-ocr/<run-id>/`.
- Execution path: plant two- and three-column pages with a paragraph broken by a figure, a table,
  an aside, a column, and a page; a table cited before it is printed and one cited after; an
  uncited figure; and an ambiguous join. Build the flow, render, project, and resume. Then
  re-render the hybrid and MinerU runs of the target scan and count the joins and moved assets.
- Acceptance gates: `make ci` green. On the planted pages every passage is one item matching its
  planted text, every cited table and figure follows its citing passage, the uncited figure stays
  beside its passage, and the ambiguous join stays a flagged separate item. Every fragment keeps
  its page link and region in the vault and the citation sidecar, the corpus still cites a page
  for every character, and a re-render after resume is byte-identical. On the target scan, report
  passages joined across columns and pages and assets moved to a citation, and check a seeded
  sample of joins and moves against the scan; one the scan contradicts keeps the task open.
- Documentation target: [Structure and the reading vault](current/book-recovery/structure-and-rendering.md)
  and [Corpus projection](current/book-recovery/corpus-projection.md).

#### book-pilot-flow-reference

The pilot reference is a per-page list of blocks, each with its own reading order. A reviewer
fixes order by renumbering micro-blocks, the score cannot tell a wrong order from a paragraph
split into pieces, and the worksheet shows one page beside its scan but never the content as a
reader meets it.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: CLEAR
- Requires: `book-logical-content-flow`
- Dependencies: The [reference format](current/book-recovery/quality-metrics.md#reference-transcription),
  the [pilot worksheet](current/book-recovery/tool-selection.md#pilot-reference-review), and the
  flow builder.
- User-visible outcome: the reference records each page's flow -- ordered items, each with its
  kind, text, LaTeX or table, caption link, and the regions of the fragments it joins. The
  pre-draft is built through the flow builder from the blind merge. The worksheet gains a flow
  view: the whole pilot as one continuous document with page breaks, each item opening its scan
  crop, with move, split, join, edit, and per-page accept. The side-by-side page view stays for
  block-level fixes. The scorer reports flow-order agreement and counts wrongly split and wrongly
  joined passages apart.
- Scope boundary: in scope -- a versioned reference format whose reader still loads the current
  one; the flow pre-draft; the flow view and its revisions; the flow metrics; and the
  agent-check record the next task writes, with a verdict per item and field kept apart from the
  pre-draft and the reviewer's revisions. Character and word error, formula fidelity, table
  similarity, figure overlap, caption association, and the printed page keep their definitions.
  Out of scope -- engine names in the draft, a remote service, and committing any page content.
- Data and artifact paths: `src/book_ocr/pilot_review/`, `src/book_ocr/metrics/`,
  `src/book_ocr/contracts/pilot_review.py` with regenerated `schemas/`, synthetic fixtures in
  `src/book_ocr/testing/`, and `tests/recovery/`.
- Execution path: prepare a synthetic pilot from two planted engines, edit it in the flow view
  through the worksheet server, finalize, and score lanes with a planted split, a planted join,
  and a planted swap.
- Acceptance gates: `make ci` green. The pre-draft of the planted pages splits no passage the flow
  builder joins; each planted split, join, and swap lands in its own count; a current-format
  reference scores unchanged; the blind pre-draft, the agent-check record, and every reviewer
  revision stay separately recoverable; finalization binds each acceptance to the source and
  reference bytes.
- Documentation target: [Quality metrics](current/book-recovery/quality-metrics.md) and
  [Tool selection](current/book-recovery/tool-selection.md#pilot-reference-review).

#### book-pilot-agent-block-check

Checking every block of 25 pilot pages against the scan by hand costs the reviewer tens of
minutes a page, most of it spent on order and fragments rather than on reading. The agent can make
the block-level check against the scan and leave the reviewer the continuous content to read.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: RUN NEEDED
- Requires: `book-pilot-flow-reference`
- Dependencies: The frozen pilot in `samples/aerospace-engineering/pilot_pages.json`, the target
  scan under `$DATA_DIR/books/`, and saved readings of the pilot pages from two shortlisted engines
  on the GPU host, re-read on the GPU where their stage keys changed. The target scan is
  [development example data](../design/spec.md#boundary), so the agent session reads the pilot
  renders and crops.
- User-visible outcome: a review bundle in which every item on every pilot page carries an agent
  verdict per field -- text, LaTeX, table structure, figure box, caption link, flow position and
  joins, printed page number -- of confirmed, corrected with its scan evidence, or unsure with the
  reason. The reviewer reads a corrected continuous flow and sees which items the agent could not
  settle.
- Scope boundary: in scope -- page renders at native and zoomed resolution and per-item crops;
  characters compared with attention to the dangerous-substitution classes; LaTeX compared symbol
  by symbol and parsed; table rows, columns, spans, and cells; figure boxes that hold the whole
  illustration and its labels but not its caption; caption links; flow order, joins, and splits;
  the printed folio. Corrections are agent-check revisions, and a value the scan does not settle
  is an unsure verdict. Out of scope -- accepting a page, which stays the reviewer's; reading
  engine names or candidate scores; supplying a value the scan does not show; any page outside
  the pilot.
- Data and artifact paths: the review bundle under
  `$DATA_DIR/book-ocr/<run-id>/pilot/reference-review/` with its crops, and the task record, which
  holds counts and never page content.
- Execution path: prepare the blind bundle, check every item of every page against the scan in
  flow order and record its verdicts, validate the bundle, report counts per field and verdict,
  and hand the bundle to the reviewer.
- Acceptance gates: `make ci` green. Every item on all 25 pages has a verdict on every field that
  applies, every correction names its evidence region, the bundle validates, and the blind
  pre-draft still matches its prepared digest. The record reports corrections and unsure verdicts
  per field and page class. The reviewer's later edits to agent-confirmed fields are this check's
  measured error rate, which `book-pilot-reference-transcription` records.
- Documentation target: [Tool selection](current/book-recovery/tool-selection.md#pilot-reference-review).

### Stage 1 PDF source ontology -- `pdf-source-ontology`

#### book-source-ontology

A vault reader can navigate the document hierarchy and printed references. Browsing by concept
requires a source-backed view of the terms and relationships in the recovered PDF.

- Serves: `pdf-source-ontology` -- [Source-grounded ontology](../design/spec.md#source-grounded-ontology)
- Agent status: CLEAR
- Dependencies: Resolved [hybrid ledger text](current/book-recovery/pipeline-and-resume.md#hybrid-pdf-recovery),
  printed references and vault anchors, plus a synthetic glossary and passages that plant terms,
  aliases, ambiguous uses, and explicit relationships.
- User-visible outcome: the standalone CLI and Python API publish a machine-readable ontology
  and an Obsidian view with links from each concept or relationship to its source evidence.
- Scope boundary: recover terms, definitions, aliases, and explicit source relationships locally.
  Preserve ambiguity and route uncertain proposals to review. Treat unresolved OCR as
  insufficient evidence and preserve the source text. Concept ids are stable functions of the
  source checksum and the concept key, because the knowledge graph, the Obsidian profiles, and
  the KN Event Horizon package below reuse them. Typed candidates, taxonomy mappings, and the
  plugin profiles are the follow-up tasks of this group.
- Data and artifact paths: the recovery and vault output under `$DATA_DIR`, a registered
  ontology record contract, regenerated schemas, and synthetic fixtures in `tests/recovery/`.
- Execution path: publish the ontology from resolved recovery output, follow evidence anchors
  from the Obsidian view, and compare repeat publication and the public machine-readable form.
- Acceptance gates: `make ci` is green. Match planted concepts, definitions, aliases, and
  relationships. Keep unsupported or ambiguous assertions out of accepted output and verify
  every accepted source span and link. Check byte stability after resume, and verify that
  evidence touched by corrections is rechecked before publication.
- Documentation target: [Book recovery](current/book-recovery.md).

#### book-term-candidates

A concept view built from the glossary alone misses the book's acronyms, symbols, parameters,
and named systems. The index, the acronym and symbol lists, headings, and defined-term patterns
already print them, and nothing proposes them with their spans and types.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Requires: `book-source-ontology`
- Dependencies: The index-line parsing and printed-page mapping in
  [structure](current/book-recovery/structure-and-rendering.md), the resolved ledger, and the
  [term sources](../design/knowledge-graph.md#term-and-entity-candidates). An optional
  named-entity proposer runs from an isolated environment under `$DATA_DIR/venvs/` and is never a
  package dependency.
- User-visible outcome: the ontology review shows typed term and entity candidates -- concept,
  parameter, unit, symbol, acronym, organization, mission, spacecraft, system, standard -- each
  with its PDF page, span, block, and method, and a candidate becomes a concept or alias only
  through the `book-source-ontology` evidence rules.
- Scope boundary: in scope -- index *see* and *see also* lines and sub-entries, glossary pairs,
  acronym and symbol lists, headings, deterministic defined-term patterns, a configurable closed
  type set, gazetteer matches against reference-scheme labels, and an optional proposer behind a
  fake in CI. Out of scope -- person-name typing or linking, model-written definitions or types,
  and taxonomy mapping.
- Data and artifact paths: `src/book_ocr/ontology/`, a registered candidate record contract with
  regenerated `schemas/`, the run directory under `$DATA_DIR/book-ocr/<run-id>/`, and synthetic
  fixtures in `src/book_ocr/testing/` and `tests/recovery/`.
- Execution path: extend the synthetic book with planted index, glossary, acronym, symbol, and
  defined-term text; run the candidate step through the CLI and Python API; compare against the
  planted gold; repeat after resume.
- Acceptance gates: `make ci` green. Report precision and recall per type on planted terms. Every
  candidate carries a span inside resolved text and no span over a marker. Person names stay
  untyped. Output repeats byte for byte after resume. The optional proposer is adopted only if it
  adds planted-term recall beyond the deterministic sources; otherwise its closure goes to the
  closed-research register.
- Documentation target: [Book recovery](current/book-recovery.md).

#### book-reference-taxonomy-alignment

A reader who already works in a domain taxonomy -- the ESA Generic Product Tree, the ESA
Technology Tree, the NASA Technology Taxonomy, or a vertical scheme -- has no way to see where a
book's concepts sit in it, and an automatic match would silently assert equivalences the book
never makes.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Requires: `book-term-candidates`
- Dependencies: Operator-supplied reference schemes as SKOS Turtle or the documented table
  profile, with publisher, edition, and checksum. KN Event Horizon's reviewed space schemes come
  from its shipped SKOS export (`kn vocabulary export --format skos`); tests use a synthetic
  Turtle file of the same shape and read no KN checkout. The
  [alignment design](../design/knowledge-graph.md#domain-taxonomy-alignment).
- User-visible outcome: each book concept shows proposed `exactMatch`, `closeMatch`,
  `broadMatch`, `narrowMatch`, or `relatedMatch` mappings to reference concepts with method,
  score, and evidence, and a reviewer accepts or rejects each one through the review queue.
- Scope boundary: in scope -- the scheme reader and checksum check, label normalization with the
  book's acronym expansions, lexical and context scoring, proposals, review decisions, and the
  scheme's own verification state carried through. Out of scope -- adding concepts, definitions,
  or relationships from a scheme, replacing printed terms with scheme labels, committing a scheme
  whose licence forbids it, and any network lookup.
- Data and artifact paths: `src/book_ocr/ontology/`, a registered mapping record contract with
  regenerated `schemas/`, reference schemes under `$DATA_DIR/taxonomies/`, and synthetic schemes in
  `src/book_ocr/testing/`.
- Execution path: align the synthetic book against a planted scheme with exact, close, broad,
  and no-match cases; decide proposals through the queue; republish; resume.
- Acceptance gates: `make ci` green. Proposals match the planted gold, none is accepted without a
  reviewer decision, and no planted non-match receives a proposal. A changed scheme checksum is
  refused. Accepted mappings survive a resume and a re-alignment with the same inputs byte for
  byte, and a rejected mapping is not proposed again for the same evidence.
- Documentation target: [Book recovery](current/book-recovery.md).

#### book-ontology-recognition-cross-check

An index term that never appears on the page it cites, or a token one edit away from a term the
book defines, is a probable OCR or page-mapping error that the queue cannot see today.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Research: yes
- Requires: `book-term-candidates`
- Dependencies: The [cross-check design](../design/knowledge-graph.md#recognition-cross-check),
  the review queue and worksheet, and the dangerous-substitution classes of the
  [evidence-constrained correction](current/book-recovery/correction.md) guard.
- User-visible outcome: the review queue carries lexicon flags -- an index locator whose page
  lacks its term, a near-miss token, an inconsistent acronym or symbol -- each with its evidence,
  crop, and page link, and the processing report counts flags raised, confirmed, and rejected.
- Scope boundary: in scope -- the lexicon from the book apparatus and accepted reference labels,
  the three flag kinds, queue entries and report counts, and an off switch in the profile. Out of
  scope -- editing text, feeding the correction overlay without a reviewer decision, and
  loosening the correction guard.
- Data and artifact paths: `src/book_ocr/ontology/`, `src/book_ocr/review/`, the queue contract
  with regenerated `schemas/`, and synthetic near-miss fixtures in `tests/recovery/`.
- Execution path: plant misreadings and mapping gaps in the synthetic book; run the cross-check
  through the CLI; decide flags in the worksheet; measure the confirmed rate on the reviewed
  sample of the target scan under `$DATA_DIR`.
- Acceptance gates: `make ci` green. Planted misreadings and gaps are flagged, no text changes,
  and the ledger and overlay stay byte-identical without a decision. On the reviewed sample, when
  fewer than one flag in ten is confirmed, the cross-check stays off by default and the result
  goes to the closed-research register.
- Documentation target: [Uncertainty and review](current/book-recovery/uncertainty-and-review.md).

#### book-knowledge-graph-export

A consumer, an agent, or an ontology tool needs the book's concepts, typed relations, and
mappings in a machine-readable form that keeps source statements apart from navigation and
co-mention.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Requires: `book-reference-taxonomy-alignment`
- Dependencies: The ontology, candidate, and mapping records above, and the
  [graph design](../design/knowledge-graph.md#knowledge-graph-and-corpus-view). SKOS Turtle is
  written with the standard library or the smallest justified dependency, added to `uv.lock`.
- User-visible outcome: the CLI and API publish a node-and-edge graph record and SKOS Turtle
  for the book: a `native` scheme in the `unverified` state, printed definitions, aliases,
  broader and narrower links, notations, and accepted mappings, with every edge carrying its kind
  and evidence.
- Scope boundary: in scope -- the graph contract registered in `contracts/catalog.py`, edge kinds
  `asserted`, `structural`, `mention`, and `mapped`, Turtle output, and byte stability. Out of
  scope -- OWL reasoning, inferred edges, and proposals or rejected mappings in accepted output.
- Data and artifact paths: `src/book_ocr/ontology/`, `src/book_ocr/contracts/`, regenerated
  `schemas/`, and the export under the run directory.
- Execution path: export the synthetic book, parse the Turtle in a test, and compare the graph
  record against planted gold after a resume.
- Acceptance gates: `make ci` green. The Turtle parses and round-trips labels and languages; every
  edge names its kind and an evidence span that resolves to a vault anchor; no proposal or
  rejected mapping appears; repeat export is byte-identical.
- Documentation target: [Book recovery](current/book-recovery.md).

#### book-ontology-obsidian-profiles

Ontology plugins read different keys, and two give `type` incompatible meanings, so one hand-made
vault convention cannot serve the core graph, Tag Ontology, Open Ontologies, and Ontomark at once.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Requires: `book-knowledge-graph-export`
- Dependencies: The [plugin facts and profile table](../design/knowledge-graph.md#metadata-profiles),
  the vault renderer and validator, and the [Obsidian review guide](../guide/obsidian-review.md).
- User-visible outcome: `book-ocr render --ontology-profile core|tag-ontology|open-ontologies|ontomark`
  adds concept notes, taxonomy hubs, and review notes with that profile's keys, and the vault
  check validates them.
- Scope boundary: in scope -- concept and scheme notes, flat properties and quoted link lists,
  nested tags, the Tag Ontology dictionary, Open Ontologies class notes and inline relation fields
  with the Turtle file, Ontomark class and individual front matter, folder conventions the guide
  names for exclusion, and validator checks per profile. Out of scope -- changing content note
  text, anchors, or file names, installing or configuring plugins, and any plugin feature that
  sends note text to a service.
- Data and artifact paths: `src/book_ocr/render/`, `src/book_ocr/validate/`, and synthetic vault
  fixtures in `tests/recovery/`.
- Execution path: render the synthetic book in each profile, validate it, and compare the content
  notes with the plain render.
- Acceptance gates: `make ci` green. Each profile's YAML parses; Tag Ontology entries carry a
  description, existing `broader` and `related` targets, and no cycles; Ontomark links are quoted
  lists; the Turtle file parses; every concept note links to its evidence anchors; content notes
  are byte-identical to the plain render; every profile repeats byte for byte.
- Documentation target: [Structure and rendering](current/book-recovery/structure-and-rendering.md)
  and the [Obsidian review guide](../guide/obsidian-review.md).

#### book-corpus-knowledge-graph

A reader working across several recovered books cannot see which books treat the same reference
concept, and merging concepts by label would join different meanings.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Requires: `book-ontology-obsidian-profiles`
- Dependencies: Two or more processed book vaults with accepted mappings, and the
  [corpus view design](../design/knowledge-graph.md#knowledge-graph-and-corpus-view).
- User-visible outcome: a corpus vault holds each processed book as a folder plus hub notes for
  shared reference concepts, and a corpus graph record lists which book concepts share a
  reference concept, with evidence from each book.
- Scope boundary: in scope -- books recovered by this library, grouping through accepted mappings
  or recorded reviewer decisions, relative links that keep each book folder resolving, and the
  corpus graph record. Out of scope -- merging concept ids, grouping by label alone, and books not
  processed by this library.
- Data and artifact paths: `src/book_ocr/ontology/`, `src/book_ocr/render/`, and the corpus vault
  under a caller-supplied path or `$DATA_DIR/book-ocr/corpus/`.
- Execution path: build the corpus from two synthetic books that share planted concepts and one
  planted homonym; validate the corpus vault; rebuild after one book changes.
- Acceptance gates: `make ci` green. Shared concepts group only through accepted mappings; the
  homonym stays apart; every link in the corpus vault and in each nested book resolves; a rebuild
  touches only hubs for the changed book; repeat build is byte-identical.
- Documentation target: [Book recovery](current/book-recovery.md) and the
  [Obsidian review guide](../guide/obsidian-review.md).

#### stage-1-implementation-audit (optional)

The [closing audit](../guide/planning-workflow.md#closing-implementation-audit) of Stage 1: the
standalone recovery of `scanned-book-recovery` and the source ontology and knowledge graph of
`pdf-source-ontology`. Each task proves its own stage; what none can see is the stage against its
spec -- a property two tasks each assumed the other owned, an ontology span that a reviewer
decision or a re-recognition moved, or a seam whose fixture agreed with itself but not with the
release run, the queue review, and the Obsidian and ontology reviews. The
[recovery audit record](records/0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md)
is this audit's baseline for `scanned-book-recovery`: its property-to-test map, seam review, and
whole-scan runs at hybrid stage versions 4 and 5 and on the MinerU GPU profile.

- Serves: `pdf-source-ontology` -- [Source-grounded ontology](../design/spec.md#source-grounded-ontology)
- Agent status: CLEAR
- Requires: `book-ocr-first-release`, `book-ontology-vault-review`
- Dependencies: Agent support: fixtures and injected fakes; a finding that needs a GPU run becomes a
  task in the owning group. The prerequisite chain reaches every required Stage 1 task. The
  limitations the queue review, the Obsidian checklist, the ontology vault review, and the release
  record find are this audit's input, measured against the map in record 0036.
- User-visible outcome: every load-bearing property of
  [Scanned book recovery](../design/spec.md#scanned-book-recovery),
  [Source-grounded ontology](../design/spec.md#source-grounded-ontology), and
  [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies),
  and every clause of registry rows 3 and 4, names the test or human gate that pins it; each
  limitation the release gates recorded is a regression fixture or a stated non-goal; the seams
  below are integration-tested.
- Scope boundary: in scope -- the property-to-test map extended to the ontology and graph; a logic
  review of the seams: ontology evidence anchors across a ledger rebuild, a reviewer decision, and
  a correction; concept-id stability under a parameter or engine change; candidate spans against
  markers; taxonomy mappings and corpus grouping against accepted reviewer decisions; the SKOS and
  graph exports and the Obsidian profiles against the export-contract boundary a consumer reads;
  and the redistribution class on every ontology and graph export path, beside the recovery seams
  record 0036 lists; integration tests for each unpinned seam, extending the synthetic book;
  synthetic regression fixtures for the release-gate limitations (never page content); shared
  helpers and module splits inside `src/book_ocr/`. Out of scope -- re-running the pilot or the
  release review, committing any page image or recovered text, and new capability.
- Data and artifact paths: `src/book_ocr/`, `tests/recovery/`, and the audit's task record.
- Execution path: CPU-only inside `make ci`, plus one repeat of the release profile and the
  ontology build over the target scan under `$DATA_DIR` for the release-scale seams.
- Acceptance gates: `make ci` green; the map covers every property and evaluation clause of rows 3
  and 4; each new integration test is shown once in the record to fail with its seam broken on
  purpose; every finding is fixed, routed to a task in the owning group, or sent through the spec
  lifecycle, and listed in the record.
- Documentation target: the [book recovery](current/book-recovery.md) area page and the topic
  pages whose behavior changed.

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
  A finding inside loc-lm-bench is reported to its owner and recorded, never patched here.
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
- Requires: `book-knowledge-graph-export`
- Dependencies: The [package contract](../design/kn-event-horizon.md#package-contract) and KN's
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
  records that class in the manifest and every document; markers stay marker tokens; the fixture
  reads without private names.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).

#### book-kn-consumer-acceptance

The package contract is only proven when KN Event Horizon imports it through its own reviewed
source path at a pinned release, and that check belongs to neither repository alone.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Requires: `book-kn-knowledge-package`, `book-ocr-knowledge-release`
- Dependencies: The KN owner supplies a revision that pins the knowledge release in its lockfile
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
- Data and artifact paths: the knowledge release wheel, the fixture package, and the KN revision's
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
- Dependencies: The knowledge release, the fixture package, and the KN revision results the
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
  knowledge release.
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

#### book-pilot-reference-transcription

The release pipeline comparison needs an independent reference. Every block on every pilot page
-- text, formula, table, figure box, caption, reading order, printed page number -- is checked
against the scan by the agent in `book-pilot-agent-block-check`. A person then reads each page
as continuous content -- passages, formulas, tables, and figures in logical order -- against the
scan, fixes what remains, and accepts it, because a reference drafted by the candidates and
accepted unread would hand the pilot to whichever candidate drafted it.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-pilot-agent-block-check`
- Dependencies: Agent support: the blind pre-draft in the logical flow, merged from at least two
  engines of the [survey shortlist](current/book-recovery/tool-selection.md#selection-for-the-pilot)
  with every disagreement flagged and no engine names, and the agent's block-level check with a
  verdict per item and field. The reference format is [quality
  metrics](current/book-recovery/quality-metrics.md). The pilot list is [page
  classes](current/book-recovery/tool-selection.md#page-classes). Human step that gates completion:
  a reviewer reads every pilot page in the worksheet's flow view against its scan, fixes the
  remaining order, split, join, and content errors, checks a seeded sample of 30 agent-confirmed
  items at block level, and records an accept per page.
- User-visible outcome: a verified reference transcription of the frozen pilot, a scored and
  selected release profile, and a mechanically validated vault and corpus from the library using
  that profile.
- Scope boundary: the agent checks every block against the scan and the reviewer checks the flow.
  Preserve the blind pre-draft, the agent check, and the review history. Count an existing page
  acceptance only if its scan and exact accepted transcription still match. Use the verified
  reference for the frozen comparison and the optional-correction decision. Republish if the
  selected profile differs from the provisional one. Keep recovered page content under `DATA_DIR`.
- Data and artifact paths: reference and run artifacts under `$DATA_DIR/book-ocr/`; checksum,
  reviewer record, library build, and selected profile beside
  `samples/<book-slug>/pilot_pages.json`.
- Execution path: review every page in the worksheet's flow view (`make book-ocr-pilot-review`),
  validate the digest with the score command, and score the frozen candidates. Use
  `book-ocr survey pdf-score` for the saved [local PDF readings](current/book-recovery/pdf-recognition.md),
  including the RapidOCR table diagnostic. Stage the release corpus and vault through the library
  commands.
- Human step: read, correct, and accept every pilot page in the flow view; a page left unaccepted
  keeps the comparison from starting.
- Acceptance gates: `make ci` green; every pilot page carries an acceptance bound to the source and
  reference bytes; the scorer verifies the recorded digest. Report the reviewer's edits to
  agent-confirmed fields per field and the seeded sample's agreement as the agent check's error
  rate. A sample error is corrected and the agent re-checks that field on every page; a candidate
  margin smaller than the measured rate is no evidence for a selection. Report per-class margins and
  intervals against the baseline PDF lane, dangerous substitutions, and agreement with the unedited
  draft. Name candidates that win no class and keep the current profile where the comparison
  supplies no evidence of a safe improvement. Check specialist formula fidelity and table similarity
  against the selected pipeline, and report figure overlap and caption association. Count fixed
  errors and formerly correct tokens made wrong separately. Enable correction only if overall error
  falls and dangerous substitutions do not rise. Record negative decisions with reopening conditions
  in [future research](future-research.md). Before downstream review, pin the release vault, corpus
  and report with full page coverage, source provenance, and evidence of reproducible publication
  after resume for the selected profile.
- Documentation target: `docs/impl/current/book-recovery/tool-selection.md`.

#### book-review-queue-resolution

Exercise human queue decisions on a seeded sample of the release vault. The review must show
that a correction follows its source region and that remaining uncertainty stays visible.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-pilot-reference-transcription`
- Dependencies: Agent support: Draw a seeded sample across chapters and page classes. Include
  unresolved technical content and missing regions where present. Open the sample in the
  [local worksheet](current/book-recovery/uncertainty-and-review.md#local-worksheet).
  Recover a ledger anchor for a sampled missing region before saving its verdict.
  Human step that gates completion: review the seeded entries against their crops and source pages.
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

### Stage 1 PDF source ontology -- `pdf-source-ontology`

#### book-ontology-vault-review

Mechanical checks prove that the profiles parse and the links resolve. Only a person working in
Obsidian with the plugins can judge whether the concept notes, taxonomy hubs, and graph help a
reader understand the book's domain and move through it, and whether each accepted assertion
says what its cited text says.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: HUMAN-GATED
- Requires: `book-ontology-obsidian-profiles`, `book-ontology-recognition-cross-check`, `book-corpus-knowledge-graph`
- Dependencies: Agent support: An agent renders the release vault of the target scan in each
  profile, prepares a corpus vault with a second processed book, decides the cross-check
  default from the measured flags, and draws a seeded checklist of concepts, mappings, and
  flags. Human step that gates completion: the operator follows the
  [Obsidian review guide](../guide/obsidian-review.md) with the recorded plugin versions and
  records a verdict per checklist item.
- User-visible outcome: a recorded verdict that the ontology views work as navigation and audit
  tools in the operator's Obsidian, with each failed item turned into a fix under its owning task
  or a new task in this group.
- Scope boundary: in scope -- the sampled concepts and their evidence, accepted and proposed
  mappings, cross-check flags, the corpus hubs, and the plugin views named in the guide. Out of
  scope -- deciding the whole mapping queue, and any plugin feature that sends note text to a
  service.
- Data and artifact paths: the profile vaults and corpus vault under `$DATA_DIR`; the checklist,
  plugin versions, and verdicts committed under `samples/<book-slug>/` without page content.
- Execution path: the agent prepares the vaults and checklist; the operator works it in Obsidian.
- Human step: open each profile vault, work the checklist, and record a verdict per item.
- Acceptance gates: every item carries a verdict bound to the vault digests and plugin versions;
  sampled accepted assertions match their cited spans; failures route to fixes and their checks
  rerun.
- Documentation target: [Book recovery](current/book-recovery.md) and the
  [Obsidian review guide](../guide/obsidian-review.md).

### Stage 3 KN Event Horizon integration -- `kn-event-horizon-integration`

#### book-ocr-knowledge-release

KN Event Horizon pins a tagged build. The knowledge package, the ontology extensions, and their
contracts need a release that the ontology review and the package checks accepted together.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: HUMAN-GATED
- Requires: `book-ocr-first-release`, `book-ontology-vault-review`, `book-kn-knowledge-package`
- Dependencies: Agent support: An agent prepares the changelog, the version bump, the release
  checklist, and the clean-venv wheel run with the knowledge package. Human step that gates
  completion: the owner reviews the checklist and tags the release on `main`.
- User-visible outcome: a tagged version whose wheel, package schema, ontology contracts, and
  fixture package KN can pin.
- Scope boundary: the version in `pyproject.toml`, release notes, tag, and installation notes for
  the package command. KN's adoption is `book-kn-consumer-acceptance`.
- Data and artifact paths: `pyproject.toml`, the release notes, and the git tag.
- Execution path: `make quality` and the clean-venv wheel run of recovery, ontology, profiles,
  and packaging on the release commit, then the owner's tag.
- Human step: approve and push the release tag.
- Acceptance gates: `make quality` passes on the tagged commit; the wheel writes a fixture package
  whose hashes verify and whose schema matches the committed one; every acceptance it relies on
  names the same build.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.
