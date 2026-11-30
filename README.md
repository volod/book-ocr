# book-ocr

Recover a scanned, born-digital, or mixed PDF book into a reviewable Obsidian vault and a
page-cited retrieval corpus. Every passage stays one click from the scanned page it
came from, every uncertain span is marked instead of guessed, and an interrupted run resumes
without repeating a finished stage.

book-ocr is a Python library and a standalone command. A retrieval project installs it, mounts its
commands under its own CLI, and ingests the projected corpus through published contracts.
The library originated in [loc-lm-bench](https://github.com/volod/loc-lm-bench).

## Install

```bash
uv tool install "book-ocr @ git+https://github.com/volod/book-ocr"
book-ocr --help
```

Installing downloads no model. OCR, layout, formula, and table engines run from isolated
environments that `book-ocr survey install` creates under `$DATA_DIR/venvs/`. Extras:
`book-ocr[docling]` runs the baseline PDF lane in-process, and `book-ocr[telemetry]` records peak
RAM and VRAM.

## Recover a book

After installing the engines named in your [recovery profile](docs/guide/usage.md), run:

```bash
book-ocr run ./scan.pdf --pages 1-40 --config ./profile.yaml --dry-run
book-ocr run ./scan.pdf --pages 1-40 --config ./profile.yaml
book-ocr review-queue "$run_dir"
book-ocr review-queue open "$run_dir"
# After saving decisions and stopping the worksheet:
book-ocr run --resume "$run_dir"
book-ocr review-queue "$run_dir"
book-ocr structure "$run_dir"
book-ocr render "$run_dir" --output ./vault
book-ocr validate ./vault --run "$run_dir"
book-ocr project "$run_dir" --out ./corpus --licence local-only
```

Use the [hybrid PDF profile](samples/hybrid-pdf/recovery.yaml) as `--config` for born-digital,
scanned, and mixed PDFs. It checks which native text is visible and uses the local Tesseract CLI
for raster and unresolved regions. It publishes illustrations with captions and source links.
On page-sized scans, missed text such as index entries and dot leaders can appear as unreadable
markers with source crops in the vault and review queue, and as marker tokens in the corpus.
An interrupted render leaves the previously published vault unchanged. Install Tesseract and the
language data named by `ocr_language`. [Hybrid PDF usage](docs/guide/usage.md#hybrid-pdf-recovery)

A profile that names a GPU engine -- every shortlisted engine except RapidOCR -- needs a usable
NVIDIA GPU. The run is refused, or stops with exit code 3, rather than reading on the CPU, and
resume continues once the GPU is fixed. [GPU engines](docs/guide/usage.md#gpu-engines)

Set `run_dir` to the path printed by the second command. To continue an interrupted run, use
`book-ocr run --resume "$run_dir"`. The checkout also provides Make targets for these commands.

Open the loopback URL printed by `review-queue open` to check uncertain readings against the
scan. Use `--sample <entry-ids.txt>` to review a fixed subset.
[Review queue usage](docs/guide/usage.md#review-queue)

## Review the book in Obsidian

Open the rendered vault in Obsidian to read the book against its scan: every note links its PDF
page, every uncertain span is a marker with a crop, and printed cross-references are links.
Notes follow the book's logical flow rather than page geometry: where recognition returns
paragraph regions, a paragraph broken by a column, a page, a figure, or a boxed aside reads as
one; on pages read as OCR lines the break is flagged for review instead of guessed. A cited table
or figure follows the passage that cites it. The corpus reads the same flow and still cites
every fragment's page and region.
[Logical content flow](docs/impl/current/book-recovery/structure-and-rendering.md#logical-content-flow)

Choose an ontology profile with `book-ocr render <run-dir> --ontology-profile core`.
Use `tag-ontology`, `open-ontologies`, or `ontomark` for the corresponding plugin. Each
profile adds concept metadata, taxonomy hubs, and review navigation to the same reading vault.
The [Obsidian review guide](docs/guide/obsidian-review.md) covers installing Obsidian and the graph
and ontology plugins (Knowledge Graph Analysis, Tag Ontology, Open Ontologies, Ontomark), what to
check, and which plugin features send note text to a service and must stay off for a
`local-only` book. A re-render keeps the vault's `.obsidian/` settings folder.

## Align book concepts with a reference taxonomy

The source ontology and typed term inventory use the book's glossary, index, and acronym lists.
Add a checksum-pinned SKOS Turtle or CSV scheme to propose mappings with page evidence. Review
each proposal in the worksheet. The next render publishes accepted mappings on concept notes.

```sh
book-ocr align-taxonomy <run-dir> --scheme <scheme.yaml>
book-ocr review-queue build <run-dir>
book-ocr review-queue open <run-dir> --taxonomy
```

[Scheme manifests and publication](docs/impl/current/book-recovery/source-ontology.md#reference-taxonomy-alignment)

## Cross-check OCR against the book's lexicon

After `book-ocr structure`, opt in to flags for missing index terms, printed-page mapping gaps,
near-miss spellings, and inconsistent acronym expansions or symbol units.

```sh
book-ocr review-queue build <run-dir> --cross-check
book-ocr review-queue open <run-dir> --recognition
```

Confirm or reject each flag against its scan evidence. The run report counts the verdicts.
[Recognition cross-check](docs/impl/current/book-recovery/uncertainty-and-review.md#recognition-cross-check)

## Export the book knowledge graph

After building the book structure, export the graph JSON and SKOS Turtle. Each graph edge cites
its page, resolved text span, and vault anchor. The export includes reviewer-accepted taxonomy
mappings.

```sh
book-ocr knowledge-graph <run-dir> --language en
```

Find `graph.json` and `book.ttl` in the run's `ontology/` directory.
[Graph format and export options](docs/impl/current/book-recovery/source-ontology.md#knowledge-graph-export)

## Build a cross-book Obsidian vault

Give the command two or more rendered book vaults. Each book keeps its concept IDs. Shared
hubs link concepts that have accepted mappings to the same pinned reference, or that a
reviewer explicitly grouped. Each hub links back to the evidence in each book.

```sh
book-ocr corpus-graph <first-vault> <second-vault> --out ./book-corpus
book-ocr validate-corpus ./book-corpus
```

Open `book-corpus/index.md` in Obsidian. The machine-readable groupings are in
`book-corpus/corpus-graph.json`.
[Corpus graph and rebuild options](docs/impl/current/book-recovery/source-ontology.md#cross-book-corpus-graph)

The [plan](docs/impl/plan.md) tracks the deterministic knowledge package for
[KN Event Horizon](https://github.com/volod/kn-event-horizon).
[KN Event Horizon integration design](docs/design/kn-event-horizon.md)

Runs land under `$DATA_DIR/book-ocr/<run-id>/` (default `.data/`). The full operator workflow --
stages, resume, pilots, scoring, the tool survey -- is the [usage guide](docs/guide/usage.md); the
Python API, the mountable command, and the export contracts are the
[library interface](docs/impl/current/book-recovery/library-interface.md).

Recovery records use the `book-ocr` namespace and projected uncertainty uses
`{{book-ocr-marker:...}}`. The page-citation sidecar uses the shared `llb.pdf-citations` format.
If you have an extraction-era run, start a fresh run from the source PDF with the same profile
and regenerate its vault and corpus. The namespace change invalidates all earlier stage keys.

## Evaluate local PDF recognition

`make book-pdf-evaluate` compares Docling, Unstructured, and MarkItDown with paired native,
raster, and mixed PDF controls. It checks the frozen pilot checksum before running the OCR lanes
and saves raw readings, geometry, engine settings, and resource measurements under `DATA_DIR`.
On the 25-page handbook pilot, no new lane qualified for general page reading. The saved
Docling RapidOCR readings support table scoring once the pilot reference is accepted.
[Setup and commands](docs/guide/usage.md#local-pdf-recognition-evaluation)

## Development commands

| Command | Purpose |
| --- | --- |
| `make help` | List supported workflows |
| `make bootstrap` | Create or update the locked development environment |
| `make run` | Show the installed identity (`book-ocr info`) |
| `make build` | Build the wheel and source distribution |
| `make test` | Run the unit test suite |
| `make format` | Apply Ruff formatting |
| `make ci` | Run required local and CI checks, including the record-contract drift check |
| `make quality` | Run CI checks, coverage, Markdown lint, and package build |
| `make generate-contracts` | Regenerate `schemas/` after a deliberate contract change |
| `make plan-status` | Count tasks and show lane priorities after checking open-task prerequisites |
| `make lint-spec-plan` | Check the capability registry, plan, and closed-research register |
| `make quality-report` | Report files over the soft size limit |

Direct `uv` commands should first source `scripts/shared/common.sh` and run `bocr_load_env` so
cache and link behavior follows `.env`.

## Documentation model

| What you need | Where to look |
| --- | --- |
| Product intent, capability boundaries, and evaluation | [Specification](docs/design/spec.md) |
| Remaining work, ordered by capability | [Forward plan](docs/impl/plan.md) |
| Available behavior and how to verify it | [Current implementation](docs/impl/current.md) |
| Original task contracts, decisions, and acceptance evidence | [Task records](docs/impl/records/README.md) |
| Research questions already closed, and what would reopen them | [Closed-research register](docs/impl/future-research.md) |

Define new capabilities and their evaluation in the specification before adding plan tasks.
[Planning workflow](docs/guide/planning-workflow.md)

## Agent support

Shared rules for starting work, editing code, and verifying changes live in
[AGENTS.md](AGENTS.md). Claude Code imports it from [CLAUDE.md](CLAUDE.md), and Gemini's entry file
[GEMINI.md](GEMINI.md) points to it. [Agent integration details](docs/guide/development.md#agent-instructions)

## Layout

```text
src/book_ocr/              the library and the `book-ocr` command
src/book_ocr/contracts/    record families, export contracts, schema catalog
src/book_ocr/testing/      synthetic scans and runs for tests and consumers
schemas/                   committed JSON Schemas of every record family
samples/                   page lists and run profiles of a target book (no page content)
make/recovery.mk           operator targets
tests/                     unit, recovery, and governance tests
docs/                      specification, plan, current state, records, guides
scripts/shared/            shared shell environment helpers
.github/workflows/         required CI
```

No page image or recovered text of a copyrighted book is ever committed; CI exercises the
pipeline on synthetic pages with known ground truth.

## License

MIT. See [LICENSE](LICENSE).
