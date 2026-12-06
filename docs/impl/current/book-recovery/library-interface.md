# Library Interface

Install book-ocr, call it from Python or a mounted command, and test ingestion with synthetic
scans and projected documents.
[Library interface and export contracts](../../../design/spec.md#library-interface-and-export-contracts)

## Install

```sh
uv pip install "book-ocr @ git+https://github.com/volod/book-ocr@v1.0.0rc1"
```

A consumer that locks its dependencies pins the tag as a uv git source:
`book-ocr = { git = "https://github.com/volod/book-ocr", tag = "v1.0.0rc1" }` under
`[tool.uv.sources]`. The release candidate `1.0.0rc1` is the build the Stage 2 and Stage 3
consumers verify against; it carries no reviewer verdict. What it holds, the contract digests a
consumer pins, and the changes from the pre-release `main` are in its
[release notes](../../../releases/1.0.0rc1.md).

| Requirement | What it is |
| --- | --- |
| Python | 3.12 or newer |
| Runtime dependencies | `httpx`, `numpy`, `opencv-python-headless==5.1.0.95`, `pydantic`, `pymupdf<2`, `pyyaml`, `typer` |
| `book-ocr[docling]` | Docling in-process, for the baseline PDF lane; without it the lane runs in the isolated `book-docling` environment |
| `book-ocr[telemetry]` | `nvidia-ml-py` and `psutil`: peak RAM and VRAM readings for the survey and the engine lease |

The OpenCV pin keeps variant pixels reproducible across consumer lockfiles. PDF readers import
`pymupdf`. The render tool identity consists of `pymupdf` and its binding version
(`VersionBind`). Updating the binding version changes the render key. Isolated recognition
engines install through `book-ocr survey install` under `$DATA_DIR/venvs/book-<env>/`.
[Tool selection](tool-selection.md)

The wheel and source distribution include the typed package, the worksheet assets, the scripts
invoked in isolated engine environments, and the public synthetic fixtures. Repository tests and
development commands are available from a checkout. Published schema files live in `schemas/`
in the repository and are also generated at runtime by `contracts.catalog.schema_exports()`.

## Python API

| Call | Module | What it does |
| --- | --- | --- |
| `check_request(request, registry=...)` | `book_ocr.recovery.pipeline.runner` | Run preflight without writing a run |
| `start_run(request, out_root, registry)` | `book_ocr.recovery.pipeline.runner` | Inventory a scanned PDF and run the configured stages page by page |
| `resume_run(run_dir, registry=...)` | `book_ocr.recovery.pipeline.runner` | Continue a run without repeating a completed stage |
| `build_review_queue(run_dir)` | `book_ocr.recovery.review.build` | Markers, crops, the quality manifest, and the review queue |
| `queue_path(run_dir)`, `read_queue(path)` | `book_ocr.recovery.review.io` | Locate and read the validated queue |
| `apply_review_decision(queue_path, index, action)` | `book_ocr.recovery.review.decide` | Write and return the updated queue and persist the reviewer edit |
| `build_structure(run_dir)` | `book_ocr.recovery.document.structure.build` | Printed pages, hierarchy, and the numbering inventory |
| `build_vault(run_dir, RenderOptions(...))` | `book_ocr.recovery.publication.vault` | The Obsidian reading vault. Set `ontology_profile=OntologyProfile.CORE` or another [profile](structure-and-rendering.md#obsidian-ontology-profiles) to add metadata. |
| `validate_book(vault, run_dir)` | `book_ocr.recovery.publication.validate.check` | The mechanical vault check and the processing report |
| `project_corpus(run_dir, out, licence, ...)` | `book_ocr.recovery.publication.projection.build` | The retrieval corpus and its sidecars |
| `build_ontology(run_dir, ...)`, `write_ontology(record, path)`, `ontology_json(record)` | `book_ocr.knowledge` | The source-grounded ontology record ([source ontology](source-ontology.md)) |
| `build_knowledge_graph(run_dir, ...)`, `write_knowledge_graph(record, directory)`, `graph_json(record)`, `skos_turtle(record)` | `book_ocr.knowledge` | Build the [knowledge graph](source-ontology.md#knowledge-graph-export) and publish or serialize its JSON and Turtle. The writer returns the two paths in that order. |
| `build_corpus(vaults, output, decisions=...)` | `book_ocr.knowledge.corpus.build` | Publish the [cross-book Obsidian vault](source-ontology.md#cross-book-corpus-graph) and return its graph record |
| `validate_corpus(root)` | `book_ocr.knowledge.corpus.validate` | Check the groupings, hub notes, links, and nested reading vaults |
| `write_package(run_dir, out, licence, ...)`, `read_package(path)`, `verify_package(path)` | `book_ocr.knowledge_package` | Write the [knowledge package](knowledge-package.md) as a directory or ZIP, and verify one against its manifest |
| `align_taxonomy(run_dir, manifests=(), output=None)`, `taxonomy_json(record)` | `book_ocr.knowledge` | Pin schemes and publish [reference taxonomy mappings](source-ontology.md#reference-taxonomy-alignment) with their review state |
| `build_term_candidates(run_dir, ...)`, `CandidateConfig`, `write_term_candidates(record, path)`, `term_candidates_json(record)` | `book_ocr.knowledge` | Typed review proposals from resolved text ([term and entity candidates](source-ontology.md#term-and-entity-candidates)) |

`start_run`, `check_request`, and `resume_run` refuse a profile with a GPU engine on a host whose
NVIDIA GPU is unusable, as `BookRunError`. A run stopped during execution raises
`book_ocr.support.gpu.GpuRequirementError`, whose message names the run directory to resume.
An unattended consumer treats it as a host fault, not a book fault.
[GPU requirement](pipeline-and-resume.md#gpu-requirement)

The action strings are exported from `book_ocr.recovery.review.constants` as `ACCEPT_RAW`,
`ACCEPT_CANDIDATE`, `ENTER_TEXT`, `MARK_ILLEGIBLE`, and `CLEAR_DECISION`. Pass typed text as
`f"{ENTER_TEXT}:{replacement}"`. `DECISION_TOKENS` lists the four recorded verdicts. Clearing a
decision is an action that removes the recorded verdict.

Every call takes explicit paths. Only a default falls back to the data root:
`book_ocr.support.paths.resolve_data_dir` reads an explicit value, else `DATA_DIR`, else `.data`,
and resolves a relative value against the working directory. The package ships `py.typed`.

## Commands

`book-ocr` is one Typer application, `book_ocr.cli.book_app`: `run`, `status`, `engines`,
`score`, `compare`, `pilot-select`, `pilot-run`, `pilot-review`, `review-queue`, `structure`,
`render`, `ontology`, `term-candidates`, `align-taxonomy`, `knowledge-graph`, `corpus-graph`,
`validate`, `validate-corpus`,
`project`, `package`, `validate-package`, `survey`, and `info`.
`python -m book_ocr` is the same command.
`LOG_LEVEL=debug` shows per-stage events. A consumer mounts the same app under its own CLI:

```python
app.add_typer(book_app, name="book-ocr", callback=set_data_dir, help=book_app.info.help)
```

The production callback sets `DATA_DIR` to the consumer's data root. The checkout Make targets
resolve `.env` and `DATA_DIR` before calling the command. [Usage guide](../../../guide/usage.md)

`review-queue build` builds the queue.
`review-queue open` serves the standalone browser worksheet.
[Review queue usage](../../../guide/usage.md#review-queue)

For a mounted CLI test, call `book_ocr.cli.context.set_stage_registry(ctx, registry)` in a parent
or mount callback. The registry is scoped to that invocation and used by `run`, `run --resume`,
their dry runs, and `status`. Pass the same registry to the Python API when mixing CLI and API in a
test. Standalone invocations use the built-in registry.

## Export contracts

These modules provide the data a consumer reads when ingesting a projection.

| Module | What a consumer reads |
| --- | --- |
| `book_ocr.contracts.projection` | The sidecar suffixes (`.citations.json`, `.references.json`, `.metadata.json`), `PdfCitations` and its page record, the redistribution classes, and `BOOK_OCR_PARSER` for recovered-book citations |
| `book_ocr.contracts.structure` | `ITEM_KINDS`, the technical reference kinds (figure, table, equation) |
| `book_ocr.contracts.references` | `BookReferences` (`book-ocr.references` 1.1.0) carries printed citations, index lines, and hierarchy place; a page mapped through a fitted folio is marked `fitted` |
| `book_ocr.contracts.scan_condition` | `ScanCondition` (`book-ocr.scan-condition` 1.0.0), the projection's `scan-condition-<source-sha256>.json`: each page the scan repeats with its first copy, each run of printed pages it lacks with the contents chapters inside, and the other [scan and book defects](scan-defects.md), with `DEFECT_KINDS` and `INFO_KINDS` ([fields](corpus-projection.md#scan-condition)) |
| `book_ocr.contracts.markers` | `MARKER` matches `{{book-ocr-marker:<reason>:<block-id>:<start>-<end>}}` and `MARKER_REASONS` enumerates reasons a consumer can apply in its gold-span policy |
| `book_ocr.contracts.catalog` | `read_current(record)` and the JSON Schema of every record family |

The citation sidecar keeps `llb.pdf-citations` 1.0.0, the shared PDF text-lane record. This lets
the same citation reader load page offsets from either lane. The metadata sidecar carries the
operator-declared class as `licence` for the consumer's egress gate.

## Record contracts

Every durable record a run writes is a strict, frozen pydantic model with a `schema_id` and a
`schema_version`, registered in `src/book_ocr/contracts/catalog.py`: the run configuration, stage
record, page manifest, page signals, variant manifest, page classes, pilot selection, block
ledger, correction overlay, resolved page, model corrections, reviewer decisions, review queue,
quality manifest, document structure, the four pilot-review records (review manifest, page
revision, agent check, and acceptance), the projected references, the book ontology,
`BookTermCandidates`, `BookTaxonomyMappings`, `BookKnowledgeGraph`
(`book-ocr.knowledge-graph`), `CorpusKnowledgeGraph` (`book-ocr.corpus-graph`), the knowledge
package's `KnowledgePackageManifest` (`book-ocr.knowledge-package`) and `BookReviewSummary`
(`book-ocr.review-summary`), the projection's `ScanCondition` (`book-ocr.scan-condition`), and
the shared page-citation record `PdfCitations`. All 29 families are at `1.0.0` except the pilot
acceptance at `1.1.0`, which binds the agent check each page carried when it was accepted, and
the knowledge package at `1.1.0`, which added the scan-condition member
([record 0061](../../records/0061-kn-event-horizon-integration-book-package-scan-defects.md)),
and the references, ontology, and knowledge graph at `1.1.0`, whose index pages and locators
carry `fitted`
([record 0066](../../records/0066-pdf-source-ontology-book-concept-locator-navigation.md)).
28 use IDs of the form `book-ocr.<family>` and schema URNs of the form
`urn:book-ocr:artifact-contract:<schema_id>:<version>`; the citation record keeps
its shared ID `llb.pdf-citations` and the URN namespace of that ID,
`urn:llb:artifact-contract:llb.pdf-citations:1.0.0`, so a package manifest can name the digest
of its published schema. The ontology, mapping, and graph records carry an optional `licence`
that a run leaves absent and the knowledge package sets.
`make check-contracts` (inside `make ci`) compares generated schemas byte for byte with
`schemas/<schema_id>/<version>.schema.json`. `make generate-contracts` rewrites them after a
deliberate change.

The rename invalidates every extraction-era run's stage keys, including render. Start a fresh
run and regenerate its exports. Resume refuses an old config, and the reuse index skips old
stage records. Consumers can adopt the public models and marker regex when they update their
dependency pin. [Namespace record](../../records/0032-scanned-book-recovery-book-contract-namespace.md)

## Test fixtures for consumers

These installed fixtures generate synthetic data on the CPU.

| Module under `book_ocr.testing` | Entry points |
| --- | --- |
| `scan` | `make_scan` writes a six-page test PDF with a planted caption on one page |
| `synthetic_book` | `write_scan`, `make_registry`, `stage_specs`, and `begin` exercise an 11-page recovery with a planted failure and an open dispute |
| `synthetic_pages` | Ground-truth constants and `Plant`, `line`, and `folio` for extending the synthetic book |
| `project_sample` | `sample_run` writes a finished three-page run for projection |
| `projected` | `write_projected_document` writes Markdown with citation, reference, and metadata sidecars from `PageFragment` records that specify page, block ID, text, and preceding whitespace. `source` and `source_sha256` bind the document to a source PDF as a real projection is bound to its scan, so a consumer can pair it with its own conversion of that PDF |
| `flow_pilot` | `planted_run` reads the three planted flow pages with a layout engine, a line engine, or a layout engine with one planted split, join, or swap; `write_pilot` freezes them as a pilot and `write_truth` writes their true flow as a version 2 reference |
| `taxonomy_scheme` | `planted_schemes` writes checksum-pinned Turtle and CSV manifests for the planted ontology book. |
| `ontology_pages` | `ontology_pdf`, `ontology_run`, and `ontology_registry` read a six-page planted book with a chapter, glossary, index, acronym list, and nomenclature. The module includes accepted ontology gold. `tests/knowledge/candidates/test_candidates.py` has the candidate gold. |
| `knowledge_package` | `write_fixture_package` writes the planted ontology book's [knowledge package](knowledge-package.md) as a ZIP or directory; `planted_package_run` returns the recovered, aligned, and queued run behind it |
| `scan_condition_pages` | `condition_run` recovers, structures, and queues a sixteen-page planted book whose scan repeats five pages (PDF 7-11 repeat PDF 2-6) and lacks printed pp. 6-8, with chapter 3 inside the gap; `write_condition_package` packages it; `REPEATED`, `GAP_PDF`, `GAP_BEFORE_PDF`, `GAP_PRINTED`, `GAP_CHAPTER`, and `GAP_CHAPTER_PRINTED` are what its scan-condition record must name |
| `review_run` | `write_run` writes a one-page run for queue building. `write_orphaned_queue` records a decision and rebuilds the page, then returns the queue path containing the orphaned decision |

## Where it lives

| Path | Role |
| --- | --- |
| `src/book_ocr/cli/` | `book_app`, one module per command grouped by domain, and the console-script runtime |
| `src/book_ocr/recovery/` | The recovery domain: `pipeline` (the runner), `stages`, `preprocess`, `recognition`, `ledger`, `correct`, `resolve`, `document`, `review`, `evaluation`, and `publication` (vault, validation, projection) |
| `src/book_ocr/knowledge/` | The knowledge domain: ontology, apparatus readers, term candidates, taxonomy alignment, graphs, the cross-book corpus, and their vault views. Its source-agnostic `core` reads the book through a [port](source-ontology.md#the-ontology-core-and-its-port) |
| `src/book_ocr/contracts/` | Record families, export contracts, and `catalog.py` |
| `src/book_ocr/knowledge_package/` | The knowledge package writer and its verifying reader |
| `src/book_ocr/support/` | `paths`, `fsutil`, `pdf` diagnostics, `hardware`, `telemetry`, `vram`, `ollama`, `metadata`, `markdown` anchors, `project_root` |
| `src/book_ocr/testing/` | The consumer fixtures above |
| `src/book_ocr/recovery/evaluation/compare/baseline/docling.py` | The in-process baseline PDF lane |
| `schemas/` | Committed JSON Schemas |
| `make/recovery.mk` | The operator targets |

Tests: `tests/cli/test_cli.py`, the export-contract step of
`tests/recovery/test_synthetic_book.py`, and the schema checks in
`tests/recovery/ledger/test_block_ledger.py`, `tests/recovery/resolve/test_resolve.py`, and
`tests/recovery/document/structure/test_structure.py`. The consumer seams have their own pins:
`tests/cli/test_mounted_parity.py` (a mount whose callback moves `DATA_DIR` publishes the
same run, vault, and corpus bytes as the library's own command),
`tests/recovery/publication/projection/test_projection.py` (the metadata sidecar's exact keys
with a non-local `source_system`, every citation block's id, every marker row's reason, block, and offsets
against its token, and `diagnostics.source_sha256` as the source PDF's digest), and
`tests/testing/test_consumer_fixtures.py`.

## Consumer verification

loc-lm-bench is the first consumer ([Stage 2](../../../design/spec.md#stage-2-loc-lm-bench-integration)),
and it pins the release candidate `v1.0.0rc1` as its uv git source. Every `book_ocr` import it
makes is on this interface: `llb book-ocr` mounts `book_app` and adds only its data root, its
mounted parity test passes the planted engines through `cli.context.set_stage_registry`, its
artifact registry holds `book-ocr.references` with a schema byte-identical to `schemas/`, it reads
markers with `contracts.markers`, and its fixtures come from `book_ocr.testing`.

On 2026-12-02, at the tag, its book seam tests and `make ci` passed. Through the mount, the
release-candidate MinerU profile recovered six pilot pages of the target scan on the GPU. The
standalone command reused all 36 of the mounted run's stages and wrote a byte-identical corpus,
and knowledge packages written through the mount and standalone agreed in every member but the
run's metadata. The final release is re-pinned the same way; a re-pin whose results differ
reopens the check. [Consumer record](../../records/0052-loc-lm-bench-integration-book-contract-namespace.md)

KN Event Horizon is the second consumer
([Stage 3](../../../design/spec.md#stage-3-kn-event-horizon-integration)). Its `dev` extra pins
`v1.0.0rc1` as a uv git source only for `book_ocr.testing`; its runtime never imports
`book_ocr`. It reads the [knowledge package](knowledge-package.md) with its own reader, pins
every member contract digest of the release notes, and refuses any other. Its staged import,
`kn book import`, turns every document into page-and-span evidence
(`page=<n>;chars=<start>-<end>;doc=<doc-id>`, split around markers), classifies every concept,
typed term, open proposal, mapping, and relation with a reason, binds `local-only` to no export
audience, and reports an unchanged package as `not_modified` in directory or ZIP form.

On 2026-12-02, at KN revision `1ab0e55`, its book, package-reader, SATCOM, and CLI tests passed
(70), and both imports reproduced: the fixture package with 5 documents and 53 evidence spans,
and a `local-only` package of the target scan's six pilot pages with 7 documents, 80 spans, and
no refused span; each repeat was `not_modified`. KN carries the package into its raw archive and
evidence store, and checks its exports, as its own later work. A package schema or digest change
reopens this check on both sides.
[Consumer record](../../records/0056-kn-event-horizon-integration-book-kn-consumer-acceptance.md)

That check is reopened. After the candidate, the package schema moved to `1.1.0`: one
`corpus/scan-condition-<source-sha256>.json` member (`book-ocr.scan-condition`) per package joined
the manifest's contract list, and the manifest's own schema digest changed. KN's reader at `1ab0e55`
pins package version `1.0.0` and every contract digest, so it refuses a `1.1.0` package until its
plan task
[`book-package-scan-condition`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-package-scan-condition)
reads the record and re-pins the final release. Its fixture is
`book_ocr.testing.scan_condition_pages`.
[Record 0061](../../records/0061-kn-event-horizon-integration-book-package-scan-defects.md)

The Stage 3 audit maps every clause of the evaluation to a book-ocr or KN test and pins the
package against the vault, a review decision, and the run's own exports. It found that the
reader accepted a package missing a member its manifest also dropped. book-ocr now refuses that
package. KN's reader at `1ab0e55` still accepts a document without its metadata sidecar, and
that finding was reported to KN's owner.
[Audit record](../../records/0057-kn-event-horizon-integration-stage-3-implementation-audit.md)

## Extraction evidence

Run `make ci` for schema drift and integration coverage, and `make quality` for the coverage
gate and distribution build. Install the wheel in a fresh environment and run
`python -I /path/to/checkout/tests/wheel_smoke.py` from an empty working directory to exercise the
installed API and CLI: recovery with an interruption and resume, review, the vault and its
validation, projection, the planted ontology and graph through the API and the `ontology` and
`knowledge-graph` commands, and the native, raster, and mixed controls through the hybrid route
(which needs Tesseract with English data on the host). On 2026-12-01 it passed in 12.8 s with a
289 MB peak in a fresh Python 3.12 venv outside the checkout.

The `project`, `render`, and `ontology` packages export their entry points lazily: importing any
of their modules loads only what it needs. With eager exports, importing
`book_ocr.recovery.publication.projection.build` first -- the documented projection entry point --
failed in an import cycle the test suite's own import order hid. `tests/test_public_import_order.py`
imports each public entry module first in a fresh interpreter.

The baseline wheel, contract, and consumer parity measurements are recorded with their
acceptance boundaries. [Extraction record](../../records/0030-scanned-book-recovery-book-recovery-library-extraction.md)
[Extraction audit](../../records/0031-scanned-book-recovery-book-ocr-library-extraction-audit.md)
