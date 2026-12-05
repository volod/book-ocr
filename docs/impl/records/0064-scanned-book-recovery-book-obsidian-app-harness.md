# 0064 -- book-obsidian-app-harness

## Work contract

```markdown
#### book-obsidian-app-harness (optional)

Both Obsidian checklists ask what the app shows: whether a `#page=` link opens the right page,
a formula renders, a plugin loads the dictionary or the Turtle file, a view lists the classes.
The agent checks the files the app reads, with each plugin's own parsing rule
([record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md),
[record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md)), but it has never
run Obsidian. Every app-level verdict so far rests on one owner session (Obsidian 1.15.1) or on
structure alone. Rendering, a plugin's panel, and a plugin update that reads the same files
differently go unobserved, and a re-render needs the owner again.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: RUN NEEDED
- Research: yes
- Dependencies: the owner's authorization to download Obsidian and the four plugins of the
  [Obsidian review guide](../guide/obsidian-review.md) into an isolated environment under
  `$DATA_DIR` on the development host and run them there; without it, downloading and running
  plugin code is refused. Candidate drivers: `obsidian-launcher` and
  `wdio-obsidian-service` (3.5.0, which download a pinned Obsidian and drive it through
  WebdriverIO), or Playwright on the Electron app under a virtual display.
- User-visible outcome: either one command opens a vault in a pinned Obsidian with pinned
  plugins and writes a verdict per checklist item from what the app shows, so a re-render is
  rechecked without the owner, or a closed-research section says why an agent cannot and what
  would change that.
- Scope boundary: in scope -- launching a pinned Obsidian headless with network off after
  install, reading the app's own state (metadata cache, resolved links, rendered math and
  tables, plugin views and their errors), screenshots for the items a person reads, and the
  app and ontology-view checklists. Out of scope -- shipping the harness or Obsidian with the
  package, any plugin feature that sends note text to a service, and judging navigation taste.
- Data and artifact paths: the environment and runs under `$DATA_DIR/book-ocr/`; the harness
  script and its verdicts beside the checklists under `samples/<book-slug>/`, without page
  content.
- Execution path: install the driver, Obsidian, and the plugins in the isolated environment;
  open each vault of the two checklists; map each item to an app query; plant failures.
- Acceptance gates: on the target vaults the harness reproduces the owner's round-1 verdict on
  the `#page=` link and the agent's verdicts on every other item, or names each disagreement
  with the app's evidence; each planted failure is reported (a malformed formula, a broken
  anchor, a dictionary with a cycle, Turtle that does not parse, an unquoted Ontomark link). If
  Obsidian or a plugin view cannot be read headless on the host, close negative in
  [future research](future-research.md) with the blocking condition as the reopening bar.
- Documentation target: the [Obsidian review guide](../guide/obsidian-review.md).
```

## Implementation and decisions

- **Authorization.** On 2026-12-05 the owner asked the agent to implement and run this task.
  That request is the authorization the task's dependency names. It covers downloading
  Obsidian, the four plugins of the review guide, and the Open Ontologies engine into
  `$DATA_DIR`, and running them on the development host. Unprivileged user namespaces are
  blocked on the host (`kernel.apparmor_restrict_unprivileged_userns = 1`), so the network is
  cut with Docker's `--network none` instead of `unshare -n`.
- **Driver.** The plan named `obsidian-launcher` and `wdio-obsidian-service` 3.5.0 or Playwright.
  None of them was needed. The harness installs no npm package:
  - Obsidian's Electron accepts `--remote-debugging-port`.
  - Node 22's built-in WebSocket client speaks the DevTools protocol.
  - The AppImage unpacks with `unsquashfs` at the ELF runtime's end, without running any
    downloaded code.
  - The image (`node:22-bookworm-slim` plus Xvfb and Electron's libraries) holds no Obsidian.
    The pinned files are mounted read-only from `$DATA_DIR`.
  - `xvfb-run` hangs as PID 1 in a container, so the driver starts Xvfb itself under `--init`.
- **Isolation.**
  - Each vault opens as a hardlinked copy, read-only except for its own `.obsidian/`, so the
    app cannot write to a rendered vault, and the bound digests are of the sources.
  - Open Ontologies downloads its engine on first run. Its settings point `enginePath` at the
    engine pinned by the release's `SHASUMS.txt`, and the engine serves on the container's
    loopback.
  - Every session logged 4 refused update checks (`ERR_INTERNET_DISCONNECTED`).
  - Obsidian's case-sensitivity probe fails with `EROFS` on the read-only vault. That error is
    expected and left out of the error count.
- **What is read.** Each item kind has one function in the app's window:
  - `checks-app.mjs`: page-anchored items, the reading view's sections for one page,
    MathJax's own output (errors and decoded `\tag` labels), rendered tables measured on
    screen, images' natural size, links followed in the workspace, the PDF viewer's page, and
    the image view.
  - `checks-vault.mjs`: navigation, contents, the concepts hub, the graph renderer, and the
    processing report.
  - `checks-view.mjs`: the Properties panel, the Bases controller, Tag Ontology's loaded model
    and error, Open Ontologies' validation result, inline fields and vault sync, Ontomark's
    index and panel, and Obsidian's front-matter links.
  - A checklist's `-note-N` anchor that a re-render renumbered rebinds to the notes that open
    the same PDF page. The evidence names the candidates and the one that answered.
  - V11 is judgement and stays with a reader.
- **Plants.** `planted_book.py` builds the library's synthetic ontology book, renders it in
  the four profiles, and plants these failures:
  - P02, a malformed formula;
  - P08, a broken anchor;
  - P14, a figure anchor followed directly by a page anchor (added after the first run showed
    the pattern);
  - P11, a tag dictionary with a cycle;
  - P12, Turtle that does not parse;
  - P13, an unquoted Ontomark link.

  The core plant also holds a valid twin of each app item kind, P01-P10. The twins caught two
  harness bugs during development: page segments taken from the cache's block positions
  (swapping P01 and P02), and a caption pattern that rejected `P-1`.
- **Two vault defects the file checks missed.** Obsidian files a block id written on a line of
  its own under the block before it, and keeps one id per block.
  - The renderer writes a page anchor before the page's text, so the app files it under the
    previous page's last block. A followed page link highlights the end of the previous page
    (screenshot of A17: the previous page's running header).
  - When an anchor line follows another, the app keeps only the last. Figure, table, and
    subsection ids at a page's end lose to the page anchor.

  Both are routed to the new agent task `book-vault-block-anchors`, which the release now
  requires. `book-concept-locator-navigation` requires it too, since locators target page
  anchors.
- **Guide filter.** `-path:source` matches anywhere in a path. The guide's graph filter hid 19
  concept notes and 13 content notes whose names hold a folder's name. The guide now anchors
  the filter to the folders, and the harness applies the anchored form.
- **Not changed.** The committed checklists keep their verdicts until the release build. Then
  the plan's finalization reruns them with the harness, and its verdicts replace the structural
  ones. Nothing here ships in the package.

## Acceptance evidence

Status: **accepted** on 2026-12-05.

What ran: `make book-obsidian-harness-install`, then `make book-obsidian-harness` with the
2026-12-05 profile vaults and corpus vault of record 0063. It ran Obsidian 1.15.1 with
Knowledge Graph Analysis 0.6.7, Tag Ontology 0.14.6, Open Ontologies 0.1.4 with engine 1.2.0,
and Ontomark 0.9.0, all pinned by sha256. The host was the RTX PRO 3000 Blackwell laptop, CPU
only (the app renders in software). Ten sessions took 2 min 41 s.

| Gate | Result |
| --- | --- |
| The owner's round-1 `#page=` verdict reproduced | A01: the link `p. 52 (PDF 69)` opens the PDF viewer at page 69 of 1,067, and the screenshot shows printed 52. A02 and A03 open PDF 691 and 750, whose screenshots show printed 678 and 737, read by the agent |
| The agent's verdicts on every other item, or each disagreement named | 28 of 31 agree. **A11**: the embed loads (113x142) with no caption, so the item fails as worded; recorded pass by the owner's decision. **A17**, **V01**: the evidence link opens its note, and the app highlights the block it filed the page anchor under, which ends before the anchor's line (lines 74 and 260 against 76 and 262). These two are new findings. V11: judgement, not checked |
| Vaults bound | The digests by the ontology checklist's method equal the recorded ones for `core`, `tag-ontology`, `open-ontologies`, `ontomark`, and the corpus. The app checklist ran on `core`, whose reading notes are the plain vault's; its bound 2026-12-04 vault is no longer on disk. Each session records both digests in `samples/aerospace-engineering/obsidian-harness-verdicts.json` |
| Each planted failure reported | Malformed formula (P02: one MathJax error, label `(P-2)` not drawn); broken anchor (P08); shadowed figure anchor (P14); cyclic dictionary (P11: the plugin refuses it, "Cycle in broader relations"); Turtle (P12: `valid: false`, parser error); unquoted Ontomark link (P13: Obsidian does not index `subclass-of`, though Ontomark reads it). All 8 valid twins pass |
| Headless on the host | Every view and plugin answered under Xvfb with the network off. Nothing goes to the closed-research register |

In figures, on the core vault, the app shows:

- A04: (12-1) and (12-2) drawn.
- A07: 25 cells with 5 spans, 212 px tall. A08: 299 cells with 5 spans. A09: 8 rows of 4.
- A15: 852 reciprocal Next/Previous pairs. A16: 860 contents links, none broken.
- A18 graph, with the anchored filter: 2,243 notes, 1,382 concepts, 853 content notes.
- A19: 3 folio breaks. A20: a 1241x1755 image. A21: crop 372x68.
- V02: 1,375 of 1,382 concepts link only index pages, as recorded. V03: Bases lists 1,382.
- V04: 1,383 entries, all reachable. V06: 7,618 triples. V07: 396 fields, all resolve.
- V08: 1,382 concept classes and 584 individuals. V09: 980 quoted relation links in all
  notes, none bad (record 0063's 584 counted a narrower set of notes). V10: 2 book links,
  0 hubs.

The anchor audit of the core vault:

- 392 of 3,897 ids are missing from the block index: 173 table, 154 figure, 41 subsection,
  17 page, 4 section, 3 equation.
- 729 links point at a dropped id.
- 1,830 of 1,847 page anchors are filed under the previous block.
- 29,217 links target page anchors.

Counts differ from the 2026-12-04 checklist notes (for example 852 against 832 Next links)
because this is the 2026-12-05 render after records 0061 and 0062.

`make ci`: see Handoff.

What would overturn it: an Obsidian release that indexes a block id on its own line, or several
ids under one block, differently. Rerun on the new pin. Also a planted failure that passes, or a
valid twin that fails.

## Handoff

- Before: 5 tasks (agent lane 3, human lane 2; CLEAR 2, RUN NEEDED 1, HUMAN-GATED 2).
- After: 5 tasks (agent lane 3, human lane 2; CLEAR 3, HUMAN-GATED 2). Removed
  `book-obsidian-app-harness`. Added `book-vault-block-anchors` (agent lane,
  `scanned-book-recovery`). `book-ocr-release` and `book-concept-locator-navigation` require it.
  `stage-1-finalization` reruns both checklists through the harness on the release build.
- Capabilities affected: `scanned-book-recovery` (the app check and the routed anchor defect).
  It stays `planned` until the release.
- Evidence under `$DATA_DIR/book-ocr/obsidian-harness/`: the pinned environment, and each run's
  plan, results, screenshots, logs, and planted vaults.
