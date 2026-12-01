# Book knowledge graph export

## Work contract

```markdown
#### book-knowledge-graph-export

A consumer, an agent, or an ontology tool needs the book's concepts, typed relations, and
mappings in a machine-readable form that keeps source statements apart from navigation and
co-mention.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: The ontology and [candidate records](current/book-recovery/source-ontology.md#term-and-entity-candidates),
  the [mapping record](current/book-recovery/source-ontology.md#reference-taxonomy-alignment), and the
  [graph design](../design/knowledge-graph.md#knowledge-graph-and-corpus-view). SKOS Turtle is
  written with the standard library or the smallest justified dependency, added to `uv.lock`.
- User-visible outcome: the CLI and API publish a node-and-edge graph record and SKOS Turtle
  for the book: a `native` scheme in the `unverified` state, printed definitions, aliases,
  broader and narrower links, notations, and accepted mappings, with every edge carrying its kind
  and evidence.
- Scope boundary: in scope -- the graph contract registered in `contracts/catalog.py`, edge kinds
  `asserted`, `structural`, `mention`, and `mapped`, Turtle output, and byte stability. Out of
  scope -- OWL reasoning, inferred edges, and proposals or rejected mappings in accepted output.
- Data and artifact paths: `src/book_ocr/ontology/`, `src/book_ocr/contracts/`, regenerated
  `schemas/`, and the export under the run directory.
- Execution path: export the synthetic book, parse the Turtle in a test, and compare the graph
  record against planted gold after a resume.
- Acceptance gates: `make ci` green. The Turtle parses and round-trips labels and languages; every
  edge names its kind and an evidence span that resolves to a vault anchor; no proposal or
  rejected mapping appears; repeat export is byte-identical.
- Documentation target: [Book recovery](current/book-recovery.md).
```

## Implementation and decisions

`book-ocr knowledge-graph`, the Make target, and the Python API rebuild graph JSON and SKOS
Turtle from the same projection used for ontology evidence. The graph uses supported printed
definitions to publish typed nodes, retains source statements and navigation as distinct edge
kinds, and rebuilds mappings from current evidence and reviewer decisions. Turtle uses the
standard library and RDFLib, already a project dependency, parses it in the acceptance test.

The first full-scan export encountered 75 repeated structure IDs across 661 tree nodes. The
export now assigns graph IDs per occurrence. Graph edges use the structure node attached to
the projected note instead of looking up a structure ID that may be shared by multiple nodes.
The regression test plants a repeated ID and checks that mention edges still cite the right
section.

## Acceptance evidence

Status: accepted.

- `make ci` passed with 627 tests. `make lint-md` passed with zero broken links.
- `make generate-contracts` adds the graph schema. The contract reader checks node IDs, edge
  kinds, endpoint roles, and evidence spans.
- `tests/recovery/test_knowledge_graph.py` checks the planted gold for concepts, aliases,
  asserted links, index sub-entries, and typed nodes. It also checks supported hierarchy,
  printed cross-references, index locators, mentions, and graph evidence against corpus
  citations and vault anchors.
- On synthetic input, both files repeat after `resume_run`. RDFLib parses Turtle and preserves
  printed labels, the language override, and a non-ASCII symbol. The fixture accepts two
  mappings (one Turtle IRI and one CSV ID), rejects one, and leaves others pending. The export
  publishes exactly the two accepted mappings.

### Full handbook scan

On 2026-11-30, `make book-ocr-knowledge-graph BOOK_RUN=<run-dir> BOOK_LANGUAGE=en` exported all
1,067 pages of the scanned 2011 aerospace engineering handbook. The supplied PDF's SHA-256 was
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`. The run reused the resolved
MinerU Standard 4.2.3 ledger from the original image variant. Both exports and the matching
corpus projection used the CPU on the Intel Core 5 210H laptop with a GeForce RTX 5050 Laptop
GPU. No recognition stage ran again. Language was set to English and the remaining projection
settings used their defaults, including the 12,000-character section cap.

| Reading | Result |
| --- | --- |
| Graph nodes | 3,591: 1,285 concepts, 578 typed entities, 661 structure nodes, 1,067 pages |
| Graph edges | 19,850: 53 asserted, 6,187 structural, 13,610 mention, 0 mapped |
| Edge provenance | All 58,588 spans matched corpus character offsets, PDF page and block, and existing vault anchors |
| Cross-reference destinations | All 3,054 target spans matched cited corpus blocks |
| Parsed Turtle | 7,240 triples with 1,863 native terms and 578 notations |

`make book-ocr-project` with `BOOK_LICENCE=local-only BOOK_LANGUAGE=en` reproduced the corpus
for the evidence check. The complete graph validates against its published JSON Schema.
Repeating the export to a different directory gave identical bytes under `cmp`. SHA-256 hashes
were
`980b595f6d2eaebf7440c78ba2f01ff62ea5f0e6adf09d2d4e01ca8ab6df1e84` for `graph.json` and
`15529ab731c86f1dcd38829dd73a6e1a26f546394a20e712b0b8296e23c2d64a` for `book.ttl`.

The complete scan had one pending mapping and no accepted mapping. The run verifies provenance
and reproducibility on the complete recovery. The synthetic gold checks accepted mapping
publication and correct edge classification. Review of the actual scan would be needed to
measure real-book concept and relation accuracy. A revised ledger, pinned scheme, review
decision, or projection setting can change the counts and bytes.

## Handoff

The plan goes from 15 tasks (9 agent, 6 human) to 14 (8 agent, 6 human). Graph export provides
inputs for `book-ontology-obsidian-profiles` and `book-kn-knowledge-package`. The
`pdf-source-ontology` registry capability remains planned while its other gates are open.
