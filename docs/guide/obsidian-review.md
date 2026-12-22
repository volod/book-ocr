# Reviewing a Recovered Book in Obsidian

This guide shows an operator how to install Obsidian and the graph and ontology plugins, then how
to read and audit a vault that `book-ocr render` produced. The review covers page links, markers,
cross-references, the core graph, and the selectable ontology profiles. The profile formats are
in the [knowledge graph design](../design/knowledge-graph.md#metadata-profiles).

## Before you start

- A run with a document structure, rendered and validated. The commands are in the
  [usage guide](usage.md#reading-vault).
- A desktop computer. Every ontology and graph plugin named here is desktop-only.
- The book's redistribution class. For a `local-only` or copyrighted book, use no plugin feature
  that sends note text to a service. Each such feature is marked **Network** below. Recovery
  stays local, and the review must stay local too.

Never edit content notes to fix the book. The next render replaces them. Record text fixes as
review decisions in the [review queue worksheet](usage.md#review-queue), then resume and
re-render.

## 1. Install Obsidian

Download the installer for your system from the official site, <https://obsidian.md/download>.

| System | Route | Notes |
| --- | --- | --- |
| Linux | AppImage: `chmod +x Obsidian-*.AppImage` and run it | Reads files anywhere you can read them |
| Linux | `.deb` package: `sudo apt install ./obsidian_*_amd64.deb` | Same file access as the AppImage |
| Linux | Flatpak: `flatpak install flathub md.obsidian.Obsidian` | Sandboxed. A `symlink` source PDF outside the vault may not open; render with `BOOK_SOURCE_POLICY=copy` |
| Linux | Snap: `sudo snap install obsidian --classic` | Same caution as Flatpak |
| macOS | Disk image from the download page | Drag the app to Applications |
| Windows | Installer from the download page | Use a vault path without a reserved name |

Start Obsidian and note its version from **Settings > General**. The vault records the version
its page-link form was checked against as `obsidian_version` in `metadata/render.json`. Your
review verdicts must name the version you used.

## 2. Prepare a review vault

Render a vault whose PDF the app can always open, with a page image beside every PDF link:

```sh
make book-ocr-render BOOK_RUN=<run-dir> BOOK_SOURCE_POLICY=copy BOOK_PAGE_FALLBACK=1
make book-ocr-validate BOOK_DIR=<run-dir>/vault/<book-slug>
```

The vault is `<run-dir>/vault/<book-slug>/` unless you pass `BOOK_OUTPUT`; the slug is the
folder name of the book's citation, which `render` prints. Validation must
report zero findings before review.

A re-render replaces every generated file. It keeps the top-level `.obsidian/` folder, which
holds your app settings and installed plugins, and drops every other file it did not write. If
you keep your own query notes or bases, review a synced copy and keep them in a folder the sync
leaves alone:

```sh
rsync -a --delete --exclude '.obsidian/' --exclude '_workbench/' \
  <run-dir>/vault/<book-slug>/ <review-dir>/
```

Repeat the `rsync` after each re-render. Your notes live in `<review-dir>/_workbench/`.

## 3. Open the vault and set the core options

1. **Open folder as vault** and choose the vault or the review copy.
2. **Settings > Files and links**: set **New link format** to *Relative path to file*, so any
   link you add matches the vault's relative links.
3. **Settings > Core plugins**: turn on Graph view, Backlinks, Outgoing links, Outline, Tags
   view, Page preview, Properties view, and Bases.
4. **Settings > Editor**: leave Markdown and math rendering at their defaults. Formulas render
   with the built-in MathJax.

## 4. Read and audit the book

These checks work on every vault today and form the
[Obsidian acceptance](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md)
checklist.

| What to open | What to check |
| --- | --- |
| `00_Table_of_Contents.md` and the figure, table, and equation lists | Every entry opens its note; the hierarchy matches the printed contents |
| `05_Pages.md` | Find a printed page: each row gives the book page, the PDF page, the note that holds it, and its scan. Note names follow the same order: part, section, title, book pages, PDF pages, as in `0659_ch17_17-1-1_electro-optical-observation-payloads_p500-503_pdf551-554` |
| `05_Pages.md`, `Scan condition` | Every scan and book defect in one list: repeated pages with their first copy, printed pages the scan lacks and the chapters inside them, skipped numbers, unrecognized chapter headings, headings out of section order, and blank, dark, partial, or turned pages. The page map gives each page a condition and a row for each gap |
| A `Scan defects on these pages` or `Scan notes` callout at the top of a note | The note's defects in words, book page first, with what to do: read the first copy, continue where the book continues, or check the scan. A warning means text is lost or may be misplaced; an info callout loses nothing. See [scan and book defects](../impl/current/book-recovery/scan-defects.md) |
| The links at the top and bottom of each note | Contents, previous, and next are reciprocal; the page link, such as `p. 52 (PDF 69)`, opens the built-in viewer at PDF page 69, which shows printed page 52 |
| The page-image link beside each page link | `scan p. 52` opens `source/pages/pdf0069_p52.png` when the `#page=` link does not reach the right page |
| Paragraphs | Text continues across columns and pages in source order; no column is missing; a paragraph a figure, table, or aside interrupted reads as one, and the item follows it |
| `metadata/flow.json` | Items flagged `join-unclear` or `placement-unclear` are where the renderer kept two passages, or an item, apart; open their regions on the scan |
| Formulas | Display and inline math render; equation numbers appear as tags and match the scan |
| Tables | Markdown and HTML tables render; caption, cells, and spans match the scan |
| Figures | The embed shows the region the page shows, with the printed caption |
| Cross-references | A cited figure, table, equation, section, or page opens its anchor, such as `^fig-1-1` or `^p0007`; an unresolved citation stays plain text |
| Markers | `[!unreadable]`, `[!low-confidence]`, and `[!formula-table]` are links to the PDF page, followed by an embedded crop from `review/` where one is kept; decide them in the worksheet, not in the note |
| `metadata/processing_report.md` | Page status, warnings, queue counts, and confidence buckets agree with what you saw |

Front matter carries `book`, `node_id`, `pdf_start`, `pdf_end`, `printed_start`, `printed_end`,
and `review_count`. **Properties view** shows them per note. To list the notes with open review
markers, create a base in your workbench with a filter on `review_count` greater than zero. With
the optional Dataview plugin, the same list is:

````markdown
```dataview
TABLE pdf_start, printed_start, review_count
FROM "content"
WHERE review_count > 0
SORT review_count DESC
```
````

## 5. Use the graph

Open **Graph view**. Type this filter so the graph shows notes, not files:

```text
-path:/^(assets|review|metadata|source)\//
```

Keep the folder anchor. `path:` matches anywhere in the path, so a bare `-path:source` also hides
every note whose name contains "source": on the aerospace handbook that filter hid 19 concept
notes and 13 content notes.

The graph shows the contents hub, the previous and next chain, printed
cross-references, which reveal the sections a chapter cites most, and the concept notes under
`concepts/`: each links the concepts the book relates it to and the passages that print it. Open
a note's **local graph** from its menu and raise the depth to see its neighbours. When the vault
has an ontology profile, *Groups* can colour `concepts/`, `taxonomy/`, and `content/`.

Open `04_Concepts.md` from the contents to browse by concept. A concept note quotes the
definition the glossary prints, lists the aliases, relationships, and index locators, and links
each one to the page anchor of the passage that prints it; the passage holds the exact words. An
index locator also opens the page the index cites, beside its PDF page; `folio fitted` means
that page's number was not read on the scan but fixed by its neighbours, and a page the scan
lacks or holds twice is named as such.
`review/ontology/proposals.md` lists what the evidence did not settle -- an unresolved reading,
an ambiguous term, a target the book never defines. Fix an unresolved reading in the review
queue and render again; nothing in that list is an accepted assertion.

The same Concepts hub links to **Term candidates**. The review note groups occurrences by
proposed type and links each one to the printed evidence. Acronym expansions and symbol
meanings link to their printed context when present.

## 6. Install community plugins

**Settings > Community plugins > Turn on community plugins**, then **Browse**, search for the
plugin, **Install**, and **Enable**. Each plugin below was checked against the version named.
Re-check its directory page before you rely on a setting.

### Knowledge Graph Analysis

Id `knowledge-graph-analysis`, version 0.6.7, Obsidian 1.7.2 or later, desktop, MIT.

- **Use it for** local centrality: degree, betweenness, closeness, and eigenvector. Large nodes
  are hub sections, and high betweenness marks sections that bridge parts of the book.
- **Settings**: put `assets, review, metadata, source` in *Exclude Folders*.
- **Network**: the Vault Analysis tabs send note text to Google Gemini once you enter an API key.
  Leave *Gemini API Key* empty for a `local-only` or copyrighted book.
- **Do not** apply its suggested connections to the vault. They write links into notes that the
  next render removes. The plugin's README states it is not benchmarked above 1,000 notes, and a
  full handbook vault holds more, so expect slow first passes.

### Tag Ontology

Id `tag-ontology`, version 0.14.6, Obsidian 1.7.2 or later, desktop, MIT. No network use.

- **Use it for** the taxonomy as nested tags in the graph, with a dictionary of descriptions,
  aliases, broader, and related tags.
- **Needs** the core Graph view with its tag filter. The `tag-ontology` profile writes the
  dictionary at the plugin's default path, `tow/tag-dictionary.json`.
- **Check** a dictionary with its command-line tool, which npm downloads:
  `npx tag-ontology check --root <vault> --json`.
- The plugin uses undocumented graph internals and may break after an Obsidian update.

### Open Ontologies

Id `open-ontologies`, version 0.1.4, Obsidian 1.7.2 or later, desktop, MIT. Not yet in the
community store, so install it through BRAT:

1. Install and enable **BRAT** from the community browser.
2. Run the command **BRAT: Add a beta plugin for testing** and enter
   `fabio-rovai/obsidian-open-ontologies`.
3. Enable **Open Ontologies**.

- **Use it for** validating `ontology/book.ttl`, browsing the ontology tree, and SPARQL
  queries over a vault rendered with the `open-ontologies` profile.
- **Network**: on first run it downloads its engine for your platform and verifies its checksum.
  It then serves the vault graph on `127.0.0.1` with a bearer token that grants read and write
  access. Do not share the token, and regenerate it after use with an agent.
- Inferred connections are the reasoner's view. They are not statements the book prints, and they
  are not evidence for review verdicts.

### Ontomark

Id `ontomark`, version 0.9.0, Obsidian 1.7.2 or later, desktop, MIT or Apache-2.0.

- **Use it for** class and individual browsing, stated and inferred parents, and SPARQL in a vault
  rendered with the `ontomark` profile. It reads front matter only.
- **Network**: assisted ingest and *Extract facts from this note* send note text to an endpoint
  you configure. Leave every endpoint unset for a `local-only` or copyrighted book.
- Its reviewed edits write front matter. Do not apply them to a published vault, because the next
  render replaces them.

### Plugins you do not need

- **Ontology Workspace** (`roam-workspace`) is a journal and page-stream workspace, not an
  ontology tool. Its licence restricts commercial use. No book-ocr view targets it.
- **Dataview** is optional. Bases covers the same property lists without a plugin.

## 7. Choose a metadata profile

Two plugins read the `type` key in incompatible ways, so a vault carries one profile. Use a
different output directory for each profile you want to open side by side.

```sh
book-ocr render <run-dir> --ontology-profile open-ontologies --output <vault-dir>
book-ocr validate <vault-dir>
```

In the checkout, set `BOOK_ONTOLOGY_PROFILE=open-ontologies` on `make book-ocr-render`.
Omit the option for the plain reading vault.

| Profile | Works with | What it adds |
| --- | --- | --- |
| `core` | Core graph, Bases, Properties, Dataview, Knowledge Graph Analysis | Concept notes with aliases, broader, narrower, related, accepted mappings, and evidence links |
| `tag-ontology` | Tag Ontology | Nested taxonomy tags and `tow/tag-dictionary.json` |
| `open-ontologies` | Open Ontologies | Class notes, typed relation fields, and `ontology/book.ttl` |
| `ontomark` | Ontomark | Class, individual, and property front matter with quoted link lists |

Open **Taxonomy schemes** from the Concepts hub. For a pinned scheme, follow **Mapping review**
to inspect proposed, accepted, and rejected rows against their page evidence. Accepted mappings
also link to the reference concept from the published profile. If **Tag hierarchy review**
appears, inspect the cited broader links that would form a cycle in the dictionary.

On each concept note, verify that the definition matches the printed text, every evidence link
opens the cited span, and each relationship agrees with its source. The
[ontology vault review](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0063-pdf-source-ontology-book-ontology-vault-review.md)
records plugin behavior alongside those verdicts.

## Browse a cross-book corpus

Render each book as a standalone vault. For the combined view, the `core` profile supplies
the properties the built-in Graph and Bases views use. For plugin review, open the
corresponding standalone profile vault.

```sh
book-ocr corpus-graph <first-vault> <second-vault> --out <corpus-vault>
book-ocr validate-corpus <corpus-vault>
```

Open the corpus directory as an Obsidian vault, then open `index.md`. Under **Books**, open
each contents note and follow a content, PDF, and concept link. Under **Shared concepts**,
open each sampled hub, follow a member to its concept note, and open its cited evidence.
For a reference hub, compare each member's relation with the accepted mapping in that book.
For a reviewer hub, compare the displayed rationale and membership with the decision.
When a book changes, re-render its standalone vault and pass the full set of book inputs
again. The command preserves the corpus's top-level Obsidian settings.
[Corpus graph options and decision fields](../impl/current/book-recovery/source-ontology.md#cross-book-corpus-graph)

## 8. Record the review

The review record lives under `samples/<book-slug>/` and holds no page content. For each
checklist item record the verdict, bound to the vault's content digest (the checklist states its
`digest_method`), with the Obsidian version and each plugin's version. A failed item names the
file and anchor, and the fix goes to the task that owns that behavior. A check made without the
app, against the files and each plugin's parsing rule, records `reviewer: agent`, its `method`,
the plugin source revisions it read, and no Obsidian version. A check through the pinned app
([step 9](#9-let-an-agent-work-the-checklists-in-the-app)) writes its own verdict file beside the
checklists, with the Obsidian and plugin versions it ran.

For the aerospace handbook the agent drew the checklists, audited the content against the
scan, and checked every item against the files
([record 0058](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md),
[record 0063](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0063-pdf-source-ontology-book-ontology-vault-review.md)),
so a
review in the app is about what the app shows: `samples/aerospace-engineering/obsidian-app-checklist.json`
(page links, math, tables, embeds, navigation, cross-references, markers) and
`samples/aerospace-engineering/ontology-view-checklist.json` (the profile and plugin views). The
committed files name items by PDF page and anchor only; a local companion under `$DATA_DIR`
beside the run evidence holds an `obsidian://` link to each item. Fill `verdict` (`pass` or
`fail`) and `note`, and the Obsidian and plugin versions, in the committed file.

## 9. Let an agent work the checklists in the app

`make book-obsidian-harness` works both checklists in the pinned Obsidian. It checks what the
app does, not what a file says: whether a link resolves and opens the right place, whether the
app indexes an anchor, whether a formula or table renders, and what each plugin loads. It runs
headless in a Docker container with the network off, so no page leaves the host. The first
command needs the network and Docker; it downloads Obsidian, the four plugins above, and the
Open Ontologies engine, each pinned by sha256 in `scripts/obsidian-harness/pins.json`, into
`$DATA_DIR/book-ocr/obsidian-harness/env/`:

```sh
make book-obsidian-harness-install
make book-obsidian-harness HARNESS_PROFILES=<dir of the four profile vaults> \
  HARNESS_CORPUS=<corpus vault> HARNESS_APP_VAULT=<reading vault>
```

`HARNESS_APP_VAULT` defaults to the `core` profile vault, whose reading notes are the plain
vault's. Each vault is bound by both checklists' digest methods. The harness opens a hardlinked
copy of each vault, read-only except for its own `.obsidian/`, so it never writes to the
rendered vault. It also builds planted vaults from the library's synthetic book. Each planted
vault holds one failure the harness must report, with the evidence that failure must show: a
malformed formula, a broken anchor, a figure anchor that the next page anchor shadows, a page
anchor without its carrier, a tag dictionary with a cycle, Turtle that does not parse, and an
unquoted Ontomark link. Each failure has a valid twin that must pass. A run of every vault
takes about three minutes. Name a subset with `HARNESS_SESSIONS`, for example `core,core-plant`.
A partial run writes its verdicts beside the run and leaves the committed file alone.

It writes `samples/<book-slug>/obsidian-harness-verdicts.json`. That file holds each item's
app verdict beside the recorded verdict, the evidence as counts, anchors, and labels, the
planted results, and each vault's anchor audit: the anchor ids the app leaves out of its block
index, and the page anchors it files under the previous page. Note and concept names are
reduced to their numbers. Screenshots, `results.json`, and the logs stay under the run in
`$DATA_DIR/book-ocr/obsidian-harness/runs/`. Read the screenshots of the PDF page links
yourself: the harness checks the page the viewer opened, and a person or an agent reads its
folio. The harness leaves judgement items, such as V11, to a reader.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| The PDF link opens page 1 or nothing | Use the page-image link. Under Flatpak or Snap, re-render with `BOOK_SOURCE_POLICY=copy` |
| Plugins disappeared after a re-render | The vault was published before `.obsidian/` was carried over, or the folder was moved. Re-install, or use a review copy |
| My notes disappeared after a re-render | Keep them in `_workbench/` of a review copy, as in step 2 |
| The graph is unreadable | Apply the path filter in step 5, or open the local graph of one note |
| A concept or note is missing from the filtered graph | The filter lacks the folder anchor of step 5 |
| A page link highlights the end of the previous page | The vault was rendered before page anchors moved onto their carriers; render it again. `book-ocr validate` reports such a vault as `unindexed-block-anchor` |
| A formula shows raw LaTeX | Check the marker beside it. An unparsed formula keeps its crop for review |
