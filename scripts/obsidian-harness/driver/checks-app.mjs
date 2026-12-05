// App checklist items, one function per kind. Each runs in the Obsidian window, reads what the
// app resolved and rendered, and returns { verdict, evidence }; evidence holds counts, anchors,
// labels, and paths, never the book's text.

const PDF_PAGE_TIMEOUT_MS = 60_000;

async function pageOf(item) {
  const B = window.__bocr;
  const file = item.file ? app.vault.getAbstractFileByPath(item.file) : B.fileForAnchor(item.anchor);
  if (!file) return { error: `no note holds ^${item.anchor}` };
  const range = await B.segment(file, item.anchor);
  if (range.start < 0) return { error: `^${item.anchor} has no line of its own` };
  const view = await B.openPreview(file, `#^${item.anchor}`);
  const els = await B.renderedRange(view, range);
  const text = range.lines.slice(range.start, range.end).join('\n');
  delete range.lines;
  return { B, file, range, view, els, text };
}

async function mathIn(page) {
  const B = window.__bocr;
  for (const el of page.els.filter((e) => e.querySelector('mjx-container'))) await B.reveal(page.view, el);
  const els = page.els;
  return els.flatMap((el) => [...el.querySelectorAll('mjx-container')]).map((m) => ({
    display: m.getAttribute('display') === 'true',
    errors: m.querySelectorAll('mjx-merror').length,
    labels: [...m.querySelectorAll('mjx-labels')].map(B.mathText),
    width: Math.round(m.getBoundingClientRect().width),
  }));
}

export async function displayMath(item) {
  const page = await pageOf(item);
  if (page.error) return { verdict: 'fail', evidence: page };
  const math = await mathIn(page);
  const display = math.filter((m) => m.display);
  const tags = [...page.text.matchAll(/\\tag\{([^}]*)\}/g)].map((m) => `(${m[1]})`);
  const labels = display.flatMap((m) => m.labels);
  const missing = tags.filter((t) => !labels.includes(t));
  const errors = display.reduce((n, m) => n + m.errors, 0);
  const crops = page.els.flatMap((el) => [...el.querySelectorAll('img')])
    .filter((img) => /review\//.test(img.getAttribute('src') ?? '') || /review\//.test(img.closest('[src]')?.getAttribute('src') ?? ''));
  const verdict = display.length && !errors && !missing.length ? 'pass' : 'fail';
  return {
    verdict,
    evidence: { note: page.file.path, display: display.length, math_errors: errors, labels, source_tags: tags, missing_labels: missing, loaded_images: crops.length },
  };
}

export async function inlineMath(item) {
  const page = await pageOf(item);
  if (page.error) return { verdict: 'fail', evidence: page };
  const math = (await mathIn(page)).filter((m) => !m.display);
  const drawn = math.filter((m) => !m.errors && m.width > 0);
  const inSentence = page.els.flatMap((el) => [...el.querySelectorAll('p mjx-container')]).length;
  return {
    verdict: drawn.length && inSentence && math.every((m) => !m.errors) ? 'pass' : 'fail',
    evidence: { note: page.file.path, inline: math.length, drawn: drawn.length, in_paragraph: inSentence, math_errors: math.reduce((n, m) => n + m.errors, 0) },
  };
}

function tableShape(table) {
  const rows = [...table.querySelectorAll('tr')];
  const cells = [...table.querySelectorAll('td, th')];
  const spans = cells.filter((c) => Number(c.getAttribute('rowspan') ?? 1) > 1 || Number(c.getAttribute('colspan') ?? 1) > 1);
  const widths = rows.map((r) => [...r.children].reduce((n, c) => n + Number(c.getAttribute('colspan') ?? 1), 0));
  return { rows: rows.length, cells: cells.length, spans: spans.length, widths: [...new Set(widths)], height: Math.round(table.getBoundingClientRect().height) };
}

async function tablesIn(page) {
  const tables = [];
  for (const el of page.els.filter((e) => e.querySelector('table'))) {
    await page.B.reveal(page.view, el);
    tables.push(...[...el.querySelectorAll('table')].map(tableShape));
  }
  return tables;
}

export async function htmlTable(item) {
  const page = await pageOf(item);
  if (page.error) return { verdict: 'fail', evidence: page };
  const tables = await tablesIn(page);
  const sourceSpans = /(rowspan|colspan)=/.test(page.text);
  const ok = tables.some((t) => t.cells && t.height > 0 && (!sourceSpans || t.spans));
  return { verdict: ok ? 'pass' : 'fail', evidence: { note: page.file.path, tables } };
}

export async function markdownTable(item) {
  const page = await pageOf(item);
  if (page.error) return { verdict: 'fail', evidence: page };
  const tables = await tablesIn(page);
  const ok = tables.some((t) => t.rows > 1 && t.widths.length === 1 && t.height > 0);
  return { verdict: ok ? 'pass' : 'fail', evidence: { note: page.file.path, tables } };
}

export async function figureEmbed(item) {
  const page = await pageOf(item);
  if (page.error) return { verdict: 'fail', evidence: page };
  const images = [];
  for (const el of page.els) {
    for (const img of el.querySelectorAll('.internal-embed img, img')) {
      for (let i = 0; i < 20 && !img.complete; i += 1) await page.B.wait(100);
      const embed = img.closest('.internal-embed');
      images.push({ src: embed?.getAttribute('src') ?? null, width: img.naturalWidth, height: img.naturalHeight });
    }
  }
  const plain = page.text.replace(/\[([^\]]*)\]\([^)]*\)/g, '$1');
  const caption = plain.match(/^(Fig(?:ure|\.)\s*(?:[A-Z]-?)?\d[\w.-]*?)\.?\s/m)?.[1] ?? null;
  const shown = images.filter((i) => i.width > 0 && i.height > 0);
  return {
    verdict: shown.length && caption ? 'pass' : 'fail',
    evidence: { note: page.file.path, images, caption_label: caption },
  };
}

const PAGE_ANCHOR_LINK = /^#\^p\d{4}(-note-\d+)?$/;

export async function crossReference(item) {
  const page = await pageOf(item);
  if (page.error) return { verdict: 'fail', evidence: page };
  const refs = page.B.linksIn(page.file, page.range)
    .map((l) => ({ link: l.link, ...page.B.resolve(l.link, page.file.path) }))
    .filter((r) => r.subpath.startsWith('#^') && !PAGE_ANCHOR_LINK.test(r.subpath));
  const broken = refs.filter((r) => !r.dest || !r.anchorOk);
  let followed = null;
  if (refs.length) {
    const target = broken[0] ?? refs[0];
    followed = await page.B.follow(target.link, page.file.path);
    followed.subpath = target.subpath;
  }
  const landed = followed && followed.file === (broken[0] ?? refs[0]).dest && followed.flashed > 0;
  return {
    verdict: refs.length && !broken.length && landed ? 'pass' : 'fail',
    evidence: { note: page.file.path, references: refs.length, broken: broken.map((r) => r.subpath), followed },
  };
}

async function openPdfAt(link, sourcePath) {
  const B = window.__bocr;
  await app.workspace.openLinkText(link, sourcePath, false);
  const deadline = Date.now() + PDF_PAGE_TIMEOUT_MS;
  let state = {};
  while (Date.now() < deadline) {
    const view = app.workspace.activeLeaf.view;
    const viewer = view.viewer?.child?.pdfViewer?.pdfViewer;
    state = { viewType: view.getViewType(), file: view.file?.path ?? null, page: viewer?.currentPageNumber ?? null, pages: viewer?.pagesCount ?? 0 };
    const rendered = view.contentEl?.querySelector(`.page[data-page-number="${state.page}"] canvas`);
    if (state.pages && rendered) break;
    await B.wait(500);
  }
  await B.wait(1500);
  return state;
}

export async function pdfPageLink(item) {
  const B = window.__bocr;
  const file = item.file ? app.vault.getAbstractFileByPath(item.file) : B.fileForAnchor(item.anchor);
  if (!file) return { verdict: 'fail', evidence: { error: `no note holds ^${item.anchor}` } };
  const all = B.linksIn(file, { start: 0, end: Number.MAX_SAFE_INTEGER });
  const pdfLinks = all.filter((l) => new RegExp(`\\.pdf#page=${item.pdf_page}$`).test(decodeURI(l.link)));
  if (!pdfLinks.length) return { verdict: 'fail', evidence: { note: file.path, error: `no link to PDF page ${item.pdf_page}` } };
  const link = pdfLinks[0];
  const resolved = B.resolve(link.link, file.path);
  const opened = await openPdfAt(link.link, file.path);
  return {
    verdict: resolved.dest && opened.viewType === 'pdf' && opened.page === item.pdf_page ? 'pass' : 'fail',
    evidence: { note: file.path, label: link.displayText, target: resolved.dest, opened },
    screenshot: true,
  };
}

export async function pageFallback(item) {
  const B = window.__bocr;
  const file = item.file ? app.vault.getAbstractFileByPath(item.file) : B.fileForAnchor(item.anchor);
  if (!file) return { verdict: 'fail', evidence: { error: `no note holds ^${item.anchor}` } };
  const pattern = new RegExp(`source/pages/pdf${String(item.pdf_page).padStart(4, '0')}_[^/]*\\.png$`);
  const link = B.linksIn(file, { start: 0, end: Number.MAX_SAFE_INTEGER }).find((l) => pattern.test(decodeURI(l.link)));
  if (!link) return { verdict: 'fail', evidence: { note: file.path, error: 'no scan link for the page' } };
  const resolved = B.resolve(link.link, file.path);
  await app.workspace.openLinkText(link.link, file.path, false);
  let img = null;
  for (let i = 0; i < 40; i += 1) {
    img = app.workspace.activeLeaf.view.contentEl.querySelector('img');
    if (img?.complete && img.naturalWidth) break;
    await B.wait(250);
  }
  const view = app.workspace.activeLeaf.view;
  return {
    verdict: resolved.dest && view.getViewType() === 'image' && img?.naturalWidth ? 'pass' : 'fail',
    evidence: { note: file.path, label: link.displayText, target: resolved.dest, view: view.getViewType(), width: img?.naturalWidth ?? 0, height: img?.naturalHeight ?? 0 },
    screenshot: true,
  };
}

export async function formulaCrop(item) {
  const math = await displayMath(item);
  const page = await pageOf(item);
  const crops = [];
  for (const el of page.els) {
    for (const embed of el.querySelectorAll('.internal-embed')) {
      const src = embed.getAttribute('src') ?? '';
      if (!src.startsWith('review/') && !src.includes('/review/')) continue;
      const img = embed.querySelector('img');
      for (let i = 0; i < 20 && img && !img.complete; i += 1) await page.B.wait(100);
      crops.push({ src, width: img?.naturalWidth ?? 0, height: img?.naturalHeight ?? 0 });
    }
  }
  const shown = crops.filter((c) => c.width > 0);
  return {
    verdict: math.verdict === 'pass' && shown.length ? 'pass' : 'fail',
    evidence: { ...math.evidence, crops },
  };
}

// A checklist names a page by its anchor, and a re-render renumbers -note-N anchors. Try the
// named anchor first, then every note that opens the same PDF page; report which one answered.
export async function anchored(name, item) {
  const B = window.__bocr;
  const exact = B.fileForAnchor(item.anchor);
  const pdf = item.pdf_page ?? Number(item.anchor.match(/^p(\d{4})/)?.[1]);
  const others = B.pageAnchors(pdf).filter((c) => !(exact && c.file === exact && c.anchor === item.anchor));
  const candidates = exact ? [{ file: exact, anchor: item.anchor }, ...others] : others;
  const tried = [];
  let result = { verdict: 'fail', evidence: { error: `no note opens PDF page ${pdf}` } };
  for (const c of candidates) {
    result = await window.__bocrChecks[name]({ ...item, anchor: c.anchor, file: c.file.path });
    tried.push({ anchor: c.anchor, verdict: result.verdict });
    if (result.verdict === 'pass') break;
  }
  result.evidence = { ...result.evidence, anchor_used: tried.at(-1)?.anchor ?? null, rebound: !exact, candidates: tried };
  return result;
}

// Follow a link to a page anchor from another note, as an index locator or the page map does:
// the app must land on that page, not on the end of the page before it.
export async function pageAnchor(item) {
  const B = window.__bocr;
  const file = item.file ? app.vault.getAbstractFileByPath(item.file) : B.fileForAnchor(item.anchor);
  if (!file) return { verdict: 'fail', evidence: { error: `no note holds ^${item.anchor}` } };
  const from = app.vault.getMarkdownFiles().find((f) => f.path !== file.path) ?? file;
  await B.openPreview(from);
  const followed = await B.follow(`${file.path}#^${item.anchor}`, from.path);
  const ok = followed.file === file.path && followed.page_anchor_lands_on_page === true;
  return { verdict: ok ? 'pass' : 'fail', evidence: { note: file.path, followed }, screenshot: true };
}
