# Source ontology

The concepts, aliases, and relationships a recovered book prints, each with the page, the span,
and the vault anchor of its evidence. See the
[source-grounded ontology specification](../../../design/spec.md#source-grounded-ontology). It
reads the same text the [corpus projection](corpus-projection.md) publishes, so an evidence
offset is an offset a consumer can open, and an unresolved reading is a marker token that never
counts as evidence.

`book-ocr render` publishes the ontology with every vault. `book-ocr ontology` writes the same
record without rendering. It is a command, not a stage. A missing structure, a source checksum
that disagrees, or a page list that disagrees is exit code 2. The command prints counts and no
recovered text.

```sh
make book-ocr-ontology BOOK_RUN=<run-dir>
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A book-ocr run that already has a document structure | required |
| `BOOK_ONTOLOGY` | Record file to write | `ontology/ontology.json` inside the run |
| `BOOK_SECTION_CAP` | The section cap of the vault and corpus, so evidence offsets agree | `12000` |
| `BOOK_SLUG` | Lowercase ASCII vault name | the PDF file name |
| `BOOK_REFERENCE_GRAMMAR` | The grammar the vault and corpus use | the handbook grammar |

## Where it lives

| Module | Role |
| --- | --- |
| `kn_ontology.contracts.ontology` | The `kn-ontology.ontology` 2.0.0 record: concepts, aliases, index locators, relationships, proposals, and evidence spans |
| `src/book_ocr/knowledge/ontology/source.py` | The book's evidence source: the projected documents of a run, the role each one plays (glossary, index, body), the taint of each span, and the printed-page map |
| `kn_ontology.ontology.documents` | A document and its blocks as the core reads them, and how a span of one becomes evidence |
| `src/book_ocr/knowledge/apparatus/glossary.py`, `index.py`, `index_case.py`, `index_wraps.py` | The readers of the printed apparatus: glossary entries, and index lines (their levels by case and order, and entries printed over several lines) |
| `kn_ontology.ontology.statements` | Plain relationship and alias statements in running text |
| `kn_ontology.ontology` (`assemble`, `aliases`, `relations`, `book`) | What the evidence supports, and the proposals for the rest |
| `kn_ontology.ontology.terms` | Concept keys, label checks, and the stable ids |
| `kn_ontology.contracts.term_candidates`, `kn_ontology.candidates.patterns` | The typed candidate record and the printed-term rules |
| `kn_ontology.vault.notes` | The concepts hub, concept notes, and review notes |
| `src/book_ocr/knowledge/ontology/build.py`, `src/book_ocr/cli/knowledge/ontology.py` | `build_ontology`, `write_ontology`, and `book-ocr ontology` |
| `src/book_ocr/testing/ontology_pages.py` | The planted book and its gold |

Tests: `tests/knowledge/ontology/test_source.py` runs the planted book through `run`,
`structure`, the ontology, `render`, `validate`, `project`, a reviewer decision, and `resume`.
`tests/knowledge/ontology/test_readers.py` pins each reader rule on planted text. No page of a real
book enters git.

### The ontology core and its port

Book-ocr uses the source-agnostic builders and contracts from `kn_ontology`, pinned to the
published Git tag `v3.1.0`. The library owns claim acceptance, term-candidate extraction,
scheme loading and matching, the term graph and SKOS, cross-source grouping, the ontology
notes and metadata profiles, and the lexicon cross-check. Recovery calls book-specific
knowledge behavior through `book_ocr.knowledge` and uses shared types from
`kn_ontology.contracts`. `tests/test_package_layout.py` guards this boundary.
[Standalone library interface](https://github.com/volod/kn-ontology/blob/v3.1.0/docs/impl/current/product-core.md)

The core reads producer-specific evidence through protocols in `kn_ontology.port`.
Book-ocr supplies the following implementations.

| Port | What it supplies | book-ocr's implementation |
| --- | --- | --- |
| Evidence source | The documents with their blocks and unresolved-reading spans, and their language | `BookSource` in `knowledge/ontology/source.py`, over the corpus projection |
| Page links | A cited page's printed label, and where an index locator's printed page opens | `BookPageLinks` in `knowledge/vault/conventions.py` |
| Vault conventions | The slug function, the home note, and how an unresolved token reads on a note | `BOOK_VAULT` in `knowledge/vault/conventions.py` |
| Review store | Mapping verdicts by record name, and the lock that serializes them | `RunReviewStore` in `knowledge/taxonomy/decisions.py`, the run's `review/` directory |
| Confusion class | The OCR confusion class of a one-character substitution | `knowledge/recognition/check.py`, over the recovery scorer's classes |

The printed-apparatus readers, the publication of each record over a run, the graph's structure
and printed cross-reference edges, the nested corpus vault, and the bridge into the review queue
stay book adapters. The lexicon check reports its own flag type, and the adapter turns each flag
into the `book-ocr.recognition-review` row the queue holds. The candidate configuration that
`book_ocr.knowledge.CandidateConfig` names is the core's, refusing also a gazetteer label that
holds a marker token. The adoption reproduces the post-migration vaults, records, Turtle,
corpus, and package of both planted books byte for byte.
[Adoption record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0072-kn-ontology-extraction-book-ocr-kn-ontology-adoption.md)

The Stage 4 audit checks that whole-block uncertainty reaches `SourceDoc`, the taxonomy
review store shares the worksheet lock, packaged records dispatch to the standalone models,
and the runtime Git requirement resolves to the locked release. The replay includes both
planted books and all four vault profiles.
[Stage 4 audit and property map](../../records/0073-kn-ontology-extraction-stage-4-implementation-audit.md)

## Evidence

The record reads the documents the corpus projection would write with the same section cap,
slug, and grammar. A document whose structure-node title is `glossary`, `glossary of terms`,
`terminology`, or `definitions` is a glossary. A document the grammar names an index is the
index. A term-list title such as `List of Acronyms`, `Symbols and Units`, or `Nomenclature`
identifies the section's list role. Other documents are read as running text.

An evidence span requires `doc_id`, the half-open character range `[char_start, char_end)`,
the reader's `method`, and its `role` (`term`, `definition`, `alias`, `statement`,
`cross-reference`, or `index-entry`). A producer can omit `locators`. book-ocr supplies both
supported kinds, each at most once:

| `kind` | Fields | Meaning |
| --- | --- | --- |
| `page` | `page`, `block_id` | The one-based PDF page and its ledger block |
| `note` | `file`, `anchor` | The relative vault file and the block anchor named by the citation sidecar |

A span that crosses blocks is one row per block. A page anchor such as `p0002` opens the start
of the page in the vault. The character range still cites the exact span. A concept's
`sources` lists objects identified by `kind`. The `index` source owns its `locators`, including
each printed page, its PDF page when known, and whether that page's folio was fitted.

The five record families use `kn-ontology.*`: term candidates at schema `1.0.0`, and the
ontology, mappings, knowledge graph, and corpus graph at `2.0.0`. The book catalog's
`read_current` dispatches them through the core catalog and refuses any other version.
`tests/knowledge/test_record_snapshot.py` pins the complete records of both planted books,
including the records embedded in the profile and corpus vaults.
[Record 0069](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md)

A span is tainted when an unresolved token lies inside it, or when its block carries a block
marker (low confidence, an orphaned edit, an empty or failed block). A tainted span supports
nothing: what it would have supported is a proposal whose label keeps the printed text, marker
token included.

## What becomes a concept

**Glossary entries.** An entry opens at the start of a block or a line as `Term: definition`,
or with ` -- `, an en dash, or an em dash. A line that opens no entry continues the one above. The
headword is at most eight words, holds at least two letters, and holds no sentence, bracket, or
dot leader. `Low Earth orbit (LEO)` is the headword `Low Earth orbit` with the alias `LEO`. A
definition that is only `See X.` makes the headword an alias of X. Trailing `Also called X.` and
`See also X; Y.` sentences are aliases and cross-references, not definition. A definition that
opens `1.` and goes on `2.` is two senses, and so is a headword the glossary prints twice with
different definitions: each sense is its own concept, keyed `bus#1`, `bus#2`.

**Index headings.** The index is read by the parser the vault linker and the reference sidecar
use ([cross-references](structure-and-rendering.md#cross-references)), across all of its
documents in order. First, an entry printed over several lines is read as one line, keeping
every offset. An entry continues on the next line when:

- its line ends in a hyphen before a lowercase letter: a broken word, read whole, so
  `Attitude Determination and Control Sys-` / `tem (ADCS)` is one heading;
- a parenthesis it opens closes within three lines: a hyphen before a capital stays (`(P-` /
  `POD)`), and a see clause may run over all three lines;
- or it prints no pages and the next line opens with a parenthesis (`(CGRO)`) or a dot leader
  (`....218, 221-223`).

A parenthesis that never closes joins nothing (`Magnetoplasma (VAS-`). A `see` or `see also`
clause, at the end of a line or in parentheses, is then blanked out, keeping every offset. A
heading ends where a parenthetical clause opens, at a dot leader, or before a bare page range.

A sub-entry is read from the indent. When fewer than 5% of index lines kept an indent and at
least 30% open with a capital, the index shows its levels by case:

- A lowercase line sits under the heading before it.
- A capitalized line is a heading when it lies on the longest alphabetical run of capitalized
  lines, because an index prints its headings in alphabetical order.
- A book may order the words after the first by other rules than this reader. So a capitalized
  line off the run is still a heading when its first word is that of the run heading before or
  after it (`Attitude (psychological)` before `Attitude control`, `Payload, of a space mission`
  after `Payload Processing Facility`).
- A layout engine that reads a column out of order moves a heading out of place but not out of
  its letter. So a pageless capitalized line off the run that opens lowercase sub-entries is a
  heading when it opens with the letter of a run heading beside it (`Hydrogen` below
  `Hyperspectral Imaging`). A capitalized sub-entry from another letter that has sub-entries of
  its own stays under its heading (`Control methods` under `Attitude control`).
- No line sits under a heading across a letter heading (`## D`); a running `# Index` title is
  not one.

A heading becomes a concept only when the index prints pages for it or its sub-entries, or a
cross-reference. Some headings name no term: a line the layout engine cut off (a trailing hyphen
or an unbalanced parenthesis that no line finishes), a line no label fits, and a heading whose
label ends in a preposition or conjunction because its first sub-entry was glued to it. Each
still holds the sub-entries below it, so they never pass to the heading before. An
abbreviation's full stop (`vs.`, `e.g.`, `i.e.`, `cf.`) ends no sentence, so `vs. altitude` is a
sub-entry. A sub-entry is a locator of its heading: printed page,
the PDF page it maps to, `fitted` when that page's folio was fitted rather than read, the printed
heading, and the sub-entry. A printed page maps when exactly one page of the scan carries it, read
or fitted, and a vault note prints its text, by the vault's
[page rule](structure-and-rendering.md#cross-references); the PDF page is null when the scan lacks
the page or holds it twice.

An index heading joins the glossary concept with the same key, or the concept a glossary alias
names; otherwise it is an index concept with no definition. A heading whose key two glossary
senses share is an `ambiguous-term` proposal. A key is the printed label after NFC, case
folding, one form of dash and apostrophe, and collapsed whitespace. A concept id is `c-` plus the
first 16 hex digits of SHA-256 over the source checksum and the key, so it survives a resume, a
re-render, and a correction elsewhere in the book. A relationship id digests its kind and ends,
and a proposal id its claim (kind, reason, method, label, relation, ends) and the printed block
of its first span. No id digests a document offset, which a different section cap moves: the
same claim made twice in one block is one proposal with both spans.
`tests/knowledge/test_stage1_seams.py` rebuilds the planted book at the smallest section
cap and finds every concept, alias, relationship, proposal, and graph node and source edge
unchanged.

## Aliases and relationships

An alias is accepted when its owner is one concept and no other concept claims the name or uses
it as its own key. Two concepts that claim `ACS` both keep it out: every claim becomes an
`ambiguous-alias` proposal. An alias whose owner the book never heads is an `ungrounded-endpoint`
proposal. Sources: glossary parentheses, `Also called`, `See X`, an index `X, see Y` with no
pages, and running text `X, also called Y,` or `X (also known as Y)` after a book term.

| Kind | Basis | Printed as |
| --- | --- | --- |
| `broader` | asserted | `X is a Y`, `X is a type (kind, form, class, sort) of Y` in running text |
| `part-of` | asserted | `X is part of Y`; `X consists of (comprises, is composed of, is made up of) A, B, and C` |
| `related` | asserted | Glossary `See also`; index `see also` and `see` on a heading or a sub-entry |
| `index-subentry` | structural | An index sub-entry that is itself a book term, under its heading |

A relationship is accepted when both ends are one concept each. The object of `is a` is the
longest book term the phrase opens with, followed by the end of the sentence or a restrictive
clause. A negated, hedged, or modal sentence (`is not a`, `may be a`, `is usually a`) matches no
pattern. A statement whose ends are both words the book never heads is dropped; one known end
and one unknown end is an `ungrounded-endpoint` proposal; an end two senses share is
`ambiguous-term`. A `see` targets one heading, which may be `Heading, sub-entry`; a `see also`
lists several, split at semicolons when it has any and at commas otherwise. `structural` edges
are the book's apparatus and are never domain statements.

## Publication

The ontology is rebuilt from the current ledger, overlay, and reviewer decisions every time it is
published, so a correction that touches a term or a definition is re-read before anything is
written. A reviewer who settles an unresolved headword makes it a concept on the next render; one
who keeps a misreading leaves the relationship it would have supported a proposal. The record is
canonical JSON with sorted keys; concepts sort by key, relationships by kind and ends, proposals
by kind, reason, and label.

The vault gains `ontology/ontology.json`. When the book prints a glossary or an index the record
reads, it also gains `04_Concepts.md`, linked from the contents after the figure, table, and
equation lists, one note per concept under `concepts/`, and `review/ontology/proposals.md`.
A plain render's concept note has `bocr_kind: concept`, `bocr_concept_id`, `book`, and
`aliases` in front matter. The note quotes the printed definition and lists aliases,
relationships (outgoing and incoming, with their basis), and index locators, each linked to
its evidence anchors. A mapped locator links the vault anchor of the cited page, where its
printed text opens, with the PDF page beside it, and adds `folio fitted` for a fitted folio; a
locator whose page the scan holds twice links each copy, and one the scan lacks says `not in the
scan` (`src/book_ocr/knowledge/vault/locators.py`). The view
writes no definition of its own and never changes a content note. The vault check resolves every
link it adds ([vault validation](structure-and-rendering.md#vault-validation)). Select an
[Obsidian ontology profile](structure-and-rendering.md#obsidian-ontology-profiles) for flat
properties, taxonomy hubs, and plugin-specific views.

## Evidence on the target scan

**What ran.** On 2026-11-30, on the GeForce RTX 5050 laptop host (Intel Core 5 210H, 12
threads), CPU only: the ontology does no recognition and uses no GPU. The source is the
1,067-page target scan, read through two finished full runs: MinerU Standard (layout only) and
the hybrid profile with `signals`. Recognition was not repeated. `book-ocr ontology` took 59.5 s
(291 MB peak) on the MinerU run and 75.0 s (859 MB) on the hybrid run. `book-ocr render` of the
MinerU run, ontology included, took 2 min 31 s (324 MB) and was run twice to two directories.

**What the book prints.** In this baseline, before the term-candidate work, the scan has an
index of 36 pages (PDF 1002-1037) and no section the
glossary rule names, so every concept is an index heading with no definition, and body statements
contribute only where both ends are index headings.

| Run | Concepts | Aliases | Locators (mapped to a PDF page) | Relationships | Proposals |
| --- | --- | --- | --- | --- | --- |
| MinerU Standard | 1,303 | 74 | 6,070 (2,419) | 52 related, 124 index-subentry, 1 part-of | 346 |
| Hybrid with `signals` | 42 | 0 | 35 (9) | 1 index-subentry | 287 |

In this run the MinerU index was a column of Python list cells -- the parser defect fixed on
2026-12-01 ([record 0049](../../records/0049-pdf-source-ontology-stage-1-implementation-audit.md))
-- with no indent, so its levels are read by case and order. Its proposals are 207 `see` targets and
136 relationship ends the book never heads (most are `Heading, sub-entry` targets) and 3 contested
aliases. The hybrid route's index lines are mostly low-confidence OCR, so its blocks are tainted and
212 of its 287 proposals are `unresolved-text`: the ontology accepts little rather than accepting
noise. In this baseline a printed page with no observed folio left the locator unmapped, as the
reference sidecar did; since record 0066 a fitted folio maps and is marked.

**Checked against the scan.** On two seeded index pages, PDF 1010 and 1021, 41 of the 44 accepted
headings are headings the page prints, with the printed label. The three errors are cells MinerU
glued to the next line (`Modulation techniques`, `Modular processing Assembly, Integration and
Test (AI&T)`) and one capitalized sub-entry that kept its bare page (`Mission Operations Center
(MOC) 875`). Headings the scan prints with only web-article pages (`W29/10`) or a page range
with neither leader nor comma are not accepted.

**Repeat publication.** The two renders wrote byte-identical vaults apart from `run_dir` in
`metadata/render.json` and the validation report; the vault record equals the `book-ocr ontology`
record byte for byte. `book-ocr validate` reported 0 findings over the vault with its 1,303
concept notes. Against a render of the same run from the previous release, only the contents
link, the reference counts, and the 35 index notes changed, the last because the shared index
parser then read double-quoted cells (retired with the parser fix) and a leader before a comma
list: index page citations it
recognizes rose from 3,943 to 4,684, and resolved index links from 1,548 to 1,860.

**Locator navigation.** On 2026-12-06 the four profile vaults of the target scan's release run
were re-rendered, and the run was projected and its cross-check queue rebuilt
([record 0066](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0066-pdf-source-ontology-book-concept-locator-navigation.md)).
Of
6,354 index locators, 5,808 map to a PDF page and a vault anchor, 721 of them through a fitted
folio. That is up from 4,878, with none fitted. The 546 that stay unmapped cite a page the scan
holds twice (224) or lacks (322); no mapping-gap flag cites a page the scan holds once (930
before). Concept notes that link only index pages fell from 1,375 to 66: 57 whose every locator
the scan lacks, and 9 with no locator. In a seeded sample of 20 concepts, 50 of 54 mapped
locators land on a page that prints the term. Fitted locators raise an index-term-absent flag at
the read locators' rate (48% and 50%). In the pinned Obsidian, three followed locators (a
fitted folio, a split page, and a page reached by a cut paragraph) land on the cited page.

**Index attribution.** On 2026-12-06 the same run's index was read again, the four profile vaults
re-rendered, and the queue rebuilt
([record 0067](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0067-pdf-source-ontology-book-index-entry-attribution.md)).
The
ontology has 1,463 concepts, up from 1,382. 105 headings changed their locators, and no
unaffected concept's id changed. In a fresh seeded sample of 20 concepts with sub-entries, read
against the index lines, none holds a sub-entry or a page that another heading prints. Index
locators rose from 6,354 to 6,656, and mapped ones from 5,808 to 6,085. The index-term-absent
flag rate stays at 50%, so the extra flags come from more locators, not wrong ones.

**What would overturn it.** An accepted concept whose evidence span holds a marker token or does
not cite its block's page. A second publication of these runs that differs by a byte. A content
note that the ontology changes. More than one wrong heading in ten on another seeded index page,
which would mean case and order do not mark this index's levels. A sub-entry in a seeded sample
that the index lines print under another heading. A mapping-gap flag on a
printed page the scan holds once, or a mapped locator whose PDF page breaks its read neighbours'
folio offset.

## Limits

- The vault link opens the page anchor of the note that holds the evidence, not the exact
  passage; the record keeps the exact span.
- A glossary is found by its section title only.
- An index sub-entry that names a book term is a `structural` link, not a domain statement
  (`Ballistic coefficient` under `SkyLab`).
- On the target scan, 571 of 6,656 index locators stay unmapped: 238 cite a printed page the
  scan holds twice and 333 one it lacks
  ([record 0067](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0067-pdf-source-ontology-book-index-entry-attribution.md)).
  76 of 1,463 concept notes link only the index pages: 62 whose every locator the scan lacks or
  holds twice, and 14 with no locator, which only a cross-reference makes.
- A page anchor opens where the paragraph that reaches the page starts, so a page whose first
  text continues the previous page's paragraph opens on that paragraph (p. 893 of the target
  scan); a page reached by a paragraph cut at the section cap opens on the cut piece that holds
  its text, which can start with the previous page's words (p. 789).
- Index attribution has limits
  ([record 0067](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0067-pdf-source-ontology-book-index-entry-attribution.md)):
  - A heading glued to its first sub-entry is named by both when the label ends in no
    preposition or conjunction (`Radiation effect on spacecraft structures` for `Radiation`).
    Its sub-entries stay with it.
  - A three-level index read without indent attributes a sub-sub-entry to the top heading
    (`requirements impact` to `Attitude control`, not to `Control methods` under it).
  - A heading that prints no label the reader accepts holds its sub-entries out of the ontology
    rather than lend them to the heading before (`J2 (oblateness term ...; See also
    Oblateness)`, printed with a subscript 2).
  - Pages in a form the page-tail parser does not read are lost, not misplaced: a one-dot
    leader (`.970`), and companion-website pages (`W26/11-12`).
  - Index text the recognition engine misread is out of reach. On the target scan one index
    page came back with a line number before each of its 58 lines, and the 42 sub-entries
    with pages among them sit under `New-Space community`.

## Term and entity candidates

`book-ocr term-candidates <run-dir>` writes `ontology/term-candidates.json` in the run. Every
render writes the same record into the vault. Open **Term candidates** from the Concepts hub
to browse the occurrences and their source links. Use the same section cap, slug, and reference
grammar for candidates, the vault, and the projection. If a run's structure predates recognition
of unnumbered term-list titles, run `book-ocr structure` again before generating the candidates.

Each occurrence carries its printed label, proposed type, method, and one exact character
range inside a resolved ledger block, with the PDF page and vault anchor. Where available,
support spans link to the printed definition, expansion, or referenced label. A marker, a tainted
block, or a generated title cannot support a candidate. Matching source occurrences can appear
under more than one method. The accepted ontology uses its existing source-evidence rules.
The index reader excludes headings in the surname-first person-name format from both outputs.

The readers cover index headings, cross-references and term-like sub-entries, glossary terms and
aliases, acronym lists, symbol and unit lists, and headings. Running text contributes
expansion-plus-acronym pairs with matching initials, explicit definitions, variable definitions
introduced by `where`, units printed with measurements, standard identifiers, and names with
printed organization, mission, spacecraft, or system cues. Uncued names and unsupported
nomenclature layouts can be missed. A reference-label match contributes a proposal at the printed
occurrence.

The default enables all ten types. Supply a YAML file with `--candidate-config` on
`term-candidates` or `render` to enable a subset or match operator-supplied reference labels.
An omitted `enabled_types` uses the full set. Gazetteer matching uses whole tokens, case-folded
labels, and normalized whitespace, dashes, and apostrophes. It preserves the printed label in
the record.

```yaml
enabled_types: [concept, acronym, symbol]
gazetteer:
  Lag window: concept
```

On the cached MinerU full scan, the surname-first filter removed 18 index names from the
1,303 previously accepted concepts, including the target heading `Hohmann, Walter`.
The [candidate task record](../../records/0043-pdf-source-ontology-book-term-candidates.md)
reports the per-type planted scores, publication checks, and full-scan evidence. The optional
named-entity proposer is inactive after the
[planted recall comparison](../../future-research.md#book-term-candidates----optional-named-entity-proposer).

## Reference taxonomy alignment

`book-ocr align-taxonomy <run-dir> --scheme <manifest.yaml>` proposes mappings from the
book's accepted concepts to a taxonomy supplied locally. Repeat `--scheme` to pin a set of
schemes. The command writes `ontology/taxonomy-mappings.json` in the run by default. Use
`--out` for a different output path. A later call without `--scheme` reuses the pinned set.
The pin records the checksum and input path relative to the run. A new explicit set replaces
the pin after every checksum and scheme passes validation.

Each YAML manifest names the file, scheme ID, publisher, edition, and SHA-256 of the file bytes.
Keep manifests and reference files under `$DATA_DIR/taxonomies/`. Quote editions that look
numeric.

```yaml
file: domains.csv
scheme_id: example-systems
publisher: Example Standards Group
edition: "1.0"
sha256: "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
verification: unverified
```

- For SKOS Turtle (`.ttl`), supply the absolute IRI of a `skos:ConceptScheme` as `scheme_id`.
  The reader uses active, named concepts in that scheme, their preferred and alternative
  labels, and their direct broader links. It also reads the inverse `skos:narrower` links.
  English preferred labels take precedence for display, followed by untagged labels.
  Counterparts in other schemes are outside the match set unless their schemes are also pinned
  explicitly. The parser reads the supplied bytes locally.
- The UTF-8 CSV profile uses the header `id,pref_label,alt_labels,broader`. IDs and preferred
  labels are required. Use a pipe between alternative labels or broader IDs and leave an
  optional field empty. A broader ID must refer to a different row in the same CSV. For example,
  `sensor,Sensor,Detector,` and `sun,Sun sensor,Solar aspect sensor,sensor`.
- `verification` is optional and defaults to `unverified`. A KN Turtle export carries its own
  `kn:verificationState` at the exact IRI exported by the core as
  `SKOS_VERIFICATION_PREDICATE`. The reader preserves that state and refuses conflicting manifest
  metadata. Scheme verification and a reviewer's verdict on a mapping are independent.

Matching uses NFC, case folding, collapsed spaces, normalized punctuation, and a conservative
trailing-plural rule. It compares printed book labels and aliases with scheme preferred and
alternative labels, using unambiguous acronym expansions printed in the book. A preferred label
agreement proposes `exactMatch`. A normalized singular, alias, acronym, or qualified label can
propose `closeMatch`. An agreeing broader context raises the lexical score. A qualified label
such as `Sensor: Sun sensor` needs confirmation from the book's printed parent and the scheme's
broader label.

With no lexical match in that scheme, a direct printed relationship to an independently matched
book concept can propose `broadMatch`, `narrowMatch`, or `relatedMatch`. An index sub-entry
supplies hierarchy context when its label ends with the parent term as a whole phrase. The
mapping direction always starts at the book concept. Scores rank the heuristics and the evidence
spans identify the printed support. Concepts without qualifying evidence remain unmapped.

Build the [review queue](../../../guide/usage.md#review-queue), then open it with `--taxonomy`.
Compare the book concept and scan evidence with the reference label, scheme metadata, mapping
type, method, and score. **Accept mapping** or **Reject mapping** writes a verdict keyed to the
scheme checksum and exact supporting text. The worksheet keeps the outcome visible and counts
only proposed rows as pending. The verdict journal is `review/taxonomy-decisions.json`. It is
independent of the OCR correction overlay.

Republish with `align-taxonomy` and `render` after review. The vault links the alignment record
from the Concepts hub and displays accepted mappings on the applicable concept notes. The
source ontology keeps the book's printed labels and claims. Use matching render and projection
options for citation offsets and vault paths. A changed scheme file is refused until explicitly
repinned with a new checksum. Changed evidence or scheme metadata calls for a fresh decision,
while a resume with the same inputs preserves both accepted and rejected verdicts.

The [task record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0044-pdf-source-ontology-book-reference-taxonomy-alignment.md)
gives the planted cases and measurements from the full handbook scan.

## Knowledge graph export

Run the export after `book-ocr structure`. It rebuilds from the resolved ledger, current
reviewer edits, and any pinned reference schemes. It writes `ontology/graph.json` and
`ontology/book.ttl` inside the run. Pass `--out <directory>` to place both files elsewhere.

```sh
book-ocr knowledge-graph <run-dir> --language en
```

Use the vault's `--section-cap`, `--slug`, `--reference-grammar`, and `--candidate-config` if it
overrides any of them. `--language` sets the language tag for labels and definitions.
By default the projection's script detector supplies it. The command reports node and edge
counts. In Python, import `build_knowledge_graph` and `write_knowledge_graph` from
`book_ocr.knowledge`. Pass `citation=...` to `write_knowledge_graph` to name the source on the
Turtle scheme. To read the JSON, use `BookKnowledgeGraph` in `kn_ontology.contracts.graph`
or the [contract catalog](library-interface.md#record-contracts).

The `kn-ontology.knowledge-graph` 2.0.0 record contains concepts, evidenced typed entities,
structure nodes, and pages. Entity nodes come from acronym and nomenclature entries or
parenthetical acronyms with resolved expansions. Their identity includes the printed
definition, so two uses of the same symbol can differ. Repeated structure IDs have distinct
graph IDs. Navigation follows the section assigned to each projected note.

| Edge kind | Meaning |
| --- | --- |
| `asserted` | An explicit relationship accepted by the source ontology |
| `structural` | A supported parent link, a resolved printed cross-reference, a mapped index locator, or an index sub-entry |
| `mention` | A resolved occurrence of an unambiguous book label or alias in body text, or the defining occurrence of a typed entity |
| `mapped` | A reviewer-accepted SKOS mapping whose evidence still agrees with the current ledger and pinned reference scheme |

Every edge carries one or more evidence spans. A span names the corpus document and offsets,
PDF page, ledger block, and vault file and anchor. Printed cross-reference edges also carry
the destination's corpus span. Mapping proposals and rejections stay in the alignment record.

The published Turtle uses a checksum-scoped `native` scheme with verification state
`unverified` and the book's citation as `dcterms:bibliographicCitation`. It
includes printed preferred labels, aliases, definitions, and notations for defined acronyms,
symbols, and units. It writes both directions of the SKOS broader/narrower pair, with
`bocr:indexSubentry` marking index-derived hierarchy, and uses `bocr:partOf` for part-whole
statements. Accepted mappings point to the supplied reference IRI or to a scheme-scoped IRI
for a local table ID. The JSON carries edge provenance and navigation.

`tests/knowledge/graph/test_graph.py` checks planted relationships and edge kinds, resolves
every edge's evidence against the corpus citations and rendered vault, parses the Turtle with
RDFLib, and compares export bytes after recovery resumes.

A CPU export on 2026-11-30 reused the MinerU Standard recovery of all 1,067 pages of the
aerospace engineering reference scan. It produced 3,591 nodes and 19,850 edges. All 58,588 edge
evidence spans agreed with the projected corpus and opened existing vault anchors. Both files
repeated byte for byte. The run's single reference mapping was pending review, so the exports
contained zero mapped edges. Different resolved text, section settings, or reviewer decisions
can change these counts. The [task record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0046-pdf-source-ontology-book-knowledge-graph-export.md#full-handbook-scan)
gives the input checksum, run settings, and verification details.

## Cross-book corpus graph

After rendering two or more distinct source books, give `corpus-graph` their standalone
vault directories. Use `render --slug` when the book slugs would collide. To publish new
mapping verdicts, re-render the affected book before rebuilding the corpus.

```sh
book-ocr corpus-graph ./first-book ./second-book --out ./book-corpus
book-ocr validate-corpus ./book-corpus
```

In the checkout, use `make book-ocr-corpus-graph BOOK_VAULT=<vault> BOOK_OTHER_VAULT=<vault>`
with optional `BOOK_OUTPUT` and `BOOK_CORPUS_DECISIONS`. Use
`make book-ocr-validate-corpus BOOK_DIR=<corpus-vault>` to check the result. The default corpus
path is `$DATA_DIR/book-ocr/corpus/`. The Python entry points are
`book_ocr.knowledge.corpus.build.build_corpus(vaults, output, decisions=...)` and
`book_ocr.knowledge.corpus.validate.validate_corpus(root)`.

Open `index.md` for the contents of each book under `books/<slug>/` and each shared concept
under `hubs/`. The corpus rebases book-root wikilinks and external PDF references for nesting.
Each hub's `citations` property lists one entry per member source. Books with equal citations
keep their separate memberships and links.
Book IDs, content text, note names, and block anchors carry through. The build validates the
staged vault before installing it and preserves the top-level `.obsidian/` settings. Keep
personal notes in a separate review copy. Rebuilding with the same inputs at the same location
produces identical generated bytes and keeps unchanged hub files and their modification times.

`corpus-graph.json` is the
[`kn-ontology.corpus-graph` 2.0.0 contract](../../../../schemas/kn-ontology.corpus-graph/2.0.0.schema.json).
A reference hub requires accepted mappings from at least two source PDFs to the same reference
ID under the same scheme ID, publisher, edition, and file checksum. It carries each original
concept ID, mapping ID, directional SKOS relation, and evidence span. For broader, narrower,
and related mappings the hub shows the common reference target and the individual relations.
Identical book labels or reference labels alone do not group concepts. The validator reconstructs
the graph and hub notes from the nested books, checks each membership evidence anchor, and runs
the reading vault checks on every book. The corresponding recovery runs must remain available.

### Explicit reviewer groups

Pass `--decisions <file.json>` to publish reviewer groups alongside the reference hubs.
The file is an array of records. Each record has a unique ASCII slug `decision_id`, a
`label`, a `reviewer`, a `reason`, and a `members` array. Each member supplies a
`source_sha256` and `concept_id` from its book's `ontology/ontology.json`. A decision
must name existing concepts from at least two distinct books. Explicit groups use evidence
from the accepted concepts. Keep the decision input outside the generated vault and pass it
again on each rebuild.

The full handbook and a synthetic companion were validated together on 2026-11-30. The
handbook had no accepted mappings at publication time, so that run produced zero hubs.
The two planted books verify shared hubs and selective rebuilds.
[Obsidian corpus review](../../../guide/obsidian-review.md#browse-a-cross-book-corpus)
[Corpus graph acceptance record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0048-pdf-source-ontology-book-corpus-knowledge-graph.md)
