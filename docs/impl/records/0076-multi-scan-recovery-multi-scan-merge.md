# multi-scan-merge

## Work contract

```markdown
#### multi-scan-merge

No single scan of the edition is complete, and the operator needs one result built from the best
page of each.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: CLEAR
- Requires: `multi-scan-compare`
- Dependencies: none.
- User-visible outcome: `book-ocr scan-merge` and `make merge-scan` compose a merged source PDF
  with a provenance plan, recover it while reusing the inputs' recognition, and leave an ordinary
  run that the quick-start publication steps finish.
- Scope boundary: Whole-page selection, the merged PDF, the merge plan, reuse from several runs,
  and the publication steps. Correcting text across scans is out of scope.
- Data and artifact paths: `<out>/source/merged.pdf`, `<out>/merge-plan.json`, `<out>/runs/`.
- Execution path: `book-ocr scan-merge --in A --in B --out DIR` over the synthetic edition.
- Acceptance gates: The merged run holds every planted slot once in printed order from its
  planted winner, reuses every recognition stage, and recovers the planted text; `make ci` passes.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

## Implementation and decisions

`compose.py` copies each slot's winning page byte for byte into `source/merged.pdf` and writes
`merge-plan.json` (`book-ocr.merge-plan`). `merge.py` starts an ordinary run over it under the
first input's stages. Reuse now spans several runs: the run configuration gained the additive
`reuse_also` list, the `ReuseIndex` searches every listed run, and a reused stage record names
the run that supplied it. The plan records the run directory before recognition, so a rerun
with the same `--out` resumes. `scripts/quick-start/finish.sh` now holds quick-start steps 3-5
for both quick-start and `scripts/multi-scan/merge.sh`; both scripts set `errtrace` so the
failure message still names the failing step inside the shared function.

Decisions:

- Whole pages are merged by building a new source PDF, not by copying ledgers between runs, so
  the merged run is an ordinary run: every block traces to a page of its own source, and the
  plan maps that page back to its input.
- The run-config schema changed additively at `1.0.0`: an existing `config.json` without
  `reuse_also` still reads, so existing runs resume.

## Acceptance evidence

Accepted on 2026-12-10.

- `.venv/bin/python -m pytest -q tests/recovery/multiscan/test_merge.py
  tests/recovery/pipeline/test_reuse_runs.py tests/cli/test_merge_scan.py`: passed. Each merged
  page decodes to its planted page and winning scan, `reused_stages` is 12 and
  `recomputed_stages` 0 with each layout record naming the input that read it, the merged run's
  structure reads printed pp. 1-10 in order, a rerun resumes the same run, and other inputs or a
  changed merged PDF are refused.
- A first version lost the run directory when it wrote the final plan, so a rerun started a new
  run; the resume test caught it and pins the fix.
- `make ci` passed on the resulting tree.

## Handoff

The real-scan comparison, merge, and approval of the two development scans is the open
`multi-scan-target-run` task. Plan counts before this work: 0 tasks; with the capability planned: 4
(3 CLEAR, 1 RUN NEEDED); after the three accepted tasks left the plan: 1 (RUN NEEDED). The
`multi-scan-recovery` registry row is `shipped`; current state is
[multi-scan recovery](../current/book-recovery/multi-scan.md).
