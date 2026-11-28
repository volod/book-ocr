# Product Core

The installed identity of book-ocr: what is distributed, under which names, and how a checkout or
an installed wheel proves it.

| Name | Value |
| --- | --- |
| Distribution | `book-ocr` (`pip install "book-ocr @ git+https://github.com/volod/book-ocr"`) |
| Import package | `book_ocr` |
| Commands | `book-ocr` (recovery, review, export; `book-ocr info` reports this identity) and `book-ocr-plan` (plan summary) |
| Module entry | `python -m book_ocr` runs `book-ocr` |
| Repository | [github.com/volod/book-ocr](https://github.com/volod/book-ocr) |
| Description | Recover a scanned PDF book into a reviewable Obsidian vault and a page-cited retrieval corpus |
| Python | 3.12 and 3.13 (CI matrix) |
| Shell prefix | Every tracked shell function is `bocr_*` (`scripts/shared/common.sh`) |

## Where it lives

| Module | Role |
| --- | --- |
| `src/book_ocr/metadata.py` | `ProjectInfo` and `project_info()`: distribution, import package, installed version, and a source-checkout fallback |
| `src/book_ocr/cli/__init__.py` | `book_app`, the one Typer application, and `main()` for the console script |
| `src/book_ocr/cli/info.py` | `book-ocr info` |
| `src/book_ocr/cli/runtime.py` | Logging (`LOG_LEVEL`), Ctrl-C, and crash reporting for the console script |
| `src/book_ocr/__main__.py` | `python -m book_ocr` |
| `pyproject.toml` | Distribution metadata, dependencies, the `docling` and `telemetry` extras, and both console scripts |

Tests: `tests/test_metadata.py` covers the identity and its source-checkout fallback;
`tests/test_cli.py` covers `info`, the exit status `main()` returns, and the command list.

## How it is verified

```sh
make bootstrap
make doctor   # imports book_ocr and prints the distribution name
make run      # book-ocr info
make build    # source and wheel distributions
```

The README and `pyproject.toml` carry the same description. The library itself is
[scanned book recovery](book-recovery.md); how a consumer installs and mounts it is the
[library interface](book-recovery/library-interface.md).
