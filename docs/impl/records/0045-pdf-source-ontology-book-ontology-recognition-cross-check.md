# Recognition cross-check

## Work contract

```markdown
#### book-ontology-recognition-cross-check

An index term that never appears on the page it cites, or a token one edit away from a term the
book defines, is a probable OCR or page-mapping error that the queue cannot see today.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Research: yes
- Dependencies: The [typed term inventory](current/book-recovery/source-ontology.md#term-and-entity-candidates),
  the [cross-check design](../design/knowledge-graph.md#recognition-cross-check),
  [accepted reference mappings](current/book-recovery/source-ontology.md#reference-taxonomy-alignment),
  the review queue and worksheet, and the dangerous-substitution classes of the
  [evidence-constrained correction](current/book-recovery/correction.md) guard.
- User-visible outcome: the review queue carries lexicon flags -- an index locator whose page
  lacks its term, a near-miss token, an inconsistent acronym or symbol -- each with its evidence,
  crop, and page link, and the processing report counts flags raised, confirmed, and rejected.
- Scope boundary: in scope -- the lexicon from the book apparatus and accepted reference labels,
  the three flag kinds, queue entries and report counts, and an off switch in the profile. Out of
  scope -- editing text, feeding the correction overlay without a reviewer decision, and
  loosening the correction guard.
- Data and artifact paths: `src/book_ocr/ontology/`, `src/book_ocr/review/`, the queue contract
  with regenerated `schemas/`, and synthetic near-miss fixtures in `tests/recovery/`.
- Execution path: plant misreadings and mapping gaps in the synthetic book; run the cross-check
  through the CLI; decide flags in the worksheet; measure the confirmed rate on the reviewed
  sample of the target scan under `$DATA_DIR`.
- Acceptance gates: `make ci` green. Planted misreadings and gaps are flagged, no text changes,
  and the ledger and overlay stay byte-identical without a decision. On the reviewed sample, when
  fewer than one flag in ten is confirmed, the cross-check stays off by default and the result
  goes to the closed-research register.
- Documentation target: [Uncertainty and review](current/book-recovery/uncertainty-and-review.md).
```

## Implementation and decisions

The queue uses the current source ontology and typed term inventory. It checks index locators
against observed linkable folios and resolved passages, looks for one-edit variants on indexed or
heading-scoped pages, and compares printed acronym expansions and symbol units. An accepted
reference mapping can add a spelling to its concept's indexed pages. Short tokens must match
one of the correction guard's dangerous-substitution classes.

Every flag has source evidence, a scan link, and a crop when its ledger block has an image
region. The optional `recognition` rows in the review queue use a separate verdict journal.
Confirming a flag preserves the finding for review. Applying a text correction uses the regular
OCR reviewer edit. The run processing report reads the built queue for its counts.

The profile key and CLI switch support opt-in use and preserve the selection on rebuild.
The production default stays off. The scan cleared the review floor, with confirmations
concentrated in folio links and 5,005 entries to triage on this book. A sample drawn after
repairing the folio catalog or an independently reviewed sample with broader coverage could
change that decision.

## Acceptance evidence

Accepted on 2026-11-30. `make ci` passed all 622 tests and checked 23 contract families.
`make lint-md`, `node --check src/book_ocr/review/worksheet.js`, and `git diff --check` passed.

The six-page planted book used the `planted-1` layout and line readers. Running
`.venv/bin/pytest -q tests/recovery/test_recognition_cross_check.py` passed three tests. The CLI
flagged all six planted checks, covering the locator gap and missing term, the indexed and
section-heading near misses, an inconsistent expansion, and a symbol unit mismatch. A seventh
case in a separate test produced a near miss only after the worksheet accepted its reference
mapping. The tests exercise the crop and PDF links, wrong-action refusal, worksheet verdicts,
off switch, missing structure refusal, and byte-identical queue regeneration after resume.
Ledger, resolution, and overlay bytes matched their pre-review copies.

### Full handbook scan

On 2026-11-30, `book-ocr review-queue build <run-dir> --cross-check` checked all 1,067 PDF pages of
the scanned 2011 aerospace engineering handbook. The source PDF SHA-256 was
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`. It used a copy of the
existing MinerU Standard 4.2.3 original-image resolved ledger and the default 12,000-character
projection cap. The three pinned reference schemes from the
[alignment run](0044-pdf-source-ontology-book-reference-taxonomy-alignment.md#full-handbook-scan)
yielded one pending mapping and zero accepted mappings. Queue building and review ran on the
Intel Core 5 210H CPU. The RTX 5050 Laptop GPU, 8,151 MiB, ran no stage. No OCR engine or model
ran again. The measured build took 126 seconds.

The sample selected 30 flags without replacement using Python 3.12.16
`random.Random(20261130).sample(queue["recognition"], 30)`. The sample file listed the IDs in
draw order, one per line with a trailing newline. Its SHA-256 was
`50af7414bf5f8e5feb74a0aa94ff36502a3034fbfb57ee766ec0c911e42b9084`. The reviewer compared
the source crops and the original PDF pages, using the visible printed folios to check
missing links. The verdicts were saved through the loopback worksheet opened with
`book-ocr review-queue open <run-dir> --recognition --sample <sample-file>`.

| Reason | Raised | Reviewed | Confirmed | Rejected |
| --- | ---: | ---: | ---: | ---: |
| Mapping gap | 3,640 | 23 | 21 | 2 |
| Index term absent | 1,262 | 6 | 1 | 5 |
| Near miss | 37 | 0 | 0 | 0 |
| Acronym expansion | 66 | 1 | 0 | 1 |
| Symbol unit | 0 | 0 | 0 | 0 |
| Total | 5,005 | 30 | 22 | 8 |

The sample confirmed 22 of 30 flags (73.3%), above the 10% floor. Of those, 21 were missing
index links to visually verified folios, including two that the structure marked ambiguous.
One was a recovered index locator attached to the preceding heading. Two mapping-gap flags
pointed into a visible jump in printed page numbers and lacked a verified destination. The
other rejections came from index shorthand or an acronym expansion that the scan actually
printed. The sample estimates the value of this combined queue on this scan. It has no
reviewed near misses, no symbol-unit cases, and just one acronym case. It provides no estimate
of real-book recall. A corrected folio catalog or different scan could change the flag mix
and the confirmed fraction.

All 5,005 flags had crops. The report showed 22 confirmed, 8 rejected, and 4,975 pending. Before
and after recording the worksheet verdicts, the 1,067 ledgers, resolved records, and overlays
matched the copied source run byte for byte. The table reports the SHA-256 of concatenated
binary file digests in PDF-page order.

| Record | SHA-256 |
| --- | --- |
| Block ledger | `92eaede472e1a082323dfd2b827746d71da2de9a45d7f551704b93522776f2a1` |
| Resolved text | `d9f9ef65b5ae2fab3515a4b5ff9e7952e0939f812fdbe96e3aa2d47aec31f437` |
| Correction overlay | `b545efcef5c82c6f32676933829117dab2c4abd9a8b2209a8d23f4116c67198f` |

The recognition verdicts stayed in the advisory journal. The loopback worksheet server was
stopped after review. Rebuilding with `book-ocr review-queue build <run-dir>` took 123 seconds
and reproduced the reviewed queue byte for byte. The queue SHA-256 was
`a0ccdbece242b40f267b3ba3a909bf61bf9f3a82cb772e1de937bb7d373fb439`.

## Handoff

The forward plan moves from 16 to 15 tasks (10 to 9 agent tasks, six human tasks). The
`pdf-source-ontology` capability remains planned for the other registry gates. Its vault
review now names the opt-in cross-check as an available input.
