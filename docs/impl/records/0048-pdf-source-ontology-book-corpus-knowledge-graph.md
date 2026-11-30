# Book Corpus Knowledge Graph

## Work contract

```markdown
#### book-corpus-knowledge-graph

A reader working across several recovered books cannot see which books treat the same reference
concept, and merging concepts by label would join different meanings.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: Two or more processed book vaults with accepted mappings, the
  [Obsidian ontology profiles](current/book-recovery/structure-and-rendering.md#obsidian-ontology-profiles),
  and the [corpus view design](../design/knowledge-graph.md#knowledge-graph-and-corpus-view).
- User-visible outcome: a corpus vault holds each processed book as a folder plus hub notes for
  shared reference concepts, and a corpus graph record lists which book concepts share a
  reference concept, with evidence from each book.
- Scope boundary: in scope -- books recovered by this library, grouping through accepted mappings
  or recorded reviewer decisions, relative links that keep each book folder resolving, and the
  corpus graph record. Out of scope -- merging concept ids, grouping by label alone, and books not
  processed by this library.
- Data and artifact paths: `src/book_ocr/ontology/`, `src/book_ocr/render/`, and the corpus vault
  under a caller-supplied path or `$DATA_DIR/book-ocr/corpus/`.
- Execution path: build the corpus from two synthetic books that share planted concepts and one
  planted homonym; validate the corpus vault; rebuild after one book changes.
- Acceptance gates: `make ci` green. Shared concepts group only through accepted mappings; the
  homonym stays apart; every link in the corpus vault and in each nested book resolves; a rebuild
  touches only hubs for the changed book; repeat build is byte-identical.
- Documentation target: [Book recovery](current/book-recovery.md) and the
  [Obsidian review guide](../guide/obsidian-review.md).
```

## Implementation and decisions

`book-ocr corpus-graph` consumes rendered vault snapshots and groups their published accepted
mappings by pinned scheme identity and reference ID. Optional reviewer decisions can group
named source concepts explicitly. Reference memberships retain their own SKOS type and mapping
evidence. Reviewer memberships carry the accepted concept's evidence. Each book is identified
by its source PDF checksum, and the groupings preserve its original concept IDs.

A corpus keeps each book at `books/<slug>/`. The publisher qualifies vault-root wikilinks and
rebases external PDF links while retaining source links, book-relative paths, content text,
and anchors. The staged tree must validate before installation. Changed hubs are added,
replaced, or removed as needed. Equal note files retain their bytes and modification time.
The top-level Obsidian settings carry over.

## Acceptance evidence

Status: accepted. `make ci` passed with 646 tests and 25 current record schemas.
`make lint-md` and `git diff --check` also passed.

### Planted books

`tests/recovery/test_corpus_knowledge_graph.py` renders two independently identified six-page
books through the normal renderer. Each contributes accepted mappings to two shared reference
concepts. The two books define the same printed homonym differently. The test compares every
published membership's concept ID, note, mapping state, and evidence against its book. It
checks explicit reviewer grouping, confirms pending and rejected rows leave no hubs, and
checks that the corpus and both profiles validate after nesting.

The rebuild repins one book to a scheme with an unchanged target ID and label but a different
file checksum, then accepts that book's new mapping. Exactly the old hub for that target
disappears. The other hub retains its bytes and modification time, and a subsequent build
produces identical bytes. Corrupt hub links and unscoped nested links fail validation, and
a failed build leaves the previously installed corpus intact.

### Full handbook scan and companion volume

On 2026-11-30, the corpus used all 1,067 pages of the supplied scanned 2011 aerospace engineering
handbook. The input PDF and ledger source matched SHA-256
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`. A fresh `core`
vault reused the resolved MinerU Standard 4.2.3 ledger from the original image variant with the
default symlink source policy, grammar, candidate types, and 12,000-character section cap.
The companion was the six-page synthetic book from the test, rendered as `open-ontologies`
with the reference source policy and one accepted fixture mapping. Both vaults were rendered
and validated on the CPU on an Intel Core 5 210H laptop with an NVIDIA GeForce RTX 5050 Laptop
GPU. The corpus work used no GPU stages and reused the handbook recognition results.

```sh
make book-ocr-render BOOK_RUN=<handbook-run> BOOK_OUTPUT=<handbook-vault> BOOK_ONTOLOGY_PROFILE=core
make book-ocr-render BOOK_RUN=<fixture-run> BOOK_OUTPUT=<fixture-vault> \
  BOOK_ONTOLOGY_PROFILE=open-ontologies BOOK_SOURCE_POLICY=reference
make book-ocr-corpus-graph BOOK_VAULT=<handbook-vault> BOOK_OTHER_VAULT=<fixture-vault> \
  BOOK_OUTPUT=<corpus-vault>
make book-ocr-validate-corpus BOOK_DIR=<corpus-vault>
```

| Reading | Result |
| --- | --- |
| Corpus validation | 2 books, 1,073 pages, and 49,338 nested-book links checked, with zero findings and 4 existing handbook recovery warnings |
| Handbook content | 1,212 content notes matched the standalone notes byte for byte after restoring the standalone wikilink targets |
| Reference hubs | 0. The handbook had 1 pending mapping and zero accepted mappings. The synthetic companion had 1 accepted mapping and 11 pending mappings |
| Repeat at the same directory depth with input order reversed | All 3,385 regular-file SHA-256 values or symlink targets matched by relative path |
| Corpus graph SHA-256 | `3f15e1de4c86cc004a82cea7e851b1d31aa93996743d21d6210174690f5dab1c` |

The full scan verifies nesting and mechanical validation at book scale. The two planted books
supply positive evidence for cross-book hubs and the incremental rebuild. A new ledger, render
setting, pinned scheme, or mapping decision can change the counts or bytes. The operator
Obsidian review will sample the links and judge the real-book assertions against the scan.

## Handoff

The plan goes from 13 tasks (7 agent, 6 human) to 12 (6 agent, 6 human).
The `pdf-source-ontology` capability stays planned while its remaining gates are open.
`book-ontology-vault-review` now links to the available corpus workflow and retains its
operator verdict in Obsidian.
