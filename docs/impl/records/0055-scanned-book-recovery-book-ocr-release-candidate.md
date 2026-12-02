# 0055 -- book-ocr-release-candidate

## Work contract

```markdown
#### book-ocr-release-candidate

Stage 2 and Stage 3 consumers each verify against a tagged build they pin, and the owner's
Obsidian checks come at the end. A release candidate tagged once the knowledge package exists
gives both consumers that build now; the final release `book-ocr-release` follows the checks.

- Serves: `scanned-book-recovery` -- [Reusable library and release gates](../design/spec.md#reusable-library-and-release-gates)
- Agent status: HUMAN-GATED
- Dependencies: Agent support: the candidate version (`1.0.0rc1`) in `pyproject.toml`, draft
  release notes, `make quality`, and the clean-venv wheel smoke including the knowledge-package
  fixture; the agent commits and opens a pull request only when the owner asks. Human step that
  gates completion: the owner merges into `main` and pushes the candidate tag there.
- User-visible outcome: a tagged release candidate whose wheel, export contracts, package
  schema, and fixtures loc-lm-bench and KN Event Horizon can pin.
- Scope boundary: the candidate version, notes, and tag. Out of scope -- the owner's Obsidian
  checks and the final release, which come later; a candidate carries no reviewer verdict.
- Data and artifact paths: `pyproject.toml`, the release notes, and the git tag.
- Execution path: `make quality` and the clean-venv wheel run through the CLI and public Python
  API on the candidate commit, then the owner's tag.
- Human step: merge and push the candidate tag.
- Acceptance gates: `make quality` passes on the tagged commit. The wheel built from it passes
  independent API and CLI recovery, resume, vault validation, projection, ontology publication,
  and knowledge packaging on native, scanned, and mixed fixtures. Its schemas and public export
  readers agree, and the library interface documents how to install the candidate.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.
```

The owner merged the knowledge package into `main` on 2026-12-02 and asked the agent to prepare
`1.0.0rc1`.

## Implementation and decisions

- **Version.** `pyproject.toml` is at `1.0.0rc1`, the PEP 440 form of the candidate. `make lock`
  changed only the project's own entry in `uv.lock`. The installed command reports
  `book-ocr 1.0.0rc1`.
- **Release notes.** [`docs/releases/1.0.0rc1.md`](../../releases/1.0.0rc1.md) is new, linked
  from the docs index and the library interface. It covers what the candidate holds, the
  install line for the tag, and the schema digests of the seven contracts a knowledge-package
  manifest lists. It also lists the changes a consumer of the pre-release `main` makes and the
  known limits. The repository had no release-notes convention; one page per tagged build under
  `docs/releases/` starts it.
- **Install docs.** The library interface now installs the tag (`@v1.0.0rc1`) and gives the uv
  source line with `tag`, replacing the bare default-branch source.
- **Tag name.** `v1.0.0rc1`, the name the notes, the install line, and the consumers' pins use.

## Acceptance evidence

Status: accepted on 2026-12-02. The owner merged the candidate (pull request #8) and pushed the
lightweight tag `v1.0.0rc1` on `main` at `4bd2b00`, the merge commit.

Host: the RTX PRO 3000 Blackwell laptop (Intel Core Ultra 7 265HX), CPython 3.12.3, CPU only.

| Gate | Result |
| --- | --- |
| `make quality` passes on the tagged commit | On a branch at `4bd2b00`, before any edit: format, lint, mypy (451 files), complexity, shell lint, 0 broken links, 0 plan and register findings, 28 contract families with 0 findings, 708 tests, 91.24% branch coverage against the 90% floor, Markdown lint, and both `1.0.0rc1` distributions |
| The wheel passes independent API and CLI checks | The documented install, `uv pip install "book-ocr @ git+https://github.com/volod/book-ocr@v1.0.0rc1"`, went into a fresh Python 3.12 venv from GitHub and resolved commit `4bd2b00` (requested revision `v1.0.0rc1`). `book-ocr info` reported `1.0.0rc1`. `tests/wheel_smoke.py`, run from an empty directory outside the checkout, passed in 9.5 s with a 291 MB peak: recovery and resume, review, vault validation, projection, the planted ontology and graph, knowledge packaging (25 members verified), and the native, raster, and mixed controls |
| Schemas and export readers agree | The tag-installed wheel's `export_problems` against the committed `schemas/` found nothing, for all 28 families |
| The library interface documents the install | Its Install section and the [release notes](../../releases/1.0.0rc1.md) give the tag install and the uv source line |

The same day, loc-lm-bench pinned the tag and passed its consumer checks, which closed
`book-contract-namespace` ([record 0052](0052-loc-lm-bench-integration-book-contract-namespace.md)).

## Handoff

- Plan: 10 tasks before (4 agent, 6 human). Closing this task, `book-contract-namespace`, and
  `stage-2-implementation-audit` leaves 7 (2 agent, 5 human).
- `book-kn-consumer-acceptance` no longer waits on a book-ocr task. It waits on the KN owner's
  revision that pins `v1.0.0rc1`. The first `stage-1-finalization` step left, and the steps
  were renumbered.
- Next: the KN owner pins `v1.0.0rc1` (`book-kn-consumer-acceptance`); the owner works the two
  Obsidian checklists.
