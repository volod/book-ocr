# Book Knowledge Graph, Taxonomies, and Obsidian Views

This page is the design analysis behind the
[book knowledge graph and domain taxonomies](spec.md#book-knowledge-graph-and-domain-taxonomies)
section of the specification. The specification owns the promises and their evaluation. This
page records the inputs, the plugin facts the profiles depend on, the conventions chosen, and the
risks. The work that remains is in the [plan](../impl/plan.md), under `pdf-source-ontology`.

## What the vault offers now and what is missing

A rendered vault already carries the document hierarchy, block anchors (`^p0007`, `^sec-1-1`,
`^fig-1-1`), page links, resolved printed cross-references, and index lines whose printed
pages map to PDF pages ([structure and the reading vault](../impl/current/book-recovery/structure-and-rendering.md)).
A reader can move by chapter, by printed reference, and by index term. Obsidian's core graph
then shows mostly the chain of previous and next links and the contents hub. It cannot show
which concepts a chapter treats, how the book's terms relate, or where a term sits in a domain
taxonomy the reader already uses. The [source ontology](../impl/current/book-recovery/source-ontology.md)
adds source-backed concepts, aliases, definitions, and explicit relationships. The extension
adds typed term candidates, taxonomy alignment, a recognition cross-check, a typed graph, a
corpus view across processed books, and plugin-specific metadata profiles.

## Term and entity candidates

Sources, from most to least reliable. Every candidate carries its span, PDF page, block id,
and method:

| Source | What it yields | Notes |
| --- | --- | --- |
| Back-of-book index | Terms, sub-entries, *see* and *see also* lines, printed-page locators | Already parsed and mapped to PDF pages; *see* proposes an alias, *see also* a related concept, a sub-entry a narrower or faceted concept |
| Glossary | Term and definition pairs | The definition is the printed text with its anchor, never a rewrite |
| Acronym and symbol lists | Acronym expansions, symbol meanings, units | Feed the cross-check's nomenclature |
| Headings | Topic labels and their hierarchy | Structural membership, not a domain is-a relation |
| Defined-term patterns | An expansion followed by its acronym, "X is defined as", "where X is the" after an equation | Deterministic, local, and testable on planted text |
| Gazetteer | Labels of operator-supplied reference schemes | Finds mentions of known concepts, and proposes nothing new |
| Named-entity proposer (optional) | Organizations, missions, spacecraft, standards | Isolated environment, local model, adopted only if it adds planted-term recall |

The typed set is closed and configurable. Person names are not typed or linked. KN Event
Horizon exchanges no personal contact data, and a book's authors and cited people stay printed
text. A model never supplies a definition, a relationship, or a type that the page does not
support. Its output is a candidate on the same review path as a pattern match.

Relationships come only from explicit source statements, under the
[source ontology](../impl/current/book-recovery/source-ontology.md) rules: "X is a Y",
"X consists of Y", an index sub-entry, *see also*, a symbol definition after an equation, or a
glossary cross-reference. Section membership and co-mention are
structural or mention edges. They are never published as domain statements.

## Domain taxonomy alignment

A reference scheme is operator input: SKOS Turtle or a documented table profile with publisher,
edition, and checksum. KN Event Horizon already exports its reviewed schemes as SKOS Turtle with
`kn vocabulary export --format skos --scheme <id>`. Examples include the ESA Generic Product
Tree, the ESA Technology Tree, and the NASA Technology Taxonomy. Each keeps its own `verified` or
`unverified` state. A vertical taxonomy in the table profile works the same way.

Matching normalizes labels with Unicode NFC, case folding, collapsed whitespace, singular forms,
and acronym expansion from the book's own list. It scores lexical agreement together with
context agreement: the scheme concept's broader label against the book concept's index parent or
section. A proposal names its SKOS mapping type, method, score, and evidence. Nothing is
accepted without a reviewer. A no-match stays unmapped, never forced to the nearest concept. A
book concept with no scheme stays in the book's native taxonomy, which comes from the index
sub-entry structure.

## Recognition cross-check

The ontology feeds recognition review. It does not feed recognition output:

- **Index locator check.** An index term whose mapped PDF pages lack the term in resolved text
  points to an OCR misreading of the term, a misread printed-page number, or a mapping gap.
  Structure already records mapping gaps, so the flag names which of these the evidence fits.
- **Near-miss tokens.** A token within a small edit distance of a lexicon term, on a page where
  that term is expected (index locator, section topic), is flagged. Confusions of `l` and `1`
  and of `O` and `0` are already dangerous-substitution classes.
  The flag never edits text, and the evidence-constrained guard still governs any correction.
- **Acronym and nomenclature consistency.** An acronym used with two expansions, or a symbol
  whose unit disagrees with the book's list, is flagged.

Each flag is a review-queue entry with its evidence and the same crop and page link as other
entries. A reviewer records whether it is a recognition or mapping error. The run report counts
flags raised, confirmed, rejected, and pending. The specification sets the evidence floor for
enabling it by default.

## Knowledge graph and corpus view

Node kinds: concept, typed entity, structure node, page. Edge kinds stay distinct: `asserted`
(an explicit source relationship), `structural` (hierarchy, printed cross-reference, index
locator), `mention` (a concept mentioned in a note), and `mapped` (an accepted taxonomy
mapping). Every edge carries its evidence span. The graph record is a node-and-edge JSON
contract registered in `contracts/catalog.py`, beside SKOS Turtle for interchange.

Across books processed by this library, the corpus view groups concepts only through accepted
mappings to the same reference concept or a recorded reviewer decision. Each book keeps its
concept ids. Two books that print the same label for different meanings stay apart. This follows
KN Event Horizon's rule that nothing merges by name alone.

A corpus vault holds each book vault as a folder plus hub notes for the shared reference
concepts. Relative Markdown links keep their targets inside the nested book. Vault-root wikilinks
carry the nested book path, and PDF links that leave the vault resolve from the new location.
[Cross-book corpus graph](../impl/current/book-recovery/source-ontology.md#cross-book-corpus-graph)

## Obsidian plugins

Facts below come from the community directory pages and README files of each plugin, read
on 2026-11-29; the Tag Ontology and Ontomark versions, and each plugin's parsing rules, were
re-read from source on 2026-12-05. They change between releases. The [Obsidian review guide](../guide/obsidian-review.md)
tells an operator how to install and use them.

| Plugin (id) | Version, minimum app, platforms, licence | What it reads | Network | Use in book vaults |
| --- | --- | --- | --- | --- |
| Knowledge Graph Analysis (`knowledge-graph-analysis`) | 0.6.7, 1.7.2+, desktop, MIT | Wikilinks as edges; folders and tags only to exclude | Centrality runs locally (WASM). Its AI tabs send note text to Google Gemini with the user's key | Local centrality on concept and content notes. Leave the key empty for `local-only` books, exclude `assets/`, `review/`, `metadata/`, `source/`, and keep suggested links out of a published vault |
| Open Ontologies (`open-ontologies`) | 0.1.4, 1.7.2+, desktop, MIT; BRAT or manual install | `type: "[[Class]]"` as `rdf:type`, `prop:: [[Target]]` inline fields, tags as SKOS concepts, wikilinks; validates `.ttl`, `.owl`, `.rdf`, `.jsonld` | Downloads its engine once with a checksum and serves MCP on loopback with a read-write bearer token | `open-ontologies` profile: class notes, typed relation fields, and the book Turtle file; SPARQL over the vault |
| Tag Ontology (`tag-ontology`) | 0.14.6, 1.7.2+, desktop, MIT | Front matter and inline tags, nested tags; a dictionary at `tow/tag-dictionary.json` with `description`, `aliases`, `broader`, `related`, `facet` | None | `tag-ontology` profile: nested taxonomy tags and a generated dictionary; its CLI checks the dictionary |
| Ontomark (`ontomark`) | 0.9.0, 1.7.2+, desktop; MIT or Apache-2.0 per README | Front matter only: `type: class`, `individual`, or `property`, `subclass-of`, `instance-of`, `equivalent-to`, `disjoint-with`, `domain`, `range`, `aliases`, `iri`; quoted link lists | None by default; optional assisted ingest sends note text to a configured endpoint | `ontomark` profile: classes and individuals with quoted list links; local OWL 2 EL classification |
| Ontology Workspace (`roam-workspace`) | 0.1.2, 1.8.7+, desktop and mobile (mobile not validated); source-available, noncommercial | Journal folders, daily notes, bookmarks; optional Metadata Menu FileClass | None | Not an ontology tool. No profile targets it |

Two plugins give the `type` key incompatible meanings: Open Ontologies expects a link to a class
note, and Ontomark expects `class`, `individual`, or `property`. A vault therefore carries one
profile. The `core` profile avoids `type` and uses `bocr_kind`. Every profile is generated, so
switching profiles is a re-render, never a hand edit.

A community discussion on formal ontologies in vaults
([Obsidian forum](https://forum.obsidian.md/t/do-formal-ontologies-help-ai-agents-in-our-vaults/110048))
reports that an AI agent ignored a hand-built ontology and answered from search, front matter,
and links. Contributors argued that inference belongs in a tool, not in the model, and that
annotation pays off only where a query needs it. The design follows both points. The ontology is
generated from evidence rather than maintained by hand, metadata stays minimal, and the graph
and SKOS records give agents a queryable form. The suggested
[r/semanticweb thread](https://www.reddit.com/r/semanticweb/comments/1x4fbgx/make_an_obsidian_vault_into_an_ontology_with/)
could not be retrieved by the automated fetch and is not used as evidence.

## Metadata profiles

Every profile writes content notes unchanged. It adds concept notes under `concepts/`, scheme
hubs under `taxonomy/<scheme>/`, proposals under `review/ontology/`, and exports under
`ontology/`. Properties stay flat YAML so Bases and Dataview read them. Links in lists are
quoted strings. The [render guide](../impl/current/book-recovery/structure-and-rendering.md#obsidian-ontology-profiles)
documents the profile switch and vault checks.

| Key | `core` | `tag-ontology` | `open-ontologies` | `ontomark` |
| --- | --- | --- | --- | --- |
| Kind of note | `bocr_kind: concept` | `bocr_kind: concept` | `type: "[[ontology/classes/Concept]]"` | `type: class` |
| Class membership | `tags: [bocr/kind/concept]` | `tags`, nested by taxonomy path | `type` link | a typed entity is `type: individual` with `instance-of` |
| Aliases | `aliases` | `aliases` | `aliases` | `aliases` |
| Broader and narrower | `broader`, `narrower` link lists | dictionary `broader` | `broader:: [[...]]` fields | `subclass-of` for asserted is-a only; other broader links stay annotations |
| Related | `related` link list | dictionary `related` | `related:: [[...]]` fields | annotation only |
| Accepted mapping | `mapped_exact`, `mapped_close`, ... | facet `taxonomy` | `closeMatch:: [[...]]` | annotation only |
| Evidence | `evidence` list of vault anchors | same | same | same |
| Book identity | `bocr_concept_id`, `book` | same | same | same, plus `iri: urn:book-ocr:...` |

The planted fixture checks each profile's YAML, dictionary rules, quoted Ontomark links, and
Turtle. It checks that only accepted mappings leave the review view as profile links. Plugins
remain optional.

## Risks

- **Plugin drift.** Plugin keys and behavior change between releases, and Tag Ontology uses
  undocumented graph internals. Profiles name the plugin version they were checked against, and
  the operator review records the versions used.
- **Network features.** Two plugins can send note text to a service. Using either on a
  `local-only` book would break the local-recovery boundary. The review guide warns at each step.
- **Graph noise.** Mention edges can swamp asserted ones. The graph keeps edge kinds distinct and
  profiles write only asserted, structural, and accepted mapped edges into note metadata.
- **Review load.** Candidates, mappings, and flags add queue entries. Each kind is counted
  separately in the processing report, so its cost is visible before it is adopted.
