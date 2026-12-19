# Book Recovery: Run Ledger and Resume

The skeleton every later recovery stage plugs into: one `book-ocr` run over a scanned PDF, with the
source identified by checksum, a per-page inventory, a per-page, per-stage status ledger, a
content-addressed stage cache, and a processing report. Render, signals, variants, page classes,
the recognition stages, and resolution ship on that seam, plus two deterministic stand-ins, so
resume, reuse, and failure isolation run over a real book. Operator usage:
[book-ocr guide](../../../guide/usage.md).

`make quick-start /path/to/book.pdf` runs the CUDA MinerU workflow from engine setup through
vault validation and local-only export. It pauses for the review worksheet when stdin is a
terminal and the review queue has entries. Each invocation logs to its own work directory,
writes the knowledge package beside the run there, and prints the paths to the generated
artifacts. See the [quick start](../../../../README.md#quick-start-recover-a-technical-scan).

## Where it lives

| Module | Owns |
| --- | --- |
| `src/book_ocr/recovery/pipeline/runner.py` | `start_run`, `resume_run`, `execute`: batch-major, then stage-major, walk; manifest and report after every batch and on the way out of an interrupt |
| `src/book_ocr/recovery/pipeline/stage_exec.py` | One stage on one page: skip, reuse, or execute with bounded retry; the failed and blocked outcomes |
| `src/book_ocr/recovery/pipeline/cache.py` | Cache keys, committed stage directories, the atomic `.partial` -> `<stage>` commit, debris removal, `ReuseIndex` |
| `src/book_ocr/recovery/pipeline/config.py` | `RunRequest`, `preflight` (the whole dry run), `config.json` read and write |
| `src/book_ocr/recovery/pipeline/ranges.py` | Page-range parsing, batching, page ids |
| `src/book_ocr/recovery/pipeline/source.py` | Source fingerprint (`support.fsutil.sha256_file`), the copy, symlink, and reference policies, the overlap refusal, resume verification |
| `src/book_ocr/recovery/pipeline/inventory.py` | Document diagnostics (`support.pdf.inspect_pdf`), per-page inventory, native-resolution rendering |
| `src/book_ocr/recovery/ledger/` | The page manifest projected from the stage records (`manifest.py`); block assembly is the [block ledger](block-ledger.md) |
| `src/book_ocr/recovery/pipeline/report.py`, `logs.py` | The Markdown report and the JSON-lines event log |
| `src/book_ocr/recovery/pipeline/models.py` | Stage-model availability: `ollama:<tag>` against the daemon's served tags, `fake:<name>` |
| `src/book_ocr/recovery/stages/` | The `Stage` protocol and registry, `render`, `signals`, `variants`, `classes`, `fake-preprocess`, `fake-ocr`, `hybrid`, the configured recognition stages, `correct`, and `resolve` |
| `src/book_ocr/cli/` | The `book-ocr` Typer app: `run`, `status`, `score`, `pilot-select`, `engines`, `review-queue`, `structure`, `render`, `validate`, and the rest ([library interface](library-interface.md#commands)) |
| `src/book_ocr/contracts/` (`run.py`, `blocks.py`, `preprocess.py`, `classes.py`, `resolve.py`, `review.py`, `structure.py`, `catalog.py`) | The registered families and their schema exports |
| `make/recovery.mk` | `make quick-start`, `make book-ocr`, `make book-ocr-status`, `make book-ocr-engines`, `make book-ocr-review-queue`, `make book-ocr-structure` |
| `make/publication.mk`, `make/evaluation.mk` | `make book-ocr-render` and `make book-ocr-validate`; `make book-ocr-score` and `make book-ocr-pilot-select` |

Tests: `tests/recovery/` (ranges, run, resume) and `tests/cli/test_cli.py`, over a
synthetic six-page scan built by `src/book_ocr/testing/scan.py` -- grey line patterns at
150 dpi, one landscape page, one RGB page, one landscape scan placed rotated onto a portrait page,
one page with embedded text -- so no page of a real book enters git.

## How a run decides what to do

**Walk order.** Pages go in chapter-sized batches (`--batch-pages`, default 25). Inside a batch each
stage runs over every page before the next stage starts, so a model-backed stage will load its model
once per batch rather than once per page. Concurrent GPU stages are out of scope.
A subprocess page timeout closes the recognition server before the stage retries. The retry
starts a fresh server, which the batch can reuse for subsequent pages.

**The stage seam.** A stage declares its `name`, `version`, the upstream stages it reads
(`inputs`), whether it reads the source PDF, whether it needs a model, its `tool_identity`, how it
validates parameters, and `effective_params` -- its parameters with every default and `auto`
resolved for this page. It writes files into a private work directory and never decides whether it
should run.

**The cache key** is the SHA-256 of the stage-record family ID, the stage name and version, the
tool identity, the model, the digest of the effective parameters, and the input digests. For a
stage that reads the PDF, the inputs are the source checksum and PDF page. Other stages use each
upstream stage's output digest. The `render` key is a
function of the source bytes, and a recognition key is a function of the page-image digest. A stage
whose output names the page -- the ledger, the signal file -- also includes the PDF page, so
identical images do not share that file. A value a stage derives from the page -- `render`'s native
resolution, its automatic colorspace -- is in the key. Every component is stored beside the key in
`stage.json`, so a reader can see why two records share one. `resolve` also digests the page's
reviewer decisions; that file lives outside the stage cache
([uncertainty and review](uncertainty-and-review.md)). `correct` digests the facing block on
each neighbour page, so an interior change there does not re-run this page
([evidence-constrained correction](correction.md)).

**Per page and stage**, in order:

1. An upstream stage not `done` on this page -> `blocked` (nothing runs; nothing is written).
2. A committed record under the same key whose outputs still hash to what it recorded -> skipped.
3. A record under the same key in the `--reuse-from` run -> its directory is copied in and committed
   with `reused_from` set. Engine recognition can also reuse a reading when the image and
   effective parameters, including its upright turn, match. It uses the new page's signal
   digest for the committed key, so a later resume checks the new page's full inputs.
4. Otherwise the stage runs in `pages/<pNNNN>/.<stage>.partial/`. On success the record is written
   into that directory last and the directory is renamed to `pages/<pNNNN>/<stage>/`, so a reader
   sees a whole stage or none. An `Exception` is retried up to `--max-attempts` and then committed as
   a `failed` record with the error and no outputs; it fails that page's stage, never the job.

A `BaseException` -- Ctrl-C, or the kill the interpreter never sees -- is not caught: it leaves only
the `.partial` directory, which nothing reads and the next invocation deletes before it starts.

**The ledger.** `metadata/page_manifest.json` lists every selected page with its batch, inventory,
page-image digest, and each stage's status (`done`, `failed`, `blocked`, `pending`), cache key,
attempts, error, and reuse origin, plus per-stage totals. It is rebuilt from the stage records rather
than accumulated, so `status` after a kill reports exactly what a resume will find.

**The source.** Identified by the PDF lane's SHA-256 fingerprint and opened read-only. `symlink`
(default) and `copy` place it under `source/`, the copy made read-only; `reference` records only its
absolute path. A run refuses an `--out-dir` that is, or lies inside, the directory holding the
source. A resume re-hashes the stored source and any PDF given on the command line and refuses a
mismatch rather than mixing pages of two documents.

**The inventory** is what the PDF says before anything renders: page size, `/Rotate`, page-box
orientation, image count, the largest image's pixel size, its native resolution, the quarter turn
it is PLACED at, and embedded-text characters. The resolution is measured along the image's own
pixel rows through its placement matrix, not across the bounding box -- see the evidence below for
why that matters. The placement rotation says nothing about whether the printed content reads
upright; that measurement is the signals stage
([page signals and variants](page-preprocessing.md#what-is-measured)).

## Hybrid PDF recovery

The [hybrid profile](../../../../samples/hybrid-pdf/recovery.yaml) runs `render`, `signals`,
`hybrid`, `blocks`, and `resolve` through the same CLI and Python API. `signals` records each
page's orientation, which the vault's [logical content
flow](structure-and-rendering.md#logical-content-flow) reads to leave a turned page in engine
order; `hybrid` does not read it, so adding it kept every hybrid cache key. `hybrid` reads the
page's PDF paint trace and the original render. It uses painted native text with visible
contrast. Ignored, transparent, and fully covered text stays in the raw evidence. Suspect
character maps and text under later images are sent through the visible OCR route. Trusted
native lines are masked from OCR where they stand alone. In raster placements that also carry
native text, OCR can independently read the same region.

The stage runs local Tesseract on the remaining image window after background flattening and
removal of recognized grid rules. OCR word boxes are translated out of the window and through
any fallback rotation. Native boxes use the PDF crop and rotation and the exact render DPI.
`blocks` matches overlapping text by geometry, retains both raw readings, and orders the
merged regions by column and position. When they disagree on letters or technical characters,
the affected text goes through the existing review overlay. Ignored or suspect native
readings cannot become primary or register as agreement. Blank pages and unread regions keep
the same source-linked representation in the vault and corpus.

The stage commits five `reading.json` streams under `pages/<pNNNN>/hybrid/`: `native/`,
`hidden/`, `suspect/`, `ocr/`, and `visuals/`. `stage.json` records the OCR window and
error, if any. The cache keys include source identity, PDF page, render digest, DPI,
PDF and image library versions, and the Tesseract version and trained-data digests when
available. Missing OCR still yields native readings, and unrecovered visible regions carry
review markers. The profile recognizes fully ruled rectangular grids. Other tables and weak
or tightly composed visuals may require review of the original page.

Hybrid stage version 5 checks uncovered ink on pages with one raster placement covering at least
70% of the render and a paint trace consisting of the image and any ignored text. It uses glyph
sizes, aligned baselines, repeated row spacing, dot leaders, and corner or gutter geometry to
route missed print and scan-edge artifacts to the existing `unknown` blocks in the OCR stream.
It also checks for short missed lines below the figure size threshold. Candidate crops stay in
the rendered page's coordinate frame. A new run with `BOOK_REUSE_FROM` can reuse committed
renders from the previous hybrid version while rebuilding affected stage outputs.

The [hybrid task record](../../records/0034-scanned-book-recovery-book-hybrid-pdf-recovery.md)
documents the paired controls, interrupted publication, and the run on the frozen handbook pilot.
The [full hybrid runs](full-run-evidence.md#full-hybrid-cpu-run) cover all 1,067 pages of the
handbook and include the visual precision comparison.

## GPU requirement

Quick-start calls `make doctor-cuda` before downloading weights. The isolated interpreter runs
`src/book_ocr/devtools/cuda_setup.py` with the engine bin directory first on PATH. A failed
compiler, socket, driver or kernel check stops setup. The direct run and resume commands
retain their own GPU and memory gates. Run the [setup checks](../../../guide/development.md#cuda-setup)
separately before using those commands on a new host.
[Host checks and verification](../../records/0087-adhoc-cuda-setup.md)

A GPU engine fails loudly instead of reading on the CPU, as the
[specification](../../../design/spec.md#scanned-book-recovery) requires.

| Module | Owns |
| --- | --- |
| `src/book_ocr/support/gpu.py` | `probe_gpus` (the `nvidia-smi` answer or its problem), `require_gpu`, `GpuRequirementError`, and `GpuUseWatch`, which samples `nvidia-smi --query-compute-apps` while an engine runs and walks `/proc` parents to the engine's process |
| `src/book_ocr/recovery/stages/gpu.py` | Which configured stages need the GPU, the declared VRAM budget, and the preflight refusal |
| `src/book_ocr/recovery/recognition/engines/shortlist.py` | `CPU_ENGINES`: `rapidocr` reads on the CPU, and every other shortlisted adapter carries `gpu=True` |
| `src/book_ocr/recovery/recognition/engines/launch.py`, `engines/candidate.py` | The watched engine call and the stop on a CPU fallback, including an Ollama model placed without VRAM |

A stage declares GPU users through `gpu_users(spec)`. An engine stage names each selectable
engine flagged as a GPU engine or given a positive `vram_mb` budget. The correction stage names
an `ollama:` model. Preflight -- dry run, start, and resume -- refuses with
`GpuRequirementError: <users>: requires a usable NVIDIA GPU, but <problem>`. It does so when
`nvidia-smi` is missing, exits non-zero (its first message line is quoted), times out, or lists
no GPU, and when free memory is below the largest declared budget that fits the device. A caller
that passes `host_vram_mb` declares the host's GPU as well, which is how tests simulate one.

The runner repeats the availability check before every batch of a GPU stage. After a process engine
exits with output, the call must show at least one process of its tree holding GPU memory. Where the
driver lists no process at all, a device-memory rise of at least 256 MB counts instead. A served
vLLM engine cannot start without the GPU, and its container needs the NVIDIA runtime, which the
engine check already requires. A `GpuRequirementError` from a stage is not retried and is not
recorded as a failed page. The runner logs `stage_gpu_unusable` and `run_stopped`, publishes the
manifest, and re-raises with the run directory. The CLI exits `3`. The interrupted attempt is
discarded on resume. A fully cached resume of a GPU profile still needs the GPU, because the check
runs before cache lookup.

`tests/recovery/pipeline/test_gpu_requirement.py` covers the probe messages, process-tree
attribution and
the device-rise fallback, the engine flags, preflight refusal including a busy GPU, a GPU lost
between batches, a CPU fallback mid-run with resume, and the CLI exit code. With each guard
removed, its tests fail. The whole suite also passes with the probe forced to report no GPU,
which is how a CI runner without one behaves.

## Contracts

`config.json`, every `stage.json`, `pages/<pNNNN>/blocks.json`, and `metadata/page_manifest.json`
are registered families -- `book-ocr.run-config`, `book-ocr.stage-record`,
`book-ocr.block-ledger`, and `book-ocr.page-manifest`, each at `1.0.0` with no older form
(see [record contracts](library-interface.md#record-contracts)).
The stage-record family ID partitions the cache from builds made before the namespace rename.
Those runs need to be restarted from the source PDF before rebuilding their exports.
The block ledger is what a later stage reads
([block ledger](block-ledger.md)). Resolution adds `book-ocr.resolved-page`,
`book-ocr.correction-overlay`, `book-ocr.model-corrections`, and
`book-ocr.reviewer-decisions`
([uncertainty and review](uncertainty-and-review.md)). The review queue adds
`book-ocr.review-queue` and `book-ocr.quality-manifest`; that command is not a stage.
`book-ocr structure` adds `book-ocr.document-structure`; that command is not a stage either
([structure](structure-and-rendering.md)). The
processing report and the JSON-lines
log are human and diagnostic outputs and stay unregistered, as the data-prep policy does for
Markdown reports.

## Evidence

**What ran.** On 2026-11-19 on the RTX PRO 3000 Blackwell laptop host (Intel Core Ultra 7 265HX,
CPU-only for this capability: no model loaded, no GPU memory allocated), over the 1,067-page target
handbook scan (163.7 MB; every page an image, no embedded text), with the stage list `render,
fake-preprocess, fake-ocr`, default batches of 25 and the symlink policy.

- **Full run.** 3,201 page stages (1,067 x 3) completed in 49 s wall at about 0.5 GB resident
  memory, writing 0.9 GB. The mean render took 0.04 s per page. Rendering, not OCR, is all this
  measures; it says the skeleton adds no meaningful cost to a 1,000-page job.
- **A real kill.** A fresh run killed with `SIGKILL` after 12 s had committed 698 page stages
  (render through page 248) and left exactly one `.partial` directory (page 249's render). The resume
  skipped all 698, ran the remaining 2,503, deleted the partial, and its 1,067 page images were
  byte-identical to the uninterrupted run's. The log's `stage_done` events total 3,201 across both
  invocations: no stage executed twice.
- **The inventory caught a mis-measured resolution.** 1,022 pages place a portrait image upright
  (1,240 x 1,654 on all but the 1,238 x 1,592 cover); 45 (PDF pages 126-150, 152-160, 181,
  445-454) place a 1,654 x 1,240 landscape scan rotated onto the portrait page, 26 at a quarter
  turn and 19 at three quarters. The first build
  measured resolution across the bounding box and read those 45 as 200 dpi; measured along the
  placement matrix all 1,067 read 150 dpi. Sampled page 126 renders upside down, so content
  orientation cannot be read from the placement. Measuring and correcting it is the signals stage
  ([page signals and variants](page-preprocessing.md)).
- **Content addressing held.** That fix changed the `render` key of every page (its effective
  parameters now carry the resolved resolution). A run reusing the pre-fix run re-rendered all
  1,067 pages, took `fake-preprocess` and `fake-ocr` from the earlier run for the 1,022 pages whose
  image bytes did not change, and re-ran them for exactly the 45 rotated pages whose image did.
- **Failure isolation and reuse at small scale.** On PDF pages 1-40 with forced failures on page 4
  (`fake-preprocess`) and page 7 (`fake-ocr`), each failed after 2 attempts and failed only its own
  stage; page 4's `fake-ocr`, which reads only the render, completed. A fresh run with
  `--reuse-from` and one changed `fake-ocr` parameter took all 40 renders and 39 completed
  preprocess stages from the earlier run and re-ran only `fake-ocr`.

**What would overturn it.** A completed stage executing again on resume under an unchanged key; a
key that stays the same when anything its output depends on changes (the class of the resolution
bug above -- a stage that resolves a value from the page and does not return it from
`effective_params` reintroduces it); or a reader seeing a stage directory without its record.

The `make ci` gates pin each property on the synthetic scan: range refusals by name, deterministic
page and stage naming, a simulated kill mid-write that leaves only a `.partial` and is re-run alone
on resume, a forced failure that fails only its page and appears in the report, a downstream stage
blocked by its failed upstream while an unrelated sibling completes, a parameter change that re-runs
only its stage, a resolved-resolution change that re-renders, a source-checksum mismatch on resume
that refuses, and the source byte-identical after a run under all three policies.
