// Vault-wide items: navigation, contents, the concepts hub, the graph view, and the processing
// report. Installed in the Obsidian window as a script; reads only the app's own state.

const CONTENTS_NOTE = '00_Table_of_Contents.md';
const CONCEPTS_HUB = '04_Concepts.md';
const REPORT_NOTE = 'metadata/processing_report.md';
const NAV_STEPS = 3;
const GRAPH_SETTLE_TRIES = 120;

function navLink(path, label) {
  const B = window.__bocr;
  const file = app.vault.getAbstractFileByPath(path);
  const link = (B.fileCache(file).links ?? []).find((l) => l.displayText === label);
  if (!link) return null;
  return B.resolve(link.link, path).dest;
}

export async function navigation() {
  const B = window.__bocr;
  const notes = app.vault.getMarkdownFiles().filter((f) => f.path.startsWith('content/'));
  let next = 0;
  let previous = 0;
  const broken = [];
  for (const note of notes) {
    const after = navLink(note.path, 'Next');
    if (after) {
      next += 1;
      if (navLink(after, 'Previous') !== note.path) broken.push(note.path);
    }
    if (navLink(note.path, 'Previous')) previous += 1;
  }
  // Walk it as a reader does: from the first contents entry, Next three times, then back.
  const first = (B.fileCache(app.vault.getAbstractFileByPath(CONTENTS_NOTE)).links ?? [])
    .map((l) => B.resolve(l.link, CONTENTS_NOTE).dest).find((p) => p?.startsWith('content/'));
  const walk = [first];
  for (const label of [...Array(NAV_STEPS).fill('Next'), ...Array(NAV_STEPS).fill('Previous')]) {
    const here = walk[walk.length - 1];
    const link = (B.fileCache(app.vault.getAbstractFileByPath(here)).links ?? []).find((l) => l.displayText === label);
    const shown = link ? await B.follow(link.link, here) : { file: null };
    walk.push(shown.file);
  }
  const back = walk[0] === walk[walk.length - 1] && walk.slice(0, 4).join() === walk.slice(3).reverse().join();
  return {
    verdict: next && !broken.length && back ? 'pass' : 'fail',
    evidence: { next_links: next, previous_links: previous, not_reciprocal: broken.length, walk_returns: back, walk_steps: walk.length - 1 },
  };
}

export async function contents() {
  const B = window.__bocr;
  const links = (B.fileCache(app.vault.getAbstractFileByPath(CONTENTS_NOTE)).links ?? [])
    .map((l) => ({ link: l.link, ...B.resolve(l.link, CONTENTS_NOTE) }));
  const toNotes = links.filter((l) => !l.linkpath || /\.md$/.test(l.dest ?? l.linkpath) || !/\.[a-z]+$/i.test(l.linkpath));
  const broken = toNotes.filter((l) => !l.dest || l.anchorOk === false);
  const nodeOf = (path) => B.fileCache(app.vault.getAbstractFileByPath(path)).frontmatter?.node_id ?? '';
  const childOf = (parent) => toNotes.find((l) => nodeOf(l.dest).startsWith(`${nodeOf(parent.dest)}/`));
  const chapter = toNotes.find((l) => /\/chapter-[^/]+$/.test(nodeOf(l.dest)) && childOf(l));
  const section = chapter && childOf(chapter);
  const opened = [];
  for (const target of [chapter, section].filter(Boolean)) {
    const shown = await B.follow(target.link, CONTENTS_NOTE);
    opened.push({ node: nodeOf(target.dest), opened: shown.file === target.dest });
  }
  return {
    verdict: toNotes.length && !broken.length && opened.length === 2 && opened.every((o) => o.opened) ? 'pass' : 'fail',
    evidence: { links_to_notes: toNotes.length, broken: broken.length, opened },
  };
}

export async function conceptNote() {
  const B = window.__bocr;
  const hub = (B.fileCache(app.vault.getAbstractFileByPath(CONCEPTS_HUB)).links ?? [])
    .map((l) => B.resolve(l.link, CONCEPTS_HUB).dest).filter((p) => p?.startsWith('concepts/'));
  const concepts = [...new Set(hub)];
  if (!concepts.length) return { verdict: 'fail', evidence: { concept_links: 0 } };
  const first = concepts[0];
  const evidence = (B.fileCache(app.vault.getAbstractFileByPath(first)).links ?? [])
    .map((l) => ({ link: l.link, ...B.resolve(l.link, first) })).find((l) => l.subpath.startsWith('#^'));
  const shown = evidence ? await B.follow(evidence.link, first) : null;
  const ok = evidence && evidence.anchorOk && shown.file === evidence.dest && shown.flashed > 0 && shown.page_anchor_lands_on_page !== false;
  return {
    verdict: ok ? 'pass' : 'fail',
    evidence: { concept_links: concepts.length, first_evidence: evidence ? { target: evidence.dest, anchor: evidence.subpath, followed: shown } : null },
  };
}

// The global graph with the filter the guide gives; counts come from the graph renderer.
export async function graphNodes() {
  const B = window.__bocr;
  let leaf = app.workspace.getLeavesOfType('graph')[0];
  if (!leaf) {
    leaf = app.workspace.getLeaf(true);
    await leaf.setViewState({ type: 'graph', active: true });
  }
  app.workspace.setActiveLeaf(leaf, { focus: true });
  const renderer = leaf.view.renderer;
  let last = -1;
  let stable = 0;
  for (let i = 0; i < GRAPH_SETTLE_TRIES && stable < 6; i += 1) {
    await B.wait(500);
    const count = renderer.nodes.length;
    stable = count === last && count > 0 ? stable + 1 : 0;
    last = count;
  }
  // The harness's own Bases file is not part of the vault under review.
  const nodes = renderer.nodes.filter((n) => !n.id.startsWith('_harness/'))
    .map((n) => ({ id: n.id, type: n.type, out: Object.keys(n.forward ?? {}), in: Object.keys(n.reverse ?? {}) }));
  return { nodes, links: renderer.links.length, search: leaf.view.dataEngine.filterOptions.search.getValue?.() ?? null };
}

export async function graphView() {
  const graph = await graphNodes();
  const files = graph.nodes.filter((n) => n.type === '' || n.type === undefined);
  const linked = files.filter((n) => n.out.length || n.in.length);
  const byType = {};
  for (const n of graph.nodes) byType[n.type || 'file'] = (byType[n.type || 'file'] ?? 0) + 1;
  const concepts = files.filter((n) => n.id.startsWith('concepts/')).length;
  const content = files.filter((n) => n.id.startsWith('content/')).length;
  return {
    verdict: files.length && concepts && content && linked.length ? 'pass' : 'fail',
    evidence: { filter: graph.search, nodes: graph.nodes.length, by_type: byType, linked: linked.length, links: graph.links, concept_nodes: concepts, content_nodes: content },
    screenshot: true,
  };
}

export async function processingReport() {
  const B = window.__bocr;
  const file = app.vault.getAbstractFileByPath(REPORT_NOTE);
  if (!file) return { verdict: 'fail', evidence: { error: 'no processing report' } };
  const view = await B.openPreview(file);
  const els = await B.renderedRange(view, { start: 0, end: Number.MAX_SAFE_INTEGER });
  const items = els.flatMap((el) => [...el.querySelectorAll('li')]).map((e) => e.innerText);
  const folio = items.filter((t) => /^folio break at PDF \d+/i.test(t));
  return { verdict: folio.length ? 'pass' : 'fail', evidence: { folio_break_warnings: folio.length } };
}

// Every ^id the notes carry against the block index the app builds from them. Obsidian files a
// block id on a line of its own under the block before it, and keeps one id per block, so an id
// in the text can be missing from the index, and a page anchor can belong to the previous page.
export async function anchorAudit() {
  const B = window.__bocr;
  const ID_LINE = /^\^([A-Za-z0-9-]+)$/;
  const PAGE = /^p\d{4}(-note-\d+)?$/;
  const CARRIER = '<div></div>';
  const out = { notes: 0, ids: 0, indexed: 0, shadowed: 0, shadowed_by_kind: {}, shadowed_examples: [], page_anchors: 0, page_anchor_on_carrier: 0, page_anchor_on_previous_block: 0, page_examples: [] };
  for (const file of app.vault.getMarkdownFiles().filter((f) => f.path.startsWith('content/'))) {
    const lines = (await app.vault.cachedRead(file)).split('\n');
    const blocks = B.fileCache(file).blocks ?? {};
    out.notes += 1;
    lines.forEach((line, i) => {
      const id = line.trim().match(ID_LINE)?.[1];
      if (!id) return;
      out.ids += 1;
      const block = blocks[id.toLowerCase()];
      if (!block) {
        const kind = id.match(/^[a-z]+/)?.[0] ?? 'other';
        out.shadowed += 1;
        out.shadowed_by_kind[kind] = (out.shadowed_by_kind[kind] ?? 0) + 1;
        if (out.shadowed_examples.length < 8) out.shadowed_examples.push(id);
      } else {
        out.indexed += 1;
      }
      if (PAGE.test(id)) {
        out.page_anchors += 1;
        if (block && lines[block.position.start.line].trim() === CARRIER) out.page_anchor_on_carrier += 1;
        else if (block && block.position.end.line < i) {
          out.page_anchor_on_previous_block += 1;
          if (out.page_examples.length < 5) out.page_examples.push(id);
        }
      }
    });
  }
  // The links a reader follows into those anchors, from every note.
  out.links_to_dropped_ids = 0;
  out.links_to_page_anchors = 0;
  out.dropped_by_kind = {};
  for (const file of app.vault.getMarkdownFiles()) {
    for (const link of [...(B.fileCache(file).links ?? []), ...(B.fileCache(file).frontmatterLinks ?? [])]) {
      const id = decodeURI(link.link).split('#^')[1];
      if (!id) continue;
      const dest = app.metadataCache.getFirstLinkpathDest(decodeURI(link.link).split('#')[0], file.path);
      if (!dest) continue;
      if (!B.fileCache(dest).blocks?.[id.toLowerCase()]) {
        const kind = id.match(/^[a-z]+/)?.[0] ?? 'other';
        out.links_to_dropped_ids += 1;
        out.dropped_by_kind[kind] = (out.dropped_by_kind[kind] ?? 0) + 1;
      } else if (PAGE.test(id)) {
        out.links_to_page_anchors += 1;
      }
    }
  }
  return out;
}
