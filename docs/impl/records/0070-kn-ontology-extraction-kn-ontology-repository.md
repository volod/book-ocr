# 0070 -- kn-ontology-repository

## Work contract

````markdown
#### kn-ontology-repository

The library needs its own repository before code can move. The owner creates `volod/kn-ontology`
from the `agent-py` template. The agent then personalizes it as
[record 0001](records/0001-project-identity-personalize-template-project.md) did for this
repository. It writes kn-ontology's specification and capability registry from the
[library's scope](../design/kn-ontology.md#the-librarys-scope), and plans the code intake as a
task that this repository's `kn-ontology-library-extraction` carries out.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: BLOCKED BY HUMAN
- Dependencies: the owner creates the repository from the template and gives the agent a
  checkout. The agent can prepare the specification text and the registry now, from the
  design page.
- User-visible outcome: kn-ontology exists with its identity, its governance and CI, a
  specification whose registry lists the library's capabilities, and a plan for the intake.
  Knowledge ordering for linear artifacts is listed as a planned research capability.
- Scope boundary:
  - In scope: the identity, the README, the specification, the registry, the plan, and green CI
    on the template's skeleton.
  - Out of scope: the code, which comes with `kn-ontology-library-extraction`; any tag; and any
    other repository.
- Data and artifact paths: the kn-ontology checkout. Here, a task record.
- Execution path: the owner creates the repository. The agent personalizes it, writes the
  specification and the plan, and runs `make ci` and `make plan-status` there.
- Human step: creating `volod/kn-ontology` from the template, and asking for each commit and
  push.
- Acceptance gates:
  - The repository exists and its `make ci` passes.
  - Its registry names every capability in the library's scope, each with an evaluation, and
    its plan holds the intake task.
  - Nothing in it names a book-ocr type.
- Documentation target: [kn-ontology design](../design/kn-ontology.md), with a link to the
  repository's specification.
````

## Implementation and decisions

The owner supplied the template checkout for `volod/kn-ontology` on branch
`ko-01-initial-extraction`. Repository identity, packaging, governance, and the library's spec,
plan, and capability registry were prepared together with code intake. The startup smoke is
a Python fixture through Make. The registry includes knowledge ordering as planned research.

## Acceptance evidence

Status: accepted locally on 2026-12-07. In the personalized target checkout, `make bootstrap`,
`make ci` (82 tests), `make plan-status`, `make lint-md`, `make doctor`, and `make run` passed.
The checkout contains the typed library and its plan tracks coverage, first publication,
and optional knowledge-ordering research.

## Handoff

The book-ocr plan moves from five tasks (three agent, two human) to four (two agent, two human).
`kn-ontology-repository` closes, and the external evidence for extraction moves to the
human-assisted lane. The `kn-ontology-extraction` capability stays planned through adoption.

The [standalone specification](https://github.com/volod/kn-ontology/blob/main/docs/design/spec.md)
and [extraction record](0071-kn-ontology-extraction-kn-ontology-library-extraction.md) carry
the library contract and the remaining gates.
