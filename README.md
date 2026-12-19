# book-ocr

Recover PDF books into searchable text, a linked Obsidian vault and a page-cited knowledge
base. Combine scans of the same edition into one offline reading archive.

## Quick start: recover a technical scan

Run these commands in Bash from the repository root. This example uses Ubuntu 24.04,
Python 3.12 and an NVIDIA GPU with the driver and CUDA toolkit installed.
See [CUDA setup](docs/guide/development.md#cuda-setup) for other configurations.

### 1. Install dependencies and prepare the local environment

```bash
sudo apt-get update
sudo apt-get install -y git make pipx build-essential libpython3.12-dev ninja-build unzip
export PATH="$HOME/.local/bin:$PATH"
command -v uv >/dev/null || pipx install uv
nvidia-smi

source scripts/shared/common.sh
bocr_load_env
make bootstrap
make book-survey-install BOOK_SURVEY_ENVS=mineru-cuda
make doctor
mkdir -p "$DATA_DIR/books"
```

### 2. Recover and publish one scan

`DATA_DIR` defaults to `.data` in the repository. Put your PDF in `$DATA_DIR/books`
and replace the example filename. Quick-start automatically publishes and validates
the Obsidian vault, exports the corpus and verifies the knowledge package.

```bash
make quick-start "$DATA_DIR/books/scan-a.pdf" </dev/null
```

The command prints **Work directory** and **Recovery run**. Their default paths are
`$DATA_DIR/book-ocr/quick-start.<name>.<id>/` and `<work>/<run-id>/`, respectively.

| Result | Default location |
| --- | --- |
| Obsidian vault | `<run>/vault/<citation-folder>/` |
| Validation report | `<run>/vault/<citation-folder>/metadata/processing_report.md` |
| Page images and OCR | `<run>/pages/` |
| Retrieval corpus | `<run>/corpus/` |
| Knowledge package | `<work>/knowledge.zip` |
| Quick-start log | `<work>/quick-start.log` |

- **Import the book into a knowledge base.** Use [knowledge.zip](docs/guide/usage.md#knowledge-package)
  to index passages for search or question answering with page citations, or explore
  relationships between concepts in the knowledge graph. The package also includes a
  review summary and checksums. You can open the Obsidian vault without unpacking it.
- **Troubleshoot a run.** Open `quick-start.log` to see which stage failed and read the
  error messages leading up to it. After a successful run, find the final summary at
  the end of the log to locate the vault, validation report and exported files.

**For one scan, you can stop here.** In Obsidian choose **Open folder as vault**,
select the printed **Obsidian vault** directory and open `00_Table_of_Contents.md`.

To publish a portable copy from an existing recovery, set `run` to the printed
**Recovery run** path containing `config.json`. These commands copy the source PDF into
the vault and create a vault-only ZIP without repeating recognition.

```bash
run="$DATA_DIR/book-ocr/quick-start.scan-a.REPLACE_ME/REPLACE_WITH_RUN_ID"
vault="$DATA_DIR/book-ocr/my-book-vault"
make book-ocr-render BOOK_RUN="$run" BOOK_OUTPUT="$vault" \
  BOOK_SOURCE_POLICY=copy BOOK_PAGE_FALLBACK=1
make book-ocr-validate BOOK_RUN="$run" BOOK_DIR="$vault"
.venv/bin/python -m zipfile -c "$DATA_DIR/books/my-book-vault.zip" "$vault"
```

### 3. Optional: merge and publish multiple scans

Recover the second scan from the same edition. Skip the vault-only export above.

```bash
make quick-start "$DATA_DIR/books/scan-b.pdf" </dev/null
```

Set `a` and `b` to the two printed **Work directory** paths. Confirm the scans are the same
edition before merging. The merge publishes the vault, corpus and knowledge package.

```bash
a="$DATA_DIR/book-ocr/quick-start.scan-a.REPLACE_ME"
b="$DATA_DIR/book-ocr/quick-start.scan-b.REPLACE_ME"
merge="$DATA_DIR/book-ocr/my-book-merge"

make compare-scan "$a" "$b"
make merge-scan "$a" "$b" SCAN_OUT="$merge" </dev/null
```

The comparison defaults to `$DATA_DIR/book-ocr/scan-compare-<time>/`. The merge above
uses `$merge/runs/<run-id>/` for the run and `$merge/knowledge.zip` for the package.
Without `SCAN_OUT`, the merge directory defaults to `$DATA_DIR/book-ocr/merge-scan.<id>/`.

### 4. Create the full offline release from a merge

`make recovery-release` requires a published merge. It writes `$merge/recovery.zip`
by default. This example saves the archive alongside the original PDFs instead.

```bash
archive="$DATA_DIR/books/my-book-recovered.zip"
make recovery-release SCAN_OUT="$merge" RELEASE_ZIP="$archive"
unzip "$archive" -d "$merge/extracted"
(cd "$merge/extracted/Recovery" && sha256sum -c SHA256SUMS)
```

In Obsidian, choose **Open folder as vault**, select `Recovery/Vault` inside the extracted
folder and open `00_Table_of_Contents.md`. For the browser reader, open
`Recovery/Reader/index.html`. The archive includes the original PDFs.

## Documentation

- [Run the five recovery stages individually](docs/guide/recovery-stages.md)
- [Compare scans and use agent review](docs/guide/usage.md#several-scans-of-one-book)
- [Release an archive](docs/guide/usage.md#release-a-recovered-edition)
- [Install Obsidian and review a book](docs/guide/obsidian-review.md)
- [Usage guide](docs/guide/usage.md) and [development setup](docs/guide/development.md)
- [Library interface](docs/impl/current/book-recovery/library-interface.md)
- [Release notes and migration](docs/releases/2.0.0.md)
- [Documentation index](docs/README.md), [project rules](AGENTS.md) and [MIT license](LICENSE)
