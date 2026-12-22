# Library Interface

Install book-ocr, call it from Python or a mounted command, and test ingestion with synthetic
scans and projected documents.
[Library interface and export contracts](../../../design/spec.md#library-interface-and-export-contracts)

## Install

The current release is `v3.1.0`:

```sh
uv pip install "book-ocr @ git+https://github.com/volod/book-ocr@v3.1.0"
```

A consumer that locks its dependencies pins the tag as a uv git source:
`book-ocr = { git = "https://github.com/volod/book-ocr", tag = "v3.1.0" }` under
`[tool.uv.sources]`. Check that `book-ocr info` reports `3.1.0` before switching a consumer.
The [release notes](../../../releases/3.1.0.md) name what changed since `3.0.0`, and the
[3.0.0 notes](../../../releases/3.0.0.md) give the contract digests and the changes a consumer
adopts from `2.0.0`. The release writes and reads only the `3.0.0` package and its
contracts, described below.

The current build installs kn-ontology transitively using the Git tag `v3.1.0`. Consumers
that import `kn_ontology` directly can use the following PEP 508 dependency.

```text
kn-ontology @ git+https://github.com/volod/kn-ontology@v3.1.0
```

uv rejects a conflicting Git reference. The tag's Python distribution reports `3.1.0`,
which is the value recorded in the knowledge package manifest.
[kn-ontology release](https://github.com/volod/kn-ontology/releases/tag/v3.1.0)

| Requirement | What it is |
| --- | --- |
| Python | 3.12 or newer |
| Runtime dependencies | `httpx`, `kn-ontology`, `numpy`, `opencv-python-headless==5.1.0.95`, `pydantic`, `pymupdf<2`, `pyyaml`, `typer` |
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
| `book_ocr.contracts.keys` | The document, part, and publication kinds, the registry snapshot (`KEYS`, `REGISTRY`), and `document_key`, which reads a [document key](corpus-projection.md#document-keys) from a file name. `registry/key-registry.json` holds the [same snapshot](knowledge-package.md#key-registry-manifest) for a consumer that does not install book-ocr |
| `book_ocr.contracts.publication`, `book_ocr.contracts.segmentation` | `PublicationHistory` (`book-ocr.publication-history` 1.0.0) and `Segmentation` (`book-ocr.segmentation` 1.0.0) |
| `book_ocr.contracts.projection` | The sidecar suffixes (`.citations.json`, `.references.json`, `.metadata.json`), `PdfCitations` and its page record, the redistribution classes, and `BOOK_OCR_PARSER` for recovered-book citations |
| `book_ocr.contracts.structure` | `ITEM_KINDS`, the technical reference kinds (figure, table, equation) |
| `book_ocr.contracts.references` | `BookReferences` (`book-ocr.references` 2.0.0) carries printed citations, index lines, and hierarchy place; a page mapped through a fitted folio is marked `fitted` |
| `book_ocr.contracts.scan_condition` | `ScanCondition` (`book-ocr.scan-condition` 2.0.0), the projection's `scan-condition-<source-sha256>.json`: each page the scan repeats with its first copy, each run of printed pages it lacks with the contents chapters inside, and the other [scan and book defects](scan-defects.md), with `DEFECT_KINDS` and `INFO_KINDS` ([fields](corpus-projection.md#scan-condition)) |
| `book_ocr.contracts.markers` | `MARKER` matches `{{book-ocr-marker:<reason>:<block-id>:<start>-<end>}}` and `MARKER_REASONS` enumerates reasons a consumer can apply in its gold-span policy |
| `book_ocr.contracts.catalog` | `read_current(record)` and the JSON Schema of every record family |

The citation sidecar is `llb.pdf-citations` 2.0.0, the shared PDF text-lane record. Its
`doc_id` is a document key when the parser is `book-ocr` and a file name otherwise. This lets
the same citation reader load page offsets from either lane. The metadata sidecar carries the
operator-declared class as `licence` for the consumer's egress gate.

## Record contracts

Every durable record a run writes is a strict, frozen pydantic model with a `schema_id` and a
`schema_version`, registered in `src/book_ocr/contracts/catalog.py`: the run configuration, stage
record, page manifest, page signals, variant manifest, page classes, pilot selection, block ledger,
correction overlay, resolved page, model corrections, reviewer decisions, review queue, quality
manifest, document structure, the four pilot-review records (review manifest, page revision, agent
check, and acceptance), the projected references, the book ontology, term candidates, reference
taxonomy mappings, the book and corpus graphs, the knowledge package and its review summary, the
publication history and segmentation, the scan condition, the shared page-citation record, the scan
comparison, merge plan, scan approval and its agent verdicts, and the document identity, content
anchors, identity declarations, and identity proposal.
Five of the 39 families come from `kn_ontology.contracts.catalog`. The package manifest is at
`3.0.0`. The ontology, taxonomy mappings, knowledge graph, corpus graph, projected references,
page-citation record, scan condition, and review queue are at `2.0.0`, and the pilot acceptance
is at `1.1.0`. All other families are at `1.0.0`. Each family has one version: the catalog, the
package reader, and a resume refuse any other.

Each schema URN is `urn:<namespace>:artifact-contract:<schema_id>:<version>`. The namespace
is the first segment of the schema ID: `book-ocr`, `kn-ontology`, or `llb` for
`llb.pdf-citations`. The ontology, mapping, and graph records carry an optional `licence`
that a run leaves absent and the knowledge package sets.
`make check-contracts` (inside `make ci`) compares generated schemas byte for byte with
`schemas/<schema_id>/<version>.schema.json`, and the key registry manifest with
`registry/key-registry.json`. `make generate-contracts` rewrites them after a deliberate change.

The rename invalidates every extraction-era run's stage keys, including render. Start a fresh
run and regenerate its exports. Resume refuses an old config, and the reuse index skips old
stage records. Consumers can adopt the public models and marker regex when they update their
dependency pin. [Namespace record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0032-scanned-book-recovery-book-contract-namespace.md)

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
| `src/book_ocr/knowledge/` | The knowledge domain: ontology adapters, apparatus readers, term candidates, taxonomy alignment, graphs, the cross-book corpus, and their vault views. `kn_ontology` reads the book through a [port](source-ontology.md#the-ontology-core-and-its-port) |
| `src/book_ocr/contracts/` | Record families, export contracts, and `catalog.py` |
| `src/book_ocr/knowledge_package/` | The knowledge package writer and its verifying reader |
| `src/book_ocr/support/` | `paths`, `fsutil`, `pdf` diagnostics, `hardware`, `telemetry`, `vram`, `ollama`, `metadata`, `markdown` anchors, `project_root` |
| `src/book_ocr/testing/` | The consumer fixtures above |
| `src/book_ocr/recovery/evaluation/compare/baseline/docling.py` | The in-process baseline PDF lane |
| `schemas/`, `registry/` | Committed JSON Schemas, and the key registry manifest |
| `make/recovery.mk`, `multiscan.mk`, `publication.mk`, `knowledge.mk`, `evaluation.mk` | The operator targets, one file per section of `make help` |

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

The measured consumer baseline pins book-ocr `v1.0.0` at `a245dc9`. The owner will verify the
3.1.0 pins in the consumer repositories after release. See the
[3.1.0 consumer checks](../../../releases/3.1.0.md#consumer-checks) and the
[1.0.0 consumer results](../../records/0074-kn-event-horizon-integration-book-ocr-release-finalization.md#consumer-migration-and-verification).

**loc-lm-bench.** The [Stage 2 consumer](../../../design/spec.md#stage-2-loc-lm-bench-integration)
mounts `book_app` as `llb book-ocr` with its data root. It uses the public recovery module
paths, `review-queue build`, and the `book-ocr.references` `1.1.0` schema. In the six-page GPU
pilot, the standalone command reused all 36 mounted stages. Both commands produced identical
projections when given the same run. The independent runs' corpus and package differences were
limited to the acquisition run ID and capture time in their governance sidecars and the
package manifest's corresponding metadata.

**KN Event Horizon.** The [Stage 3 consumer](../../../design/spec.md#stage-3-kn-event-horizon-integration)
uses book-ocr in its test extra for the fixture. Its runtime verifies the package on disk against
the eight published schema digests. The staged reader accepts the `2.0.0` manifest and resolves
the `kn-ontology.*` page locators. It reports scan defects and links each repeated page to the
first copy's evidence. The released fixture and local-only pilot both staged with page-and-span
evidence, classified reconciliation, and export audience `none`. Both repeats were
`not_modified`. The archive fixture also rebuilt with the same evidence IDs and proposal keys.

## Extraction evidence

Run `make ci` for schema drift and integration coverage, and `make quality` for the coverage
gate and distribution build. Install the wheel in a fresh environment and run
`python -I /path/to/checkout/tests/wheel_smoke.py` from an empty working directory to exercise the
installed API and CLI: recovery with an interruption and resume, review, the vault and its
validation, projection, the planted ontology and graph through the API and CLI, all four
ontology vault profiles, knowledge package validation, and the native, raster, and mixed controls
through the hybrid route, which needs Tesseract with English data on the host.
[Adoption verification](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0072-kn-ontology-extraction-book-ocr-kn-ontology-adoption.md)
[3.0.0 release build](../../records/0092-shared-key-scheme-shared-key-release.md#release-build),
[3.1.0 release checks](../../records/0093-adhoc-release-3-1-0.md#acceptance-evidence)

The `project`, `render`, and `ontology` packages export their entry points lazily: importing any
of their modules loads only what it needs. With eager exports, importing
`book_ocr.recovery.publication.projection.build` first -- the documented projection entry point --
failed in an import cycle the test suite's own import order hid. `tests/test_public_import_order.py`
imports each public entry module first in a fresh interpreter.

The baseline wheel, contract, and consumer parity measurements are recorded with their
acceptance boundaries. [Extraction record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0030-scanned-book-recovery-book-recovery-library-extraction.md)
[Extraction audit](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0031-scanned-book-recovery-book-ocr-library-extraction-audit.md)
