# 0044 Book Reference Taxonomy Alignment

## Work contract

```markdown
#### book-reference-taxonomy-alignment

A reader who already works in a domain taxonomy -- the ESA Generic Product Tree, the ESA
Technology Tree, the NASA Technology Taxonomy, or a vertical scheme -- has no way to see where a
book's concepts sit in it, and an automatic match would silently assert equivalences the book
never makes.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: The [typed term inventory](current/book-recovery/source-ontology.md#term-and-entity-candidates).
  Operator-supplied reference schemes as SKOS Turtle or the documented table
  profile, with publisher, edition, and checksum. KN Event Horizon's reviewed space schemes come
  from its shipped SKOS export (`kn vocabulary export --format skos`); tests use a synthetic
  Turtle file of the same shape and read no KN checkout. The
  [alignment design](../design/knowledge-graph.md#domain-taxonomy-alignment).
- User-visible outcome: each book concept shows proposed `exactMatch`, `closeMatch`,
  `broadMatch`, `narrowMatch`, or `relatedMatch` mappings to reference concepts with method,
  score, and evidence, and a reviewer accepts or rejects each one through the review queue.
- Scope boundary: in scope -- the scheme reader and checksum check, label normalization with the
  book's acronym expansions, lexical and context scoring, proposals, review decisions, and the
  scheme's own verification state carried through. Out of scope -- adding concepts, definitions,
  or relationships from a scheme, replacing printed terms with scheme labels, committing a scheme
  whose licence forbids it, and any network lookup.
- Data and artifact paths: `src/book_ocr/ontology/`, a registered mapping record contract with
  regenerated `schemas/`, reference schemes under `$DATA_DIR/taxonomies/`, and synthetic schemes in
  `src/book_ocr/testing/`.
- Execution path: align the synthetic book against a planted scheme with exact, close, broad,
  and no-match cases; decide proposals through the queue; republish; resume.
- Acceptance gates: `make ci` green. Proposals match the planted gold, none is accepted without a
  reviewer decision, and no planted non-match receives a proposal. A changed scheme checksum is
  refused. Accepted mappings survive a resume and a re-alignment with the same inputs byte for
  byte, and a rejected mapping is not proposed again for the same evidence.
- Documentation target: [Book recovery](current/book-recovery.md).
```

## Implementation and decisions

The alignment command pins local SKOS Turtle or CSV files by SHA-256. SKOS parsing selects
one named scheme and preserves its verification state. The matcher uses the accepted book
ontology, printed aliases, and acronym evidence from the typed candidate inventory. Reference
broader labels can corroborate lexical agreement, and a direct printed relationship can support
a directional proposal to an independently matched term. The mapping record carries both ends,
the heuristic method and score, scheme provenance, and the exact book citations.

The worksheet shows the scan crop, page links, and the reference evidence used by the matcher.
Accept and reject write a mapping verdict keyed to the scheme and supporting book evidence.
The vault publishes the alignment record and shows accepted mappings on the book's concept
notes. The mapping workflow leaves the source ontology and OCR records intact.

## Acceptance evidence

Accepted on 2026-11-30. `make ci` passed all 619 tests and checked 23 contract families.
`make lint-md` and `git diff --check` passed.

The six-page planted book uses the `planted-1` layout and line engines.
`.venv/bin/pytest tests/recovery/test_taxonomy_alignment.py tests/recovery/test_taxonomy_match.py`
checks the CLI, Python API, review HTTP actions, crops, vault, and resume. The Turtle fixture
yielded all nine planted mappings across the five SKOS mapping types. The near spelling,
foreign-scheme term, deprecated term, and ambiguous acronym yielded zero mappings. The CSV
fixture exercised parent-scoped labels and a lexical score of 1.0 with corroborating context.
The acronym and Unicode checks compared the citations and required a fresh ID when the source
definition changed.

Every planted mapping began as `proposed`. The worksheet accepted one and rejected one.
After a recovery resume, rebuilding the queue and republishing produced the same alignment
bytes, with both decisions still present and neither entry pending. The test compared the
block ledgers, resolution, and correction overlays across the process. Editing the Turtle
without repinning returned exit 2 and preserved the previous mapping and pin files. Repinning
the changed bytes generated fresh IDs for that scheme.

### Full handbook scan

On 2026-11-30, on the Intel Core 5 210H laptop, `book-ocr align-taxonomy` ran on all 1,067
pages of the 2011 aerospace reference handbook scanned PDF (source SHA-256
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`). The run used the existing
MinerU Standard 4.2.3 layout and resolved ledger, with the original image variant. Alignment,
review-queue generation, and rendering used the CPU. No recognition stage or model ran again.
Alignment used default projection settings, including section cap 12,000.

The local KN Event Horizon SKOS exports supplied these pinned subsets:

| Scheme and edition | Active concepts | Scheme verification | Proposed mappings |
| --- | ---: | --- | ---: |
| ESA Generic Product Tree, Issue 1 Revision 1 (2011) | 48 | unverified | 0 |
| ESA Technology Tree, 4.1 (STM-277, 2023) | 133 | verified | 1 |
| NASA Technology Taxonomy, 2024 | 17 | unverified | 0 |

Of 1,285 source-grounded book concepts, one produced a `closeMatch` from a printed alias
(score 0.90), with primary evidence on PDF page 1008. The other 1,284 concepts had no qualifying
proposal across these subsets. The real proposal remains pending, with zero accepted or
rejected. This measures overlap under the shipped rules. A more complete reference scheme or a
different resolved index can change coverage. Real-book precision and recall require reviewed
gold.

`book-ocr align-taxonomy <run-dir>` repeated against the pinned inputs in 61.40 seconds.
`book-ocr review-queue build <run-dir>` took 114.05 seconds and produced one pending taxonomy
entry with a source crop. `book-ocr render <run-dir> --output <vault>` published 1,212 content
files. The run and vault alignment SHA-256 matched at
`bf8b69f37089800480521ad1ceb0d63781dbbb2a83a857af5671c159b59006bb`.
A repeat through `make book-ocr-align-taxonomy BOOK_RUN=<run-dir>` matched that digest.
`book-ocr validate <vault>` reported zero findings and four structure and printed-reference
warnings: 518 references in mapping gaps, 2,564 ambiguous references, 42 structure conflicts,
and 650 fallback page mappings.

## Handoff

The forward plan moves from 17 to 16 tasks (11 to 10 agent tasks, six human tasks). The
`pdf-source-ontology` capability remains planned. The recognition cross-check now links to the
available mappings, and `book-knowledge-graph-export` uses the new mapping record as input.
