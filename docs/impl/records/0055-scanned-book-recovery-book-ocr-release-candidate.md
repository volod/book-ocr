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

Status: open. The agent's gates pass on the candidate tree. The human step remains: merge into
`main` and push the tag. The tagged commit's `make quality` is re-run after it.

Host: the RTX PRO 3000 Blackwell laptop (Intel Core Ultra 7 265HX), CPython 3.12.3, CPU only,
on 2026-12-02. Branch `bo-05-release-candidate` from `main` at `d3cd014`.

| Gate | Result |
| --- | --- |
| `make quality` | Format, lint, mypy (451 files), complexity, shell lint, 0 broken links, 0 plan and register findings, 28 contract families with 0 findings, 708 tests, 91.24% branch coverage against the 90% floor, Markdown lint, and both distributions (`book_ocr-1.0.0rc1.tar.gz`, `book_ocr-1.0.0rc1-py3-none-any.whl`) |
| Clean-venv wheel | The wheel was installed into a fresh Python 3.12 venv and run from an empty directory outside the checkout. `book-ocr info` reported `1.0.0rc1`. `tests/wheel_smoke.py` passed in 9.3 s with a 296 MB peak. It covered recovery of the 11-page synthetic book with an interruption and resume, the review queue, a valid vault, 5 projected documents with 3 markers, and the CLI dry run, planted failure, and resume (11 cached stage results). It also covered the planted ontology (21 concepts, a 39-edge graph), the fixture knowledge package (25 members verified, `local-only`), and the native, raster, and mixed PDF controls in column order with the table |
| Schemas and export readers agree | The installed wheel's `export_problems` against the checkout's `schemas/` found nothing, for all 28 families |
| Install documented | The library interface and the release notes give the tag install and the uv source line |

The wheel's SHA-256 is not recorded as an identity. It is built from a tree that includes this
record, and wheel builds are not byte-reproducible, so the tag is the identity a consumer pins.

## Handoff

- **Owner:** merge `bo-05-release-candidate` into `main`, then push the tag:

  ```sh
  git tag v1.0.0rc1 <merge-commit> && git push origin v1.0.0rc1
  ```

- **Agent, after the tag:**
  - Re-run `make quality` and the wheel smoke on the tagged commit, mark this record accepted,
    and remove the task from the plan. That releases `book-contract-namespace` and
    `book-kn-consumer-acceptance`.
  - Pin loc-lm-bench to the tag and repeat its parity and contract checks
    (`book-contract-namespace`).
- Plan counts are unchanged until the tag: 10 tasks (4 agent, 6 human).
