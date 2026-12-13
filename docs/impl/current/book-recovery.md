# Scanned Book Recovery

Recovering scanned, born-digital, and mixed PDFs into a page-and-block ledger that a reading
vault and a corpus projection both render from. See the
[Scanned book recovery specification](../../design/spec.md#scanned-book-recovery). The capability is
`shipped` in the [registry](../../design/spec.md#capability-registry). The current release is
[`v2.0.0`](../../releases/2.0.0.md). It is a library and a
standalone command; how another project installs it, mounts its commands, and reads its corpus is
the [library interface](book-recovery/library-interface.md).

What exists today is the run skeleton, page signals and variants, a class for every page and a
seeded pilot drawn from those classes, the block ledger, the resolution of each block into one
text with a correction overlay, the review queue and local worksheet for uncertain readings,
the quality harness, and the tool survey. `book-ocr` inventories a scanned PDF and renders
each page at its native resolution, measures that render, and writes only the corrections the
measurements call for
([page signals and variants](book-recovery/page-preprocessing.md)). `classes` then assigns every
page the classes it matches, and `pilot-select` draws a seeded pilot from them
([page classes](book-recovery/tool-selection.md#page-classes)). `book-ocr` drives a registry
of stages page by page with a per-page, per-stage ledger and a content-addressed stage cache,
and resumes a finished stage instead of repeating it. `layout`, `ocr`, `formula`, and `table` run a
configured engine on the original render or on a named variant. When `by_page_class` is set, the
engine follows the page's class, and the pages of a batch that share an engine run together.
The [hybrid PDF profile](book-recovery/pipeline-and-resume.md#hybrid-pdf-recovery) combines
visible native text with local OCR and recovers source-linked visual placements. A profile that
names a GPU engine [fails instead of falling back to the CPU](book-recovery/pipeline-and-resume.md#gpu-requirement).
`blocks` merges them into `pages/<pNNNN>/blocks.json`
([block ledger](book-recovery/block-ledger.md)). An optional `correct` stage, off unless
the run names it, may propose a substitution the crop supports; the guard refuses a rewrite
([evidence-constrained correction](book-recovery/correction.md)). `resolve` chooses one text
per block and records corrections in an overlay; the raw ledger stays unchanged.
`book-ocr review-queue` turns each
unresolved span, empty content block, and low-confidence reading into a marker, a crop, a manifest
row, and a workbench entry
([uncertainty and review](book-recovery/uncertainty-and-review.md)). `book-ocr survey`
installs every candidate recovery tool into its own environment and smokes it on one synthetic and
one real page. `book-ocr score` compares a raw engine, the resolved pipeline, or the
baseline PDF lane with a reference transcription
([quality metrics](book-recovery/quality-metrics.md)).
`book-ocr structure` reads the ledgers and writes the printed-page mapping, the hierarchy, and
the numbering inventory. `book-ocr render` writes the Obsidian vault from that file in the
book's logical content flow, links each citation the structure names uniquely, and
`book-ocr validate` checks it
([structure and the reading vault](book-recovery/structure-and-rendering.md)).
`book-ocr project` writes the retrieval corpus from the same ledger
([corpus projection](book-recovery/corpus-projection.md)). Every render, and `book-ocr ontology`,
publishes the book's source-grounded concepts, aliases, and relationships from that corpus text,
with a concept note per concept in the vault
([source ontology](book-recovery/source-ontology.md)). `book-ocr term-candidates` and
the vault expose [typed term proposals](book-recovery/source-ontology.md#term-and-entity-candidates)
with the resolved span for each occurrence. `book-ocr align-taxonomy` proposes mappings to
checksum-pinned SKOS or CSV reference schemes for the worksheet and vault.
[Reference taxonomy alignment](book-recovery/source-ontology.md#reference-taxonomy-alignment)
`book-ocr knowledge-graph` exports evidenced nodes and edges and a native SKOS scheme.
[Knowledge graph export](book-recovery/source-ontology.md#knowledge-graph-export)
`book-ocr corpus-graph` nests multiple reading vaults and links reviewed cross-book concepts to
each book's evidence. `book-ocr validate-corpus` checks the graph, hubs, and nested vaults.
[Cross-book corpus graph](book-recovery/source-ontology.md#cross-book-corpus-graph)
The knowledge domain builds all of these from a self-contained
[ontology core](book-recovery/source-ontology.md#the-ontology-core-and-its-port) that reads the
book through a port of evidence source, vault conventions, and review store; recovery reaches the
domain only through its public entry points.
The generated books in CI exercise
vault publication, recovery from interruption, the export contracts, a reviewer revision, and
the link from a projected block to the cited scan region
([full-run rehearsal](book-recovery/full-run-evidence.md)). Operator usage is
the [book-ocr guide](../../guide/usage.md), and reading the vault in Obsidian is the
[Obsidian review guide](../../guide/obsidian-review.md). The pre-release
[implementation audit](../records/0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md)
maps every property and registry clause of this capability to the tests that pin it. Its second
pass re-audits the version 5 hybrid route and pins its unread-region markers in the corpus. The
[Stage 1 pre-release audit](../records/0049-pdf-source-ontology-stage-1-implementation-audit.md)
extends that map to the source ontology and knowledge graph, benchmarks the MinerU release
candidate on the frozen pilot and the whole target scan, and records the fixes it made: MinerU's
nested index lines, folios on a scan whose text block drifts or whose pages repeat or go
missing, upside-down pages read upright, the page image a PDF-reading engine receives, stable
ontology proposal ids, the scorer's speed, and an import cycle the installed wheel hit.
Two or more scans of one edition can be compared page by page, merged into one run from the best
page of each, and approved with a recorded verdict
([multi-scan recovery](book-recovery/multi-scan.md)).
A recovered result is identified by a short citation of its book, built from the front matter
it shows and a text key that two scans of one edition share
([document citation](book-recovery/citation.md)).
The [Stage 4 implementation audit](../records/0073-kn-ontology-extraction-stage-4-implementation-audit.md)
maps the extraction to its tests, including the book adapters, contract identity, package
verification, and installation through the published dependency.

| Page | What it answers |
| --- | --- |
| [Library interface](book-recovery/library-interface.md) | Installing the wheel, the Python API, the mountable `book-ocr` command, the export and record contracts with their schemas, the consumer test fixtures, and the extraction evidence |
| [Run ledger and resume](book-recovery/pipeline-and-resume.md) | The run directory, the stage seam, cache keys and atomic commits, failure isolation, source policy, the page inventory, and the full-book kill-and-resume evidence |
| [Page signals and variants](book-recovery/page-preprocessing.md) | The per-page signal vector, the corrections those signals call for, the guards that refuse a damaged page, and the map that puts an engine box back on the original render |
| [Block ledger](book-recovery/block-ledger.md) | The page block contract, reading order, the engine adapter seam, reconciliation, and how a stage selects an engine |
| [Evidence-constrained correction](book-recovery/correction.md) | The optional `correct` stage: a local model proposes substitutions, a mechanical guard admits or refuses them, and a refusal becomes an uncertainty marker |
| [Uncertainty and review](book-recovery/uncertainty-and-review.md) | The resolved text of each block, the correction overlay, what a formula or table publishes while a value is open, the uncertainty markers, and the review queue |
| [Tool selection](book-recovery/tool-selection.md) | Which dewarp, layout, OCR, formula, table, converter, and vision-model candidates install and run on this host, and the page classes a pilot is drawn from: the per-stage shortlist with version, licence, VRAM and RAM, install route, and one-page smoke result; what was not installed and why. The pilot comparison scores accepted pages and writes the book-ocr config; the handbook winner waits on the accepted reference |
| [Quality metrics](book-recovery/quality-metrics.md) | The reference format and the per-page, per-class score of a raw engine, the resolved pipeline, and the baseline PDF lane: character and word error, dangerous substitutions kept apart, abstentions, formula fidelity, tables, figures, captions, reading order, and the printed page |
| [Structure and the reading vault](book-recovery/structure-and-rendering.md) | The printed-page mapping, the hierarchy, the running headers, the figure, table, and equation inventory, the Obsidian vault rendered from them, the cross-reference links, and the mechanical check of that vault |
| [Scan and book defects](book-recovery/scan-defects.md) | Duplicate, missing, out-of-order, blank, dark, partial, and turned pages, skipped printed numbers, unrecognized chapters, and headings out of section order: how each is found and the callout and Pages row a reader sees, plus the cases designed but not yet detected |
| [Formulas, tables, and figures](book-recovery/formulas-tables-figures.md) | Native formula and table structure on the ledger, LaTeX and equation numbers, Markdown / HTML / image tables, cell disputes, the crops kept beside an uncertain formula, and figure assets with their printed captions |
| [Source ontology](book-recovery/source-ontology.md) | Concepts, aliases, relationships, typed term proposals, reviewed reference mappings, and the JSON and SKOS graph exports, and cross-book hubs with evidence anchors |
| [Knowledge package](book-recovery/knowledge-package.md) | The one directory or ZIP a knowledge base imports: corpus, ontology, SKOS, mappings, graph, and review summary from one projection, with a manifest of member digests, the declared class on every member, deterministic bytes, and a verifying reader |
| [Corpus projection](book-recovery/corpus-projection.md) | The retrieval rendering of the same ledger: content only, page citations, the printed references, stable document ids, append-only revisions, and the operator-declared redistribution class |
| [Full-run rehearsal](book-recovery/full-run-evidence.md) | The generated book that walks every stage from the PDF through a validated vault, a projected corpus, a killed resume, and one reviewer revision, plus the provisional full run on the target scan |
| [Document citation](book-recovery/citation.md) | The citation of a recovered result: the identity record, the text key and how it was tuned, the local rules and optional local model for each bibliographic field, the vault folder name, and how two results relate |
| [Multi-scan recovery](book-recovery/multi-scan.md) | Comparing recovered scans of one edition page by page with a recommendation, merging the best page of each into one run that reuses their recognition, and the assisted approval that records a verdict bound to the artifacts it judged |
