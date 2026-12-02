# 0032 -- book-contract-namespace

## Work contract

```markdown
#### book-contract-namespace

Record ids, the marker token, the schema URN, and the stage tool identities still carry the `llb.`
namespace of the first consumer. A release freezes them: once release artifacts are pinned, a
rename invalidates every cache key and every acceptance bound to those bytes.

- Serves: `scanned-book-recovery` -- [Library interface and export contracts](../design/spec.md#library-interface-and-export-contracts)
- Agent status: CLEAR
- Dependencies: Agent support: Fixtures, the schema drift check, and the consumer parity fixture.
  The supported [library interface](current/book-recovery/library-interface.md) defines the reads
  that need coordination. The consuming project updates its reads in the same window, because
  neither side keeps a compatibility alias before release; loc-lm-bench owns its side in its own plan.
- User-visible outcome: identifiers that name this library, and one recorded decision per
  identifier that stays a consumer's -- the page-citation sidecar written in a PDF text lane's
  record shape is the expected one.
- Scope boundary: in scope -- the record-family ids and their `schemas/` paths, the schema URN, the
  marker token and its regex, the stage tool and fake model identities that enter cache keys and
  recovery records, the survey freeze file and container prefix, and every current doc that names
  them. Out of scope -- a compatibility reader for the old ids (no release has shipped them), and
  the consumer's code.
- Data and artifact paths: `src/book_ocr/contracts/`, `schemas/`, `src/book_ocr/stages/`,
  `src/book_ocr/survey/`, and the current docs.
- Execution path: change in place, `make generate-contracts`, `make ci`, then the consumer's parity
  and contract tests against this branch before either side merges.
- Acceptance gates: `make ci` green with regenerated schemas; no `llb` identifier left outside the
  decisions the record lists; the consumer's parity and contract tests pass against the renamed
  library; the record states that every earlier run's cache keys are invalidated.
- Documentation target: `docs/impl/current/book-recovery/library-interface.md`.
```

## Implementation and decisions

- Renamed all 19 registered families and their schema directories to `book-ocr.<family>` and
  their schema URNs to `urn:book-ocr:artifact-contract:<schema_id>:<version>`. Each family uses
  version `1.0.0`. Regenerated the schemas and updated the checked-in pilot selection.
- Projection writes `book-ocr.references` sidecars and `{{book-ocr-marker:...}}` tokens. The
  regex, writer, and render guards share the marker prefix. Export model fields, token groups,
  and sidecar filenames retain their existing shape.
- **Retained identifier.** `llb.pdf-citations` 1.0.0 belongs to the shared PDF text-lane
  format. Keeping it lets the same reader load page offsets from direct text extraction and
  book recovery. The legacy IDs in refusal tests and the isolated wheel's `llb` import check
  are test inputs. Earlier task records preserve their historical names.
- Stage identities use `book-ocr-` for engine dispatch, blocks, correction, resolution, and
  fake stages. The fake engine records `book-ocr-fake-1`. The stage-record family ID enters the
  cache digest for every stage, including render. **Every earlier run's cache keys are
  invalidated.** The renamed library refuses to resume earlier runs and skips their stage
  records when asked to reuse them. Start a fresh run from the source and regenerate exports.
- The survey writes `book-ocr-freeze.txt` in each installed environment and starts served
  candidates with the `book-ocr-survey-` container prefix.

## Acceptance evidence

Status: library verification passed on 2026-11-28. Coordinated consumer acceptance is open.
Verification used CPython 3.12.16 on an Intel Core 5 210H host, with synthetic PDF pages and
injected readings.

| Gate | Result |
| --- | --- |
| `make generate-contracts` and `make ci` | 19 generated families with zero findings, 320 production files checked by mypy, and 495 tests passed |
| `make quality` | 495 tests passed, 90.52% branch coverage against the 90% floor, and Markdown lint and both package builds passed |
| Schema compatibility | Substituting the IDs and URN prefix in the 19 prior schemas produced byte-for-byte matches with the generated schemas, confirming the record shape stayed stable |
| Cache invalidation | The prior digest differs even with identical render tool, version, and inputs. An old config is refused, and a fresh run given an old stage record runs the stage |
| `make build` and `make run` | Built the wheel and source distribution and ran the installed `book-ocr info` command |
| Clean wheel run | `python -I` with `tests/wheel_smoke.py` recovered and resumed 11 pages, validated the vault, read five projected documents with three markers, and produced zero repeat-projection revisions. The CLI resumed a six-page run with 11 cached stage results |
| Public consumer checkout | At `cea5ec2312f96fa35ac93299076bb3cdb9b7cc48`, the consumer's PDF citation model loaded all five sidecars from the wheel run. Its references model rejected all five new reference IDs. Its inline reader missed all three new markers, while its citation sidecar reader flagged all three |

The public [loc-lm-bench checkout](https://github.com/volod/loc-lm-bench/tree/cea5ec2312f96fa35ac93299076bb3cdb9b7cc48)
still uses its in-tree OCR CLI. It lacks the extracted-library parity fixture and a dependency
that can be pointed at this branch. The unmodified reader probe exercises the shared citation
seam and reproduces the consumer updates needed before parity and contract acceptance.
To repeat the probe, add the consumer's `src/` to `PYTHONPATH` in the wheel environment. Use
the consumer's `PdfCitations` and `BookReferences` models on each sidecar in the smoke corpus.
Pass the character spans from `book_ocr.contracts.markers.MARKER` to the consumer's
`llb.goldset.markers.marker_overlap` and `sidecar_marker_overlap`.
An old cache hit, a schema field difference, or a refused PDF citation would invalidate the
corresponding library result. The two consumer failures are scoped to the tested revision.

## Handoff

The initial library change left seven tasks open, three agent and four human. The standalone
qualification plan moves `book-contract-namespace` to Stage 2 under `loc-lm-bench-integration`.
Its consumer gate follows the first standalone release. The standalone pilot and release
use library-side evidence. Close the Stage 2 task when loc-lm-bench adopts the public contracts
and its mounted-command parity and contract tests pass against the pinned release.
The Stage 2 task closed at the release candidate: [record 0052](0052-loc-lm-bench-integration-book-contract-namespace.md).
