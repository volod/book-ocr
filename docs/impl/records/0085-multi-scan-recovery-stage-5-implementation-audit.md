# Stage 5 implementation audit and 2.0.0 release build

## Work contract

```markdown
#### stage-5-implementation-audit (optional)

Document citation and multi-scan recovery were accepted task by task. No review has checked
their seams as a whole: identification, publication, the kn-ontology views, and the multi-scan
records.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: CLEAR
- Dependencies: none.
- User-visible outcome: A property-to-test map of the document-citation and multi-scan
  specification sections and registry rows, with every seam pinned by an integration test or
  recorded as a finding.
- Scope boundary: The [closing audit](../guide/planning-workflow.md#closing-implementation-audit)
  over `document-citation` and `multi-scan-recovery`. It covers the map, a logic review of the
  seams, and an integration test for each unpinned seam. The seams are identity currency on
  publish, front-matter offsets, package 2.1.0 verification, the citation in knowledge views,
  reuse across runs, and approval binding. Each finding is fixed or routed. No new capability.
- Data and artifact paths: The task record under `docs/impl/records/` and tests under `tests/`.
- Execution path: Read both specification sections, records 0075-0081 and their successors,
  and the tests; write the map into the task record.
- Acceptance gates: Every evaluation bullet of both sections maps to a test or a finding. Each
  new seam test fails once against a deliberately broken seam. Every finding is fixed, routed to
  a task, or sent through the capability lifecycle. `make ci` passes.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

The owner also moved the local release checks into this record and asked to remove the
human-assisted task from the plan. The owner will merge, tag, and run the downstream checks
in KN Event Horizon and loc-lm-bench. The original release task follows.

```markdown
#### book-ocr-2-release-finalization

Book-ocr 2.0.0 changes the vault, the corpus filenames and offsets, and the package schema that
both consumers read. The Obsidian acceptance of 1.0.0 covers notes that have changed since.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: HUMAN-GATED
- Dependencies: The owner's release tag. An agent changes loc-lm-bench or KN Event Horizon only
  when the owner asks; it prepares the build evidence, the harness run, and the migration notes.
- User-visible outcome: The `v2.0.0` tag identifies a wheel, contracts, and package digests that
  passed the clean-install smoke, both Obsidian checklists on re-rendered vaults, and both
  consumers' checks.
- Scope boundary: `make quality` and the wheel smoke in a clean environment, the four profile
  vaults and the release vault rendered again, `make book-obsidian-harness` over them, the
  release notes' final digests, and the consumer checks the notes list. No new behavior.
- Data and artifact paths: `docs/releases/2.0.0.md`, harness evidence under `$DATA_DIR/book-ocr/`,
  and the task record.
- Execution path: `make quality`, `make book-obsidian-harness`, and the
  [consumer checks](../releases/2.0.0.md#consumer-checks).
- Acceptance gates: The clean wheel reports `2.0.0` and passes the API and CLI smoke. Both
  checklists pass on the release build. The release notes' digests equal `schemas/` on the
  tagged tree. KN imports a 2.1.0 package and its repeat reports `not_modified`. loc-lm-bench
  passes mounted parity at the new pin. The owner tags the commit whose `pyproject.toml` reads
  `2.0.0`.
- Documentation target: [Library interface](current/book-recovery/library-interface.md#consumer-verification).
```

## Implementation and decisions

Both capabilities were shipped when the audit began. Records 0075-0084 supply the earlier
acceptance evidence. The audit followed a resolved page through identity, published documents
and knowledge views, and the comparison, merge and approval records.

- Identity currency is now covered through `project_corpus` after a real reviewer decision and
  resume. The old declaration survives, the input digests are refreshed, and the sidecar carries
  the confirmed citation.
- Package verification accepted a changed anchors member when the member digest was updated to
  match. It now checks the count, sampling parameters, and text-key tokens against the identity
  record. The reader also verifies the planted package from 1.0.0.
- Approval captured artifact hashes after the operator answered. Removing a package or changing
  the identity during the session could leave an apparently current approval. It now snapshots
  artifact digests before the checks, so `--status` marks that decision stale.
- The old relation test compared the complete scan with each variant. The new test covers every
  pair, 36 in all. The bare scan and the revised edition have anchor Jaccard 0.5, above the 0.3
  threshold for `same-text`. The chapter also overlaps both editions. The specification's
  evaluation and registry now reflect the existing distinction between bibliographic evidence of
  edition and evidence of shared text. A scan with a proven edition difference reads
  `other-edition` in the planted edition matrix.

### Property-to-test map

Paths in the table are relative to `tests/`. The citation rows cover the
[document-citation evaluation](../../design/spec.md#where-the-citation-appears) and registry row 9.
The multi-scan rows cover the [multi-scan evaluation](../../design/spec.md#multi-scan-recovery) and
registry row 10.

| Property | Checks |
| --- | --- |
| Planted citations in Latin, Cyrillic and Han. Reject a misread ISBN with evidence | `recovery/identity/test_identify.py` checks complete and other-script citations, rejected ISBN, and preservation of the citation across repeats. |
| Every pair, including a revised edition, a misread ISBN, a fragment, an extension, and unrelated scans | `recovery/identity/test_identify.py::test_every_pair_matches_the_planted_relation` and `test_a_second_edition_shares_most_text_but_reads_as_another_edition`. `recovery/identity/test_relation.py` covers direction, conflict and uncertain results. |
| At least 95% of seeded same-edition and extended pairs share two tokens. Unrelated text never does in the trials | `recovery/identity/test_textkey.py::test_two_scans_of_one_edition_share_two_tokens_and_unrelated_text_never_does` runs 20 trials each for Latin, Cyrillic and Han. |
| Identity repeats byte for byte and publication refreshes stale inputs without losing declarations | `recovery/identity/test_identify.py::test_a_complete_scan_is_cited_by_its_front_matter_with_evidence`, `recovery/identity/test_publication.py`, and `recovery/identity/assist/test_session.py::test_an_operator_declaration_survives_a_review_decision_on_the_title_page` |
| A local-model value must appear on its cited page and the cached answer is reused | `recovery/identity/fields/test_model.py` checks refusal of the unshown value and reuse by model digest and prompt. |
| Stale and bad-checksum agent proposals are refused. Image-only fields need operator acceptance | `recovery/identity/assist/test_fold.py` checks candidate-set refusal and the ISBN refusal with evidence. `recovery/identity/assist/test_session.py` checks image acceptance and a proposal made stale by a reviewer edit. |
| Corpus title and sidecars carry the citation and extended name. Recovered text and offsets normalize to the bare projection | `recovery/publication/projection/test_front_matter.py` compares text, citations and references at the default cap and with section splits. `recovery/identity/test_publication.py` checks the scan condition. |
| Named vault, every note with properties, reports, repeat renders, and cited knowledge views | `recovery/identity/test_publication.py` checks reading vaults. `knowledge/vault/test_profiles.py` checks all four profiles and missing or changed citations. `knowledge/graph/test_graph.py` checks SKOS. `knowledge/corpus/test_corpus_graph.py` checks member citations on cross-book hubs. |
| Package 2.1.0 manifest, identity, anchors, SKOS and sidecars agree. A planted 2.0.0 package still verifies | `knowledge_package/test_identity.py` and `test_package.py`. Independent member mutations include foreign citations, malformed titles, and mismatched anchors with matching member digests. |
| Comparison records every planted slot, counts repeats once, reports the gaps and recommends the expected merge or complete scan | `recovery/multiscan/test_compare.py` checks every slot, each gap, the cover and missing page contribution, the complete clean scan and either input order. |
| Merged scan has every planted winner, in printed order, with all recognition reused and the planted text | `recovery/multiscan/test_merge.py` checks source raster identities, order, reuse provenance, text and repeat resume. `recovery/pipeline/test_reuse_runs.py` checks first matching run and fallback. |
| Worn and clean scans share an edition. Merge retains the title scan's citation and records both inputs. A proven second edition needs an explicit override | `recovery/multiscan/test_compare.py` and `test_merge.py` check colophon ISBN, merge citation and `derived_from`, the next-edition refusal, and the override. `cli/test_multiscan.py` exercises the commands. |
| Approval shows the merged citation and inputs, records a seeded sample, refuses a failing check before justified override, folds in agent verdicts, and detects stale artifacts | `recovery/multiscan/test_merge.py::test_the_approval_shows_the_merged_identity_and_any_override` checks provenance. `recovery/multiscan/approval/test_session.py` checks valid records, check refusal and override, agent binding, and staleness when the manifest, package or identity changes. `cli/test_multiscan.py::test_scan_merge_then_approve` exercises the CLI. |

## Acceptance evidence

Accepted on 2026-12-13 against the 2.0.0 release build. The Obsidian checks meet the 1.0.0
baseline with its documented A11 exception.

The two defect tests failed against the previous code. The reader accepted the modified anchors,
and approval recorded the changed identity digest and omitted the removed package. The stale
publication test also failed when `is_current` was forced to accept the old record and the
published identity kept its stale input digests. Dropping one pair from the matcher failed the
pair-matrix check at 35 of 36 results.

### Release build

The release build gate covers `make ci`, `make quality`, the installed wheel smoke, the package
schema digests in the release notes, and both Obsidian checklists. The cross-repository checks
and release tag are the owner's work.

- `make ci` passed 1,002 tests and all static gates. The sandboxed attempt had blocked socket
  creation in three local HTTP fixture tests. The full pass ran with loopback access.
- `make quality` passed with loopback access. The same 1,002 tests reached 92.07% combined line
  and branch coverage, above the 90% floor. Markdown lint passed and the build wrote the
  `2.0.0` source distribution and wheel.
- A fresh CPython 3.12.16 environment installed the wheel and the runtime requirements exported
  from `uv.lock`, including kn-ontology 2.0.0 at `056df3d`. `book-ocr info` reported `2.0.0`.
  From an empty directory, `python -I /path/to/checkout/tests/wheel_smoke.py` exercised the
  installed API and CLI, four synthetic profile vaults, a 28-member package with identity and
  anchors, and native, raster, and mixed PDF controls. Recovery resumed after the planted failure.
  The wheel built by `make quality` was then reinstalled in the clean environment, and the smoke
  passed again from a second empty directory.
- All ten package SHA-256 digests in the release notes match the checked-in schema bytes and the
  installed wheel's `contract_digests()`. All 37 current exports from the installed wheel also
  match the checked-in schemas byte for byte. The install resolves the recorded Git dependency.
- The installed reader also verified the 1,050-page merged handbook package from
  [record 0084](0084-multi-scan-recovery-multi-scan-target-run.md#full-book-merge-and-review).
  Its 3,316 members include an identity with 9,163 anchors and six text-key tokens and a merge
  provenance list of both inputs. An inconsistent key, source, or contract digest would fail
  verification.

### Obsidian release checks

On 2026-12-13 the installed wheel used the cached 1,067-page recovery of the aerospace
engineering handbook from record 0084. The Intel Core 5 210H host ran the release checks on
the CPU. `book-ocr render --page-fallback` built a reading vault and each of `core`,
`tag-ontology`, `open-ontologies` and `ontomark`. Each of the five renders validated with zero
findings and six recovery warnings. The PDF page numbers in the checklists identify that input
scan. A planted six-page companion and the core vault supplied the inputs for
`book-ocr corpus-graph` and `validate-corpus`. The corpus validated two books over 1,073 pages
with six recovery warnings. It had zero hubs, as the two inputs have no accepted shared members.

`make book-obsidian-harness` checked the reading, profile, and corpus vaults in Obsidian 1.15.1
with networking disabled. All ten sessions finished and all 17 planted controls returned their
expected verdicts. Of 34 app-checkable items, 33 passed. A11 reproduced the
captionless margin-icon exception from [the 1.0.0 build](0074-kn-event-horizon-integration-book-ocr-release-finalization.md#obsidian-re-render).
A01-A03 opened PDF pages 69, 691, and 750. The screenshots show printed folios 52, 678, and
737, respectively. V01 displayed both `citation` and `extended_name` on the concept note.
[Obsidian verdicts and vault digests](../../../samples/aerospace-engineering/obsidian-harness-verdicts.json)

For V11, the core vault has 1,509 concepts and 6,851 index locators. Of those, 6,260 map to a
PDF page, including 715 through fitted folios. Seed 67 selected 20 concepts from the 875 with
sub-entries. All 50 sampled locators carry the printed heading or sub-entry in their cited OCR
block. One began in the next block after its heading. The 47 mapped locators had PDF links in
their concept notes. The remaining three targets were two missing folios and one repeated
folio, each explicitly marked in the note. A link that lands on the wrong page or a label
attributed to a neighbouring heading would reopen the check.

## Handoff

`make plan-status` went from two tasks (one `CLEAR` and one `HUMAN-GATED`) to zero. Both
capability registry rows are `shipped`. The owner will merge and tag this branch and run
the checks described in the [consumer migration notes](../../releases/2.0.0.md#consumer-checks).
