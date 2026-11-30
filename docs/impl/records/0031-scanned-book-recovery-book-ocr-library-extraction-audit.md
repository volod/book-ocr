# 0031 -- book-ocr-library-extraction-audit

## Work contract

```markdown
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
```

## Implementation and decisions

- Replaced copied install hints and consumer-specific operating instructions with the installed
  `book-ocr` commands. The README uses the standalone workflow. Maintainers use
  `make plan-status` in the checkout, which has the plan and its validation inputs. The wheel
  exposes one console command, `book-ocr`.
- Exposed `BOOK_OCR_PARSER` in the projection contract and retained the original import as an
  alias for the existing consumer. Documented `ITEM_KINDS`, the queue reader and path, and all
  review actions. The CLI takes a stage registry through the invocation context for run,
  preflight, resume, and status. The synthetic publication test uses this hook.
- Added public fixture functions to write a projected document from page fragments and to
  produce an orphaned reviewer decision through a real queue rebuild. Tests import planted
  data where it is defined. The one-page review fixture always writes under its supplied root.
- Shared Docling's engine-side extraction between the installed extra and the isolated launcher.
  Both paths use the same fallback order, page export, and text cleanup. Shared PDF page
  copying across the baseline, survey, and recognition stage. The marker prefix and reason
  vocabulary drive the token generator, regex, and render guards.
- Migrated all PyMuPDF imports and annotations to `pymupdf`. PDF diagnostics close the
  document and report password requirements before inspecting pages. The render identity
  still uses the binding's `VersionBind`.
- Split the 834-line survey registry by engine route and candidate family. The registry
  preserves its row order and content. `make quality-report` went from 22 to 21 production
  modules and from 14 to 15 test modules over 250 lines. The remaining sizes are a soft
  limit decision. Existing recovery modules and colocated suites can be split when work
  offers a clear functional seam. The closing implementation audit owns broader recovery
  seam review.
- The source archive omits the partial checkout test tree that setuptools previously
  collected. Both distributions carry the typed runtime, packaged worksheet assets, isolated
  runners, and public fixture builders. The installed smoke script lives in the checkout.

### Coverage exclusions

The branch coverage floor stays at 90%. These exact files run as scripts from isolated engine
interpreters. CPU tests exercise their host-side dispatch, output handling, and failure paths.

| Path under `src/book_ocr/` | Execution boundary |
| --- | --- |
| `engines/runners/paddle_blocks.py` | Recognition in the PaddleOCR environment |
| `engines/runners/rapidocr_blocks.py` | Recognition in the RapidOCR environment |
| `preprocess/runners/page_dewarp_runner.py` | Page dewarp in the light environment |
| `preprocess/runners/uvdoc_runner.py` | UVDoc in the PaddleOCR environment |
| `survey/runners/opencv_preprocess.py` | OpenCV survey smoke in the light environment |
| `survey/runners/paddle_runner.py` | PaddleOCR survey smoke in the PaddleOCR environment |
| `survey/runners/rapidocr_runner.py` | RapidOCR survey smoke in the light environment |

The shared Docling runner remains measured because the installed library imports it. The
worksheet tests drive the HTTP handler against a real review bundle through an in-memory
connection. Other added tests cover CLI paths, parser and engine failures, schema drift,
dewarp maps, optional telemetry, and model transport using synthetic responses.

## Acceptance evidence

Status: accepted on 2026-11-28. CPU only on an Intel Core 5 210H host with CPython 3.12.16
and PyMuPDF 1.28.2. The inputs were generated scans and injected OCR responses.

| Gate | Result |
| --- | --- |
| `make ci` | Passed with 492 tests, 320 source files checked by mypy, and 19 schema families with no drift |
| `make quality` | 492 tests and 90.50% branch coverage against the 90% floor, up from 84.15% with 416 tests at the pre-audit tree. Markdown lint and both builds passed |
| Render compatibility | Six pages of the same synthetic PDF under the pre-audit and audited trees produced identical cache keys and PNG digests at the same PyMuPDF version |
| Record compatibility | All 19 schema digests, the marker regex, and all 36 candidate rows and six environment rows match the pre-audit tree |
| Independent wheel smoke | `tests/wheel_smoke.py` in a fresh venv outside the checkout with Typer 0.29.3 recovered and resumed 11 pages, validated the vault, read five projected documents with three markers, and produced zero revisions on repeat projection. The CLI passed dry run, six-page run, status with one planted failure, and resume with 11 cached stage results |
| Extras | The wheel declares `docling`, `telemetry`, and `dev`. A resolver dry run selected Docling 2.154.0 with RapidOCR 3.10.0 and telemetry dependencies `nvidia-ml-py` 13.615.71 and `psutil` 7.2.2. Runtime tests use fakes for those dependencies |
| Package contents | The audited wheel held 330 files (527,150 bytes). The sdist held 336 files (397,011 bytes). Both contained all eight launcher scripts, all three worksheet assets, `py.typed`, and the fixture helpers. Both were free of checkout tests, PDF or page image files, and bytecode |

A schema, render key, pixel digest, or survey row difference at the same version would overturn
the compatibility result. A wheel that requires the consumer checkout, loses an isolated runner
or worksheet asset, or fails the clean-environment smoke would fail distribution acceptance.

## Handoff

The plan goes from eight tasks (four agent, four human) to seven (three agent, four human).
`scanned-book-recovery` remains planned pending the release gates. `book-contract-namespace`
owns the remaining schema IDs, marker spelling, stage and fake model identities, survey freeze
name, and container prefix. Consumer repository changes and real-engine requalification remain
with their coordinated tasks. Historical records retain their original commands and names.
