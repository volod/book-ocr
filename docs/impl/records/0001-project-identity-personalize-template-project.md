# 0001 -- personalize-template-project

## Work contract

The original plan task, as it stood in the template:

```markdown
#### personalize-template-project

Personalize a new GitHub repository created from this template before starting product work.

- Serves: `project-identity` -- [Project identity](../design/spec.md#project-identity)
- Agent status: CLEAR
- Dependencies: A checkout of the new repository and a project name and short description. Use
  the owner's explicit choices and project-specific details already in the spec or README. Treat
  starter placeholders as missing. Identify the new repository and its slug from `origin` and
  fill gaps from its GitHub metadata, available on the repository page or via
  `gh repo view OWNER/REPO --json name,description,url`. A repository slug and a display name can
  differ. Ask the owner only for details that remain missing or ambiguous.
- User-visible outcome: The README describes the new project, and the installed package and
  commands use its identity.
- Scope boundary: Update starter names, URLs and links, setup examples, and repository layout.
  Replace the template setup instructions in the README with the project's own setup. Keep existing
  product requirements, planning rules, and quality gates. This task covers identity and packaging.
- Data and artifact paths: `src/agent_py/`, `tests/`, `pyproject.toml`, `uv.lock`, `Makefile`,
  `README.md`, `AGENTS.md`, `docs/`, and any other tracked scripts or configuration with
  project-specific references. Use the
  [record file naming rules](../guide/planning-workflow.md#record-file-naming)
  to name and index the task record under `docs/impl/records/`.
- Execution path: Capture the initial `make plan-status` counts and open a task record before
  editing. Use the resolved project name to choose a valid distribution name, a non-keyword Python
  import name, and CLI names for both entry points. Move `src/agent_py/` and update imports,
  metadata, tests, coverage and mypy settings, Make targets, agent instructions, and docs. Use the
  actual repository URL for repository links and update links to moved paths and renamed headings.
  Use the resolved description for the README and package metadata, and use it for the spec purpose
  if the spec still contains starter text. Regenerate the lockfile with `make lock` and install
  with `make bootstrap`.
- Acceptance gates: Audit tracked files for starter names and URLs. Replace active references and
  preserve historical evidence in task records. Verify the installed import and CLI with
  `make doctor` and `make run`, run the renamed plan command, and pass `make build`. Verify the
  README and package metadata agree on the project description. Document the resulting identity in
  a new `current/product-core.md` page linked from the [areas index](current.md#areas), point the
  `project-identity` registry row at it, and replace the
  [starter identity](../guide/development.md#starter-identity) section of the development guide
  with a link to it. Follow the
  [completion workflow](../guide/planning-workflow.md#completion-transition) to record the evidence
  and plan counts. When removing this task, retire the template-only assertion in
  `tests/quality/test_plan_summary.py` that expects it as the first task, then run `make ci` on the
  resulting tree. If the identity remains unresolved, identify the missing input and leave the task
  open.
- Documentation target: A new `current/product-core.md` page listed in the
  [areas index](current.md#areas).
```

## Implementation and decisions

The repository was created from the agent-py template for the scanned-book recovery library that
lived in loc-lm-bench. The owner named it `book-ocr` on GitHub (`volod/book-ocr`) and asked for a
standalone `book-ocr` command and library; the description comes from that purpose.

| Starter | Now |
| --- | --- |
| Distribution `agent-python-project` | `book-ocr` |
| Import package `agent_py` (`src/agent_py/`) | `book_ocr` (`src/book_ocr/`) |
| Command `agent-py` (argparse, `info`) | `book-ocr` (Typer app `book_ocr.cli.book_app`, `info` among the recovery commands) |
| Command `agent-py-plan` | `book-ocr-plan` |
| Shell prefix `apy_` | `bocr_` |
| `https://example.com/agent-python-project` URLs | `https://github.com/volod/book-ocr` |

Decisions:

- **Typer, not argparse.** The recovery commands are a Typer application a consumer mounts under
  its own CLI (`add_typer`), so the starter's argparse parser was replaced rather than kept beside
  it. `book-ocr info` keeps the identity smoke the template provided, and `python -m book_ocr`
  runs the same command.
- **The starter identity section** of the development guide became a link to the new
  [product core](../current/product-core.md) page, and the template-only assertion that the plan
  starts with this task became a check that the repository plan is valid and names both lane
  priorities (`tests/quality/test_plan_summary.py`).
- The spec's purpose, scope, architecture, and registry describe the product; the template's
  governance sections (documentation integrity, extending the spec, plan integrity) are kept
  unchanged.

## Acceptance evidence

Accepted on the resulting tree.

- Starter names: `grep` for `agent_py`, `agent-py`, `agent-python-project`, `Agent Python
  Project`, `apy_`, and `example.com` over tracked files finds none outside this record.
- `make bootstrap` installed the locked environment; `make doctor` printed `book-ocr`; `make run`
  printed `book-ocr 0.1.0 (book_ocr)`; `make plan-status` ran under its new name.
- `make build` wrote `book_ocr-0.1.0.tar.gz` and `book_ocr-0.1.0-py3-none-any.whl`.
- The README and `pyproject.toml` carry the same description: "Recover a scanned PDF book into a
  reviewable Obsidian vault and a page-cited retrieval corpus".
- `make ci` green on the resulting tree; the counts and the full gate run are in the
  [extraction record](0030-scanned-book-recovery-book-recovery-library-extraction.md), which landed
  in the same change.

## Handoff

Plan counts: 1 task before (agent 1, `CLEAR`); this task left the plan. The `project-identity`
registry row now points at [product core](../current/product-core.md). No remaining work.
