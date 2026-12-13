# book-ocr

Recover a scanned, born-digital, or mixed PDF book into a reviewable Obsidian vault and a
page-cited retrieval corpus, and build the book's source-grounded ontology and knowledge graph.
Every passage stays one click from the page it came from, every uncertain span is marked instead
of guessed, and an interrupted run resumes without repeating a finished stage.

book-ocr is a Python library and a standalone command. Installing it downloads no model: recognition
engines run from isolated environments that `book-ocr survey install` creates under
`$DATA_DIR/venvs/`.

For the `v2.0.0` install command and migration from 1.0.0, see the
[2.0.0 release notes](docs/releases/2.0.0.md). Every publication carries the book's citation.
Existing consumers should update for citation-named vaults, corpus front matter and file-relative
offsets, and knowledge package schema `2.1.0`.

## Quick start: recover a technical scan

Run these steps from the repository root in Bash. Use the CUDA MinerU Standard profile for a
technical scan with equations, tables, figures, and multiple columns. It reads every PDF page
at native resolution and turns detected sideways or upside-down pages upright for recognition.
The [full-run evidence](docs/impl/current/book-recovery/full-run-evidence.md) covers this
profile on the aerospace engineering handbook. For a CPU workflow or a PDF with a usable text
layer, see [hybrid PDF recovery](docs/guide/usage.md#hybrid-pdf-recovery).

Set `CUDA_HOME` to your installed CUDA toolkit if it is not already configured. Blackwell
needs CUDA 12.9 or newer. The profile checks for a usable NVIDIA GPU and at least 6,000 MiB of
free VRAM.

```bash
make quick-start /path/to/book.pdf
```

For a PDF path containing spaces, pass the quoted path directly to the script:

```bash
bash scripts/quick-start/qs.sh "/path/to/my book.pdf"
```

The command runs all five steps below using CUDA MinerU. When run in a terminal, it opens the
review worksheet on a free local port and waits for Enter before applying saved decisions.
It skips the worksheet when the review queue is empty. With non-interactive input, it builds the
review queue, prints how to open it, and publishes the current readings. Set `BOOK_LANGUAGE`
to override the default export language (`en`).

Each invocation prints its work directory under `$DATA_DIR/book-ocr/` up front and writes
`quick-start.log` there. The final summary lists the recovery run, review artifacts, Obsidian
vault and validation report, corpus, package, and logs. If interrupted, find the run directory
containing `config.json` inside that work directory and resume from step 2.

With two or more scans of the same edition, run quick-start on each. Then compare the results.
If no single scan is complete and best, merge their best pages into one result. Record whether
the result is good enough to keep:

```bash
make compare-scan RESULT_A RESULT_B   # report and recommendation
make merge-scan RESULT_A RESULT_B     # best page of each, reusing their readings
make approve-scan MERGED_RESULT       # checks, page sample, optional agent check, verdict
```

See [several scans of one book](docs/guide/usage.md#several-scans-of-one-book).
`book-ocr identify RESULT` prints the citation of the book a result holds, and
`book-ocr identify-match RESULT_A RESULT_B` says whether two results hold the same edition, the
same text, or a part of it. When the scan's text cannot settle a field, `make identify-scan
RESULT` walks you through every field and can hand the page images to Claude Code first. See
[identify a book](docs/guide/usage.md#identify-a-book).

### 1. Select the source and prepare the engine

To run the steps individually, set `BOOK_PDF` to your local PDF. Setup installs the project
and the isolated recognition engine and downloads the model weights to the data directory.

```bash
export BOOK_PDF="/path/to/book.pdf"
export BOOK_CONFIG="samples/aerospace-engineering/mineru-standard-cuda.yaml"

make bootstrap
source scripts/shared/common.sh
bocr_load_env
nvidia-smi

make book-survey-install BOOK_SURVEY_ENVS=mineru-cuda
cache="$DATA_DIR/cache/book-survey"
HF_HOME="$cache/huggingface" MINERU_HOME="$cache/mineru" \
  "$DATA_DIR/venvs/book-mineru-cuda/bin/mineru-models-download" \
  --tier standard --small-backend torch --vlm-engine vllm --source huggingface
```

### 2. Check the configuration and recover all pages

The dry run checks the source, stages, and engine requirements. The full run writes cached
page images, page signals, positioned recognition blocks, and resolved text. Use the directory
printed after `[book-ocr] run ->` for the rest of the workflow. If interrupted, resume with that
directory to reuse committed stages. Check the status before proceeding to review.

```bash
make book-ocr BOOK_PDF="$BOOK_PDF" BOOK_CONFIG="$BOOK_CONFIG" BOOK_DRY_RUN=1
make book-ocr BOOK_PDF="$BOOK_PDF" BOOK_CONFIG="$BOOK_CONFIG"

export BOOK_RUN="/path/to/run-directory"
# After an interruption, run this before checking status:
# make book-ocr BOOK_RESUME="$BOOK_RUN"
make book-ocr-status BOOK_RUN="$BOOK_RUN" BOOK_SHOW=open
```

### 3. Check the readings against the scan

Structure infers the contents, chapter and section hierarchy, printed page numbers, and
numbered references. The queue writes uncertainty markers, source crops, and page coverage.
Use the worksheet URL printed by the last command to compare flagged readings with the PDF
and save decisions.

```bash
make book-ocr-structure BOOK_RUN="$BOOK_RUN"
make book-ocr-review-queue BOOK_RUN="$BOOK_RUN"
make book-ocr-review-queue-open BOOK_RUN="$BOOK_RUN"
```

For additional index and terminology flags, run the
[recognition cross-check](docs/guide/usage.md#recognition-cross-check) after structure:

```bash
.venv/bin/book-ocr review-queue build "$BOOK_RUN" --cross-check
.venv/bin/book-ocr review-queue open "$BOOK_RUN" --recognition
```

Cross-check verdicts are advisory. MinerU supplies no confidence scores, so manually compare
equation symbols and numbers, table cells, footnotes, captions, and printed-page mappings
against the scan even when the queue is empty. Source gaps need a better or supplemental scan.
After saving OCR decisions, stop the worksheet with Ctrl+C and apply them before publishing:

```bash
make book-ocr BOOK_RESUME="$BOOK_RUN"
make book-ocr-structure BOOK_RUN="$BOOK_RUN"
make book-ocr-review-queue BOOK_RUN="$BOOK_RUN"
```

### 4. Publish and validate the Obsidian vault

The vault includes navigable Markdown, recovered figures, tables and equations, source-page
links, and fallback page images. Publication identifies the book automatically. Use `identify`
to check the citation before rendering. The default vault path is
`$BOOK_RUN/vault/<citation folder>/`. Open the directory printed by `render` as an Obsidian
vault and inspect its processing report for page coverage, structure conflicts, and unresolved
references. Re-run this step after further review decisions.

```bash
make book-ocr-identify BOOK_RUN="$BOOK_RUN"
make book-ocr-render BOOK_RUN="$BOOK_RUN" BOOK_PAGE_FALLBACK=1
```

### 5. Export the retrieval corpus and knowledge package

The corpus writes Markdown with a cited title in front matter and sidecars linking each passage
to its source and vault anchor. The ZIP includes the corpus, the document identity and content
anchors, an ontology, SKOS scheme, knowledge graph, taxonomy mappings where available, and a
review summary. Package validation checks the manifest and agreement between members.
The exports use the `local-only` licence class. Use the book's language in `BOOK_LANGUAGE`.
The package must sit outside the run directory; the packager refuses a path inside it.

```bash
BOOK_PACKAGE="$(dirname "$BOOK_RUN")/knowledge.zip"
make book-ocr-project BOOK_RUN="$BOOK_RUN" BOOK_CORPUS="$BOOK_RUN/corpus" \
  BOOK_LICENCE=local-only BOOK_LANGUAGE=en
make book-ocr-package BOOK_RUN="$BOOK_RUN" BOOK_PACKAGE="$BOOK_PACKAGE" \
  BOOK_LICENCE=local-only BOOK_LANGUAGE=en
make book-ocr-validate-package BOOK_PACKAGE="$BOOK_PACKAGE"
```

## Documentation

- [Usage guide](docs/guide/usage.md): profiles, runs and resume, review, rendering, ontology,
  taxonomy alignment, knowledge graphs, the cross-book corpus, pilots, scoring, and the tool survey
- [Obsidian review guide](docs/guide/obsidian-review.md): reading and reviewing a recovered book
  in Obsidian with its graph and ontology plugins
- [Library interface](docs/impl/current/book-recovery/library-interface.md): the Python API, the
  mountable command, export contracts, and consumer test fixtures
- [Development guide](docs/guide/development.md): setup, Make targets, quality gates, and the
  package layout
- [Documentation index](docs/README.md): specification, plan, current implementation, records,
  and release notes
- [Project rules](AGENTS.md) for contributors and coding agents

## License

MIT. See [LICENSE](LICENSE).
