# 0057 -- stage-3-implementation-audit

## Work contract

```markdown
#### stage-3-implementation-audit (optional)

The [closing audit](../guide/planning-workflow.md#closing-implementation-audit) of Stage 3. The
package task proves its own determinism and the consumer acceptance proves one import at a pinned
release. Neither sees the knowledge package against the Stage 1 artifacts it bundles: a member
digest that a re-projection or ontology rebuild changes without a new package, a concept id or
evidence locator that resolves in the package but not in the vault, or a `local-only` class that
one member path drops.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Dependencies: The release candidate, the fixture package, and the KN revision `1ab0e55` with
  its results
  ([consumer record 0056](records/0056-kn-event-horizon-integration-book-kn-consumer-acceptance.md)).
  A finding inside KN Event Horizon is reported to its owner and recorded, never patched here.
- User-visible outcome: every clause of the Stage 3 evaluation and registry row 6 names the test
  or human gate that pins it, and every member of the package traces to the Stage 1 artifact,
  page, and span it came from.
- Scope boundary: in scope -- the clause-to-test map; a logic review of the seams: manifest
  digests against their members across resume, re-projection, and ontology rebuild; package
  identity against KN's `not_modified` rule; concept ids, mappings, and evidence locators
  against the vault and corpus; and the redistribution class on every member and the manifest;
  integration tests for each unpinned seam, extending the fixture package. Out of scope -- KN's
  implementation and review decisions, any book content in either repository, and new capability.
- Data and artifact paths: `src/book_ocr/package/`, `src/book_ocr/contracts/`,
  `src/book_ocr/testing/`, `tests/`, and the audit's task record.
- Execution path: CPU-only inside `make ci`, plus KN's package import tests against the pinned
  release candidate.
- Acceptance gates: `make ci` green; the map covers every Stage 3 clause; each new integration test
  is shown once in the record to fail with its seam broken on purpose; every finding is fixed,
  routed to a task in this group, reported to the KN owner, or sent through the spec lifecycle,
  and listed in the record.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).
```

## Implementation and decisions

The audit reviewed the package writer and reader (`src/book_ocr/package/`), the package
contracts, the fixture, and the tests against the Stage 3 evaluation as amended on 2026-12-02,
with KN's staged import at revision `1ab0e55` as the consumer side
([record 0056](0056-kn-event-horizon-integration-book-kn-consumer-acceptance.md)). New tests are in
`tests/recovery/test_package_seams.py`; one reader fix is in `src/book_ocr/package/members.py`
and `verify.py`.

### Clause-to-test map

| Clause (Stage 3 evaluation and registry row 6) | Pinned by |
| --- | --- |
| A synthetic book yields a package that validates against its schema | `test_knowledge_package.py::test_the_manifest_names_the_run_the_contracts_and_every_member` (the manifest and every JSON member validate against the committed schema they name; the contract digests equal the catalog's) |
| Its manifest hashes verify | `test_package_publication.py::test_verification_refuses_what_a_consumer_must_not_import`; `test_knowledge_package.py::test_the_manifest_refuses_an_inconsistent_member_list`; new `test_package_seams.py::test_a_package_that_drops_a_member_from_its_own_manifest_is_refused` |
| Its bytes repeat after resume | `test_package_publication.py::test_a_killed_and_resumed_run_packages_the_same_content` and `test_republishing_gives_the_same_bytes_in_both_forms`; new `test_rebuilding_the_runs_ontology_exports_leaves_the_package_unchanged` |
| At a pinned release, a committed KN revision imports the fixture | KN `pyproject.toml` pin and `uv.lock` at `1ab0e55`; KN `tests/books/test_import.py::test_an_unreviewed_contract_is_refused` (pinned digests) |
| ... and a `local-only` package of the target scan | Human-run evidence in record 0056 (no book content is committed) |
| Every document gets page-and-span evidence | KN `test_the_fixture_imports_with_page_and_span_evidence`, `test_rules.py::test_evidence_splits_around_markers_and_never_covers_one`, `test_a_cited_span_resolves_only_inside_its_block_and_page`. book-ocr `test_every_evidence_span_opens_in_the_package_corpus`; new `test_every_package_anchor_opens_in_the_release_vault` |
| KN classifies every proposed concept and mapping | KN `test_every_proposal_is_classified_with_a_reason`, `test_a_label_equal_to_a_reviewed_kn_concept_is_a_mapping_question`, `test_a_skos_copy_that_drops_a_concept_is_refused`. book-ocr `test_consumer_fixtures.py::test_the_fixture_skos_scheme_lists_concepts_and_typed_terms` |
| A `local-only` package binds to no export audience | KN `test_local_only_has_no_export_audience`, `test_rights_wider_than_the_declared_class_are_refused`, `test_a_member_with_another_class_is_refused`. book-ocr `test_the_declared_class_is_on_the_manifest_and_every_member`; new drop test (a document without its metadata sidecar) |
| A repeated import is `not_modified` | KN `test_an_unchanged_package_is_not_modified_in_either_form`, `test_rules.py::test_the_command_reports_success_then_not_modified`. book-ocr: the package moves exactly when its content does (new `test_a_resolved_review_decision_publishes_a_new_package_without_the_marker` and the rebuild test) |
| Failures keep Stage 3 open and leave Stage 1 verdicts alone | A boundary, not a test. Every finding below names the side that owns it |

### Seam review

- **Package against the vault.** Evidence spans and citation rows name `vault_file` and
  `vault_anchor`. No test opened them in a vault built from the same run. They resolve for every
  span and citation block of the fixture at the default section cap. Pinned by the new vault test.
- **Package after a review decision.** A decision is a reviewer edit that the next `resolve`
  applies ([uncertainty and review](../current/book-recovery/uncertainty-and-review.md#reviewer-edits)).
  A package written between the decision and the resume changes only `review/summary.json`: the
  entry is no longer open, and the corpus still holds its marker, which the summary still counts.
  After the resume, the document, its sidecars, and the records change, and the marker is gone.
  Each step gives a new package SHA-256, so KN's `not_modified` never hides a decision. Pinned by
  the decision test. Packaging before the resume is the operator's choice, and the summary tells
  a consumer which state it got.
- **Package against the run's own ontology exports.** The package rebuilds the ontology from its
  own projection. Overwriting the run's `ontology/ontology.json` with a floor-cap rebuild, or
  emptying its `taxonomy-mappings.json`, leaves the package byte-identical. Only the package's own
  `--section-cap` moves it, and the manifest records the cap. Pinned by the rebuild test.
- **The class on every member.** Citations and references follow loc-lm-bench's contracts and do
  not carry a class field. Each document is bound to the class through its `.metadata.json`.
  **Finding, fixed:** `read_package` checked only the members the manifest listed. A package with
  a document's metadata sidecar, or a fixed member such as `ontology/ontology.json`, removed from
  both the files and the manifest still verified. `member_set_problems` now requires the five
  fixed members, the three sidecars of every document, and a document for every sidecar. The
  writer, the schemas, and the contract digests are unchanged, so the fixture package and KN's
  pin are unaffected.
- **KN finding, reported to the KN owner, not patched here.** KN's reader at `1ab0e55` refuses a
  missing fixed member and a document without citations, but it accepts and indexes a document
  whose metadata sidecar was removed from the package and its manifest. KN then has no
  per-document class record for that document. The fit is KN's `book-sources-implementation-audit`
  or a fix in `kn.books.package`.

### Each new test fails with its seam broken

Run on 2026-12-02 from a scratch harness that monkeypatches one seam per case; every case failed
on the assertion the test exists for, and all pass unbroken.

| Seam broken on purpose | Test | Failure |
| --- | --- | --- |
| Vault rendered with section cap 200, package with the default | `test_every_package_anchor_opens_in_the_release_vault` | `content/0001_chapter-1-orbits-and-systems.md` is not a file in the vault |
| The run is never resumed after the decision | `test_a_resolved_review_decision_publishes_a_new_package_without_the_marker` | The package SHA-256 after equals the pending package's |
| The writer copies the run's exported ontology (stamped with the class) | `test_rebuilding_the_runs_ontology_exports_leaves_the_package_unchanged` | The package SHA-256 differs after the run's export was rebuilt |
| `member_set_problems` returns nothing | `test_a_package_that_drops_a_member_from_its_own_manifest_is_refused` (metadata sidecar, `ontology/ontology.json`) | `DID NOT RAISE PackageError` |

A first attempt at the ontology break copied the run's export without the class stamp; the reader
refused it as `records class None`, so the class rule catches that variant on its own.

## Acceptance evidence

Status: accepted. Host: the development laptop (RTX PRO 3000 Blackwell GPU, Intel Core Ultra 7
265HX), CPython 3.12.3, CPU only, on 2026-12-02.

| Gate | Result |
| --- | --- |
| `make ci` green | Passed: format, lint, typing, complexity, shell lint, 0 broken links, 0 plan findings, 28 contract families with 0 findings, 718 tests (709 before; 9 new) |
| The map covers every Stage 3 clause | The table above: every clause of the evaluation and registry row 6 |
| Each new test shown to fail with its seam broken | The table above: 5 of 5 cases failed, then passed unbroken |
| Every finding fixed, routed, reported, or sent through the spec | Reader member set: fixed with a regression test. KN metadata sidecar: reported to the KN owner. Pending-decision package: stated behavior, pinned. No spec change |
| KN's package import tests against the pinned release candidate | At `1ab0e55`: 70 passed (record 0056) |

What would overturn it: a package that verifies with a fixed member or a document sidecar
missing, a span or citation whose vault anchor does not open in a vault from the same run and
options, or a review decision whose resolved package keeps the old package SHA-256.

## Handoff

- Plan: 6 to 5 tasks (agent 1 to 0, human 5). Removed `stage-3-implementation-audit`. The group
  `kn-event-horizon-integration` keeps only the human-lane `book-ocr-release`.
- No registry change: row 6 stays `planned` until both consumers re-pin the final release.
- KN owner: the metadata-sidecar finding above.
