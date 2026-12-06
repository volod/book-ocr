# AGENTS.md project rules

This file is the canonical instruction source for every coding agent in this repository.
Tool-specific files contain only integration-specific routing.

## Development guardrails

- **Git:** Do not commit, push, rewrite history, or revert user changes unless explicitly asked.
- **Scope:** Preserve unrelated work. Diagnose without changing code when the request is diagnostic.
- **Python:** Support Python 3.12 or newer. Use `uv`, `uv.lock`, and `pyproject.toml` for dependency
  management. Use Make targets for standard workflows. Before a direct `uv` command, source
  `scripts/shared/common.sh` and run `bocr_load_env`.
- **Typing:** Keep production code fully typed. Do not add `from __future__ import annotations`.
- **Paths:** Never hardcode machine-specific absolute paths. Resolve from the project root and
  honor `.env` and `DATA_DIR`.
- **Secrets:** Never commit credentials or include them in logs, tests, fixtures, or documentation.
- **Dependencies:** Add the smallest justified dependency. Update `uv.lock` in the same change.
  Recognition engines are never package dependencies: they run from isolated environments under
  `$DATA_DIR/venvs/` or from an optional extra, and installing the package downloads no model.
- **Heavy compilation:** a survey install that compiles C++/CUDA caps parallelism with
  `bocr_max_jobs` from `scripts/shared/common.sh`; never inline the formula.
- **Copyrighted material:** never commit a page image or recovered text of a real book -- not in
  `tests/`, `samples/`, docs, or records. CI uses synthetic pages with known ground truth.

## Code organization

- Production Python lives under `src/book_ocr/`, in two domains: `recovery/` (scanned PDF to
  reviewed, published text) and `knowledge/` (ontology, term candidates, taxonomy, knowledge
  graphs, and their vaults). `knowledge_package/` composes both; `contracts/` and `support/` sit
  below them and import neither; `devtools/` holds repository checks no product module imports.
  The package root holds only `__init__.py` and `__main__.py`.
- Tests mirror the source tree: a module under `src/book_ocr/<path>/` is tested under
  `tests/<path>/`; a test that crosses a whole domain sits at that domain's root. Helpers shared
  across domains live in `tests/helpers/`, and committed fixtures in `tests/fixtures/`. Synthetic
  fixtures a consumer may also use live in `src/book_ocr/testing/`.
- A package with more than about a dozen modules groups them into subpackages along a functional
  seam, and a module name does not repeat its package (`survey/smoke/run.py`, not
  `survey/survey_smoke.py`).
- `src/book_ocr/cli/` owns command parsing: one Typer app, `book_app`, one module per command,
  grouped by domain in `cli/<domain>/`.
  Domain behavior belongs in focused modules, not in CLI handlers or top-level shell scripts.
- Record contracts live in `src/book_ocr/contracts/` and are registered in `catalog.py`. A contract
  change regenerates `schemas/` with `make generate-contracts` in the same change; the drift check
  in `make ci` refuses anything else. A change to an export contract (`projection`, `references`,
  `markers`) is a consumer-visible interface change and goes through the spec first.
- The library never imports a consumer. A default path falls back to `DATA_DIR`; every public
  entry point takes explicit source and output paths.
- Prefer cohesive modules and functions with small interfaces. Reuse existing code and avoid
  parallel implementations of one rule.
- Aim to keep tracked Python and shell files at or below about 250 lines. Split only at a clear
  functional seam; cohesion is more important than the number.
- Use named constants instead of unexplained literals and `logging` instead of `print()` in
  production code.
- Runtime output belongs under `$DATA_DIR/<method>/<run-id>/`, never inside `src/`.
- Shared shell behavior belongs in `scripts/shared/common.sh`. Every tracked shell function must
  use the `bocr_` prefix because sourced functions share one namespace.

## Tests and quality

- Add or update tests with every behavior change. A bug fix includes a failing regression case.
- Keep tests deterministic and network-free unless a task explicitly declares an external run.
- `make ci` is the required gate: format check, lint, typing, tests, complexity, shell lint,
  documentation links, and spec-plan integrity.
- `make quality` adds coverage, Markdown lint, and a package build. Fix findings at their source;
  do not weaken checks to fit new code.
- Use `make format` to apply formatting. Fix Markdown findings by hand.

## Start work

- Inspect `git status --short` and read the relevant specification, current docs, and tests.
- For a named plan task, check its dependencies and acceptance gates and open a numbered
  [task record](docs/guide/planning-workflow.md#record-file-naming) before editing. When asked to
  pick work, use `make plan-status` and check any external or manual dependencies.
- Fixes and maintenance can start directly when the request defines the scope. For new capabilities
  or changes to product promises, follow the [planning workflow](docs/guide/planning-workflow.md)
  before implementation.

## Local runs and evidence

A real-model run recorded as evidence uses the strongest local model that fits the host, never a
sub-7B smoke model unless the operator asks. Development hosts have an NVIDIA GPU: a run whose
profile can use it fails when the GPU is unusable and never falls back to the CPU silently, and
its evidence names the GPU and the stages that used it. A measured result in the current docs or
a record states what ran, on what, and when, every load-bearing number with its reading, and
what would overturn it; it cites no host-local `$DATA_DIR` run path. Read
[heavy runs and evidence](docs/guide/heavy-runs-and-evidence.md) before either.

## Finish work

- Review the diff against the requested scope and check the normal entry point and failure paths.
- Update the narrowest [current-state page](docs/impl/current.md) for changes to available behavior.
  Keep verification methods and durable findings there. Tooling and checks that come with the
  template are described in the [development guide](docs/guide/development.md).
- For planned work, preserve the original task and capture acceptance evidence in its
  [task record](docs/impl/records/README.md). Remove accepted tasks from the
  [forward plan](docs/impl/plan.md), update dependent tasks and registry status as needed, and report
  before/after task counts and the capabilities affected.
- When research closes negative, add its section to the
  [closed-research register](docs/impl/future-research.md) in the same change.
- Run relevant tests and `make ci`. Report failures and skipped gates explicitly. Leave unresolved
  acceptance work open.
- Inspect `git diff --check` and `git status --short`. Clean up temporary resources you started --
  background tasks, model servers, survey containers holding the GPU or a port -- and preserve
  runtime evidence under `DATA_DIR`.

Use ASCII in code, logs, comments, documentation, and generated output.
