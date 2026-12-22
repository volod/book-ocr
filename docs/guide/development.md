# Development Guide

This guide describes the tooling, quality gates, documentation checks, and agent adapters of this
repository. Product behavior is indexed under [current implementation](../impl/current.md), and
operating the recovery commands is the [usage guide](usage.md).

## Setup

Install Git, Make, and uv, then run:

```bash
make bootstrap
make doctor
make run
```

Heavy runs -- the recovery-tool survey, a pilot or full-book run on a GPU -- and the evidence they
produce follow [heavy runs and evidence](heavy-runs-and-evidence.md).

The lockfile is committed. After changing dependencies in `pyproject.toml`, run `make lock` and
include the resulting `uv.lock` change.

### CUDA setup

After `make book-survey-install BOOK_SURVEY_ENVS=mineru-cuda`, run `make doctor-cuda`.
`make doctor` includes the same checks when the engine directory exists. Quick-start runs
them after installing the engine and before downloading weights. No book is needed.

On Debian or Ubuntu with system Python 3.12, install the build prerequisites with
`sudo apt-get install build-essential libpython3.12-dev ninja-build`. Match the headers to
the interpreter in `$DATA_DIR/venvs/book-mineru-cuda/bin`. Ninja from that environment
also works. The checks exercise C and C++ compilation, local socket binding, the NVIDIA
driver, Triton initialization and a vLLM FlashAttention kernel on the GPU.

For FlashInfer sampling, point `CUDA_HOME` at a toolkit compatible with the GPU and host
compiler. The check runs a sample, which may compile kernels on first use. For native
CUDA sampling, explicitly export `VLLM_USE_FLASHINFER_SAMPLER=0` for setup and recovery.
This retains FlashAttention. Check the actual backend in
`$DATA_DIR/cache/book-ocr-engines/mineru-standard-cuda.log` during the run.

### Local ontology checkout

For co-development, bootstrap book-ocr and install the local kn-ontology checkout in editable
mode.

```bash
make bootstrap
KN_ONTOLOGY_DIR=../kn-ontology make kn-ontology-editable
```

The target resolves relative paths from the book-ocr root and installs the checkout editable
into `.venv` using the dependencies already installed by `make bootstrap`. It leaves
`uv.lock` intact. Run `make bootstrap` again to restore the locked Git release.

## Quality workflows

`make ci` is the required fast gate. GitHub Actions runs its explicit alias, `make ci-github`, on
Python 3.12 and 3.13 after `uv sync --locked --extra dev`. It checks formatting, Ruff rules, mypy,
complexity, shell scripts, documentation links, specification and plan integrity, and tests.

`make quality` adds branch coverage, Markdown style, and source/wheel builds. Run it before release
or after changing project infrastructure. `make quality-report` reports files over the 250-line soft
limit without turning cohesion into a numeric failure.

## Package layout

```text
src/book_ocr/                    `__init__.py` (project identity) and `__main__.py` only
src/book_ocr/cli/                the Typer app; commands grouped by domain in cli/<domain>/
src/book_ocr/recovery/           book recovery
    pipeline/ stages/ preprocess/ recognition/ ledger/ correct/ resolve/
    document/ (structure, flow, assets)  review/
    evaluation/ (metrics, compare, survey, pilot)
    publication/ (vault, validate, projection, citations)
src/book_ocr/knowledge/          ontology and knowledge graphs
    ontology/ apparatus/ candidates/ taxonomy/ graph/ recognition/ vault/ corpus/
src/book_ocr/knowledge_package/  the knowledge package that bundles both domains' outputs
src/book_ocr/contracts/          record families, export contracts, schema catalog
src/book_ocr/support/            paths, files, PDF diagnostics, host probes
src/book_ocr/testing/            synthetic scans and runs for tests and consumers
src/book_ocr/devtools/           documentation and plan checks
schemas/                         committed JSON Schemas of every record family
registry/                        the committed key registry manifest
samples/                         page lists and run profiles of a target book (no page content)
make/                            make targets by section, included by the root Makefile
tests/                           tests mirroring src/book_ocr/, plus governance tests
```

Tests mirror the source tree: `tests/<path>/` tests `src/book_ocr/<path>/`, a test that crosses a
whole domain sits at that domain's root, helpers shared across domains live in `tests/helpers/`,
and committed fixtures in `tests/fixtures/`. `tests/test_package_layout.py` keeps `contracts` and
`support` below both domains, keeps `devtools` out of the product, and bounds where the knowledge
domain still reads recovery internals.

Run `make help` for every workflow target. The root `Makefile` is only the entry point: it
includes `make/*.mk`, and each file opens a `##@` section that `make/help.awk` prints as one
group. `config.mk` holds the shared variables and the recipe guards (`REQUIRE_BOOK_OCR`,
`require_var`). Gates, environment, code checks, documentation, and contracts come first, then
the operator sections in the order of the `cli/` domains: recovery, multi-scan recovery,
publication, knowledge, evaluation and survey, and the Obsidian harness.

## Direct uv commands

Make targets are the stable workflow. For one-off dependency debugging:

```bash
source scripts/shared/common.sh
bocr_load_env
uv <command>
```

This resolves `DATA_DIR`, moves supported tool caches with it, and avoids cross-filesystem link
warnings.

## Runtime artifacts

Write generated data under `$DATA_DIR/<method>/<run-id>/`. Use a stable method name and a unique run
id. Keep fixtures under `tests/` only when they are small, deterministic, safe to publish, and
required for CI.

`.env.example` declares `DATA_DIR=.data`, and relative values resolve against the project root.
Ruff, mypy, pytest, and complexipy caches stay below the same root. `.gitignore` excludes runtime
artifacts, local environments, secrets, caches, and root build outputs without hiding same-named
source subpackages.

## Project identity

The distribution, import package, commands, and version are documented in
[product core](../impl/current/product-core.md).

## Record contracts

`make check-contracts` (inside `make ci`) regenerates the JSON Schema of every record family in
`src/book_ocr/contracts/catalog.py` and fails on any byte of drift in `schemas/`. After a
deliberate contract change, `make generate-contracts` rewrites the files; commit them with the
model change. Both targets also cover `registry/key-registry.json`, the manifest of the key kinds in
`src/book_ocr/contracts/keys.py`. Its digest moves only when a kind is added or retired, and
consumers pin it. The contracts themselves are the
[library interface](../impl/current/book-recovery/library-interface.md#record-contracts).

## Documentation checks

`plan_model.py` reads the capability registry and task metadata. `plan_integrity.py` checks group
placement, lane statuses, required metadata, registry order, and forward-only language.
`plan_dependencies.py` checks open task references across both lanes for unknown IDs, cycles, and
required work that depends on optional work.

`make plan-status` uses `plan_summary.py`. It counts work and surfaces lane
priority after filtering tasks whose explicit prerequisites are still open. Contributors verify
manual prerequisites before taking a task.

`make lint-spec-plan` also runs `research_register.py` over the
[closed-research register](../impl/future-research.md). It reports, with the register line:

- a `##` heading that is not a backticked task id followed by ` -- ` and the question;
- a section whose id is still an open task in the plan, or appears twice;
- a missing, repeated, out-of-order, or empty `Question`, `Answer`, `Reopening condition`, or
  `Do not re-run` part. Part headings match without case, and extra `###` subsections are allowed;
- a `- Reopening task:` line that is not a list of backticked IDs, or that names a task not open in
  either plan lane. When the owning task leaves the plan, the check fails until the section is
  updated.

Fenced examples are ignored, so the register header can show the section shape. The plan's
forward-language check does not read the register, which records history by design, and
`make plan-status` does not read it either. Reviewers judge whether a reopening condition is a
number or a change in the world.

`make lint-doc-links` uses `doc_links.py` to validate relative links and heading anchors before a
Git commit is required. Fixtures in `tests/devtools/` exercise the failure cases of every check,
including invalid task graphs, cross-lane scheduling, and refused register shapes, rather than only
asserting that the repository passes.

## Agent instructions

[AGENTS.md](../../AGENTS.md) contains shared rules and points agents to the relevant workflow.
Use repository checks to enforce testable rules and keep detailed procedures in this guide.

- Codex discovers the root policy and supports discovery of narrower instructions along the
  working-directory path. [Codex instruction discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- Claude Code expands the `@AGENTS.md` import in [CLAUDE.md](../../CLAUDE.md).
  Use `/memory` to inspect loaded instructions. [Claude Code memory](https://code.claude.com/docs/en/memory)
- Cursor Agent uses the root policy directly and supports scoped rules for directory-specific
  guidance. [Cursor rules](https://cursor.com/docs/rules)
- [GEMINI.md](../../GEMINI.md) routes Gemini contributors to the shared policy.
