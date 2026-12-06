// Helpers installed once in the Obsidian window as window.__bocr. Every check reads the app's
// own state through them: the metadata cache, link resolution, and the rendered reading view.
export function installHelpers() {
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const PAGE_ANCHOR = /^p\d{4}(-note-\d+)?$/;
  const RENDER_TRIES = 40;
  const CARRIER = '<div></div>';

  const fileCache = (file) => app.metadataCache.getFileCache(file) ?? {};

  function fileForAnchor(anchor) {
    const id = anchor.toLowerCase();
    const files = app.vault.getMarkdownFiles().filter((f) => fileCache(f).blocks?.[id]);
    return files.find((f) => f.path.startsWith('content/')) ?? files[0] ?? null;
  }

  // The line that carries ^id in the note's text: Obsidian files a block id on a line of its own
  // under the block before it, so the cache's position is not where the page starts.
  function idLine(lines, id) {
    return lines.findIndex((l) => l.trim() === `^${id}` || l.trimEnd().endsWith(` ^${id}`));
  }

  // The lines of one page in a note: from its page anchor's line to the next page anchor's line.
  async function segment(file, anchor) {
    const lines = (await app.vault.cachedRead(file)).split('\n');
    const start = idLine(lines, anchor);
    const next = lines.findIndex((l, i) => i > start && /^\^p\d{4}(-note-\d+)?$/.test(l.trim()));
    return { start, end: next < 0 ? lines.length : next, lines };
  }

  // Where the app files an anchor: the block Obsidian attaches it to, against its own line.
  async function placement(file, id) {
    const lines = (await app.vault.cachedRead(file)).split('\n');
    const block = fileCache(file).blocks?.[id.toLowerCase()];
    const line = idLine(lines, id);
    if (!block) return { anchor_line: line, block: null };
    const own = block.position.start.line <= line && line <= block.position.end.line;
    // The renderer's carrier: an empty block written just before a page's first block.
    const onCarrier = lines[block.position.start.line].trim() === CARRIER;
    return { anchor_line: line, block_start: block.position.start.line, block_end: block.position.end.line, on_own_block: own, on_carrier: onCarrier };
  }

  async function openPreview(file, subpath) {
    const leaf = app.workspace.getLeaf(false);
    await leaf.openFile(file, { active: true, state: { mode: 'preview' }, eState: subpath ? { subpath } : {} });
    await wait(800);
    return leaf.view;
  }

  // The sections the reading view renders for a line range, scrolled into view until rendered,
  // so math, tables, and embeds are what the app draws.
  async function renderedRange(view, range) {
    const renderer = view.previewMode.renderer;
    for (let tries = 0; tries < RENDER_TRIES; tries += 1) {
      const picked = renderer.sections.filter((s) => s.html !== '' && s.end.line >= range.start && s.start.line < range.end);
      const pending = picked.filter((s) => !s.rendered);
      if (picked.length && !pending.length) {
        await mathSettled(picked.map((s) => s.el));
        return picked.map((s) => s.el);
      }
      view.previewMode.applyScroll((pending[0] ?? picked[0])?.start.line ?? range.start);
      await wait(250);
    }
    throw new Error(`lines ${range.start}-${range.end} did not render`);
  }

  async function mathSettled(els) {
    let last = -1;
    for (let tries = 0; tries < 20; tries += 1) {
      const count = els.reduce((n, el) => n + el.querySelectorAll('mjx-container').length, 0);
      if (count === last) return;
      last = count;
      await wait(150);
    }
  }

  // Bring a rendered section on screen: the reading view detaches sections scrolled away.
  async function reveal(view, el) {
    const section = view.previewMode.renderer.sections.find((s) => s.el === el);
    for (let tries = 0; tries < 20; tries += 1) {
      if (el.isConnected && el.getBoundingClientRect().height > 0) return true;
      if (section) view.previewMode.applyScroll(section.start.line);
      await wait(150);
    }
    return false;
  }

  // Every (note, anchor) that opens a PDF page: the page's own anchor and its -note-N variants.
  function pageAnchors(pdfPage) {
    const id = new RegExp(`^p${String(pdfPage).padStart(4, '0')}(-note-\\d+)?$`);
    return app.vault.getMarkdownFiles().filter((f) => f.path.startsWith('content/'))
      .flatMap((f) => Object.keys(fileCache(f).blocks ?? {}).filter((k) => id.test(k)).map((anchor) => ({ file: f, anchor })))
      .sort((a, b) => a.file.path.localeCompare(b.file.path));
  }

  function linksIn(file, range) {
    const cache = fileCache(file);
    const inRange = (l) => l.position.start.line >= range.start && l.position.start.line < range.end;
    return [...(cache.links ?? []), ...(cache.embeds ?? [])].filter(inRange);
  }

  // Resolve a link as Obsidian does, and check the block or heading its subpath names.
  function resolve(linktext, sourcePath) {
    const decoded = decodeURI(linktext);
    const hash = decoded.indexOf('#');
    const linkpath = hash < 0 ? decoded : decoded.slice(0, hash);
    const subpath = hash < 0 ? '' : decoded.slice(hash);
    const dest = linkpath ? app.metadataCache.getFirstLinkpathDest(linkpath, sourcePath) : app.vault.getAbstractFileByPath(sourcePath);
    const out = { linkpath, subpath, dest: dest?.path ?? null, anchorOk: null };
    if (dest && subpath.startsWith('#^')) out.anchorOk = Boolean(fileCache(dest).blocks?.[subpath.slice(2).toLowerCase()]);
    else if (dest && subpath && !subpath.startsWith('#page=')) {
      out.anchorOk = (fileCache(dest).headings ?? []).some((h) => h.heading === subpath.slice(1));
    }
    return out;
  }

  // Follow a link as a click does; report the file the workspace shows and the flashed block.
  async function follow(linktext, sourcePath) {
    await app.workspace.openLinkText(linktext, sourcePath, false);
    await wait(1200);
    const view = app.workspace.activeLeaf.view;
    const flash = view.contentEl.querySelector('.is-flashing, .mod-flashing');
    const section = flash && view.previewMode?.renderer?.getSectionForElement?.(flash);
    const out = {
      viewType: view.getViewType(),
      file: view.file?.path ?? null,
      flashed: view.contentEl.querySelectorAll('.is-flashing, .mod-flashing').length,
      flashed_lines: section ? [section.start.line, section.end.line] : null,
    };
    const id = decodeURI(linktext).split('#^')[1];
    if (id && PAGE_ANCHOR.test(id) && view.file) {
      // A page anchor opens its page: Obsidian must file it on the carrier just before the page,
      // or on a block of the page itself, not on the previous page's last block.
      const where = await placement(view.file, id);
      out.anchor_line = where.anchor_line;
      out.anchor_on_carrier = where.on_carrier;
      out.page_anchor_lands_on_page = section ? where.on_carrier || section.start.line > where.anchor_line : null;
      out.first_visible_line = firstVisibleLine(view);
    }
    return out;
  }

  // The first line the reader sees at the top of the reading view.
  function firstVisibleLine(view) {
    const top = view.previewMode.containerEl.getBoundingClientRect().top + 1;
    const shown = view.previewMode.renderer.sections.find((s) => s.el?.isConnected && s.html !== ''
      && s.el.getBoundingClientRect().height > 0 && s.el.getBoundingClientRect().bottom > top);
    return shown ? shown.start.line : null;
  }

  function notices() {
    return [...document.querySelectorAll('.notice')].map((n) => n.innerText.slice(0, 300));
  }

  // MathJax CHTML draws glyphs from class names (mjx-c28 is '('); decode a label back to text.
  function mathText(el) {
    return [...el.querySelectorAll('mjx-c')].map((c) => {
      const code = [...c.classList].find((k) => /^mjx-c[0-9A-F]+$/i.test(k));
      return code ? String.fromCodePoint(parseInt(code.slice(5), 16)) : '';
    }).join('');
  }

  window.__bocr = {
    wait, fileCache, fileForAnchor, segment, placement, openPreview, reveal, pageAnchors, renderedRange, linksIn, resolve, follow,
    notices, mathText,
  };
  return true;
}
