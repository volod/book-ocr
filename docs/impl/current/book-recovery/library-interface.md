# Library Interface

How a project that is not this repository uses book-ocr: what it installs, which functions and
commands it calls, which files it reads back, and how it tests its ingestion without a real scan.
The contract is [Library interface and export contracts](../../../design/spec.md#library-interface-and-export-contracts).

## Install

```sh
uv pip install "book-ocr @ git+https://github.com/volod/book-ocr"
```

A consumer that locks its dependencies names the repository as a uv git source and lets its
lockfile pin the commit; loc-lm-bench does, with no tag until the first release.

| Requirement | What it is |
| --- | --- |
| Python | 3.12 or newer |
| Runtime dependencies | `httpx`, `numpy`, `opencv-python-headless==5.1.0.95`, `pydantic`, `pymupdf<2`, `pyyaml`, `typer` |
| `book-ocr[docling]` | Docling in-process, for the baseline PDF lane; without it the lane runs in the isolated `book-docling` environment |
| `book-ocr[telemetry]` | `nvidia-ml-py` and `psutil`: peak RAM and VRAM readings for the survey and the engine lease |

OpenCV is pinned because a variant's pixels, and so its cache key, must not move with a
consumer's lock. PyMuPDF stays on 1.x because the render stage imports the `fitz` module that 2.x
deprecates; its version is part of the render stage's cache key. No engine is a dependency and
installing downloads no model: every recognition engine is installed by
`book-ocr survey install` into `$DATA_DIR/venvs/book-<env>/` ([tool selection](tool-selection.md)).

## Python API

| Call | Module | What it does |
| --- | --- | --- |
| `start_run(request, out_root, registry)` | `book_ocr.runner` | Inventory a scanned PDF and run the configured stages page by page |
| `resume_run(run_dir, registry=...)` | `book_ocr.runner` | Continue a run without repeating a completed stage |
| `build_review_queue(run_dir)` | `book_ocr.review.build` | Markers, crops, the quality manifest, and the review queue |
| `apply_review_decision(queue, index, decision)` | `book_ocr.review.decide` | The one writer of a reviewer decision; a review UI calls it |
| `build_structure(run_dir)` | `book_ocr.structure.build` | Printed pages, hierarchy, and the numbering inventory |
| `build_vault(run_dir, RenderOptions(...))` | `book_ocr.render.build` | The Obsidian reading vault |
| `validate_book(vault, run_dir)` | `book_ocr.validate.check` | The mechanical vault check and the processing report |
| `project_corpus(run_dir, out, licence, ...)` | `book_ocr.project.build` | The retrieval corpus and its sidecars |

Every call takes explicit paths. Only a default falls back to the data root:
`book_ocr.support.paths.resolve_data_dir` reads an explicit value, else `DATA_DIR`, else `.data`,
and resolves a relative value against the working directory. The package ships `py.typed`.

## Commands

`book-ocr` is one Typer application, `book_ocr.cli.book_app`: `run`, `status`, `engines`,
`score`, `compare`, `pilot-select`, `pilot-run`, `pilot-review`, `review-queue`, `structure`,
`render`, `validate`, `project`, `survey`, and `info`. `python -m book_ocr` is the same command.
`LOG_LEVEL=debug` shows per-stage events. A consumer mounts the same app under its own CLI:

```python
app.add_typer(book_app, name="book-ocr", callback=set_data_dir, help=book_app.info.help)
```

The callback may set `DATA_DIR` to the consumer's data root, and must do nothing else; the parity
fixture below holds a mount to that. In this checkout, `make book-*` runs the command with `.env`
and `DATA_DIR` resolved ([usage guide](../../../guide/usage.md)).

## Export contracts

A consumer that ingests a projection needs these modules and nothing else from the package:

| Module | What a consumer reads |
| --- | --- |
| `book_ocr.contracts.projection` | The sidecar suffixes (`.citations.json`, `.references.json`, `.metadata.json`), `PdfCitations` and its page record, and the redistribution classes |
| `book_ocr.contracts.references` | `BookReferences`: printed citations, index lines, and hierarchy place of one document |
| `book_ocr.contracts.markers` | `MARKER`, the token regex, and `MARKER_REASONS`; which reasons refuse a gold span is the consumer's policy |
| `book_ocr.contracts.catalog` | `read_current(record)` and the JSON Schema of every record family |

The citation sidecar is deliberately the page-citation record of a PDF text lane
(`llb.pdf-citations` 1.0.0), so a consumer that already cites PDF pages reads a recovered book
unchanged. The metadata sidecar carries the operator-declared class as `licence`; the projection
enforces no egress, the consumer's gate does.

## Record contracts

Every durable record a run writes is a strict, frozen pydantic model with a `schema_id` and a
`schema_version`, registered in `src/book_ocr/contracts/catalog.py`: the run configuration, stage
record, page manifest, page signals, variant manifest, page classes, pilot selection, block
ledger, correction overlay, resolved page, model corrections, reviewer decisions, review queue,
quality manifest, document structure, the three pilot-review records, and the projected
references -- 19 families, each at `1.0.0` with no older read form; a resume refuses any other.
`make check-contracts` (inside `make ci`) regenerates every JSON Schema and fails when
`schemas/<schema_id>/<version>.schema.json` differs by a byte; `make generate-contracts` rewrites
them after a deliberate change. The ids keep the `llb.` namespace the first consumer registered
them under, and so do the marker token and the stage tool identities that enter cache keys; the
[plan](../../plan.md#book-contract-namespace) holds the coordinated rename.

## Test fixtures for consumers

`book_ocr.testing` ships in the wheel so a consumer can test its ingestion against a recovered
book without a copyrighted scan: `scan.make_scan` writes a six-page image-only PDF,
`synthetic_book.write_scan`, `make_registry`, and `begin` recover an 11-page planted book with
fake engines that read back exactly (one page fails, one dispute stays open), `project_sample.
sample_run` writes a finished three-page run, and `review_run` a one-page run with a queue. None
of them downloads a model or needs a GPU.

## Where it lives

| Path | Role |
| --- | --- |
| `src/book_ocr/cli/` | `book_app`, one module per command, and the console-script runtime |
| `src/book_ocr/contracts/` | Record families, export contracts, and `catalog.py` |
| `src/book_ocr/support/` | `paths`, `fsutil`, `pdf` diagnostics, `hardware`, `telemetry`, `vram`, `ollama` |
| `src/book_ocr/testing/` | The consumer fixtures above |
| `src/book_ocr/compare/docling_lane.py` | The in-process baseline PDF lane |
| `schemas/` | Committed JSON Schemas |
| `make/recovery.mk` | The operator targets |

Tests: `tests/test_cli.py`, the export-contract step of `tests/recovery/test_synthetic_book.py`,
and the schema checks in `tests/recovery/test_block_ledger.py`, `test_resolve.py`, and
`test_structure.py`.

## Extraction evidence

On 2026-11-28, on the RTX PRO 3000 Blackwell laptop host (12 GB, Intel Core Ultra 7 265HX), CPU
only, the package was moved here from loc-lm-bench and checked in four ways.

**The wheel stands alone.** `make build` wrote a 522,676-byte wheel of 323 files: no test, no page
image, no PDF; the pilot worksheet assets, `py.typed`, and the isolated-environment runners are in
it. Installed into a fresh Python 3.12 virtualenv with nothing else -- `llb` not importable -- and
run from a directory outside both checkouts, the consumer script recovered the 11-page synthetic
book with an injected kill, resumed it, validated the vault with no finding, projected 5
documents carrying 3 marker tokens, read every sidecar back through `contracts.projection` and
`contracts.references` alone, and re-projected with 0 revisions. The installed command ran a dry
run, a six-page run with one planted stage failure, `status`, and a resume that reported 11
cached stage results, with the run under `./.data/book-ocr/`.

**The contracts did not move.** The 19 schemas copied from loc-lm-bench's export regenerated from
the moved models byte for byte. One lint autofix -- a PEP 695 `type` alias for `JsonObject` --
changed four of them to `$ref` form; the drift check caught it and the alias was restored.

**The mount adds nothing.** loc-lm-bench's parity fixture runs one planted synthetic book through
run, review queue, structure, render, validate, and project under `llb book-ocr` and under the
standalone `book-ocr`. Every file of the run, the vault, and the corpus is byte-identical once the
run id, `created_at`, `duration_s`, event timestamps, `capture_time`, and the absolute `run_dir`
are set aside; every cache key and block id agrees.

**The tests moved whole.** The book suite was 358 tests in loc-lm-bench and is 356 here; the two
that exercised loc-lm-bench's ingest and review workbench moved to its consumer tests, with the
ingest, chunk-provenance, gold-span, workbench, and export-refusal halves of seven others.

What would overturn it: a wheel that fails to import or run without a consumer installed; a
schema regenerated from these models that differs from the committed file; a parity difference
outside the listed fields.
