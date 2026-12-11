# document-citation-artifacts

## Work contract

```markdown
#### document-citation-artifacts

Published artifacts name a book by its PDF file name, so a vault, corpus, or package cannot be
found by what the book is, and a corpus document does not say which book it belongs to.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Dependencies: Consumers that read the package manifest or the metadata sidecar adopt the
  additive fields at the next book-ocr minor release.
- User-visible outcome: Every corpus document opens with its extended name. Every vault note,
  report, corpus sidecar, scan-condition record, and package carries the result's citation, the
  vault folder is named from it, and quick-start prints it.
- Scope boundary: Corpus front matter and `diagnostics.text_start`, metadata sidecar fields,
  scan-condition 1.1.0, vault properties, the contents note, processing report, validation
  record and its consistency check, the vault folder name, package manifest 2.1.0 with the
  identity members, identify-on-publish when no current identity exists, and the quick-start
  step and summary. The `llb.pdf-citations` and `kn-ontology` contracts do not change.
- Data and artifact paths: `<run>/vault/<citation folder name>/`, the corpus directory, the
  package.
- Execution path: `src/book_ocr/recovery/publication/`, `src/book_ocr/knowledge_package/`,
  `scripts/quick-start/`, the contracts and regenerated schemas, and the publication tests.
- Acceptance gates: The synthetic book's vault, corpus, and package carry one citation
  throughout. Every corpus document opens with its extended name, and its text and offsets
  after `text_start` equal the projection without front matter. The vault check refuses a note
  whose citation differs. The vault re-renders byte for byte. The package verifies at 2.1.0,
  and a 2.0.0 package still verifies.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

## Implementation and decisions

- Identify-on-publish: `recovery/identity/current.py` keeps the run's record when it describes
  this source, its anchors file exists, and its structure, resolved-text, and declaration
  digests equal the run's now; otherwise it identifies the run with the local rules, keeping the
  old record's language. `recovery/publication/published.py` (`published_book`) attaches that
  identity, and render, project, the ontology and graph records, and the package all load
  through it, so they name one citation. It lives in `publication/` because knowledge reads
  recovery only through that seam (`tests/test_package_layout.py`).
- Corpus: `projection/front.py` prefixes `title: <extended name>` front matter in the shared
  `project_documents`, so the knowledge records see the same documents as the corpus, and
  shifts every block, marker, and page offset. `diagnostics.text_start` is where recovered text
  begins; the first page span starts at 0, and `n_chars` counts recovered text only. Reference,
  index, language, and ontology scanners read `ProjectedDocument.recovered`, with the front
  matter blanked to spaces, so the citation is never scanned as a reference or a term.
- Metadata sidecar: `document_citation`, `extended_name`, `identity_level`, `text_key`.
- Contracts: scan condition 1.1.0 with `document_citation`; package 2.1.0 with an `identity`
  block and the members `identity/document_identity.json` (role `identity`) and
  `identity/content_anchors.json` (role `anchors`). The catalog keeps package 2.0.0 and
  scan-condition 1.0.0 readable (`contracts/previous.py`: pinned schema digests; the old schema
  files stay and the drift check refuses a change to them). `knowledge_package/identity.py`
  refuses a member naming another citation; the member set and contract digests are
  version-aware.
- Vault: default folder `<run>/vault/<identity folder name>/` (`VAULT_DIRNAME` is now `vault`,
  so `run`/`resume` re-check vaults there; a vault an earlier release wrote under `book/` is not
  re-checked until rendered again). The contents, content, list, and page-index notes carry
  `citation` and `extended_name` (`vault/notes/citation.py`, `notes/properties.py`), and the
  contents note opens with the citation. Decision: the knowledge notes (concept hub, concepts,
  taxonomy, ontology records, term candidates) keep exactly their ontology profile's properties,
  because every profile's check refuses an extra property and the `kn-ontology` contracts must
  not change. The spec's "every vault note" now says "every reading note".
- Validation: `validate/citation.py` reports `citation-mismatch`; the processing report and
  `validation.json` carry the citation and level. The multi-scan approval reads the vault
  validation under `vault/<folder>/`, the earlier quick-start's `vault/`, or any vault below it.
- Commands: render, project, package, and validate-package print the citation; `make
  book-ocr-identify`; quick-start step 4 identifies the book, renders to the citation folder,
  validates it, and the summary prints the citation and the identity record.
- `tests/fixtures/ontology/pre-move-record-digests.json` re-pinned. A capture of every record
  from a worktree of the previous commit and from this change differed only in document ids,
  offsets, the vault folder name, and two lexical flag ids derived from evidence offsets; no
  concept, alias, relation, or term changed.
- `tests/fixtures/package/planted-2.0.0.zip.xz` is the synthetic planted package written by the
  previous code, kept to prove a 2.0.0 package still verifies.

## Acceptance evidence

Accepted on 2026-12-11.

- The synthetic book's vault, corpus, and package carry one citation throughout:
  `tests/recovery/identity/test_publication.py` publishes the planted Latin edition with no
  identity record. `test_the_vault_is_named_and_noted_by_the_citation` finds the vault at
  `vault/lunar-relay-station-design-ed2-example-2019/` with the citation on every reading note;
  `test_the_corpus_and_the_package_carry_the_same_citation` finds it in every sidecar, the scan
  condition, and the package's identity block, with the folder name as the package slug.
- Every corpus document opens with its extended name, and its text and offsets after
  `text_start` equal the projection without front matter:
  `tests/recovery/publication/projection/test_front_matter.py::test_documents_open_with_their_extended_name_and_nothing_else_moves`,
  at the default cap and at the floor cap that splits sections into parts.
- The vault check refuses a note whose citation differs:
  `tests/recovery/publication/validate/test_check.py::test_each_failure_class_names_the_offending_file`
  with `citation-mismatch` for a content note and for the contents note.
- The vault re-renders byte for byte:
  `test_the_report_carries_the_citation_and_a_rerender_repeats`.
- The package verifies at 2.1.0 and a 2.0.0 package still verifies:
  `tests/knowledge_package/test_identity.py::test_a_2_0_0_package_still_verifies` and
  `tests/knowledge_package/test_package.py`; the same file refuses a tampered sidecar, a
  stripped front matter, an altered identity member, and a 2.0.0 manifest naming an identity.
- Quick-start: `tests/cli/test_quick_start.py` and `tests/cli/test_merge_scan.py` check that
  identification precedes the render, the vault is the citation folder, and the summary prints
  the citation. Approval: `tests/recovery/multiscan/approval/test_session.py::test_the_vault_check_reads_the_vault_named_by_the_citation`.
- Real run, 2026-12-11, development host, CPU only (publication has no GPU stage): render,
  project, and package of the assisted-identification run of PDF pages 1-24 of the development
  scan. The identity record was current and stayed byte for byte unchanged. 17 of 20 vault notes
  carried the citation; the three without it were knowledge notes. Validation gave 0 findings
  once the review queue was built. A second render matched the first, apart from the report and
  the validation record. All 12 corpus documents opened with their extended name, and all 12
  sidecars named the citation. The 2.1.0 package held 56 members and verified. Details are in
  [document citation](../current/book-recovery/citation.md#measured-on-a-development-scan).
- `make ci` passed: format, lint, typing, 970 tests, complexity, shell lint, documentation
  links, spec-plan integrity, and 37 contract families with 0 findings (971 tests after the
  last change). `make quality` passed: coverage 91.89%, Markdown lint, and the package build.

## Handoff

The multi-scan integration (`document-citation-multiscan`) remains open and no longer requires
this task. Consumers that read the package manifest or the metadata sidecar adopt the additive
fields at the next book-ocr minor release; a consumer pinned to package 2.0.0 must accept
2.1.0, whose fixed member set grew by two.

Plan counts: before, 3 tasks (agent lane 3: CLEAR 2, RUN NEEDED 1); after, 2 tasks (agent lane
2: CLEAR 1, RUN NEEDED 1). Capability affected: `document-citation`, still `planned` in the
registry while `document-citation-multiscan` is open.
