# 0053 -- stage-2-implementation-audit

## Work contract

```markdown
#### stage-2-implementation-audit (optional)

The [closing audit](../guide/planning-workflow.md#closing-implementation-audit) of Stage 2. The
namespace verification proves that the consumer's mounted command and readers pass against the
pinned release. It cannot show which Stage 1 promise the consumer relies on without a test on
either side: a field a reader requires that the export contract leaves optional, a mounted
option whose default differs from the standalone command, or a marker, citation, or reference
form the consumer fixture never plants.

- Serves: `loc-lm-bench-integration` -- [Stage 2 loc-lm-bench integration](../design/spec.md#stage-2-loc-lm-bench-integration)
- Agent status: CLEAR
- Requires: `book-contract-namespace`
- Dependencies: The consumer revision, library tag, and fixture results the namespace record pins.
  A finding inside loc-lm-bench is reported to its owner and recorded, never patched here.
- User-visible outcome: every clause of the Stage 2 evaluation and registry row 5 names the
  book-ocr or consumer test that pins it, and each consumer-visible export field and mounted
  option the consumer reads is covered by a book-ocr contract test.
- Scope boundary: in scope -- the clause-to-test map; a logic review of the mounted-command
  parity, the export-contract readers for citations, references, and markers, schema versions
  and refusal of unknown ids, page provenance, and the redistribution class at the consumer
  boundary; book-ocr contract tests and fixtures for each unpinned seam. Out of scope -- the
  consumer's implementation, lockfile, and gold verification, and any contract change, which
  goes through the spec first.
- Data and artifact paths: `src/book_ocr/contracts/`, `src/book_ocr/testing/`, `tests/`, and the
  audit's task record.
- Execution path: CPU-only inside `make ci`, plus the consumer's parity and contract tests against
  the pinned release.
- Acceptance gates: `make ci` green; the map covers every Stage 2 clause; each new contract test
  is shown once in the record to fail with its seam broken on purpose; every finding is fixed,
  reported to the consumer owner, or sent through the spec lifecycle, and listed in the record.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).
```

The owner asked on 2026-12-02 to give both Stage 2 tasks a working integration, with book-ocr's
`main` in place of the release candidate for now
([record 0052](0052-loc-lm-bench-integration-book-contract-namespace.md)). That puts this audit
ahead of its prerequisite. The map, the seam review, and the contract tests below were written
against the consumer's adoption branch at the `main` pin. Repeating the consumer's tests at the
release-candidate pin is the one step left.

## Implementation and decisions

### Clause-to-test map

The clauses come from [Stage 2](../../design/spec.md#stage-2-loc-lm-bench-integration) and
registry row 5. "Consumer" means loc-lm-bench's `tests/llb/`; "library" means this repository's
`tests/`.

| Clause | Pinned by |
| --- | --- |
| The consumer pins a tagged build: the release candidate, then the final release | The consumer's `uv.lock` (the `book-ocr` git source). It is at `main` `a1678be` for now; the tag pin is open |
| It mounts `book_app` | Consumer `cli/test_cli_book_ocr.py` (run, status, resume, and dry run through `llb book-ocr`) |
| Mounted and standalone runs, vaults, and corpora are byte-identical apart from run identity and the wall clock | Consumer `book_ocr/test_book_ocr_parity.py` (the synthetic book through run to project on both paths, engines through `set_stage_registry`). Library `recovery/test_mounted_parity.py` (a mount that moves `DATA_DIR`). Library `test_cli.py::test_mounted_registry_is_used_for_dry_run_resume_and_status`. On the target scan, the reuse check of record 0052 |
| The mount may set the data root and must add nothing else | Both parity tests, plus the consumer parity assertion that the data root is in effect |
| PDF page citations | Consumer `test_book_ocr_contracts.py` (field sets; a projected sidecar validates as the consumer's `PdfCitations`). Library `recovery/test_project.py` (the partition, each block's id, `diagnostics.source_sha256`) |
| Renamed reference ids | Consumer `test_book_ocr_contracts.py` (the registered schema equals the library's; a bundle reads every references sidecar; the old id is refused). Library `make check-contracts` |
| Renamed markers | Consumer `test_book_ocr_contracts.py` (every reason decided; an undecided reason refuses; tokens from `marker_token`). Library `recovery/test_project.py` (each marker row's reason, block, and offsets against its token) |
| Provenance | Consumer `book_ocr/test_book_synthetic_ingest.py` (a hit traces to its PDF page and ledger block) and `test_book_projection_ingest.py` (every chunk carries pages) |
| Gold-span rules | Consumer `test_book_synthetic_ingest.py` (the open dispute refused) and `test_book_projection_ingest.py` (refusal before and after a revision) |
| Egress rules | Consumer `test_book_projection_ingest.py` (the `local-only` fine-tune export refused). Library `recovery/test_project.py` (`local-only` recorded, and a class change reaches every revision) |
| A revision keeps the marked original | Consumer `test_book_synthetic_ingest.py`. Library `recovery/test_project.py` (`revision_of`, plus a non-local `source_system`, which the consumer's revision retention requires) |
| Schema versions and refusal of unknown ids | Consumer `test_book_ocr_contracts.py::test_a_sidecar_with_the_extraction_era_id_is_refused`. The library refuses resume of an extraction-era run (record 0032) |
| The redistribution class at the consumer boundary | Consumer `test_book_ocr_contracts.py` (equal class sets) and the egress tests above |
| The consumer owns its code, lockfile, and gold set; a Stage 2 failure leaves the standalone verdict alone | A boundary, not a test. Every finding below names the side that owns it |

### Seam review and findings

1. **The consumer was pinned before the rename (fixed, consumer).** At `4c6b1bb` the consumer
   read `llb.` identifiers. Against `main`, 2 test modules failed to import, 5 tests failed, and
   the artifact registry refused to build. The consumer now reads the renamed contracts (record
   0052).
2. **The consumer reached past the library interface (fixed in both repositories).** Five
   imports were internal, including a monkeypatch of `runner.default_registry`. Four moved
   onto the interface in the consumer. The fifth, a fixture that binds a planted projection to
   a PDF's digest, had no public form: `write_projected_document` now takes `source` and
   `source_sha256`. The consumer moves onto it at its next pin.
3. **The consumer's marker policy failed open (fixed, consumer).** It refused a gold span only
   for a listed reason. A reason added by a later library release would have been admitted as
   evidence, both through the token regex and through the sidecar's marker rows. The policy now
   admits `low-confidence`, `orphaned`, and `blank` by name and refuses everything else. A
   consumer test fails until every library reason sits in exactly one set.
4. **Consumer-read sidecar fields were unpinned in the library (fixed, library tests).** The
   consumer reads three kinds of field the library's contracts leave untyped:
   - each marker row's `reason`, `block_id`, and offsets;
   - each citation block's `block_id`;
   - the metadata sidecar's keys, including `source_system`. Unless it names a non-local system,
     the consumer drops an acquired document's earlier revisions.

   Beside these, it pairs a projection with its own conversion of the scan by
   `diagnostics.source_sha256`. A rename of any of these (say `reason` to `kind`) would make the
   consumer admit every marker, or lose a reviewed document's original. `test_project.py` now
   pins each one. Typing the sidecars would change an export contract, and that goes through the
   spec first, so it is not done here.
5. **Data-root independence of a mount was unpinned in the library (fixed, library test).**
   Only the consumer's test held it, so a library change that wrote `DATA_DIR` into an artifact
   would surface in another repository. `test_mounted_parity.py` holds it here.
6. **The consumer exported the library's schema under its own URN (fixed, consumer).** Its
   generator stamped `urn:llb:` on every family. It now takes the namespace from the family id,
   and the export equals the library's published schema byte for byte, under test.
7. **Pre-rename engine environments (stated).** An environment installed before the rename
   records `llb-freeze.txt`. The library then reads its dewarper version as `installed`, and
   that value enters the `variants` stage key. Record 0032 rules out readers for old names. The
   consumer's docs tell an operator to reinstall once.
8. **Runs and corpora under the old pin (stated).** The library refuses to resume them, and the
   consumer's bundle reader refuses their references sidecars. The consumer's docs say to
   re-run and re-project.

The consumer's make targets were also checked against the pinned commands: every option they
pass exists in `book-ocr <command> --help`. Their defaults match the library's (`--source-policy
symlink`, `--show all`, `--size 25`, `--seed 0`).

## Acceptance evidence

Status: accepted on 2026-12-02. At the release candidate `v1.0.0rc1`, the consumer's parity and
contract tests passed again, and so did the target-scan reuse check and the mounted knowledge
package ([record 0052](0052-loc-lm-bench-integration-book-contract-namespace.md#release-candidate-pin)).
No finding above reopened. Finding 2's last internal import is gone: the consumer's comparison
fixture uses `write_projected_document(source=..., source_sha256=...)` at the tag.

Each new test failed with its seam broken on purpose and passed again with the file restored
byte for byte (checksums compared before and after). Run on 2026-12-02 on the RTX PRO 3000
Blackwell laptop host, CPU only:

| Seam broken | Test | Failure |
| --- | --- | --- |
| The projection writes `DATA_DIR` into the metadata sidecar | library `test_mounted_parity.py` | the corpus metadata files differ between the two paths |
| A marker row's `reason` renamed `kind` | library `test_project.py` | `KeyError: 'reason'` |
| `source_system` dropped from the metadata | library `test_project.py` | the metadata key set differs |
| `diagnostics.source_sha256` no longer the PDF digest | library `test_project.py` | digest mismatch |
| The fixture ignores `source` | library `test_consumer_fixtures.py` | `fixture.pdf` cited in place of the named PDF |
| The consumer mount adds an engine plant | consumer `test_book_ocr_parity.py` | the published file sets differ |
| References exported under the consumer's URN | consumer `test_book_ocr_contracts.py` | schema bytes differ from the library's |
| References bound to the citations contract in the bundle | consumer `test_book_ocr_contracts.py` | `UnknownContractError` from the registry |
| The bundle reader drops `schema_id` (an implicit alias) | consumer `test_book_ocr_contracts.py` | the old id is read, so `DatasetReadError` is not raised |
| The marker policy admits an undecided reason | consumer `test_book_ocr_contracts.py` | the unknown reason is admitted |

The `make ci` results of both repositories are in record 0052. A seam a reader depends on that
the map does not list would overturn the map's completeness.

## Handoff

Closed with `book-contract-namespace`. The map above is the regression map for the final
release's re-pin.
