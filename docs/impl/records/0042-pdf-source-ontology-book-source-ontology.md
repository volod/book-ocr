# 0042 book-source-ontology

## Work contract

```markdown
#### book-source-ontology

A vault reader can navigate the document hierarchy and printed references. Browsing by concept
requires a source-backed view of the terms and relationships in the recovered PDF.

- Serves: `pdf-source-ontology` -- [Source-grounded ontology](../design/spec.md#source-grounded-ontology)
- Agent status: CLEAR
- Dependencies: Resolved [hybrid ledger text](current/book-recovery/pipeline-and-resume.md#hybrid-pdf-recovery),
  printed references and vault anchors, plus a synthetic glossary and passages that plant terms,
  aliases, ambiguous uses, and explicit relationships.
- User-visible outcome: the standalone CLI and Python API publish a machine-readable ontology
  and an Obsidian view with links from each concept or relationship to its source evidence.
- Scope boundary: recover terms, definitions, aliases, and explicit source relationships locally.
  Preserve ambiguity and route uncertain proposals to review. Treat unresolved OCR as
  insufficient evidence and preserve the source text. Concept ids are stable functions of the
  source checksum and the concept key, because the knowledge graph, the Obsidian profiles, and
  the KN Event Horizon package below reuse them. Typed candidates, taxonomy mappings, and the
  plugin profiles are the follow-up tasks of this group.
- Data and artifact paths: the recovery and vault output under `$DATA_DIR`, a registered
  ontology record contract, regenerated schemas, and synthetic fixtures in `tests/recovery/`.
- Execution path: publish the ontology from resolved recovery output, follow evidence anchors
  from the Obsidian view, and compare repeat publication and the public machine-readable form.
- Acceptance gates: `make ci` is green. Match planted concepts, definitions, aliases, and
  relationships. Keep unsupported or ambiguous assertions out of accepted output and verify
  every accepted source span and link. Check byte stability after resume, and verify that
  evidence touched by corrections is rechecked before publication.
- Documentation target: [Book recovery](current/book-recovery.md).
```

## Implementation and decisions

`src/book_ocr/ontology/` reads a run's resolved text through the corpus projection and decides
which printed claims the evidence supports. Glossary entries, index lines, and plain statements
in running text are read as claims with their spans; `assemble` accepts concepts, aliases, and
relationships whose evidence is clean and whose ends are one concept each, and turns the rest into
proposals with a reason. The record is `book-ocr.ontology` 1.0.0, registered in
`contracts/catalog.py` with its schema. `book-ocr ontology`, `make book-ocr-ontology`, and
`book_ocr.ontology.build_ontology` publish it; every `book-ocr render` publishes it again with a
concepts hub, one note per concept, and a proposals note. The rules are in
[source ontology](../current/book-recovery/source-ontology.md).

Decisions:

- **The evidence boundary is the corpus projection.** The ontology reads the documents
  `book-ocr project` would write with the same section cap, slug, and grammar
  (`project/build.py` now exposes `project_documents` and `identified`). An evidence span is a
  corpus `doc_id` and offsets, the block and PDF page the citation sidecar names, and the vault
  note and anchor the sidecar names. A marker token is in that text, so an unresolved reading can
  never be evidence; a block marker taints the whole block. The KN package can reuse the same
  locators.
- **Vault anchors are the projection's.** They open the page anchor of the note that holds the
  block, not the exact passage. Adding per-passage anchors would change content notes, which the
  profiles task requires to stay byte-identical across profiles; the record keeps the exact span.
- **Rebuilt on every publication.** The ontology is recomputed from the current ledger, overlay,
  and reviewer decisions at each render and each `book-ocr ontology`, so a correction that touches
  evidence is re-read before anything is written. No stored ontology outlives its inputs.
- **No redistribution class on the record.** It lives in the run and the vault, which are local.
  The knowledge package declares the class when it bundles the record (Stage 3); the Stage 1 audit
  checks that path.
- **Index headings are concepts.** The specification names the index as evidence, and the target
  scan has no glossary. An index-only concept has no definition. Typing remains
  `book-term-candidates`.
- **Glossary titles** are a fixed list (`glossary`, `glossary of terms`, `terminology`,
  `definitions`), not a grammar key; nothing on the target scan needed more.
- **Proposals** live in `review/ontology/proposals.md`, where the knowledge-graph design and the
  Obsidian guide already put ontology review notes.
- **`render` imports the ontology lazily**: the ontology reads the projection, which imports the
  renderer package.

Real-scan findings, each fixed and pinned by a test in `tests/recovery/test_ontology_readers.py`
or `tests/recovery/test_index_terms.py`:

| Round | Found on the target scan | Fix |
| --- | --- | --- |
| 1 | 3,300 MinerU concepts, many sub-entries (`process for`, `cells of`) and wraps (`ments)`): the MinerU index keeps no indent | Levels read by case when fewer than 5% of lines keep an indent; wraps and lines with no pages, sub-entries, or cross-reference name no term |
| 1 | `(See also X)` inside a heading kept in the label; `Orbits, frozen` split into two targets | Parenthetical clauses blanked and the heading cut where they open; `see` targets split at semicolons only, `see also` at semicolons when present |
| 2 | Nine indented lines switched case mode off for the whole index | Indent share, not any indent; indent parent first, then case |
| 2 | `definition of ....289` labels | Shared tail parser: a dot leader before a comma list prints every page (vault and reference sidecar too) |
| 2 | Labels holding cell syntax: cells whose text has an apostrophe are written in double quotes and were not split | Shared cell parser accepts double-quoted cells; labels refuse brackets, braces, pipes, dot leaders, and fewer than two letters |
| 3 | Seeded page 1010: capitalized sub-entries (`Figures of Merit for`, `Geosynchronous orbits`) became headings | A capitalized line is a heading only on the longest alphabetical run of capitalized lines; a sub-entry's cross-reference relates its heading |
| 3 | Seeded page 1021: `Moment of Inertia definition of`, a heading glued to its first sub-entry | A heading label ending in a preposition or conjunction holds its sub-entries and names no term; a bare trailing page range ends a label |

## Acceptance evidence

Status: **accepted** on 2026-11-30.

- `make ci`: green on the final tree, 600 tests (format, lint, typing, tests, complexity, shell
  lint, documentation links, spec-plan integrity, contracts with 21 families). `make lint-md` and
  `make quality` green; the built wheel carries the 17 new modules.
- **Planted concepts, definitions, aliases, and relationships.** `src/book_ocr/testing/ontology_pages.py`
  plants a chapter of statements, a two-page glossary, and an indented index, with three digit
  disputes left open. `test_planted_concepts_aliases_and_relationships_match_the_gold` matches
  all 21 planted concepts (two senses of `Bus`), the 5 planted definitions checked, 5 aliases,
  and 8 relationships, with `index-subentry` structural and the rest asserted.
- **Unsupported and ambiguous assertions stay out.** `test_unsupported_and_ambiguous_claims_stay_in_review`:
  the unresolved headword, the unresolved definition, the see-only entry whose target is never
  defined, the shared acronym `ACS`, the ambiguous `bus` statement, the ungrounded object, and the
  unresolved statement are proposals; the negation and the hedge assert nothing. The reader tests
  pin separators, senses, trailing cross-references, negation, hedges, modal sentences, unknown
  ends, see lines, sub-entries, contested aliases, block markers, and the no-indent index.
- **Every accepted span and link.** `test_every_accepted_span_is_resolved_text_in_the_corpus`
  projects the planted run and checks every accepted span (concept, alias, locator,
  relationship): unmarked text inside its block's range, the block's page, and the vault file and
  anchor the citation sidecar names; the label and definition equal their spans.
  `test_vault_view_links_every_concept_to_its_evidence` renders, validates with 0 findings, and
  checks every concept note links each evidence anchor that exists in its content note.
- **Byte stability after resume.** `test_publication_repeats_byte_for_byte_after_resume`: a
  re-render after `resume` is byte-identical, and the CLI record (twice) equals the API record
  and the vault record.
- **Corrections are rechecked.** `test_a_reviewer_correction_is_rechecked_before_publication`:
  a reviewer who settles the unresolved headword makes `Transfer orbit` a concept with its
  definition; one who keeps the misreading `att1tude` leaves the statement an
  `ungrounded-endpoint` proposal; every other concept id is unchanged.
- **Target scan**, 2026-11-30, GeForce RTX 5050 laptop host, CPU only, MinerU Standard and hybrid
  full runs of the 1,067-page scan: MinerU 1,303 concepts, 74 aliases, 177 relationships, 346
  proposals; hybrid 42 concepts and 287 proposals, 212 of them unresolved text. Two seeded index
  pages: 41 of 44 accepted headings correct. Two renders byte-identical; validation 0 findings;
  vault record equals the CLI record; against the previous release only the contents, the
  reference counts, and the 35 index notes changed. Each run keeps its final record at the default
  `ontology/ontology.json`, rebuilt after the last refactor and byte-identical to the evidence
  run's. Numbers and readings are in
  [source ontology](../current/book-recovery/source-ontology.md#evidence-on-the-target-scan).

## Handoff

No remaining work in this task. Follow-ups already owned by open tasks:
`book-term-candidates` types the index headings and removes person-name headings
(`Hohmann, Walter`), and the Stage 1 audit checks the redistribution class on the ontology
export path and evidence anchors across a ledger rebuild.

Counts from `make plan-status`: before 19 tasks (agent 13, human 6; CLEAR=13, HUMAN-GATED=6).
After 18 tasks (agent 12, human 6; CLEAR=12, HUMAN-GATED=6). `book-source-ontology` left the plan
and the `Requires` fields of `book-term-candidates` and `book-vault-obsidian-acceptance`.
`pdf-source-ontology` stays `planned`: its other tasks remain. The next agent task is
`book-term-candidates`.
