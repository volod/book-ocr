# 0072 -- book-ocr-kn-ontology-adoption

## Work contract

````markdown
#### book-ocr-kn-ontology-adoption

book-ocr still carries its staging copy of the core. It switches to the library and removes
that copy.

1. Declare kn-ontology as a PEP 508 git reference pinned at the extracted commit, and update
   `uv.lock`.
2. Import `kn_ontology` wherever the core was used, and delete `src/book_ocr/knowledge/core/` and
   its tests.
3. Keep the book adapters and the end-to-end tests. Relocate
   `test_inverted_index_names_are_excluded_with_their_claims` to the printed-index adapter tests
   before deleting the staging core tests.
4. Add a Make target that installs a local kn-ontology checkout editable into `.venv`, from a
   directory given in an environment variable, without changing the lock.
5. Write the migration rows for every moved import path.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Requires: `kn-ontology-library-extraction`
- Dependencies: the extracted kn-ontology commit, reachable from GitHub.
- User-visible outcome: book-ocr behaves as before, and a consumer gets kn-ontology by installing
  book-ocr. The docs say which imports moved and how a consumer that imports kn-ontology pins it.
- Scope boundary:
  - In scope: the dependency and lock, the import switch, the deletion, the development target,
    the library interface and current-state docs, and the unreleased notes with the migration
    table.
  - Out of scope: re-rendering the target scan's vaults and the Obsidian harness, which run
    under `book-ocr-release-finalization`; the tags; and any consumer repository.
- Data and artifact paths: `pyproject.toml`, `uv.lock`, `Makefile` or `make/`, `src/book_ocr/`,
  `tests/`, `docs/impl/current/book-recovery/`, `docs/releases/unreleased.md`, and a task record.
- Execution path:
  1. Switch, rerun the captured outputs, and run `make ci` and `make quality`.
  2. Make a clean-venv wheel run of ontology, profiles, and packaging.
  3. Run a scratch consumer test: a project depending only on book-ocr's git reference resolves
     kn-ontology, and a project that also pins kn-ontology at another reference fails to
     resolve.
- Acceptance gates:
  - No module below `src/book_ocr/` defines what kn-ontology exports. The layout test now
    refuses a `book_ocr.knowledge.core` package.
  - Every captured output is byte-identical to the post-migration capture in
    [record 0069](records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md).
  - The wheel run passes. Both scratch-consumer cases behave as stated, with the uv version
    recorded.
  - The migration table covers every moved path.
- Documentation target: [Library interface](current/book-recovery/library-interface.md) and
  [Source ontology](current/book-recovery/source-ontology.md).
````

## Implementation and decisions

The owner verified the extraction and supplied the published
[`v1.0.0` release](https://github.com/volod/kn-ontology/releases/tag/v1.0.0).
The PEP 508 dependency names that tag and `uv.lock` resolves it to
`c14010b8456a58061c14a8d994dee3b37f655c61`. The tag's Python distribution identifies as
`0.1.0`, which the package writer reads from the library's installed metadata.

The 55 staging modules and their ported tests were removed. Book adapters use the installed
library and retain their public entry points. The printed-index personal-name regression
now runs beside the index adapter. The book catalog composes the library's five families.
RDFLib stays a direct dependency of the test extra and comes through kn-ontology at runtime.
The wheel smoke now exercises the four profile renders over the installed command.

## Acceptance evidence

Accepted on 2026-12-07 with Python 3.12.16 and uv 0.13.7. The captures used the two
six-page planted PDF books from
[record 0069](0069-kn-ontology-extraction-kn-ontology-record-contracts.md), their prepared
synthetic recovery runs and reviewed reference schemes, and no model or GPU stages.

| Gate | Result |
| --- | --- |
| Published extraction | Python 3.12 and 3.13 CI and a clean Git install passed. The fixture built three expected concepts and the installed catalog matched the five baseline schemas. [Extraction record](0071-kn-ontology-extraction-kn-ontology-library-extraction.md) |
| Capture | Replayed `tests/helpers/ontology_capture.py` from copies of the original prepared inputs, using a private bind mount to preserve the recorded paths. All 552 regular files matched the post-migration capture byte for byte, including the package manifest and members, and all 8 symlinks retained their targets. A differing file, link, or path set would fail the comparison. |
| Layout and adapters | The layout test failed against the original staging package. After removal, the focused pytest run over `tests/knowledge`, `tests/knowledge_package`, `tests/test_package_layout.py`, and `tests/contracts/test_catalog.py` passed 115 tests. The printed-index case checks both candidate terms and accepted concepts and aliases. |
| Clean wheel | `make build` built both distributions. In a fresh venv, `uv pip install <wheel>` installed the Git dependency and `python -I <checkout>/tests/wheel_smoke.py` from an empty directory passed. The smoke found all 21 planted concepts and 39 graph edges, rendered and validated all four profiles, and verified the 26-member package and its library version. It also passed the recovery, projection, and Tesseract-backed hybrid controls. |
| Consumer Git install | A scratch fixture snapshot of the working tree provided a local Git ref. A consumer naming only that book-ocr ref passed `uv sync --python 3.12` and installed kn-ontology from the resolved release commit. With a matching direct pin, `uv lock --python 3.12` passed. A different reference, `121e6feac75a842ea04280d89e992fe876e76a01`, failed `uv lock` with conflicting URLs for kn-ontology. |
| Editable checkout | `make kn-ontology-editable` refused a missing `KN_ONTOLOGY_DIR` and accepted a root-relative checkout. The installed metadata reported an editable source, the lock SHA-256 stayed the same, and `make bootstrap` restored the locked release. |
| Schema and import migration | `make check-contracts` reported 29 families and zero findings. Comparison with the pre-adoption tree accounted for all 55 staging import paths in the [migration table](../../releases/unreleased.md#ontology-library-imports). |
| Repository CI | `make ci` passed 784 tests and type-checked 489 source files. Formatting, lint, complexity, shell lint, schemas, links, plan integrity, and the closed-research register passed. |
| Release quality | `make quality` passed 784 tests with 91.55% coverage with branch measurement enabled against the 90% floor. Markdown checks and both distribution builds passed. |

## Handoff

The plan moves from 4 tasks (2 agent, 2 human) to 2 (1 agent, 1 human). The adoption and
published extraction are accepted, and `kn-ontology-extraction` is shipped. The optional
`stage-4-implementation-audit` and `book-ocr-release-finalization` can now start. The latter
owns the target-scan re-render, Obsidian checks, book-ocr release tag, and consumer re-pins.
