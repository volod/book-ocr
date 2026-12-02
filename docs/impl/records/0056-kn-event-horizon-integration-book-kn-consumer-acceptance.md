# book-kn-consumer-acceptance

## Work contract

```markdown
#### book-kn-consumer-acceptance

The package contract is only proven when KN Event Horizon imports it through its own reviewed
source path at a pinned release, and that check belongs to neither repository alone.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Dependencies: The knowledge package and its fixture, `book_ocr.testing.knowledge_package`, in
  the release candidate `v1.0.0rc1`. The KN owner supplies a revision that pins that tag in its
  lockfile and lands the KN tasks proposed in the integration design: `book-package-source`,
  `book-scheme-proposal-import`, and `book-evidence-locators`, with `approve-book-source`
  recorded for any real book.
- User-visible outcome: KN imports the fixture package and a recovered book package from the
  pinned release with page-and-span evidence, classified concept and mapping proposals, and its
  rights intact.
- Scope boundary: in scope -- verifying the pin, the fixture import, the reconciliation report,
  the rights exclusion, and the `not_modified` re-import, and recording the KN revision and
  book-ocr tag. Out of scope -- KN's implementation, lockfile, review decisions, and any book
  content in either repository.
- Execution path: run KN's package import tests against the pinned release and the fixture; import
  a `local-only` package of the target scan on the owner's host; repeat the import.
- Acceptance gates: every fixture document resolves to a PDF page and character span; every
  proposed concept and mapping is classified with a reason; no `local-only` content reaches KN's
  dashboards, Obsidian export, or interchange packages; the repeated import is `not_modified`. A
  KN failure keeps this task open and leaves the Stage 1 verdicts on their own evidence.
- Documentation target: Library interface.
```

The owner granted access to both repositories for this run: implement what KN lacked, run the
acceptance, fix what it finds on either side, and add book-ocr tasks to KN's plan.

## Implementation and decisions

- **KN had none of the proposed tasks.** Its specification did not mention books, and the
  prefetched-dataset method the design names is open in KN, behind two other open tasks. On the
  KN branch `kn-13-bo-integration` (base `f306809`), KN gained a `book-sources` capability and a
  staged import, `kn book import`, that delivers the verification, locator, classification, and
  rights checks of the three proposed tasks without writing to KN's database
  ([KN record 0064](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/records/0064-adhoc-book-package-staged-import.md)).
  KN's plan now carries the engine path (`book-package-archive-load`), the export-time check
  (`book-export-exclusion`), the final re-pin, an audit, the owner's `approve-book-source`, and
  optional vault references, identity matching, and claim extraction.
- **Pin.** KN's `dev` extra pins `book-ocr==1.0.0rc1` from the `v1.0.0rc1` git tag
  (`4bd2b00`); KN's runtime never imports `book_ocr`, and KN pins every member contract digest
  of the release notes.
- **Finding, fixed on both sides.** The SKOS scheme lists the graph's typed terms
  (`entity:<hash>`) as concepts besides the ontology's concepts. The design table did not say
  so, and KN's first consistency check refused the fixture. The design table now states it, KN
  classifies typed terms, and `test_the_fixture_skos_scheme_lists_concepts_and_typed_terms`
  pins the shape in book-ocr.
- **The target scan.** `.data/books/space-mission-engineering-the-new-smad-2011-james-wertz-scan.pdf`
  is the target scan (SHA-256 `89101813...`, 1,067 pages). The Stage 2 check's `v1.0.0rc1` run of
  its six frozen-pilot pages was packaged `local-only` with this checkout; no new recognition run
  was needed.

## Acceptance evidence

Status: accepted at KN revision `1ab0e55` (merge of KN pull request #13 into `main`). Host:
the development laptop (RTX PRO 3000 Blackwell GPU, Intel Core Ultra 7
265HX), CPython 3.12.3, on 2026-12-02. Packaging and import ran on the CPU; the pages were
recognized earlier on the GPU by the Stage 2 run.

| Gate | Result |
| --- | --- |
| Pin | KN's lock resolves `book-ocr 1.0.0rc1 (4bd2b00a)`; the manifest's seven contract digests equal the release notes, and a changed digest is refused as `contract_drift` |
| Fixture documents resolve to page and span | 5 of 5 documents, 53 evidence rows, `locator_kind: page`, locator `page=<n>;chars=<s>-<e>;doc=<doc-id>`; spans split around the 3 markers; a marker-overlapping or undeclared marker span is refused |
| Every proposed concept and mapping classified | 21 concepts (20 `accepted`, 1 `duplicate`), 8 typed terms, 12 mappings, 7 relations, and 5 open proposals `needs_mapping`; 3 marker-text proposals `rejected`; every row has a reason; no mapping or relation is accepted |
| `local-only` reaches no export | Met at import: the class binds to KN's `forbidden` export policy and the export audience is `none`, and wider rights are refused (`rights_exceed_licence`, `licence_mismatch`). KN has no dashboard, Obsidian export, or interchange package yet; the export-time check is KN's `book-export-exclusion` |
| Repeated import `not_modified` | Fixture: the same ZIP, its directory form, and a rebuilt ZIP |
| Target scan, `local-only` | 33 members, package SHA-256 `385e00c2e8515af61ee289cce6d9bc7da0b14d174b5414f22dedcaef7efa6e11`, packaged in 0.97 s with a 129 MB peak; KN import: 7 documents, 80 evidence rows, no refused span, 42 concepts `accepted`, 1 typed term, 16 open proposals, and 3 relations `needs_mapping`, 0 mappings (no reference scheme aligned in that run), in 0.77 s with an 85 MB peak; repeat `not_modified` in 0.51 s |
| KN tests | `pytest tests/books tests/engine/test_package_files.py tests/domains`: 59 passed |
| book-ocr | `tests/recovery/test_consumer_fixtures.py`: 5 passed |

**KN revision.** The owner merged `kn-13-bo-integration` into KN's `main` as `1ab0e55`; its tree
equals the tree measured above. Re-run at that revision in a fresh locked environment:
`pytest tests/books tests/engine/test_package_files.py tests/domains tests/e2e/test_cli.py
tests/i18n/test_cli.py` passed 70 tests with `book-ocr 1.0.0rc1` installed from the tag, and
`kn book import` reproduced both imports with the counts above, export audience `none`, and
`not_modified` on each repeat.

**Specification change (2026-12-02, at the owner's request).** The Stage 3 evaluation said KN
imports the fixture "through its prefetched dataset method" and that a `local-only` package
"contributes nothing to KN's exports". KN's prefetched-dataset method waits behind KN's open
ingestion-engine work, and KN has no exports yet, so the final book-ocr release would have
waited on them. The owner chose to count KN's staged import as the consumer check: the
evaluation, registry row 6, the integration design, and this task's gates now require a committed
KN revision whose `kn book import` passes the gates, with `local-only` bound to no export
audience. Carrying the package through KN's engine (`book-package-archive-load`) and checking
each export (`book-export-exclusion`) stay in KN's plan and no longer gate Stage 3. Under the
amended gates every result in the table above passes.

What would overturn the results: a fixture or target package whose evidence lands on a marker, a
row without a reason, or a repeated import that is not `not_modified`.

## Handoff

- Owner decision: the staged import counts as the Stage 3 consumer check (specification change
  above).
- Plan: 7 to 6 tasks (agent 2 to 1, human 5). Removed `book-kn-consumer-acceptance` and its
  entries in the `Requires` of `stage-3-implementation-audit` and `book-ocr-release`; the
  `stage-1-finalization` steps renumbered without the consumer step. Registry row 6 stays
  `planned` until the final release is re-pinned by both consumers.
- KN side: plan 106 to 115 tasks, capability `book-sources` registered.
