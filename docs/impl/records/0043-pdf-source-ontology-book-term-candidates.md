# 0043 Book Term Candidates

## Work contract

```markdown
#### book-term-candidates

A concept view built from the glossary alone misses the book's acronyms, symbols, parameters,
and named systems. The index, the acronym and symbol lists, headings, and defined-term patterns
already print them, and nothing proposes them with their spans and types.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: The [source ontology](current/book-recovery/source-ontology.md) record, its
  index and glossary readers, and its evidence rules; the index-line parsing and printed-page
  mapping in [structure](current/book-recovery/structure-and-rendering.md), the resolved ledger,
  and the [term sources](../design/knowledge-graph.md#term-and-entity-candidates). An optional
  named-entity proposer runs from an isolated environment under `$DATA_DIR/venvs/` and is never a
  package dependency.
- User-visible outcome: the ontology review shows typed term and entity candidates -- concept,
  parameter, unit, symbol, acronym, organization, mission, spacecraft, system, standard -- each
  with its PDF page, span, block, and method, and a candidate becomes a concept or alias only
  through the [source ontology](current/book-recovery/source-ontology.md) evidence rules.
- Scope boundary: in scope -- typing the index headings, *see* and *see also* lines, sub-entries,
  and glossary pairs the ontology already reads; acronym and symbol lists, headings,
  deterministic defined-term patterns, a configurable closed type set, gazetteer matches against
  reference-scheme labels, and an optional proposer behind a fake in CI. An index heading that
  names a person (`Hohmann, Walter` on the target scan) leaves the accepted concepts. Out of
  scope -- person-name typing or linking, model-written definitions or types, and taxonomy
  mapping.
- Data and artifact paths: `src/book_ocr/ontology/`, a registered candidate record contract with
  regenerated `schemas/`, the run directory under `$DATA_DIR/book-ocr/<run-id>/`, and synthetic
  fixtures in `src/book_ocr/testing/` and `tests/recovery/`.
- Execution path: extend the synthetic book with planted index, glossary, acronym, symbol, and
  defined-term text; run the candidate step through the CLI and Python API; compare against the
  planted gold; repeat after resume.
- Acceptance gates: `make ci` green. Report precision and recall per type on planted terms. Every
  candidate carries a span inside resolved text and no span over a marker. Person names stay
  untyped. Output repeats byte for byte after resume. The optional proposer is adopted only if it
  adds planted-term recall beyond the deterministic sources; otherwise its closure goes to the
  closed-research register.
- Documentation target: [Book recovery](current/book-recovery.md).
```

## Implementation and decisions

The candidate readers reuse the source ontology's index and glossary claims and the corpus
projection's exact offsets. Each occurrence records a proposed type, a method, a resolved block
span, and any resolved printed support. The CLI and Python API write the registered
`book-ocr.term-candidates` record. The vault rebuilds it with the accepted ontology and
links the typed review from its Concepts hub. Both commands accept the same YAML type filter
and exact reference labels. Taxonomy alignment reads this inventory in its own task.

The first planted run showed that unnumbered acronym and symbol sections were folded into the
index. Structure now recognizes their titles, with the same title rules the candidate reader
uses. A second regression showed a person-name sub-entry could lend its cross-reference to the
previous heading. The index reader now uses surname-first headings as boundaries and keeps
their claims out of the accepted ontology and candidate review.

The synthetic recovery rehearsal caught the effect of a correction on a candidate's evidence.
When the corrected document receives a new ID, its existing heading must point to the revised
document even if the printed label and offsets stay the same. The rehearsal now checks the
exact ID change along with the existing vault and corpus checks.

## Acceptance evidence

Accepted on 2026-11-30. `make ci` passed with 613 tests and 22 registered contract families.
`make lint-md` and `git diff --check` passed.

- `make book-ocr-term-candidates BOOK_RUN=<run-dir> BOOK_CANDIDATE_CONFIG=<terms.yaml>` ran
  on the six-page planted book using the `planted-1` layout and line engines. The installed CLI
  wrote 68 occurrences. After `resume_run`, the CLI and Python API matched the original bytes.
  SHA-256 is `e654081a011a7bef9d74d67107672081675419338cb2abf469fb67c2964c43aa`.
- `.venv/bin/pytest -q -s tests/recovery/test_term_candidates.py` compares distinct labels by
  type against planted gold. It checks the primary and support spans against the projection's
  citation sidecars, validates the vault, and compares its candidate bytes before and after
  resume. The reader controls check markers adjacent to a match, tainted blocks, interrupted
  matches, Unicode normalization, printed math symbols and units, and index-name boundaries.
- The optional proposer receives resolved block text and can return offsets only. The fake
  returned four extra occurrences of already recovered labels. It exercised invalid range and
  partial-word rejection and added zero distinct labels across all types. The production
  commands use the deterministic readers. [Research closure](../future-research.md#book-term-candidates----optional-named-entity-proposer)

### Planted term and entity scores

| Type | True positives | False positives | False negatives | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Acronym | 6 | 0 | 0 | 100% | 100% |
| Concept | 27 | 0 | 0 | 100% | 100% |
| Mission | 1 | 0 | 0 | 100% | 100% |
| Organization | 1 | 0 | 0 | 100% | 100% |
| Parameter | 1 | 0 | 0 | 100% | 100% |
| Spacecraft | 1 | 0 | 0 | 100% | 100% |
| Standard | 1 | 0 | 0 | 100% | 100% |
| Symbol | 4 | 0 | 0 | 100% | 100% |
| System | 4 | 0 | 0 | 100% | 100% |
| Unit | 3 | 0 | 0 | 100% | 100% |

### Cached full-scan run

On 2026-11-30, `make book-ocr-term-candidates BOOK_RUN=<run-dir>` and
`book-ocr ontology <run-dir> --out <comparison.json>` ran on the CPU of the Intel Core 5 210H
laptop. They used the existing structure and resolved ledger for all 1,067 pages of the scanned
aerospace reference handbook, read by MinerU Standard 4.2.3 at the original image variant.
Recognition was cached, and the candidate run used no GPU or model. It used all ten types, the
default reference grammar, section cap 12,000, and an empty gazetteer.

The record holds 13,768 occurrences and a repeat publication matched SHA-256
`2fc7ffaacab7180dc318c3e1798aef92363dd419cced54a15a0c1bc732bf95c1`. The accepted ontology
moved from 1,303 to 1,285 concepts after the surname-first filter. The
target heading `Hohmann, Walter` went from one accepted concept to zero, with zero typed
occurrences. These counts verify full-book publication and the named exclusion. Real-book
precision and recall would require reviewed gold. A changed text projection can change the
spans, and a surname-first shape can miss a name printed in another format.

| Concept | Acronym | Mission | Organization | Parameter | Spacecraft | Standard | Symbol | System | Unit |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5,811 | 1,039 | 399 | 355 | 152 | 245 | 26 | 0 | 433 | 5,308 |

## Handoff

The forward plan moves from 18 to 17 tasks (12 to 11 agent tasks, 6 human tasks). The
`pdf-source-ontology` registry row remains planned while taxonomy alignment, recognition
cross-checks, graph export, and vault profiles remain open. `book-reference-taxonomy-alignment`
and `book-ontology-recognition-cross-check` now link to the available candidate inventory.
