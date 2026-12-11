# multi-scan-approval

## Work contract

```markdown
#### multi-scan-approval

The operator has no recorded, reviewable decision that a final result is good enough to use.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: CLEAR
- Requires: `multi-scan-compare`
- Dependencies: none.
- User-visible outcome: `book-ocr scan-approve` and `make approve-scan` walk the operator through
  computed checks and a seeded page sample, write a prompt for Claude Code or a second-opinion
  model, fold in its verdicts, and write an approval record bound to the artifact digests.
- Scope boundary: The checklist, the sample, the interactive session, the prompt file, the
  verdict file, and the approval record. No command sends anything to a model.
- Data and artifact paths: `<result>/approval/`.
- Execution path: `book-ocr scan-approve RESULT` driven by scripted answers in tests.
- Acceptance gates: A scripted session writes a valid record, refuses approval over a failing
  check without a stated override, folds in an agent verdict file, and reports a stale approval
  after the artifact changes; `make ci` passes.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

## Implementation and decisions

`approval/` computes the checks, draws a seeded sample (worst pages, pages decided by quality in
a merge, and a seeded draw), writes each sample page's text and `approval/prompt.md`, and runs an
interactive session through an injected asker. The `book-ocr.scan-approval` and
`book-ocr.scan-approval-verdicts` contracts are new; the approval contract itself refuses an
approval over a failed check that has no stated override. `book-ocr scan-approve` and
`make approve-scan` drive it; `--status` reports whether an approval still holds.

Decisions:

- The prompt is a local file and no command calls a model. The operator hands it to Claude Code
  or another model that reads images; the verdict file binds to the sample through a digest of
  the sampled pages and their text, so verdicts for another sample are ignored.
- Typer in this environment ships without Click, so the command validates a choice itself and
  asks again.

## Acceptance evidence

Accepted on 2026-12-10.

- `.venv/bin/python -m pytest -q tests/recovery/multiscan/approval tests/cli/test_multiscan.py`:
  passed. A scripted session writes a valid record bound to the artifact digests, the same seed
  draws the same sample, a failed vault check blocks `approved` until accepted with a reason, a
  deferred session writes the prompt and a later one folds in the agent's verdicts and suggests
  `needs-work` for a major error, a verdict file for another sample is ignored, and changing the
  quality manifest turns the approval stale.
- `make ci` passed on the resulting tree.

## Handoff

The real-scan comparison, merge, and approval of the two development scans is the open
`multi-scan-target-run` task. Plan counts before this work: 0 tasks; with the capability planned: 4
(3 CLEAR, 1 RUN NEEDED); after the three accepted tasks left the plan: 1 (RUN NEEDED). The
`multi-scan-recovery` registry row is `shipped`; current state is
[multi-scan recovery](../current/book-recovery/multi-scan.md).
