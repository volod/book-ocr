# document-citation-multiscan

## Work contract

```markdown
#### document-citation-multiscan

The multi-scan comparison guesses whether two scans are one edition from shared pages alone,
and a merged result does not say what it was made from.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Dependencies: none.
- User-visible outcome: `make compare-scan` prints each pair's relation and every scan's
  citation, and `make merge-scan` refuses a pair the identity records read as `other-edition`
  or `conflict` unless overridden. The merged result names its inputs' citations, and approval
  shows the identity as a check.
- Scope boundary: The comparison, merge plan, and approval records and their reports; the merge
  refusal and its override; `derived_from`; the approval identity check and its question. The
  page ranking and slot alignment do not change.
- Data and artifact paths: the comparison, merge, and approval outputs named in
  [multi-scan recovery](current/book-recovery/multi-scan.md).
- Execution path: `src/book_ocr/recovery/multiscan/`, the multi-scan contracts, and their tests
  on the worn and clean synthetic scans, with a title page planted on the worn scan.
- Acceptance gates: The worn and clean synthetic scans read `same-edition`. A planted second
  edition is refused by the merge without the override. The merged result carries the worn
  scan's citation and both inputs in `derived_from`. An approval of the merged result
  lists the identity check.
- Documentation target: [Multi-scan recovery](current/book-recovery/multi-scan.md).
```

## Implementation and decisions

- Comparison: `compare_results` loads each run once and reads its current identity
  (`identity/match.py` `run_identity`, which recomputes a missing or stale record with the local
  rules, as publication does). Each `ScanSummary` names the citation and level, and the new
  `ScanRelation` rows (`multiscan/relations.py`) give every pair's relation, reason, shared
  text-key tokens, anchor Jaccard, and shared ISBNs. The recommendation names each pair that is
  not one edition and each pair left `uncertain` or `unrelated`; the report has an identity
  section and a relation table, and `scan-compare` prints both.
- Merge: `merge_results` writes the comparison, then raises `MergeRefusedError` for a pair in
  `REFUSED_RELATIONS` (`other-edition`, `conflict`) unless an override reason is given
  (`--override-edition`, `SCAN_OVERRIDE_EDITION` through `merge.sh`). The plan keeps each
  input's citation, every relation, and the reason, and the `MergePlan` contract refuses a
  refused pair without a reason. `multiscan/plan.py` now holds the plan's path, reading, and
  writing, so identification can read a plan without importing the merge.
- Merged identity: `identify_run` reads the plan whose `merged_sha256` equals the run's source
  digest and sets `scan.merged` and `derived_from` (citation and source digest of each input).
  The citation is still read from the merged run's own pages. `book-ocr identify` prints the
  inputs.
- Approval: `compute_checks` opens with an identity check (pass for `isbn` or `title`; warn for
  `content` or `scan`, or for a merge that crossed editions on an override; the detail names a
  merged result's inputs). The session asks whether the citation names the book the operator
  holds; a no fails the check and so blocks approval. `ScanApproval` gains `citation`, the
  identity record joins the judged artifacts, and the approval contracts moved to
  `contracts/scan_approval.py` to keep `contracts/multiscan.py` under the size guide.
- Fixture: the synthetic edition's cover is a title page and its last page prints a colophon
  (`src/book_ocr/testing/imprint.py`); scan id `SECOND` prints the next edition's year, edition,
  and ISBN over the same text.

Decisions:

- The plan's gate "the worn and clean synthetic scans read `same-edition`" needs evidence on
  both scans, but the clean scan lacks the title page. The relation rules were not loosened:
  the edition's last page prints a colophon with the ISBN, as many books do, so both scans share
  an ISBN. The specification's multi-scan evaluation now states the colophon, the
  `other-edition` refusal, and the approval's identity check.
- The comparison, merge plan, and approval contracts changed in place at `1.0.0`: all three are
  new since book-ocr 1.0.0 and ship first in 2.0.0, so no released record reads differently.
- `unrelated` is named but not refused: a supplement scan of missing pages shares no text and
  reads `unrelated`, and the specification keeps such a scan mergeable.
- `identify-match` now refreshes a stale record before relating, instead of relating the stale
  one; it shares `run_identity` with the comparison.
- Defect found by the colophon: a citation without a title dropped its edition, and with
  creators but no title it omitted `Untitled book`, against the specification's form.
  `cite.py` now puts `Untitled book` in the title's place with the edition kept;
  `tests/recovery/identity/test_cite.py::test_untitled_book_stands_in_the_titles_place_and_keeps_the_edition`
  failed before the fix.
- On the clean scan the structure still fits printed p. 9 onto the page that prints p. 10 (the
  gap at the scan's edge, an existing finding in the current-state page); the colophon was
  first placed in the folio band and moved above it while checking this, though the fitted
  folio has the same cause either way.

## Acceptance evidence

Accepted on 2026-12-12.

- The worn and clean synthetic scans read `same-edition`:
  `tests/recovery/multiscan/test_compare.py::test_each_scan_is_cited_and_one_edition_reads_same_edition`
  (shared ISBN 9781234567897; the worn scan cited at level `isbn` with its title, the clean scan
  as `Untitled book (2nd ed.). (2019). Orbit House Press. ISBN 9781234567897.`; the report
  carries both citations and the relation row).
- A planted second edition is refused by the merge without the override:
  `test_merge.py::test_another_edition_is_refused_unless_the_operator_states_why` (refused with
  `worn and second: other-edition`, the comparison written and no plan; with a reason the plan
  records it, and the contract refuses a blank reason);
  `tests/cli/test_multiscan.py::test_scan_merge_refuses_another_edition_without_a_reason` (exit
  `2`, then exit `0` with `--override-edition`); `tests/cli/test_merge_scan.py` passes
  `SCAN_OVERRIDE_EDITION` to both merge steps. `test_compare.py::test_another_edition_is_named_in_the_recommendation`
  names the refused pair and the `uncertain` pair.
- The merged result carries the worn scan's citation and both inputs in `derived_from`:
  `test_merge.py::test_the_merged_result_carries_the_worn_citation_and_names_both_inputs`
  (citation equal to the worn scan's, `scan.merged` true, `derived_from` equal to the plan's
  inputs); an ordinary run names none; `book-ocr identify` prints both inputs.
- An approval of the merged result lists the identity check:
  `test_merge.py::test_the_approval_shows_the_merged_identity_and_any_override` (pass, detail
  names both inputs; warn on an override); `approval/test_session.py` records the citation and
  the identity artifact, and a citation the operator rejects blocks approval.
- Publication run (synthetic, 2026-12-12, CPU, planted engine; no GPU stage): the merged worn
  and clean result was identified, queued, rendered, validated, projected, packaged, and
  verified through the `book-ocr` commands, all exit `0`. The vault folder was
  `spacecraft-handbook-ed2-example-2019`, and the 2.1.0 package's identity member had
  `scan.merged` true and both inputs in `derived_from`. No development scan run exists under
  this checkout's `DATA_DIR`; the real comparison and merge are `multi-scan-target-run`.
- `make ci` on the final tree: passed, 981 tests, 37 contract families, 0 findings in every
  check. `make lint-md`: 0 findings.

## Handoff

The real-scan comparison, merge, identification, and approval of the two development scans
remain `multi-scan-target-run`, which now requires only `document-citation-knowledge-views`.
`document-citation` stays `planned` while `document-citation-knowledge-views` and
`book-ocr-2-release-finalization` are open.

Plan counts: before, 5 tasks (agent lane 4: CLEAR 3, RUN NEEDED 1; human lane 1: HUMAN-GATED
1); after, 4 tasks (agent lane 3: CLEAR 2, RUN NEEDED 1; human lane 1: HUMAN-GATED 1).
Capabilities affected: `document-citation` (still `planned`) and `multi-scan-recovery`
(`shipped`; its comparison, merge, and approval now carry citations).
