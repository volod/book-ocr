# Obsidian Ontology Profiles

## Work contract

```markdown
#### book-ontology-obsidian-profiles

Ontology plugins read different keys, and two give `type` incompatible meanings, so one hand-made
vault convention cannot serve the core graph, Tag Ontology, Open Ontologies, and Ontomark at once.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: The [per-book graph and Turtle exports](current/book-recovery/source-ontology.md#knowledge-graph-export),
  the [plugin facts and profile table](../design/knowledge-graph.md#metadata-profiles),
  the vault renderer and validator, and the [Obsidian review guide](../guide/obsidian-review.md).
- User-visible outcome: `book-ocr render --ontology-profile core|tag-ontology|open-ontologies|ontomark`
  adds concept notes, taxonomy hubs, and review notes with that profile's keys, and the vault
  check validates them.
- Scope boundary: in scope -- concept and scheme notes, flat properties and quoted link lists,
  nested tags, the Tag Ontology dictionary, Open Ontologies class notes and inline relation fields
  with the Turtle file, Ontomark class and individual front matter, folder conventions the guide
  names for exclusion, and validator checks per profile. Out of scope -- changing content note
  text, anchors, or file names, installing or configuring plugins, and any plugin feature that
  sends note text to a service.
- Data and artifact paths: `src/book_ocr/render/`, `src/book_ocr/validate/`, and synthetic vault
  fixtures in `tests/recovery/`.
- Execution path: render the synthetic book in each profile, validate it, and compare the content
  notes with the plain render.
- Acceptance gates: `make ci` green. Each profile's YAML parses; Tag Ontology entries carry a
  description, existing `broader` and `related` targets, and no cycles; Ontomark links are quoted
  lists; the Turtle file parses; every concept note links to its evidence anchors; content notes
  are byte-identical to the plain render; every profile repeats byte for byte.
- Documentation target: [Structure and rendering](current/book-recovery/structure-and-rendering.md)
  and the [Obsidian review guide](../guide/obsidian-review.md).
```

## Implementation and decisions

`book-ocr render --ontology-profile` selects one of four metadata profiles. The manifest
records the choice and `book-ocr validate` checks that profile. Omit the option for a plain
vault. The profiles share the same accepted source ontology and mapping decisions
and rebuild their notes in the same vault publication transaction.

The native taxonomy and each pinned scheme have a hub. Reference concept notes and profile
links come from accepted mappings. The mapping review note lists all decision states with page
evidence. The generated tag dictionary uses each printed definition or, where none exists, the
printed label. A broader edge that would close a cycle is cited in a tag hierarchy review note.
The source ontology retains it. Ontomark uses source-asserted broader links for
`subclass-of` and keeps index structure, other relations, and mappings as annotations.
Open Ontologies reuses the standalone SKOS serializer and its evidenced term subgraph.

Plugin formats were checked against the upstream
[Tag Ontology dictionary documentation](https://github.com/NamhyeonKo/obsidian-tag-ontology#advanced-the-dictionary-file),
[Open Ontologies vault mapping](https://github.com/fabio-rovai/open-ontologies/blob/main/docs/obsidian.md),
and [Ontomark front matter](https://github.com/DreamLab-AI/ontomark-obsidian#frontmatter-reference).

## Acceptance evidence

Accepted. `make ci` passed with 641 tests. `make lint-md` and `git diff --check` passed.

### Planted book

`tests/recovery/test_ontology_profiles.py` renders and validates all four profiles through
the CLI. The fixture resumes the ledger before each repeat and compares every generated file,
including the validation reports.
The fixture compares the content paths and bytes to the plain render, follows each concept's
evidence links, confirms pending and rejected mappings stay in review, and verifies accepted
Turtle and CSV mappings. Negative checks cover missing evidence, altered taxonomy metadata,
malformed YAML link lists, missing inline relations, malformed Turtle, invalid dictionary
data, and cyclic broader links.

### Full handbook scan

On 2026-11-30 the renderer used all 1,067 pages of the supplied scanned 2011 aerospace
engineering handbook. The PDF SHA-256 was
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`.
It reused the resolved MinerU Standard 4.2.3 ledger from the original image variant on the
Intel Core 5 210H laptop with a GeForce RTX 5050 Laptop GPU. Rendering and validation ran on
the CPU against the existing OCR readings. The commands used the default symlink source policy,
12,000-character section cap, grammar, and enabled candidate types.

```sh
make book-ocr-render BOOK_RUN=<run-dir> BOOK_OUTPUT=<plain-vault>
make book-ocr-render BOOK_RUN=<run-dir> BOOK_OUTPUT=<profile-vault> BOOK_ONTOLOGY_PROFILE=<profile>
```

| Reading | Result |
| --- | --- |
| Vault validation and repeat | Zero findings and four recovery warnings for every profile. Each profile's complete generated tree matched its first render, including the reports and the source symlink target |
| Content notes | 1,212 in each vault. Identical to the plain render by path and SHA-256 |
| Concepts and review | 1,285 concepts, 53 source assertions, 122 structural relations, and 345 ontology proposals in each profile |
| Taxonomy views | Four hubs per profile, one native and three pinned. One pending mapping and zero accepted mappings |
| Tag Ontology | 1,290 valid dictionary entries. No broader cycle appeared in this scan |
| Typed profiles | 578 evidenced entity notes each in Open Ontologies and Ontomark |
| Open Ontologies Turtle | 7,240 parsed triples and 1,863 English preferred labels. The Turtle matches the standalone export byte for byte |

The shared content checksum was
`f92acedf5424f08dd120c7275c7ea4c7176dc77aff0afbc4aee8cd048c61ba21`,
computed from sorted relative paths and file SHA-256 checksums. The Open Ontologies Turtle
SHA-256 was `15529ab731c86f1dcd38829dd73a6e1a26f546394a20e712b0b8296e23c2d64a`.

The recovery warnings report 518 references in printed-page mapping gaps, 2,564 ambiguous
references, 42 structure conflicts, and 650 fallback printed-page mappings. They remain
visible in the processing report.

`make book-ocr-knowledge-graph BOOK_RUN=<run-dir> BOOK_GRAPH_DIR=<output> BOOK_LANGUAGE=en`
also reproduced the prior full-scan graph and Turtle under `cmp`. The graph contained 3,591
nodes and 19,850 edges and kept SHA-256
`980b595f6d2eaebf7440c78ba2f01ff62ea5f0e6adf09d2d4e01ca8ab6df1e84`.

These checks cover the complete ledger's profile publication. The planted fixture supplies the
evidence for accepted mappings because this scan has no accepted mapping. A revised ledger,
scheme, review decision, or render option can change the numbers. The operator review will
test plugin behavior in Obsidian and judge sampled assertions against the scan.

## Handoff

The plan goes from 14 tasks (8 agent, 6 human) to 13 (7 agent, 6 human).
`book-corpus-knowledge-graph` consumes the available profiles. The
`book-ontology-vault-review` keeps its corpus prerequisite and human Obsidian verdict.
The `pdf-source-ontology` registry capability remains planned while those gates are open.
