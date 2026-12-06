# book-ocr

Recover a scanned, born-digital, or mixed PDF book into a reviewable Obsidian vault and a
page-cited retrieval corpus, and build the book's source-grounded ontology and knowledge graph.
Every passage stays one click from the page it came from, every uncertain span is marked instead
of guessed, and an interrupted run resumes without repeating a finished stage.

book-ocr is a Python library and a standalone command. Installing it downloads no model: recognition
engines run from isolated environments that `book-ocr survey install` creates under
`$DATA_DIR/venvs/`.

## Quick start

```bash
uv tool install "book-ocr @ git+https://github.com/volod/book-ocr"

book-ocr run ./scan.pdf --pages 1-40 --config ./profile.yaml
book-ocr review-queue build "$run_dir"     # run_dir: the path `run` printed
book-ocr structure "$run_dir"
book-ocr render "$run_dir" --output ./vault
book-ocr validate ./vault --run "$run_dir"
book-ocr project "$run_dir" --out ./corpus --licence local-only
book-ocr knowledge-graph "$run_dir" --language en
```

Start the profile from the repository's
[hybrid PDF profile](samples/hybrid-pdf/recovery.yaml), which needs Tesseract with the language
data its `ocr_language` names; a profile that names a GPU engine needs a usable NVIDIA GPU.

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
