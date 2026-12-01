# 0051 -- book-review-queue-resolution

## Work contract

```markdown
#### book-review-queue-resolution

Exercise queue decisions on a seeded sample of the release vault. The review must show that a
decision follows its source region and that remaining uncertainty stays visible. MinerU
reports no confidence, so its queue holds formula, table, unreadable-region, and cross-check
entries only; the misreadings it makes silently are `book-silent-misreading-routing`'s question.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Requires: `book-pilot-reference-transcription`
- Dependencies: Agent support: draw a seeded sample across chapters and page classes from the
  [local worksheet](current/book-recovery/uncertainty-and-review.md#local-worksheet) queue,
  including unresolved technical content and missing regions where present; write a proposed
  verdict per entry with its crop and the scan evidence; after the verdicts are recorded,
  republish and check the outputs. Human step that gates completion: the owner records the
  verdicts -- their own in the worksheet, or the agent's proposals under delegation.
- User-visible outcome: an operator can resume decisions and see the reviewed text and remaining
  markers in the republished vault and corpus.
- Scope boundary: resolve the release sample through the queue and republish from the overlay.
  Remaining uncertainty stays visible, with chapter-by-chapter cleanup at the operator's
  discretion.
- Data and artifact paths: the overlay and review queue inside the run directory.
- Execution path: use the library's review, render, project, and validate commands on the selected
  profile. Pin the resulting artifacts for the Obsidian acceptance and standalone release.
- Human step: record a verdict per sampled entry -- accept raw, accept the candidate, enter the
  text, or mark it illegible -- own or delegated.
- Acceptance gates: every sampled item carries a verdict that names who decided; the refreshed
  outputs validate, preserve provenance, and report queue size before and after. Remaining
  markers and scan links resolve in both exports. Record the new output digests if decisions
  change them.
- Documentation target: `docs/impl/current/book-recovery/full-run-evidence.md`.
```

## Implementation and decisions

The release profile's queue is empty. MinerU reports no confidence, and with one reading per
block the resolver opens no span, so the queue built for the release-candidate run of the target
scan on 2026-12-01 holds 0 entries: no low-confidence, formula-table, unreadable, or failed-page
entry to sample, decide, and republish. The optional recognition cross-check adds advisory flags
(3,982 on that run); their verdicts are not text decisions, and their precision belongs to
`book-ontology-vault-review`. The queue mechanics the task would exercise -- a decision follows
its source region across a ledger rebuild, remaining markers stay visible in both exports -- are
pinned on synthetic runs (record 0036's map: overlay anchoring, markers, resume). What the empty
queue hides is the misreadings MinerU makes without a signal, about two per thousand words on
the pilot; `book-silent-misreading-routing` owns that.

## Acceptance evidence

Status: **closed** on 2026-12-01 with nothing to resolve: 0 queue entries before and after, the
release vault and corpus unchanged (record 0050's digests). Closed at the owner's direction not to
spend review time where a person's verdict cannot change the recovery.

## Handoff

`book-vault-obsidian-acceptance` no longer waits on this task.
