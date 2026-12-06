// Ontology view items: the profiles' properties, the plugins' own loaded state, and the corpus
// index. Installed in the Obsidian window as a script, after checks-vault.mjs (graphNodes).

const BASE_FILE = '_harness/concepts.base';
const CORPUS_INDEX = 'index.md';
const PANEL_SETTLE_MS = 3000;
const ENGINE_TRIES = 120;
const REQUIRED_PROPERTIES = ['bocr_kind', 'bocr_concept_id', 'aliases'];

function conceptFile(id) {
  const B = window.__bocr;
  return app.vault.getMarkdownFiles().find((f) => B.fileCache(f).frontmatter?.bocr_concept_id === id) ?? null;
}

function sampled(item) {
  const file = conceptFile(item.concept_id);
  if (!file) throw new Error(`no concept note carries ${item.concept_id}`);
  return file;
}

export async function viewConceptNote(item) {
  const B = window.__bocr;
  const file = sampled(item);
  await B.openPreview(file);
  await B.wait(800);
  const shown = [...app.workspace.activeLeaf.view.contentEl.querySelectorAll('.metadata-property[data-property-key]')]
    .map((el) => el.getAttribute('data-property-key'));
  const missing = REQUIRED_PROPERTIES.filter((key) => !shown.includes(key));
  const nested = Object.entries(B.fileCache(file).frontmatter ?? {})
    .filter(([, v]) => v && typeof v === 'object' && !Array.isArray(v)).map(([k]) => k);
  const links = [...(B.fileCache(file).frontmatterLinks ?? []), ...(B.fileCache(file).links ?? [])]
    .map((l) => ({ link: l.link, ...B.resolve(l.link, file.path) }));
  const evidence = links.find((l) => l.subpath.startsWith('#^'));
  const followed = evidence ? await B.follow(evidence.link, file.path) : null;
  const ok = !missing.length && !nested.length && evidence?.anchorOk && followed.file === evidence.dest && followed.flashed > 0
    && followed.page_anchor_lands_on_page !== false;
  return {
    verdict: ok ? 'pass' : 'fail',
    evidence: { properties_shown: shown, missing, nested, links: links.length, unresolved: links.filter((l) => !l.dest || l.anchorOk === false).length, followed },
    screenshot: true,
  };
}

export async function viewGraph() {
  const graph = await graphNodes();
  const files = graph.nodes.filter((n) => !n.type);
  const content = (p) => p.startsWith('content/');
  const concepts = files.filter((n) => n.id.startsWith('concepts/'));
  const linking = concepts.filter((n) => n.out.some(content));
  const indexOnly = linking.filter((n) => n.out.filter(content).every((p) => /_index_/.test(p)));
  return {
    verdict: concepts.length && linking.length === concepts.length ? 'pass' : 'fail',
    evidence: { filter: graph.search, concept_nodes: concepts.length, linking_content: linking.length, linking_only_index_pages: indexOnly.length },
    screenshot: true,
  };
}

export async function viewBases() {
  const B = window.__bocr;
  const file = app.vault.getAbstractFileByPath(BASE_FILE);
  if (!file) return { verdict: 'fail', evidence: { error: `no ${BASE_FILE}` } };
  const leaf = app.workspace.getLeaf(true);
  await leaf.openFile(file);
  let results = 0;
  for (let i = 0; i < 60; i += 1) {
    await B.wait(500);
    const size = leaf.view.controller?.results?.size ?? leaf.view.controller?.results?.length ?? 0;
    if (size && size === results) break;
    results = size;
  }
  const concepts = app.vault.getMarkdownFiles().filter((f) => B.fileCache(f).frontmatter?.bocr_kind === 'concept').length;
  const errors = leaf.view.controller?.errors?.length ?? 0;
  const header = leaf.view.contentEl.innerText.match(/([\d,]+) results?/)?.[1] ?? null;
  return {
    verdict: results && results === concepts && !errors ? 'pass' : 'fail',
    evidence: { results, results_header: header, concept_notes: concepts, errors },
    screenshot: true,
  };
}

function reachable(model) {
  const seen = new Set();
  const walk = (tag) => {
    if (seen.has(tag)) return;
    seen.add(tag);
    for (const child of model.children.get(tag) ?? []) walk(child);
  };
  model.roots.forEach(walk);
  return seen.size;
}

export async function viewDictionary() {
  const B = window.__bocr;
  const plugin = app.plugins.plugins['tag-ontology'];
  await app.commands.executeCommandById('tag-ontology:open-graph');
  await B.wait(PANEL_SETTLE_MS);
  const model = plugin.model;
  const evidence = {
    dictionary: plugin.dictionaryPath, found: plugin.dictionaryFound, error: plugin.error ? String(plugin.error) : null,
    entries: model?.entries?.size ?? 0, roots: model?.roots ?? [], reachable: model ? reachable(model) : 0,
    unregistered: model?.unregistered?.size ?? 0, notices: B.notices(),
  };
  const ok = evidence.found && !evidence.error && evidence.entries && evidence.reachable === evidence.entries;
  return { verdict: ok ? 'pass' : 'fail', evidence, screenshot: true };
}

export async function viewConceptTags(item) {
  const plugin = app.plugins.plugins['tag-ontology'];
  const file = sampled(item);
  const tags = plugin.model?.noteTags?.get(file.path) ?? [];
  const placed = [...tags].map((tag) => {
    const parents = plugin.model.entries.get(tag)?.broader ?? [];
    return { tag, parents, under_parent: parents.some((p) => (plugin.model.children.get(p) ?? []).includes(tag)) };
  });
  return { verdict: placed.length && placed.every((p) => p.under_parent) ? 'pass' : 'fail', evidence: { tags: placed } };
}

function validationResult(items) {
  const message = items?.[0]?.message ?? '';
  try {
    return JSON.parse(message.replace(/^onto_validate: /, ''));
  } catch {
    return { raw: message.slice(0, 300) };
  }
}

export async function viewTurtle() {
  const B = window.__bocr;
  const plugin = app.plugins.plugins['open-ontologies'];
  const leafItems = () => app.workspace.getLeavesOfType('oo-validation')[0]?.view?.items;
  // The command's own path; Obsidian cannot make a .ttl file the active file.
  plugin.tool('onto_validate', { input: plugin.fullPath('ontology/book.ttl') });
  for (let i = 0; i < ENGINE_TRIES && !leafItems()?.length; i += 1) await B.wait(500);
  const result = validationResult(leafItems());
  const ok = result.valid === true && !(result.errors ?? []).length;
  return {
    verdict: ok ? 'pass' : 'fail',
    evidence: { valid: result.valid ?? null, triples: result.triple_count ?? null, errors: result.errors ?? [], engine: plugin.manager.recentLog?.().find((l) => /ready on port/.test(l)) ?? null, notices: B.notices() },
    screenshot: true,
  };
}

export async function viewTypedLinks(item) {
  const plugin = app.plugins.plugins['open-ontologies'];
  const file = sampled(item);
  const notes = await plugin.buildNoteInputs();
  const fields = notes.flatMap((n) => n.inlineFields.map((f) => ({ ...f, from: n.path })));
  const resolved = fields.filter((f) => app.vault.getAbstractFileByPath(f.target));
  const mine = fields.filter((f) => f.from === file.path);
  const typeLink = notes.find((n) => n.path === file.path)?.frontmatter?.type ?? null;
  const typeTarget = typeof typeLink === 'string' ? app.metadataCache.getFirstLinkpathDest(typeLink.replace(/^\[\[|\]\]$/g, ''), file.path)?.path ?? null : null;
  let loaded = null;
  try {
    loaded = JSON.parse(await plugin.syncVault(true)).triples_loaded ?? null;
  } catch (error) {
    loaded = `error: ${error}`;
  }
  const ok = resolved.length === fields.length && typeTarget && typeof loaded === 'number';
  return {
    verdict: ok ? 'pass' : 'fail',
    evidence: { note_fields: mine.length, vault_fields: fields.length, resolved: resolved.length, type_target: typeTarget, vault_triples_loaded: loaded },
  };
}

export async function viewClasses(item) {
  const B = window.__bocr;
  const plugin = app.plugins.plugins['ontomark'];
  await plugin.ready;
  const entities = await plugin.api.entities();
  const counts = {};
  for (const e of entities) counts[e.kind] = (counts[e.kind] ?? 0) + 1;
  const file = sampled(item);
  const mine = entities.find((e) => e.path === file.path);
  await app.commands.executeCommandById('ontomark:open-panel');
  await B.wait(PANEL_SETTLE_MS);
  const panel = app.workspace.getLeavesOfType('ontomark-entities')[0]?.view?.contentEl.innerText ?? '';
  const listed = panel.match(/Classes \((\d+)\)/)?.[1] ?? null;
  const concepts = entities.filter((e) => e.path?.startsWith('concepts/') && e.kind === 'class').length;
  return {
    verdict: mine && concepts && listed ? 'pass' : 'fail',
    evidence: { by_kind: counts, concept_classes: concepts, panel_classes: listed ? Number(listed) : null, sampled_kind: mine?.kind ?? null },
    screenshot: true,
  };
}

// A relation property is a front-matter list of links. Obsidian links only quoted entries; an
// unquoted [[x]] parses as a nested list, which neither the graph nor backlinks see.
function relationLinks(file) {
  const B = window.__bocr;
  const cache = B.fileCache(file);
  const linked = new Set((cache.frontmatterLinks ?? []).map((l) => l.key));
  const out = [];
  for (const [key, value] of Object.entries(cache.frontmatter ?? {})) {
    if (!Array.isArray(value) || ['evidence', 'aliases', 'tags'].includes(key)) continue;
    value.forEach((entry, i) => {
      const unquoted = Array.isArray(entry);
      if (!unquoted && !(typeof entry === 'string' && entry.startsWith('[['))) return;
      const link = (cache.frontmatterLinks ?? []).find((l) => l.key === `${key}.${i}`);
      const dest = link ? app.metadataCache.getFirstLinkpathDest(link.link, file.path)?.path ?? null : null;
      out.push({ key, unquoted, linked: linked.has(`${key}.${i}`), dest });
    });
  }
  return out;
}

export async function viewLinks(item) {
  const plugin = app.plugins.plugins['ontomark'];
  await plugin.ready;
  const file = sampled(item);
  const mine = relationLinks(file);
  const all = app.vault.getMarkdownFiles().flatMap(relationLinks);
  const bad = (rows) => rows.filter((r) => r.unquoted || !r.linked || !r.dest);
  const entity = await plugin.api.entityForPath(file.path);
  return {
    verdict: !bad(mine).length && !bad(all).length ? 'pass' : 'fail',
    evidence: { note_relations: mine.length, note_bad: bad(mine).map((r) => r.key), vault_relations: all.length, vault_bad: bad(all).length, ontomark_parents: entity?.parents?.length ?? null },
  };
}

export async function viewHubs() {
  const B = window.__bocr;
  const index = app.vault.getAbstractFileByPath(CORPUS_INDEX);
  if (!index) return { verdict: 'fail', evidence: { error: 'no corpus index' } };
  const links = (B.fileCache(index).links ?? []).map((l) => ({ link: l.link, ...B.resolve(l.link, CORPUS_INDEX) }));
  const books = links.filter((l) => (l.dest ?? l.linkpath).startsWith('books/'));
  const hubs = links.filter((l) => l.dest && !l.dest.startsWith('books/') && l.dest.endsWith('.md'));
  const hubMembers = hubs.map((h) => (B.fileCache(app.vault.getAbstractFileByPath(h.dest)).links ?? []).length);
  const opened = books.length ? await B.follow(books[0].link, CORPUS_INDEX) : null;
  const ok = books.length && books.every((b) => b.dest) && hubMembers.every((n) => n > 0) && opened?.file === books[0].dest;
  return { verdict: ok ? 'pass' : 'fail', evidence: { book_links: books.length, unresolved: links.filter((l) => !l.dest).length, hubs: hubs.length, hub_members: hubMembers, opened } };
}
