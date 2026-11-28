# 0030 -- book-recovery-library-extraction

## Work contract

The task was planned in loc-lm-bench, whose `scanned-book-recovery` capability this library now
owns. Its text there, verbatim (links are relative to that repository's plan):

```markdown
#### book-recovery-library-extraction

A RAG project needs the scan-to-corpus workflow as an installable recovery tool. Extract the
qualified recovery implementation and commands before requesting operator acceptance.

- Serves: `scanned-book-recovery` -- [Reusable library and release gates](../design/spec.md#reusable-library-and-release-gates)
- Agent status: CLEAR -- build and exercise the wheel in an isolated environment.
- Dependencies: the [provisional full-run qualification](current/book-recovery/full-run-evidence.md#full-provisional-run),
  the [run and resume contract](current/book-recovery/pipeline-and-resume.md),
  [review and uncertainty](current/book-recovery/uncertainty-and-review.md), and the
  [projection boundary](current/book-recovery/corpus-projection.md).
- User-visible outcome: a separately installable Python library and CLI for recovery, pilot
  and release review, validation, vault export, and corpus projection. Existing
  `llb book-ocr` commands delegate to the library. A RAG consumer needs only exported contracts
  and the public interface.
- Scope boundary: move recovery modules, contracts, and command assets behind the library
  interface. Keep OCR backends optional, caller paths explicit, and model downloads out of
  installation. Keep RAG ingestion, graph and vector indexing, and benchmark evaluation in their
  consuming project. Build locally before release and keep copyrighted scans outside the wheel.
- Data and artifact paths: a standalone package source tree and its wheel, synthetic integration
  fixtures, and release-candidate book outputs under `DATA_DIR`.
- Execution path: use a clean `uv` environment with the recovery wheel, exercise its API and CLI
  from outside the benchmark checkout, then repeat the fixture through `llb book-ocr`.
- Acceptance gates: `make ci` green; the wheel installs and runs without `llb` or benchmark
  configuration; an independent fixture consumer recovers, resumes, validates and imports
  the projected corpus; both command paths preserve artifact ids, page provenance, uncertainty,
  licence enforcement, and idempotence. An import from the benchmark into the library or an
  unexplained output difference fails the gate.
- Documentation target: `docs/impl/current/book-recovery/pipeline-and-resume.md` and the usage guide
  `docs/guides/data-prep/book-ocr.md`.
```

The owner's direction for the move: personalize this template repository first, move every
related artifact here -- code, tests, contracts, schemas, samples, current docs, records, guides --
so loc-lm-bench keeps no history of the library's development, depend on the library from
loc-lm-bench at its latest default-branch commit with no tag until a release, plan the remaining
work in both repositories including the human-assisted steps, and leave both trees uncommitted for
review.

## Implementation and decisions

**Layout.** `src/llb/prep/book/` became the package root `src/book_ocr/`;
`src/llb/core/contracts/data_prep/book*.py` became `src/book_ocr/contracts/` (`book.py` is
`run.py`, `book_<x>.py` is `<x>.py`); `src/llb/cli/book/` became `src/book_ocr/cli/`;
`tests/llb/prep/book/` became `tests/recovery/`; `samples/book_ocr/<slug>/` became
`samples/<slug>/`; the 18 run-family schemas and `llb.book-references` moved to `schemas/`;
`make/data-prep/book.mk` became `make/recovery.mk` with the same target names.

**What the library took with it.** Every import of the consumer was replaced by a module the
library owns: `support.fsutil` (atomic writes, SHA-256), `support.paths` (`DATA_DIR`, resolved
against the working directory), `support.pdf` (diagnostics), `support.hardware`,
`support.telemetry`, and `support.vram` (survey probes), `support.ollama`, `project.language`
(the script-based language guess, proven equal over U+0000-U+1FFF), and
`compare.docling_lane` (the baseline PDF lane's Docling path, returning page texts). The strict
model bases are `contracts.base` (`DataPrepRow` is `StrictRow`). The export boundary is explicit
in `contracts.projection` (sidecar suffixes, `PdfCitations`, the redistribution classes) and
`contracts.markers` (the token regex and reasons); `contracts.catalog` registers all 19 families
and exports their schemas byte-identically to the consumer's former generator.

**What stayed the consumer's.** The review workbench adapter, the printed-reference graph, the
retrieval readings, ingest, the gold-span policy, and the egress gate stay in loc-lm-bench and
import this package. Tests that exercised them moved there as consumer tests; the library's
copies keep the library half (the export contracts parse, the revision is written, the decision
writer writes).

**Identifiers kept.** Schema ids (`llb.book-ocr-*`, `llb.book-references`, `llb.pdf-citations`),
the `{{llb-marker:...}}` token, the schema URN, and the stage tool identities (`llb-book-engines 1`
and the rest) are unchanged. They enter cache keys and artifact bytes, and the gate forbids an
unexplained output difference; the rename is its own task, `book-contract-namespace`, before the
release gates pin anything.

**Dependencies.** Runtime: `httpx`, `numpy`, `opencv-python-headless==5.1.0.95` (the survey's pin,
so variant pixels do not move with a consumer's lock), `pydantic`, `pymupdf>=1.24,<2` (the render
stage imports `fitz`, which 2.x deprecates, and its version is in the render cache key), `pyyaml`,
`typer`. Extras: `docling`, `telemetry`. The package ships `py.typed`; without it the consumer's
mypy saw the library as untyped.

**CLI.** One Typer app, `book_app`; `book-ocr` adds `info` and a console runtime (`LOG_LEVEL`,
Ctrl-C, crash line). Typer 0.27 no longer depends on Click, so the runtime reads the exit status
from `SystemExit` in standalone mode and works on the consumer's Typer 0.21 too.

**Template gates.** The moved code met the template's stricter Ruff selection after about 220
automatic fixes and a few hand fixes. Typer's `typer.Option(...)` defaults are declared immutable
calls, RUF046 is disabled because numpy and OpenCV scalars are rounded too, and two files whose
content is OCR confusables ignore RUF001. mypy found 7 errors in 313 files, all fixed. One autofix
-- UP040's PEP 695 alias for `JsonObject` -- changed four exported schemas, and the drift check
caught it before anything else did.

**Docs.** The spec's scanned-book section moved here with a new subsection, *Library interface
and export contracts*, that states the consumer seam and its evaluation; the current docs moved
under `docs/impl/current/book-recovery/` with a new [library interface](../current/book-recovery/library-interface.md)
page; the retrieval and printed-reference graph readings stayed with the consumer that measured
them; the usage guide is [docs/guide/usage.md](../../guide/usage.md); records `0002`-`0029` were
renumbered in order and kept verbatim.

## Acceptance evidence

Status: accepted for the library side on 2026-11-28 against the task's declared gates (`make ci`
and the wheel, consumer, and parity checks). Two gates stay open and are owned elsewhere: the
`make quality` coverage floor (`book-ocr-library-extraction-audit`) and the consumer's lockfile
(loc-lm-bench; see Handoff).

| Gate | Result |
| --- | --- |
| `make ci` (book-ocr) | green: format, Ruff, mypy (313 files), complexity, shell lint, doc links, spec-plan, contract drift (19 families, 0 findings), 416 tests on Python 3.12 |
| Python 3.13 | the same 416 tests and mypy green in a 3.13 environment synced from the same lock |
| `make quality` | Markdown lint and build green; **coverage 84.4% against the template's 90% floor fails** -- the isolated-environment runners, the pilot worksheet server, and the Docling lane are the largest gaps. Routed to `book-ocr-library-extraction-audit`, whose gate includes `make quality`; the floor was not lowered |
| Wheel installs and runs without the consumer | a fresh 3.12 venv with only the wheel, `llb` not importable, run outside both checkouts: recover with a kill, resume, validate (no finding), project 5 documents with 3 markers, read every sidecar through the export contracts, re-project with 0 revisions; CLI dry run, run, status, and resume (11 cached) |
| Independent fixture consumer | the same script uses only `book_ocr.testing`, the public API, and the export contracts |
| Both command paths agree | loc-lm-bench's parity fixture: every byte of run, vault, and corpus identical under `llb book-ocr` and `book-ocr`, outside run id and wall-clock fields |
| Contracts unchanged | 19 schemas regenerate byte for byte from the moved models |
| No import from the benchmark | `grep` finds no `llb` import in `src/` or `tests/` |
| Licence, provenance, uncertainty, idempotence | pinned by the moved projection, publication, and review tests, and the consumer's ingest, gold-span, and export-refusal tests |

The full numbers and their reading are on the
[library interface](../current/book-recovery/library-interface.md#extraction-evidence) page.

## Handoff

Plan counts here: 1 task before (the template's `personalize-template-project`, record 0001), 8
after -- agent lane `book-ocr-library-extraction-audit`, `book-contract-namespace`,
`book-review-queue-worksheet`, and the optional `scanned-book-recovery-implementation-audit`
(moved from loc-lm-bench and rescoped); human lane `book-pilot-reference-transcription`,
`book-review-queue-resolution`, `book-vault-obsidian-acceptance` (moved), and
`book-ocr-first-release` (new). The capability `scanned-book-recovery` is registered `planned`.

The consumer's side -- the uv git source with no tag, `llb book-ocr` mounting `book_app`, the
consumer and parity tests, and the gold-set gate that reads this library's release corpus -- is
loc-lm-bench's
[library dependency](https://github.com/volod/loc-lm-bench/blob/main/docs/impl/current/book-recovery/library-dependency.md)
page. Its `uv.lock` could not name a commit of this repository until the owner pushed it; the
owner's merge and loc-lm-bench's usage audit closed that gate there.
