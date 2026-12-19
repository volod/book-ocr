# Run the five recovery stages individually

Use these commands from the repository root to inspect, resume or repeat a stage.
For the automated workflow, see the [Quick start](../../README.md#quick-start-recover-a-technical-scan).
See [CUDA setup](development.md#cuda-setup) for compiler, headers and GPU requirements.

## 1. Select the source and prepare the engine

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
make doctor-cuda
cache="$DATA_DIR/cache/book-survey"
HF_HOME="$cache/huggingface" MINERU_HOME="$cache/mineru" \
  "$DATA_DIR/venvs/book-mineru-cuda/bin/mineru-models-download" \
  --tier standard --small-backend torch --vlm-engine vllm --source huggingface
```

## 2. Check the configuration and recover all pages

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

## 3. Check the readings against the scan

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
[recognition cross-check](usage.md#recognition-cross-check) after structure:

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

## 4. Publish and validate the Obsidian vault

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

## 5. Export the retrieval corpus and knowledge package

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

## Automated runs, agent review and release

Run these steps from the repository root in Bash. Use the CUDA MinerU Standard profile for a
technical scan with equations, tables, figures, and multiple columns. It reads every PDF page
at native resolution and turns detected sideways or upside-down pages upright for recognition.
The [full-run evidence](../impl/current/book-recovery/full-run-evidence.md) covers this
profile on the aerospace engineering handbook. For a CPU workflow or a PDF with a usable text
layer, see [hybrid PDF recovery](usage.md#hybrid-pdf-recovery).

Set `CUDA_HOME` to your installed CUDA toolkit if it is not already configured. Blackwell
needs CUDA 12.9 or newer. The profile checks for a usable NVIDIA GPU and at least 6,000 MiB of
free VRAM.

Quick-start checks the engine before fetching weights. Install C and C++ development tools
and the headers matching the engine Python. See [CUDA setup](development.md#cuda-setup)
for the checks, package names and explicit native CUDA sampler option.

```bash
make quick-start /path/to/book.pdf
```

For a PDF path containing spaces, pass the quoted path directly to the script:

```bash
bash scripts/quick-start/qs.sh "/path/to/my book.pdf"
```

The command runs the five stages above using CUDA MinerU. When run in a terminal, it opens the
review worksheet on a free local port and waits for Enter before applying saved decisions.
It skips the worksheet when the review queue is empty. With non-interactive input, it builds the
review queue, prints how to open it, and publishes the current readings. Set `BOOK_LANGUAGE`
to override the default export language (`en`).

Each invocation prints its work directory under `$DATA_DIR/book-ocr/` up front and writes
`quick-start.log` there. The final summary lists the recovery run, review artifacts, Obsidian
vault and validation report, corpus, package, and logs. If interrupted, find the run directory
containing `config.json` inside that work directory and resume from step 2.

### From recognition to an offline release

**One scan:** the quick-start command above already publishes a validated vault. Open the
printed vault directory in Obsidian and start with `00_Table_of_Contents.md`. The separate
`recovery-release` target requires a published merge of at least two scans of the same edition.

**Multiple scans:** run the following from the repository root. Non-interactive input
lets recognition and publication finish without waiting for the review worksheet.
Replace the PDF names with your files.

```bash
source scripts/shared/common.sh
bocr_load_env
make quick-start "$DATA_DIR/books/scan-a.pdf" </dev/null
make quick-start "$DATA_DIR/books/scan-b.pdf" </dev/null
```

Copy the two **Work directory** paths printed by quick-start into `a` and `b` below.
Use the directories containing `quick-start.log`. If recognition is already complete,
load the environment as above and skip the two quick-start commands.
Put the preferred scan first and choose a fresh merge directory for each book.

```bash
a="$DATA_DIR/book-ocr/quick-start.scan-a.REPLACE_ME"
b="$DATA_DIR/book-ocr/quick-start.scan-b.REPLACE_ME"
merge="$DATA_DIR/book-ocr/my-book-merge"

make compare-scan "$a" "$b"
make merge-scan "$a" "$b" SCAN_OUT="$merge" </dev/null
```

Check the comparison for edition mismatches and missing pages before merging.
Use `.venv/bin/book-ocr identify-match "$a" "$b"` to check the edition or
`make identify-scan "$a"` to resolve uncertain bibliographic fields. The merge
reuses recognition, selects pages and republishes the vault, corpus and knowledge package.
Repeat the merge command with the same inputs and `SCAN_OUT` to resume an interruption.

**Optional agent review.** An image-capable agent can apply a correction batch and
check the result without operator prompts. The agent supplies the files in the
[agent review workflow](usage.md#several-scans-of-one-book). Skip the
first command if there are no edits. The first approval call writes a prompt and
returns nonzero while waiting for verdicts. Repeat it after the agent supplies them.

```bash
proposal="$merge/agent-edits.json"  # Path to the correction batch supplied by the agent
make agent-recheck SCAN_OUT="$merge" SCAN_EDITS="$proposal"
make approve-scan "$merge" SCAN_AGENT_ONLY=1 SCAN_SEED=184
# The agent follows runs/*/approval/prompt.md inside the merge directory.
make approve-scan "$merge" SCAN_AGENT_ONLY=1 SCAN_SEED=184
make approve-scan "$merge" SCAN_STATUS=1
```

**Build and open the release.** Keep the original PDFs and input runs available.
Packaging uses local files and a README template. It requires no model or GPU.
An unreviewed merge can be released with its status shown. Stale approval blocks packaging.

```bash
archive="$DATA_DIR/books/my-book-recovered.zip"
make recovery-release SCAN_OUT="$merge" RELEASE_ZIP="$archive"
unzip "$archive" -d "$merge/extracted"
(cd "$merge/extracted/Recovery" && sha256sum -c SHA256SUMS)
```

Omit `RELEASE_ZIP` to write `$merge/recovery.zip`. Extract the entire archive and
keep it private because it includes the original scans. Start with `Recovery/README.md`
for statistics, navigation, review instructions and plugin setup.

| Goal | Open inside the extracted `Recovery/` folder |
| --- | --- |
| Read or search the book | `Book/Searchable.pdf` or `Book/Text.txt` |
| Compare the OCR with both scans | `Reader/index.html` in a browser |
| Navigate chapters and references | In Obsidian choose **Open folder as vault**, select `Vault/`, then open `00_Table_of_Contents.md` |
| Trace a page to its original scan | `Evidence/page-map.csv` and `Originals/` |
| Use the retrieval corpus and graph | `Data/knowledge.zip` |

See the [release manual](usage.md#release-a-recovered-edition),
[Obsidian setup guide](obsidian-review.md) and
[book identification guide](usage.md#identify-a-book).
