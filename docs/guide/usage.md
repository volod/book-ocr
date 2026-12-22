# Scanned-Book Recovery Runs (`book-ocr`)

`book-ocr` drives a scanned PDF -- a book of page photographs with no text layer -- through a
registry of recovery stages one page at a time, records every stage's outcome per page, and resumes
after an interruption without repeating a completed stage. The registry holds `render` (each page
at its scan's native resolution), `signals` and `variants` (the measurements and the corrections
they call for), `classes` (the page classes a pilot and an engine route on), the recognition
stages `layout`, `ocr`, `formula`, and `table`, the `blocks` stage that merges them, an
optional `correct` stage that proposes guarded substitutions, the `resolve` stage that
chooses one text per block, and two deterministic stand-in stages.
`book-ocr structure` then infers the printed pages and the hierarchy from those ledgers.
`book-ocr render` writes the reading vault from that structure, and `book-ocr project` the
retrieval corpus. A born-digital PDF with a text layer does not need this: a PDF text lane
(Docling, PyMuPDF) reads it directly.

What it does and why it is built this way:
[pipeline and resume](../impl/current/book-recovery/pipeline-and-resume.md).
One CI test walks a generated multi-chapter scan from the PDF through every stage, a killed
resume, vault validation, projection, and one reviewer revision --
[full-run rehearsal](../impl/current/book-recovery/full-run-evidence.md). That rehearsal uses
fake engines only; recognition quality and the target handbook are separate gates.

## Install

Inside this checkout, `make bootstrap` creates `.venv` with the `book-ocr` command, and every
`make book-*` target below runs it with `.env` and `DATA_DIR` resolved. Elsewhere, install the
package from the repository (a consuming project pins it in its own lockfile):

```sh
uv pip install "book-ocr @ git+https://github.com/volod/book-ocr"
uv pip install "book-ocr[telemetry] @ git+https://github.com/volod/book-ocr"  # RAM/VRAM readings
book-ocr --help
```

Installing downloads no model. Recognition engines live in isolated environments under
`$DATA_DIR/venvs/` ([recovery-tool survey](#recovery-tool-survey)); `DATA_DIR` defaults to `.data`
under the working directory. Without `make`, every target is the same `book-ocr <command>` with
the arguments its recipe under `make/` shows (`make help` names each section).

## Check before running

```sh
make book-ocr BOOK_PDF=<scan.pdf> BOOK_PAGES=1-40 BOOK_DRY_RUN=1
```

The dry run opens the source, prints its SHA-256, page count, and embedded-text diagnostics, parses
the page ranges, and checks every configured stage -- registered, configured after the stages it
reads, valid parameters, model available -- reporting every problem at once. It writes nothing and
exits 2 when anything is refused.

## Run

```sh
make book-ocr BOOK_PDF=<scan.pdf>                                  # every page, render only
make book-ocr BOOK_PDF=<scan.pdf> BOOK_PAGES=1-20,37,900- BOOK_BATCH_PAGES=25
make book-ocr BOOK_PDF=<scan.pdf> BOOK_CONFIG=<book-ocr.yaml>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_PDF` | The scanned source PDF | required for a new run |
| `BOOK_PAGES` | 1-based inclusive PDF pages: `N`, `N-M`, `N-` (to the end), `-M`, comma-separated | `1-` |
| `BOOK_BATCH_PAGES` | Pages per batch; each stage runs over a whole batch before the next stage | `25` |
| `BOOK_MAX_ATTEMPTS` | Attempts per page stage before it is recorded as failed | `2` |
| `BOOK_STAGES` | Comma-separated stage names, in order (replaces the config file's list) | `render` |
| `BOOK_CONFIG` | YAML or JSON with `pages`, `batch_pages`, `max_attempts`, `source_policy`, `stages`, `recognition_cross_check` | none |
| `BOOK_SOURCE_POLICY` | `symlink`, `copy` (read-only copy), or `reference` (absolute path only) | `symlink` |
| `BOOK_REUSE_FROM` | An earlier run whose stages are taken wherever the cache key matches | none |
| `BOOK_OUT_DIR` | Parent of the run directory | `$DATA_DIR/book-ocr` |
| `BOOK_DRY_RUN=1` | Validate only | off |

Page ranges are refused by name: a page before 1, a page past the last page, a reversed range, and
two parts that select the same page (`'1-5' and '4-6' overlap on pages 4-5`). The run directory may
not sit inside the directory that holds the source.

A config file gives each stage its parameters and model:

```yaml
pages: "1-120"
batch_pages: 20
stages:
  - name: render
    params: {dpi: native, colorspace: auto}
  - name: fake-ocr
    model: ollama:<vision-model-tag>
    params: {fail_pages: [7]}
```

A model is written `<backend>:<name>`: `ollama:<tag>` is checked against the running Ollama
daemon's served tags, `fake:<name>` is always present. `--stage-model <stage>=<model>` on the raw
CLI sets one without a file.

### Registered stages

| Stage | Reads | Writes | Parameters |
| --- | --- | --- | --- |
| `render` | the source page | `page.png` | `dpi`: `native` (the scan's own resolution) or an integer; `colorspace`: `auto` (grey when every image on the page is single-channel), `grey`, `rgb` |
| `signals` | `render` | `signals.json`, also published at `pages/<pNNNN>/signals.json` | none. The measured thresholds are part of the cache key, and so is the PDF page, because the file records the page id |
| `classes` | `render`, `signals` | `classes.json`, also published at `pages/<pNNNN>/classes.json` | none. The class cuts and the page's placement rotation are part of the cache key |
| `variants` | `render`, `signals` | `manifest.json` and `<name>/page.png` for each kept correction. This stage's directory is `pages/<pNNNN>/variants/` | `dewarp`: `opencv` (default), `page-dewarp`, `uvdoc`, or `auto` |
| `fake-preprocess` | `render` | `variant.json` naming the original image | `fail_pages`, `note` |
| `fake-ocr` | `render` | `text.txt`, a placeholder naming the page and image digest | `fail_pages`, `note` |
| `layout`, `ocr`, `formula`, `table` | `render`, `variants` when a non-original `variant` is named, and `classes` when `by_page_class` is set and `classes` is configured earlier | `reading.json`, that engine's blocks mapped back onto the render before the merge | `engine` (required), `variant` (`original` by default), `page_class`, `by_page_class` |
| `hybrid` | the source page and `render` | native, hidden, suspect, OCR, and visual readings, plus verified native images | `ocr_language` (default `eng`) |
| `blocks` | `render` and every recognition stage configured before it | `blocks.json`, then the same file published at `pages/<pNNNN>/blocks.json` | none. The cache key also includes the PDF page, because the ledger records the page id |
| `correct` | `render`, `blocks` | `corrections.json` in the stage directory, published at `pages/<pNNNN>/corrections.json`. Per-block replies are cached beside the stage | `primary` (required, same shape as `resolve`); `proposals`, read only for a `fake:` model. The stage is not in the default list. The model is required: `ollama:<tag>` or `fake:<name>` |
| `resolve` | `blocks`, `correct` when that stage is configured before it, and `classes` when `by_page_class` is set | `overlay.json` and `resolved.json`, published at `pages/<pNNNN>/` | `primary` (required: `stage`, `engine`, `variant`, optional `model`); `by_page_class`; `page_class` |

The two `fake-` stages recognise nothing. They exist so the run ledger, resume, reuse, and failure
handling can be driven without an engine. `fail_pages` forces a failure on the named PDF pages.

A recognition stage's `engine` is an id from `make book-ocr-engines`. `by_page_class` maps a page
class to a different id. When `classes` ran earlier, the class is that page's primary class and
the class file is an input of the engine stage, so a class change misses only the stages that
route on it. Pages in one batch that share an engine run together, so each engine opens at most
once per batch. The cache key records the engine that ran. A `page_class` set with no `classes`
stage still applies to every page. `blocks` refuses a run that configured no recognition stage.
`resolve` refuses a run that names no primary, or a primary stage that is not configured before
it. `correct` is off unless the run names it. It needs `blocks` before it, and a primary whose
stage is also configured before it. A backend other than `ollama` or `fake` is refused before
a page runs. What the guard admits is
[evidence-constrained correction](../impl/current/book-recovery/correction.md).
The rule, the overlay, and the reviewer file are
[uncertainty and review](../impl/current/book-recovery/uncertainty-and-review.md).
An engine that is not installed refuses the dry run by name (`EngineUnavailable`) and writes
nothing. What a block contains, and how two engines disagree, is
[the block ledger](../impl/current/book-recovery/block-ledger.md). The class cuts are
[page classes](../impl/current/book-recovery/tool-selection.md#page-classes).

```sh
make book-ocr-engines    # id, stages, and ready or refused for each registered engine
```

## Interrupt, resume, inspect

```sh
make book-ocr BOOK_RESUME=<run-dir>               # continue under the recorded config
make book-ocr-status BOOK_RUN=<run-dir>           # every page, every stage
make book-ocr-status BOOK_RUN=<run-dir> BOOK_SHOW=open
make book-ocr-status BOOK_RUN=<run-dir> BOOK_JSON=1
```

A resume reads `config.json` and refuses any run-shaping option beside it. It re-hashes the source
-- and `BOOK_PDF`, when given -- and refuses a mismatch. Resume and its dry run also recheck any
VRAM budget in the recorded config. Completed stages whose outputs still hash
to their record are skipped, the interrupted attempt is discarded and re-run, and failed stages are
retried. `status` reads the stage records on disk, so it is accurate even right after a kill.

For a run from before the `book-ocr` contract namespace, start again with its source PDF and
profile in a fresh run directory. Old stage keys cannot be reused.
[Record contracts](../impl/current/book-recovery/library-interface.md#record-contracts)

Exit codes: `0` when the run finished (failed pages are reported, not fatal), `2` when it was
refused before any stage ran, `3` when a GPU engine stopped the run because the GPU became
unusable or an engine read on the CPU, `130` on Ctrl-C.

### GPU engines

Every shortlisted engine except `rapidocr` runs its model on the GPU, and so does a correction
model on Ollama. A profile that names one needs a usable NVIDIA GPU. The dry run, the run, and
resume refuse it with exit code `2` when `nvidia-smi` is missing, fails, or lists no GPU. They
also refuse it when another process leaves less free memory than the profile's `vram_mb` budget.
The error names the engine and the `nvidia-smi` message. The run checks the GPU again before
each batch. After each engine call it confirms that one of the engine's processes held GPU memory,
or that Ollama placed the model in VRAM. A call that read on the CPU stops the run with exit code
`3` and a `stage_gpu_unusable` event in `logs/run.jsonl`. Committed stages are kept. Fix the
driver, the engine's Vulkan or CUDA runtime, or the process holding the GPU, then use
`make book-ocr BOOK_RESUME=<run-dir>`. A profile with only CPU engines, such as the hybrid
profile, never probes the GPU.
[GPU requirement](../impl/current/book-recovery/pipeline-and-resume.md#gpu-requirement)

### Hybrid PDF recovery

Select the [hybrid PDF profile](../../samples/hybrid-pdf/recovery.yaml) for born-digital,
image-only, and mixed PDFs. It runs `signals` before `hybrid`, so the vault knows which pages
were scanned upside down. It uses the local `tesseract` executable and language data
(`eng` in the profile). Set `hybrid.params.ocr_language` to match the source, using
Tesseract codes joined by `+` for multilingual material. `tesseract --list-langs` shows
the installed data.

```sh
make book-ocr BOOK_PDF=./book.pdf BOOK_CONFIG=samples/hybrid-pdf/recovery.yaml
make book-ocr-review-queue BOOK_RUN="$run_dir"
make book-ocr-structure BOOK_RUN="$run_dir"
make book-ocr-render BOOK_RUN="$run_dir" BOOK_PAGE_FALLBACK=1
make book-ocr-project BOOK_RUN="$run_dir" BOOK_CORPUS="$run_dir/corpus" BOOK_LICENCE=local-only
```

Set `run_dir` to the path printed by the recovery command. Use `BOOK_PAGES` to select
a subset or omit it to process every page. To use the same profile in Python, pass
`**load_request_file(profile)` to `RunRequest` along with `source` and call
`start_run` or `resume_run` as usual. The hybrid stage supplies the readings for `blocks`
in this profile. `hybrid/stage.json` records the page route, OCR window, reading counts, and
any OCR error. Native evidence remains available when Tesseract or a language pack is
missing. The review queue carries the resulting ink gaps.
[Routing and resume](../impl/current/book-recovery/pipeline-and-resume.md#hybrid-pdf-recovery)

On a page backed by a single dominant scan image, the hybrid stage checks uncovered ink for
printed lines, dot leaders, and scan-edge artifacts. These regions get unreadable markers and
source crops in the vault and review queue. Start a new run with `BOOK_REUSE_FROM="$earlier_run"`
to reuse the renders from an earlier run of the same PDF and rebuild its hybrid results.

### Provisional handbook run

The [MinerU Standard profile](../../samples/aerospace-engineering/provisional-mineru-standard.yaml)
selects the full aerospace engineering handbook in 25-page batches. Supply your local scan as
`BOOK_PDF`. The sample directory contains the OCR profile and pilot page-selection metadata. The
profile reads the original render once per page and uses the resulting positioned blocks for
recognition and resolution. With `upright: true` it reads a page the `signals` stage measured as
upside down or sideways turned upright, the same pixels, and maps the boxes back; the handbook scan
has eighteen such pages. Build the structure before the queue, so the recognition cross-check can
read the book's index. Run the dry check before starting and keep the GPU dedicated to this run. The
dry check needs access to the GPU to check its budget. The profile is provisional while the pilot
reference and release reviews are open.

```sh
make book-ocr BOOK_PDF=<scan.pdf> BOOK_CONFIG=<provisional-profile.yaml> BOOK_DRY_RUN=1
make book-ocr BOOK_PDF=<scan.pdf> BOOK_CONFIG=<provisional-profile.yaml>
# After an interruption, use the same run directory.
make book-ocr BOOK_RESUME=<run-dir>
make book-ocr-structure BOOK_RUN=<run-dir>
make book-ocr-review-queue BOOK_RUN=<run-dir>
make book-ocr-identify BOOK_RUN=<run-dir>
make book-ocr-render BOOK_RUN=<run-dir> BOOK_OUTPUT=<vault-dir> BOOK_PAGE_FALLBACK=1
make book-ocr-validate BOOK_DIR=<vault-dir> BOOK_RUN=<run-dir>
make book-ocr-project BOOK_RUN=<run-dir> BOOK_CORPUS=<corpus-dir> BOOK_LICENCE=local-only
```

Keep the handbook outputs local. The [full-run evidence](../impl/current/book-recovery/full-run-evidence.md)
records the profile, review load, and acceptance checks.

On a CUDA host, run the [CUDA variant](../../samples/aerospace-engineering/mineru-standard-cuda.yaml)
of the same profile. MinerU's bundled llama.cpp has only Vulkan and CPU backends, so this
profile reads with the same MinerU release through its vLLM engine and Torch small models on
CUDA. One vLLM server starts per batch, and every page reaches it over the loopback. vLLM compiles
its FlashInfer kernels at run time with the CUDA toolkit that `CUDA_HOME` names; a Blackwell GPU
(sm_120) needs CUDA 12.9 or newer. Install the environment and its weights once:

```sh
make book-survey-install BOOK_SURVEY_ENVS=mineru-cuda
export CUDA_HOME=/usr/local/cuda   # choose a toolkit compatible with the host compiler
make doctor-cuda
cache="$DATA_DIR/cache/book-survey"
HF_HOME="$cache/huggingface" MINERU_HOME="$cache/mineru" \
  "$DATA_DIR/venvs/book-mineru-cuda/bin/mineru-models-download" \
  --tier standard --small-backend torch --vlm-engine vllm --source huggingface
make book-ocr BOOK_PDF=<scan.pdf> BOOK_CONFIG=samples/aerospace-engineering/mineru-standard-cuda.yaml
```

If the vLLM log shows a missing `nvcc` or a FlashInfer sampler compilation error, set
`VLLM_USE_FLASHINFER_SAMPLER=0` before starting quick-start or resuming the same run. This selects
vLLM's native CUDA sampler and keeps the model on the GPU. Use the same setting for subsequent
resumes. The [development scan run](../impl/records/0084-multi-scan-recovery-multi-scan-target-run.md#cuda-quick-start)
records the compiler mismatch and the recovery probe.

[MinerU on a CUDA host](../impl/current/book-recovery/tool-selection.md#mineru-standard-on-a-cuda-host)
records how its readings compare with the selected profile's.

## Run directory

```text
$DATA_DIR/book-ocr/<run_timestamp>/
  config.json                    what the run is (book-ocr.run-config)
  source/<name>.pdf              the source, under the copy or symlink policy
  pages/<pNNNN>/<stage>/         one committed stage: outputs and stage.json
  pages/<pNNNN>/signals.json     the measured signal vector (book-ocr.page-signals)
  pages/<pNNNN>/classes.json     the classes the page matches (book-ocr.page-classes)
  pages/<pNNNN>/variants/        manifest and kept corrections (book-ocr.variant-manifest)
  pages/<pNNNN>/blocks.json      the page block ledger (book-ocr.block-ledger)
  pages/<pNNNN>/corrections.json admitted and refused model edits
  pages/<pNNNN>/overlay.json     applied and orphaned corrections (book-ocr.correction-overlay)
  pages/<pNNNN>/resolved.json    the resolved text (book-ocr.resolved-page)
  review/decisions.json          reviewer edits (book-ocr.reviewer-decisions)
  review/queue.json              uncertain spans for the workbench (book-ocr.review-queue)
  review/<block>-s<start>-<end>.png   a padded crop of one uncertain block
  pilot/selection.json           the seeded pilot (book-ocr.pilot-selection)
  metadata/page_manifest.json    per-page, per-stage ledger (book-ocr.page-manifest)
  metadata/document_structure.json  printed pages, hierarchy, numbering (book-ocr.document-structure)
  metadata/quality_manifest.json one row per uncertain span (book-ocr.quality-manifest)
  metadata/processing_report.md  run summary: stages and failed pages
  logs/run.jsonl                 one JSON event per line, appended by every invocation
```

`pNNNN` is the 1-based PDF page, zero-padded to four digits (wider for a longer document). A full
render of a 1,067-page, 150 dpi greyscale scan is about 0.9 GB.

## Review queue

`book-ocr review-queue` reads a finished run and writes a marker, a crop, a manifest row, and a
queue entry for every uncertain span, plus one entry for a page that failed terminally. A blank
page is recorded on the manifest and has no queue entry. The marker syntax, the coverage field,
and what a decision writes are
[uncertainty and review](../impl/current/book-recovery/uncertainty-and-review.md).

```sh
make book-ocr-review-queue BOOK_RUN=<run-dir>
make book-ocr-review-queue-open BOOK_RUN=<run-dir>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A finished book-ocr run. A terminal page failure is included | required |
| `BOOK_QUEUE_PORT` | Loopback port for the worksheet. Set to `0` for a free port | `8766` |
| `BOOK_QUEUE_SAMPLE` | File of sampled queue entry IDs | full queue |
| `BOOK_QUEUE_TAXONOMY` | Set to `1` to browse reference taxonomy mappings | full queue |

The build command prints kind counts and coverage counts. It exits with code 2 for an invalid
run path or an unfinished page. The standalone form is `book-ocr review-queue build <run-dir>`.

Open the URL printed by the Make target or by `book-ocr review-queue open <run-dir>`. Compare
the crop, scanned PDF page, raw reading, and candidate reading. Accept raw, accept the candidate
when available, enter one line of replacement text, or mark the span illegible. Entries for a
missing ledger block, an uncovered region, or a failed page remain visible with their source
evidence and require recovery work before a verdict can attach.

For a release sample, put each selected `entry_id` from `review/queue.json` on its own line in a
text file. Pass it with `--sample <entry-ids.txt>` or `BOOK_QUEUE_SAMPLE`. Keep the file with the
release review inputs. The worksheet follows queue order and opens at the first pending
entry in that selection. Unknown or duplicate IDs cause the open command to fail.

Stop the worksheet with Ctrl+C before resuming recovery. The open command refuses a stale queue.
If prompted, resume recovery to update the resolution, rebuild the queue, and reopen. After
reviewing, resume the run so `resolve` applies the saved decisions. Rebuild the queue, then
republish and validate the vault and corpus.

## Structure

`book-ocr structure` reads a finished ledger and writes `metadata/document_structure.json`: the
printed page of every PDF page, the hierarchy, the running headers, and the figure, table, and
equation numbers. It is not a stage. An unfinished ledger is exit code 2. A page that failed
terminally is included and contributes no lines. The command prints counts and does not print the
recovered text. What the inference keeps, and what the sample scan showed,
is [structure](../impl/current/book-recovery/structure-and-rendering.md).

Check the opening leaf in the printed-page map. A centered footer 1 can be observed before
consecutive running headers 2 and 3. A fitted number still has status `gap`.

```sh
make book-ocr-structure BOOK_RUN=<run-dir>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A book-ocr run. An unfinished ledger is refused; a terminal failure is included | required |

## Reading vault

`book-ocr render` writes an Obsidian vault from a run that already has a document structure. It
is not a stage. The default directory is `book/<book-slug>/` inside the run. A missing structure
is exit code 2. The command prints the vault path and does not print the recovered text. The
layout, the page links, and what the sample scan showed are in
[the reading vault](../impl/current/book-recovery/structure-and-rendering.md#reading-vault).
Notes follow the book's
[logical content flow](../impl/current/book-recovery/structure-and-rendering.md#logical-content-flow):
a paragraph of paragraph regions broken by a column, a page, or a figure reads as one, a turn
on pages read as OCR lines is flagged instead, and a cited table or figure follows its citing
passage. `metadata/flow.json` lists every item's fragments and flags.

```sh
make book-ocr-render BOOK_RUN=<run-dir>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A book-ocr run that already has a document structure | required |
| `BOOK_OUTPUT` | Vault directory | `vault/<slug>/` inside the run |
| `BOOK_SOURCE_POLICY` | `copy`, `symlink`, or `reference` | `symlink` |
| `BOOK_PAGE_FALLBACK` | Set to `1` to write a rendered image of each page | off |
| `BOOK_SECTION_CAP` | Resolved characters in one note. The floor is 200 | `12000` |
| `BOOK_SLUG` | Lowercase ASCII vault name | the citation's folder name |
| `BOOK_REFERENCE_GRAMMAR` | YAML grammar that replaces the handbook cues | the handbook grammar |
| `BOOK_ONTOLOGY_PROFILE` | Obsidian metadata profile, also available as `--ontology-profile` | plain vault |

The command also prints how many citations resolved, stayed ambiguous, or stayed unresolved.
A grammar file replaces the handbook cues entirely. What those cues match, and what the sample
scan showed, is in
[cross-references](../impl/current/book-recovery/structure-and-rendering.md#cross-references).
`render` then runs the vault check below. A failed check is exit code 1.

The [Obsidian review guide](obsidian-review.md) covers opening the vault and
[choosing a profile](obsidian-review.md#7-choose-a-metadata-profile). A re-render keeps the
vault's `.obsidian/` settings folder and replaces every other file.

After an interruption during publication, repeat `make book-ocr-render` with the same output
path. The renderer recovers any displaced prior vault and removes abandoned staging before
rebuilding. The fallback file is the original cached render for that PDF page.

## Source ontology

Every render also publishes the book's source-grounded ontology: `ontology/ontology.json`, a
`04_Concepts.md` hub linked from the contents, one note per concept under `concepts/`, and
`review/ontology/proposals.md` for the proposals the evidence did not settle. Concepts come from
the book's glossary and index, and relationships from glossary and index cross-references and
plain statements such as "X is a type of Y". Each concept note links its definition, aliases,
relationships, and index locators to the vault anchor of the passage that prints them. An
unresolved reading never supports a concept: fix it in the review queue and render again. A book
with neither a glossary nor an index gets no concept notes and an empty record.
`make book-ocr-ontology` writes the same record without rendering. It prints counts and no
recovered text. What it accepts and what the sample scan showed is the
[source ontology](../impl/current/book-recovery/source-ontology.md).

```sh
make book-ocr-ontology BOOK_RUN=<run-dir>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A book-ocr run that already has a document structure | required |
| `BOOK_ONTOLOGY` | Record file to write | `ontology/ontology.json` inside the run |
| `BOOK_SECTION_CAP` | The section cap of the vault and corpus, so evidence offsets agree | `12000` |
| `BOOK_SLUG` | Lowercase ASCII vault name | the citation's folder name |
| `BOOK_REFERENCE_GRAMMAR` | The grammar the vault and corpus use | the handbook grammar |

### Typed term review

Open **Term candidates** from the Concepts hub to see proposed types and their evidence links.
To write the same record without rendering, run:

```sh
make book-ocr-term-candidates BOOK_RUN=<run-dir>
```

The record goes to `ontology/term-candidates.json` inside the run. Set
`BOOK_TERM_CANDIDATES` to choose another path. Set `BOOK_CANDIDATE_CONFIG` on this target
and `book-ocr-render` to share a type filter and reference labels. See
[the candidate configuration](../impl/current/book-recovery/source-ontology.md#term-and-entity-candidates).

### Align with a reference taxonomy

Pin and checksum the local scheme inputs using the
[SKOS or CSV manifest profile](../impl/current/book-recovery/source-ontology.md#reference-taxonomy-alignment).
Add `--scheme` once per manifest. The Make target accepts one manifest through `BOOK_TAXONOMY`.

```sh
book-ocr align-taxonomy <run-dir> --scheme <scheme.yaml>
book-ocr review-queue build <run-dir>
book-ocr review-queue open <run-dir> --taxonomy
```

Accept or reject the proposed mappings in the worksheet. To review a subset, use `--sample`
with the mapping IDs in `review/queue.json`. Republish the run record using
`book-ocr align-taxonomy <run-dir>` and render the vault to publish the reviewed mappings.
Mapping decisions take effect on publication without a recovery resume.

## Export the knowledge graph

With the run's structure in place, publish `ontology/graph.json` and `ontology/book.ttl`.
Set `BOOK_GRAPH_DIR` to write both files to a different directory. Pass the same section cap,
slug, and reference grammar used by the vault and corpus so graph evidence opens there.

```sh
make book-ocr-knowledge-graph BOOK_RUN=<run-dir> BOOK_LANGUAGE=en
```

The graph includes accepted book relationships, navigation and mention edges, and mappings
whose evidence still matches a reviewer acceptance. Use the graph's evidence spans to inspect
the recovered source.
[Graph format and export options](../impl/current/book-recovery/source-ontology.md#knowledge-graph-export)

## Build a cross-book corpus

Use two or more standalone reading vaults. Render the affected book again after reviewing
its mappings, then rebuild with the full input set.

```sh
make book-ocr-corpus-graph BOOK_VAULT=<first-vault> BOOK_OTHER_VAULT=<second-vault> \
  BOOK_OUTPUT=<corpus-vault>
make book-ocr-validate-corpus BOOK_DIR=<corpus-vault>
```

Open `index.md` in the corpus vault to browse each book and its shared reference concepts.
Use `book-ocr corpus-graph` directly for more than two vaults.
[Corpus graph format and reviewer decisions](../impl/current/book-recovery/source-ontology.md#cross-book-corpus-graph)

## Recognition cross-check

Build the document structure and opt in to review flags derived from the book's lexicon.

```sh
book-ocr structure <run-dir>
book-ocr review-queue build <run-dir> --cross-check
book-ocr review-queue open <run-dir> --recognition
```

Use **Confirm error** or **Reject flag** after opening the scan evidence. Use
`--sample <file>` to review a saved list of flag IDs from the queue. The verdicts are recorded
in the run's processing report. To enable the first queue build through a profile, set
`recognition_cross_check: true`. To disable an existing queue's flags, rebuild with
`--no-cross-check`. See [flag meanings and evidence](../impl/current/book-recovery/uncertainty-and-review.md#recognition-cross-check).

For a printed typo, choose **Reject flag** after comparing the crop with the original page.
Read bound errata in their own vault section and follow the printed-page link to compare the two
passages. A separately scanned publisher addendum can use its own recovery run and page
citations. Keep its edition and publication details and cite both sources when you use a
corrected value.
[Printed typos and publisher errata](../impl/current/book-recovery/uncertainty-and-review.md#printed-typos-and-publisher-errata)

## Corpus projection

`book-ocr project` writes a retrieval corpus from a run that already has a document structure.
It is not a stage. One vault content file becomes one document: formulas as LaTeX, tables as
Markdown, and an unresolved span as a machine marker. Navigation, front matter, and page
furniture are left out. Each document gets a page-citation sidecar, a printed-reference
sidecar, and a metadata sidecar.
`BOOK_LICENCE` is required and has no default. A copyrighted scan is `local-only`. The command
prints counts and does not print the recovered text. What the files contain, and what the
sample scan showed, is [corpus projection](../impl/current/book-recovery/corpus-projection.md).

```sh
make book-ocr-project BOOK_RUN=<run-dir> BOOK_CORPUS=<corpus-dir> BOOK_LICENCE=local-only
# ingest the output with your consuming project
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A book-ocr run that already has a document structure | required |
| `BOOK_CORPUS` | The corpus directory to write | required |
| `BOOK_LICENCE` | `redistributable` or `local-only` | required |
| `BOOK_LANGUAGE` | Language recorded on every document | detected from the text |
| `BOOK_SECTION_CAP` | Packed source characters in one document. The floor is 200 | `12000` |
| `BOOK_SLUG` | Lowercase ASCII book name used in vault file paths | the citation's folder name |
| `BOOK_REFERENCE_GRAMMAR` | YAML grammar that replaces the handbook cues | the handbook grammar |

A missing structure, a missing licence, or an output that would replace the run is exit code 2.
An unchanged ledger projects to the same files. To project a corrected text into the same
directory, name the history it continues; without it the command refuses to reset what is
published:

```sh
make book-ocr-project BOOK_RUN=<run-dir> BOOK_CORPUS=<corpus-dir> BOOK_LICENCE=local-only \
  BOOK_HISTORY=<corpus-dir>/publication-history-<source-sha256>.json
```

A changed text is a new file with a new
[document key](../impl/current/book-recovery/corpus-projection.md#document-keys), and the history
names the publication it follows.

## Knowledge package

`book-ocr package` writes what a knowledge base such as KN Event Horizon imports: the corpus,
the ontology, the SKOS scheme, the taxonomy mappings, the graph, a review summary, and a
manifest that names every file by its SHA-256. Build the structure and the review queue first,
and align taxonomies if the book has reference schemes. A target ending in `.zip` writes a ZIP;
any other target writes a directory. `BOOK_LICENCE` is required, and the class is stamped on
every member. Pass the vault's section cap, slug, grammar, and term configuration so evidence
spans match the vault.

```sh
make book-ocr-package BOOK_RUN=<run-dir> BOOK_LICENCE=local-only BOOK_LANGUAGE=en
make book-ocr-validate-package BOOK_PACKAGE=<package>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A run with a document structure and a review queue | required |
| `BOOK_LICENCE` | `redistributable` or `local-only` | required |
| `BOOK_PACKAGE` | The package path; `.zip` writes a ZIP | `$DATA_DIR/book-ocr/packages/<run>.zip` |
| `BOOK_LANGUAGE` | Language of the documents and the scheme | detected from the text |
| `BOOK_SECTION_CAP`, `BOOK_SLUG`, `BOOK_REFERENCE_GRAMMAR`, `BOOK_CANDIDATE_CONFIG` | The vault's projection options | as for the vault |
| `BOOK_HISTORY` | The earlier package, or history record, this publication continues | none: a first publication |
| `BOOK_HISTORY_ID` | The name of a new independent history | `book-ocr:main` |

The command prints the package SHA-256 and, for a ZIP, the archive SHA-256. Packaging the same
run again with the same options writes nothing and reports `unchanged`. To replace a package after
a correction, name the package itself in `BOOK_HISTORY`; a build that would reset or fork its history
is refused. An interrupted package
leaves the existing target in place, and the next run discards the leftover. `validate-package`
exits 1 when a member does not match the manifest, its contract, or the declared class.
[Package format](../impl/current/book-recovery/knowledge-package.md)

## Vault check

`book-ocr validate` checks a rendered vault and writes `metadata/processing_report.md` and
`metadata/validation.json` into that vault. It also runs at the end of `render`, and at the end
of `run` or `resume` when the run already holds a vault. The report lists page status,
warnings, engines, readings, confidence buckets, the open review queue, and the pages still
open for a person. The page-class and chapter tables give selected pages and open entries,
including failed-page entries. Confidence buckets are diagnostic routing evidence. The
command prints failed checks and does not print recovered text. What the check refuses is
[vault validation](../impl/current/book-recovery/structure-and-rendering.md#vault-validation).

```sh
make book-ocr-validate BOOK_DIR=<book-dir>
make book-ocr-validate BOOK_DIR=<book-dir> BOOK_RUN=<run-dir>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_DIR` | A rendered reading vault | required |
| `BOOK_RUN` | The book-ocr run, when the vault was published outside it | the run recorded in the vault |

Exit code `0` means the vault passed. Exit code `1` means a check failed. Exit code `2` means
the directory is not a vault, or the run cannot be read.

## Identify a book

`book-ocr identify` writes the citation of a recovered result after its structure is built, and
`book-ocr identify-match` says how two or more results relate. Neither changes recovered text.
How the citation is read is [document citation](../impl/current/book-recovery/citation.md).

```sh
book-ocr identify <result>                        # rules only
book-ocr identify <result> --model <ollama-model> # a local model fills fields the rules miss
book-ocr identify-match <result-a> <result-b>
book-ocr identify <result-a> --adopt <result-b>   # take b's fields when the text matches
```

`identify` prints the citation, its level (`isbn`, `title`, `content`, or `scan`), the vault
folder name, and every rejected candidate with its reason. `identify-match` prints the relation
of each pair (`same-scan`, `same-edition`, `conflict`, `part-of`, `contains`, `other-edition`,
`same-text`, `unrelated`, or `uncertain`), the reason, the anchor Jaccard, and the shared
text-key tokens. `--adopt` refuses a result whose text is unrelated or that has no
bibliographic fields. A result is a run directory, a quick-start work directory, or a merge
output directory.

| Option | Meaning | Default |
| --- | --- | --- |
| `--language` | The book's language tag, used in an unidentified citation | detected from the script |
| `--model` | A local Ollama model; its answer is cached per model digest and page text | none |
| `--adopt` | Another result whose bibliographic fields this one takes, with `adopted` provenance | none |
| `--assist` | Also write `identity/prompt.md` and `identity/pages/` for an agent that reads page images | off |
| `--proposal` | An agent's `agent-proposal.json` to check and fold in | none |

When the scan's text cannot settle a field, ask an agent and decide each field yourself:

```sh
book-ocr identify <result> --assist                # writes <run>/identity/prompt.md
# In Claude Code: "Follow the instructions in <run>/identity/prompt.md"
book-ocr identify <result> --proposal <run>/identity/agent-proposal.json
make identify-scan <result>                        # keep, accept, correct, or clear each field
```

The prompt lists the candidate pages (the front matter and the last four PDF pages), their
images and recovered text under `identity/pages/`, and the values found so far. You can also
give the prompt and that folder to another model that reads images. The agent writes
`identity/agent-proposal.json`. `--proposal` refuses a proposal written for another candidate
set, for example after a review decision changed a candidate page; run `--assist` again then.
It also refuses a value on a page outside the set and an ISBN whose checksum fails. A value the
recovered text confirms enters the citation as `agent` evidence when its field is empty. A value
only the image shows waits for you.

`make identify-scan` shows each field with its source, page, and quoted line, the agent's
reading, and the rejected values. Answer `keep`, `accept` (the agent's value), `correct`, or
`clear`. A corrected value may name the PDF page that prints it, or no page when you looked it
up elsewhere. Your decisions go to `identity/declared.json` and survive every recomputation,
and a later `--adopt` does not replace them. book-ocr never sends a page anywhere and never
queries a catalogue.

| Variable | Meaning | Default |
| --- | --- | --- |
| `SCAN_REVIEWER` | Your name for the record | your login name |
| `SCAN_PROPOSAL` | An agent proposal elsewhere than `identity/agent-proposal.json` | none |

Exit code `0` means the decisions were recorded or nothing changed. Exit code `1` means
nothing was recorded, for example while you wait for the second opinion. Exit code `2` means
the result cannot be read.

## Several scans of one book

When you hold two or more scans of the same edition, recover each one, compare the results,
merge them if no single scan is complete and best, and record whether the final result is good
enough. How each step decides is
[multi-scan recovery](../impl/current/book-recovery/multi-scan.md).

```sh
make quick-start /path/to/scan-a.pdf      # prints .data/book-ocr/quick-start.scan-a.<id>
make quick-start /path/to/scan-b.pdf      # prints .data/book-ocr/quick-start.scan-b.<id>

make compare-scan .data/book-ocr/quick-start.scan-a.<id> .data/book-ocr/quick-start.scan-b.<id>
make merge-scan .data/book-ocr/quick-start.scan-a.<id> .data/book-ocr/quick-start.scan-b.<id>
make approve-scan .data/book-ocr/merge-scan.<id>
```

`compare-scan` prints each scan's citation, how each pair of scans relates (the relation
`identify-match` prints), one line per scan, and the recommendation. It writes
`scan-comparison.md` and `scan-comparison.json` under `$DATA_DIR/book-ocr/scan-compare-<time>/`,
or under `SCAN_OUT`. The report shows each scan's pages, pages held twice, failed, blank, dark,
partial, and turned pages, uncertain spans per thousand words, and the printed pages it lacks. It
also counts the pages only that scan holds and the pages it reads best, and lists the pages
decided by quality. A scan whose identity record is missing or stale is identified first with
the local rules, as publication does. The recommendation names any pair that is not one
edition (`other-edition` or `conflict`), and any pair the records leave `uncertain` or
`unrelated`, for you to check. A supplement scan of missing pages shares no text and reads
`unrelated`. A result is a quick-start work directory, a merge output, or a run directory.
Pass any number of results.

`merge-scan` copies the best page of each printed page into `merge-scan.<id>/source/merged.pdf`
and records where each page came from in `merge-plan.json`. It then recovers the merged PDF
under the first result's profile, reusing the readings of every input, and runs the
quick-start review, vault, corpus, and package steps on it. Put the scan you trust most first.
If it stops, run it again with `SCAN_OUT=<the printed directory>` to resume. The same command
without Make is `book-ocr scan-merge --in A --in B --out DIR`, with `--dry-run` to write only
the comparison, plan, and merged PDF. The merge refuses inputs that are not one edition: it
writes the comparison and exits `2`. If you merge them anyway, state why with
`SCAN_OVERRIDE_EDITION=<reason>` (`--override-edition <reason>`); the plan records the reason.
The merged result is identified from its own pages, and its identity record names each input's
citation in `derived_from`.

For an agent-only run, give an image-capable agent the two scan results and merged directory.
The agent compares the page images with the resolved readings. It can correct pages even
when the ordinary queue is empty. These commands use an existing merge and a proposal file
created by the agent. The first command updates that merge in place.

```bash
make agent-recheck SCAN_OUT="$merge" SCAN_EDITS="$proposal"
make approve-scan "$merge" SCAN_AGENT_ONLY=1 SCAN_SEED=184
# The agent follows runs/*/approval/prompt.md and writes approval/agent-verdicts.json.
make approve-scan "$merge" SCAN_AGENT_ONLY=1 SCAN_SEED=184
```

Use a `book-ocr.reviewer-decisions` record with `author` set to `reviewer`, an `agent:`
edit ID, `source` set to `agent:<merged source SHA-256>:<agent name>`, and visual evidence.
Copy page ID, block ID and anchor from the resolved page. Use zero-based, end-exclusive
offsets into `primary_text` and copy that exact nonempty slice to `raw_text`. Include the
corrected text in `replacement`. A corrected HTML table can supply a plain-text
`<caption>` immediately after the opening table tag. Keep proposals under the data directory.

The recheck imports the batch, resumes processing and rebuilds the publications. The agent
supplies the judgments externally. The command does not start a model. A missing or stale
verdict file leaves the prompt ready and returns nonzero. Use the same seed on both calls.
The agent checks all edited pages plus the regular sample. Only all matches and passing
checks qualify for approval. For other known defects use
`book-ocr scan-approve "$merge" --agent-only --seed 184 --hold "reason"`.
A recorded `needs-work` also returns nonzero. The files remain usable and the verdict
records the limitations. No operator answers are required.

Interactive `approve-scan` first shows the result's citation and asks whether it names the book you hold.
Answering no fails the identity check, so the result cannot be approved until you correct the
fields with `make identify-scan`. It then lists the computed checks, asks you to accept each
warning, and shows a sample
of pages, each with the paths of its page image and recovered text, and asks whether each
matches. It then offers a second opinion and records your verdict in `<run>/approval/`. For a
second opinion it writes `approval/prompt.md`. Ask Claude Code in this project to follow that
file, or give it with its files to another model that reads images. The model writes
`approval/agent-verdicts.json`. Run `approve-scan` again to fold those verdicts in. Approval is
refused while a failed check is not accepted with a reason.

| Variable | Meaning | Default |
| --- | --- | --- |
| `SCAN_OUT` | Output directory of `compare-scan` or `merge-scan`; a merge resumes in it | a new directory under `$DATA_DIR/book-ocr/` |
| `SCAN_OVERRIDE_EDITION` | Why `merge-scan` merges inputs that are not one edition | unset: such a merge is refused |
| `SCAN_SAMPLE` | Pages `approve-scan` asks about | `8` |
| `SCAN_SEED` | Sample seed | derived from the run id |
| `SCAN_REVIEWER` | Your name in the approval record | your login name |
| `SCAN_STATUS` | `1` only reports whether a current approval holds | unset |

`approve-scan` exits `0` for a recorded approval, `1` for another verdict, a deferred one, or
(with `SCAN_STATUS=1`) an approval that is missing or stale, and `2` when the result cannot be
read. An approval goes stale when its configuration, identity record, structure, quality
manifest, review queue, decisions, vault check, package, or merge plan changes.

## Pilot selection

`book-ocr pilot-select` reads a finished `classes` stage and writes a reproducible set of pages.
Each page records the class it represents and the signal values that placed it. The default is
25 pages at seed 0. A class with no qualifying page is reported by its prose name.

```sh
make book-ocr BOOK_PDF=<scan.pdf> BOOK_STAGES=render,signals,classes
make book-ocr-pilot-select BOOK_RUN=<run-dir>
make book-ocr-pilot-select BOOK_RUN=<run-dir> BOOK_PILOT_SIZE=25 BOOK_PILOT_SEED=0 \
  BOOK_PILOT_FROZEN=<frozen-pilot.json> BOOK_PILOT_OUT=<path>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A book-ocr run whose `classes` stage has finished for every configured page | required |
| `BOOK_PILOT_SIZE` | How many pages to select. A size below 20 is accepted | `25` |
| `BOOK_PILOT_SEED` | The seed that draws inside each class's strongest pages | `0` |
| `BOOK_PILOT_FROZEN` | Require the replay to match the source checksum, sampler settings, coverage and page records in this selection | unset |
| `BOOK_PILOT_OUT` | Also write the selection here. The run always keeps `pilot/selection.json` | unset |

The selector rehashes the run's source and checks that every class record names its configured PDF
page. Exit code 2 means the run could not be read, the source changed, class records were missing
or misplaced, or the replay differed from the frozen selection. These checks run before the
selection files are written. The cuts, the precedence, and the handbook list are
[page classes](../impl/current/book-recovery/tool-selection.md#page-classes).

## Pilot reading

`book-ocr pilot-run` reads a frozen pilot with the existing Docling-plus-Tesseract lane, then with
each roster engine that fits this host, one engine at a time. It reuses a classified run's
`render`, `signals`, and `classes`. A whole-page engine is called on the first recognition stage;
the later stages copy that reading. It does not score pages and it does not choose a winner.
Scoring is `book-ocr compare`, which still needs an accepted reference.

```sh
make book-ocr-pilot-run BOOK_PDF=<scan.pdf> BOOK_PILOT=<frozen-pilot.json> \
  BOOK_REUSE_FROM=<classified-run> BOOK_LANGUAGE=eng
make book-ocr-pilot-run BOOK_DRY_RUN=1 BOOK_PDF=<scan.pdf> BOOK_PILOT=<frozen-pilot.json> \
  BOOK_REUSE_FROM=<classified-run>
make book-ocr-pilot-run BOOK_RESUME=<campaign-dir>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_PDF` | The scan the frozen pilot was drawn from | required for a new run |
| `BOOK_PILOT` | Frozen pilot selection | required for a new run |
| `BOOK_REUSE_FROM` | Classified run whose render, signals, and classes are reused | unset |
| `BOOK_LANGUAGE` | OCR language recorded on the existing lane and on each recognition stage | `eng` |
| `BOOK_OUT_DIR` | Parent of the campaign directory and of each lane's run | `$DATA_DIR/book-ocr` |
| `BOOK_DRY_RUN` | Set to `1` to print the plan and write nothing | unset |
| `BOOK_RESUME` | Campaign directory to continue | unset |
| `BOOK_REFERENCE`, `BOOK_PREDRAFT`, `BOOK_ACCEPTS`, `BOOK_MANIFEST` | When all four are set, also write the compare manifest | unset |

The campaign directory holds `campaign.json`. Each fitting engine is a normal book-ocr run under
the same output root. An engine whose survey peak is above the host is listed and not started.
A lane that finishes no recognition call is `unavailable`. A lane that reads some pages and fails
others stays measured, and the failed PDF pages are named in the campaign index. Exit code 2 means
the PDF is missing, the pilot was drawn from another file, or a pending lane's dry run refused.
The decision rule is
[pilot comparison](../impl/current/book-recovery/tool-selection.md#pilot-comparison).

## Review the frozen pilot

Use two different shortlisted recognition runs on the frozen pilot, such as two complete lanes
from the [pilot campaign](#pilot-reading). Pass the run with layout and structured blocks as
`BOOK_PRIMARY` and a second reading as `BOOK_ALTERNATE`. Each run needs a completed render and
block ledger for every pilot page, and both runs must hold the same page renders. Set
`BOOK_ALTERNATE_OVERRIDE` to a subset read by the second engine on a better variant, such as
pages that needed a half-turn. When a ledger holds more than one engine, such as a hybrid run's
`tesseract` lines beside its `pdf-visual` figure boxes, name the one to read with
`BOOK_PRIMARY_ENGINE` or `BOOK_ALTERNATE_ENGINE`.

```sh
make book-ocr-pilot-prepare BOOK_PDF=<scan.pdf> BOOK_PILOT=<frozen-pilot.json> \
  BOOK_PRIMARY=<layout-run> BOOK_ALTERNATE=<second-run>
make book-ocr-pilot-review BOOK_REVIEW=<layout-run>/pilot/reference-review
```

The pre-draft of each page is a [version 2 reference
page](../impl/current/book-recovery/quality-metrics.md#version-2-the-pages-flow): its content as
the ordered items a reader meets, a passage the flow builder joins being one item.

Open the printed loopback URL. **Flow view** shows the whole pilot as one continuous document,
page after page with a break between them. Read it against the scan: each item's **Scan** button
opens the crop of every fragment it joins (a figure shows its crop at once). **Up** and **Down**
move an item, **Join next** joins the following item into it, **Split here** between two
fragments starts a new item, the kind selector changes what the item is, and each fragment's text,
LaTeX, or table rows are edited in place. Items the pre-draft flagged list their notes, and the
agent check's verdicts show beside each item. Expand a correction to see its exact scan region.
Expand the page's removed or joined items to inspect their flow corrections.
Enter your name in the bar, then use **Save page** or **Accept page** on each page; accepting asks
you to confirm you read the whole page against its scan. **Open page view** opens that page in
the side-by-side page view. Edits left unsaved in the flow view are discarded when you leave it,
after a confirmation.

**Page view** shows the source pixels next to the editable transcription, with disagreements and
unpaired readings indicated on the block list. Use it for block-level fixes: kinds, regions,
text, formulas, tables, and caption links. On a flow page the block order is the flow's, and
order, splits, and joins are edited in the flow view; a block given a formula, table, or figure
kind moves into an item of its own, and an added block opens a new item at the page's end. Use the page
selector, Previous, Next, and Next pending to move through the frozen set. Click a region or select
a block to compare it. Use Zoom, Rotate, and Draw region to inspect or correct geometry. Region
coordinates stay in the original scan frame when you rotate the view.

Review the entire page, including material both readings may have missed. Correct the printed
folio, block types, text and reading order, formulas and equation numbers, table cell spans, and
figure boxes and links to caption blocks. For a table, enter a JSON list of rows. A plain string is
a one-cell entry and `{"text": "header", "colspan": 2}` spans two columns. Add or remove blocks
where the scan requires it. Enter your name, confirm the full-page check, and choose **Accept page**.

**Save draft** saves a revision. Changing pages also saves pending edits, including unfinished
table JSON. Reopen the same bundle to resume, or load the pre-draft, the agent check, or an
earlier saved revision as an editable draft. An edit to an accepted page needs a new acceptance.
Copy the entire review bundle when moving computers. Its `scans/`, `predraft/`, `agent-check/`, and `history/`
directories preserve the scans, the blind draft, the agent's checks, and the reviewer's progress
alongside `review.json`, each apart from the others.

An agent's check of a page against its scan is recorded with
`book-ocr pilot-review agent-check <review-bundle> <check.json>`, where the file is a
`book-ocr.pilot-agent-check` record: the page id, the SHA-256 of the pre-draft page file it
checked, the checker and time, the checked page with its corrections, and one verdict per item
field -- `confirmed`, `corrected` with the scan region that shows the value, or `unsure` with
its reason. When a join or removal retires an item ID, give that ID a corrected `flow` verdict
and evidence. Confirmed and corrected LaTeX must parse. Each check is appended under
`agent-check/<page>/`, and the latest one starts the reviewer's draft until the reviewer saves.

Before the handoff, run the verifier with the exact frozen selection. It validates the scans,
pre-drafts, and every check revision. The JSON output gives coverage by field and page class,
plus the page and field IDs still unchecked. The default exit code is 2 if any field is
unchecked or validation fails. Use `--allow-incomplete` to report a work in progress.

```sh
book-ocr pilot-review verify-agent-checks <review-bundle> --pilot <frozen-pilot.json>
make book-ocr-pilot-review-status BOOK_REVIEW=<review-bundle>
make book-ocr-pilot-finalize BOOK_REVIEW=<review-bundle>
make book-ocr-score BOOK_RUN=<recognition-run> BOOK_REFERENCE=<finalized-reference> \
  BOOK_ACCEPTANCE=<finalized-reference>/acceptance.json
```

Finalization checks every page has a current acceptance and validates scan checksums, the pre-draft
digest, each agent check against the pre-draft it names, reference structure, and LaTeX. The printed
output path is an immutable snapshot with `pages/` for scoring and an `acceptance.json` record with
page decisions and digests: each page's acceptance names its scan, its exact page bytes, its
revision, and the agent check it carried, and the record names the source, the frozen pilot, the
pre-draft, the reference, and every agent-check file. Keep the review bundle and reference under
`DATA_DIR`. Place only the acceptance record beside the frozen `pilot_pages.json` for the repository
handoff. Pass that copy as `BOOK_ACCEPTANCE` when scoring to check that the file bytes and source
match the recorded reference. When generating the comparison manifest with `make
book-ocr-pilot-run`, set `BOOK_ACCEPTS` to that finalized `acceptance.json`. The comparison then
also checks that the manifest's reference pages are the bytes the record accepted. A hand-made
`accepts.json` with the `source_sha256` and one row per page containing `pdf_page`, `reviewer`,
and `accepted: true` is still read, without that check.

The reviewer may be the owner or an independent model the owner designates, from another model
family than the agent that checked the blocks. Either way the reviewer re-checks a seeded sample
of the agent's confirmed fields against the scan, and the share they disagree with is the
reference's error. `sample-confirmed` draws that sample: each row names the page, item, field,
regions, and the checked value. The same seed draws the same rows for any reviewer.

```sh
book-ocr pilot-review sample-confirmed <review-bundle> --size 30 --seed 0 > sample.json
```

## Score

`book-ocr score` compares a finished ledger, the resolved pipeline when the run has one, or the
baseline PDF lane's citation sidecar, with a reference transcription. It reports character and
word error, missing and duplicated words, reading order, one count per dangerous-substitution
class, formula fidelity, and the structural metrics. The substitution counts are not folded into
a single score. Figure boxes, table grids, and caption links a lane cannot express are reported
absent. The definitions, the reference format, and the hand-computed pins are
[quality metrics](../impl/current/book-recovery/quality-metrics.md).

```sh
make book-ocr-score BOOK_REFERENCE=<reference-dir> BOOK_RUN=<run-dir>
make book-ocr-score BOOK_REFERENCE=<reference-dir> BOOK_CITATIONS=<doc>.citations.json
```

`BOOK_ENGINE` scores one ledger engine and still includes the resolved lane. `BOOK_SCORE_OUT`
writes the JSON report and `BOOK_JSON=1` prints it. Without `BOOK_JSON`, the command prints a
short summary that names missing submissions, non-zero abstentions, and fields a page did not
emit. Exit code 2 is a missing input or a reference the loader refused. The command does not
recover a scan and does not write a reference.

## Compare

`book-ocr compare` reads a manifest of accepted pilot pages and writes the comparison report and
the book-ocr config the decision selected. It does not load a model and does not read the scan.
Every reference page must be accepted, and the existing lane's citation sidecar must record the
same OCR language the manifest names. Exit code 2 means the comparison cannot start. Exit code 0
with `negative: true` means no candidate beat the existing lane; that is a result, and the config
names `docling`. The decision rule, the selection-set label, and the VRAM refusal are
[pilot comparison](../impl/current/book-recovery/tool-selection.md#pilot-comparison).

```sh
make book-ocr-compare BOOK_MANIFEST=<manifest.yaml> \
  BOOK_COMPARE_OUT=<report.json> BOOK_COMPARE_CONFIG=<book-ocr.yaml>
```

## Recovery-tool survey

`book-ocr survey` installs each candidate recovery tool into its own environment and runs it on one
page, so the pilot compares only tools that demonstrably run on this host. The candidates, the
shortlist per stage, and the smoke results are in
[tool selection](../impl/current/book-recovery/tool-selection.md).

```sh
make book-survey-list                                   # every candidate: stages, route, licence
make book-survey-list BOOK_SURVEY_STAGE=formula         # only one stage's candidates
make book-survey-install                                # every isolated environment
make book-survey-install BOOK_SURVEY_ENVS=light,mineru  # just these
make book-survey-smoke                                  # every candidate on the synthetic page
make book-survey-smoke BOOK_SURVEY_CANDIDATES=tesseract,paddleocr-vl \
  BOOK_SURVEY_PAGES="synthetic <scan.pdf>:<page>"
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_SURVEY_STAGE` | `preprocess`, `layout`, `ocr`, `formula`, `table`, `convert`, or `correct` (the survey category, not the `correct` pipeline stage) | all |
| `BOOK_SURVEY_ENVS` | Comma-separated survey environments, including `pdf-docling`, `pdf-unstructured`, and `pdf-markitdown` | `all` |
| `BOOK_SURVEY_CANDIDATES` | Comma-separated candidate ids from `make book-survey-list` | `all` |
| `BOOK_SURVEY_PAGES` | Space-separated pages: `synthetic` and/or `<pdf>:<page>` (a 1-based PDF page of a real scan) | `synthetic` |

**Install.** Each environment is a uv virtualenv under `$DATA_DIR/venvs/book-<env>/`, resolved
from exact top-level pins as of the survey cutoff (`--exclude-newer`), with its full resolution
frozen to `book-ocr-freeze.txt` beside it. The shipped `.venv` is never touched. uv's download cache
defaults to `$DATA_DIR/cache/uv` (an explicit `UV_CACHE_DIR` wins), so the several CUDA torch
stacks land on the data volume rather than the home directory. Ollama candidates need their tag
pulled (`ollama pull <tag>`); Tesseract comes from the system package manager
(`tesseract-ocr`). The vLLM-served candidates (Marker `balanced`, dots.ocr, DeepSeek-OCR-2,
olmOCR-2) need nothing installed beyond Docker with the NVIDIA Container Toolkit: the smoke pulls
`vllm/vllm-openai:v0.25.1` (27.8 GB unpacked) on first use, starts its own container for the
candidate as the invoking user, and stops and removes it afterwards, keeping its log as
`server.log` in the candidate's directory. It refuses to pull onto a Docker data root with less
than 30 GB free.

**Smoke.** Candidates run one at a time; before each, the device's used VRAM is read as its
baseline, and afterwards the survey waits for VRAM to return to it. Every model a tool downloads
goes under `$DATA_DIR/cache/book-survey/` (Hugging Face, ModelScope, PaddleX, MinerU, and the XDG
cache), and usage telemetry is switched off. A candidate that is not installed, fails, times out,
runs out of GPU memory, or silently falls back to a weaker mode is recorded with that status, never
dropped. Each candidate's own output, its log, and its text (`reading.txt`) stay under its directory.

```sh
make book-survey-rescore BOOK_SURVEY_DIR=<run-dir>/survey   # recompute scores, no re-run
```

The survey writes `$DATA_DIR/book-ocr/<run_timestamp>/survey/` with `host.json` (device, VRAM
budget, cutoff), `pages/` (the smoke pages; a real page is rendered at its native resolution and
never leaves the run directory), one directory per page and candidate, and `survey.json` /
`survey.md`. These summaries are diagnostic outputs that nothing reads back.

## Local PDF recognition evaluation

Install system Poppler and Tesseract with English and orientation language data. Install the
isolated engines and fetch their weights before opening the scan. In a checkout, enable the
telemetry extra for sampled process-tree peak RSS.

```sh
source scripts/shared/common.sh
bocr_load_env
uv sync --locked --extra dev --extra telemetry
make book-survey-install BOOK_SURVEY_ENVS=pdf-docling,pdf-unstructured,pdf-markitdown,mineru

cache="$DATA_DIR/cache/book-survey"
export HF_HOME="$cache/huggingface" HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_XET=1
export MINERU_HOME="$cache/mineru" MINERU_TELEMETRY_DISABLED=1 DO_NOT_TRACK=1
"$DATA_DIR/venvs/book-pdf-docling/bin/docling-tools" models download layout tableformer rapidocr \
  --rapidocr-backend-lang onnxruntime:en --rapidocr-model-size medium \
  -o "$cache/pdf-docling-models"
hf="$DATA_DIR/venvs/book-pdf-unstructured/bin/hf"
"$hf" download unstructuredio/yolo_x_layout yolox_l0.05.onnx
"$hf" download microsoft/table-transformer-structure-recognition \
  config.json preprocessor_config.json model.safetensors pytorch_model.bin
"$DATA_DIR/venvs/book-mineru/bin/mineru-models-download" --tier standard --source huggingface
```

Point the command at the source PDF, its frozen selection, and the standalone recovery profile.
Use a new output directory. With `BOOK_OUT_DIR` omitted, the command creates a run under
`$DATA_DIR/book-ocr/`. Specify `BOOK_PDF_LANES` for a comma-separated subset of lane IDs.

```sh
make book-pdf-evaluate \
  BOOK_PDF="$DATA_DIR/books/space-mission-engineering-the-new-smad-2011-james-wertz-scan.pdf" \
  BOOK_PILOT=samples/aerospace-engineering/pilot_pages.json \
  BOOK_CONFIG=samples/aerospace-engineering/provisional-mineru-standard.yaml \
  BOOK_OUT_DIR="$DATA_DIR/book-ocr/pdf-evaluation-example"
```

`pdf-evaluation.json` indexes per-page coverage, coordinates, effective settings, and runtime
measurements. Look beside it for the copied pilot selection, environment freezes, raw JSON, and
worker logs. The MarkItDown text-layer control and Docling region probe run on the paired
synthetic PDFs. The other OCR configurations also run on the frozen pilot. The standalone
profile runs through `book-ocr run` and records the result of its normal hardware preflight.
Keep the evaluation directory local because it contains scanned pages and recovered content.
[Lane IDs and measured results](../impl/current/book-recovery/pdf-recognition.md)

After the pilot review is finalized, score the saved readings with the exact accepted reference.
The report includes paired per-class margins for metrics both the candidate and baseline emit.
If you reran the controls separately, point `--controls-from` at their evaluation directory.
The scorer checks that the source digest, frozen pilot bytes, and page frames match.

```sh
.venv/bin/book-ocr survey pdf-score "$evaluation" --reference "$reference" \
  --acceptance "$reference/acceptance.json" --out "$evaluation/pilot-scores.json"
```

## Release a recovered edition

From the project root, use the directory produced by `make merge-scan`. Keep the
input runs and original PDFs available. Finish the package and vault validation
first. The release reads local artifacts only. It needs no model, GPU or network.

```bash
make recovery-release SCAN_OUT="$merge"
make recovery-release SCAN_OUT="$merge" RELEASE_ZIP="$merge/edition.zip"
```

The default is `recovery.zip` inside the merge directory. Use a new output name to
keep a previous edition. A successful rerun replaces the selected ZIP. Allow room
for the temporary archive and PDF. A release includes the original copyrighted scans,
so keep it local. The CLI equivalent is `book-ocr recovery-release MERGE --output FILE.zip`.

Extract the entire ZIP before opening `Recovery/README.md`. This template-generated
guide links the searchable PDF, UTF-8 text, side-by-side reader, originals, page map,
Obsidian vault and knowledge package. It reports scan contributions, detected issues,
corrections, searchable pages, validation warnings and any recorded sample verdict.
It also covers installation, core plugins, optional PDF navigation, exporting notes
and checking the extracted files. The [vault guide](obsidian-review.md) covers
advanced graph profiles. Browser notes never modify the source run.

A missing approval is reported as such. A stale approval stops packaging. Recheck the
current merge with the same agent protocol before retrying. For a missing source,
restore the exact original bytes at the location recorded by the input run.
