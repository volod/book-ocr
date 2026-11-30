"use strict";

// The flow view: the whole pilot as one continuous document with page breaks. Each item opens its
// scan crops; move, split, join, and edit change the page's items, and each page is saved and
// accepted on its own revision history. Shares byId, api, state, and option with worksheet.js.

const flow = {pages: [], open: false};
const element = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
const button = (text, handler, title = "") =>
  element("button", {type: "button", textContent: text, title, onclick: handler});
const FLOW_KINDS = ["passage", "heading", "list", "formula", "table", "figure", "caption",
  "footnote", "aside", "furniture", "marker"];

function flowMessage(text, error = false) {
  byId("flow-message").textContent = text;
  byId("flow-message").classList.toggle("error", error);
}

function flowProgress() {
  const done = flow.pages.filter(entry => entry.accepted && !entry.dirty).length;
  byId("flow-progress").textContent = done + "/" + flow.pages.length + " pages accepted";
}

async function openFlow() {
  if (state.dirty) await save(false);
  const loaded = [];
  for (const row of state.pages) {
    const result = await api("/api/page/" + row.id);
    loaded.push({
      row, page: result.page, version: result.version, accepted: result.accepted, dirty: false,
      flags: new Map(result.flags.map(flag => [flag.block_id, flag.flags])),
      agent: result.agent, tableEdits: result.page.table_edits ?? {}
    });
    delete result.page.table_edits;
  }
  flow.pages = loaded;
  byId("flow-reviewer").value = localStorage.getItem("pilot-reviewer") || "";
  renderFlow();
}

function renderFlow() {
  byId("flow-doc").replaceChildren(...flow.pages.map(flowPage));
  flowProgress();
}

function rerender(entry) {
  const index = flow.pages.indexOf(entry);
  byId("flow-doc").children[index].replaceWith(flowPage(entry));
  flowProgress();
}

function touch(entry) {
  entry.dirty = true;
  rerender(entry);
}

function flowPage(entry) {
  const {row, page} = entry;
  const head = element("div", {className: "flow-page-head"},
    element("h2", {textContent: "PDF " + row.number + " / " + row.page_class.replaceAll("_", " ")}),
    element("span", {textContent: (entry.dirty ? "Unsaved changes" :
      (entry.accepted ? "Accepted" : "Pending")) + " / revision " + entry.version}),
    folioField(entry), agentLine(entry, [null]),
    ...(entry.agent?.missing.length ? [element("span", {
      className: "verdict", textContent: entry.agent.missing.length + " unchecked fields"
    })] : []),
    button("Open page view", () => openPageView(state.pages.indexOf(row))),
    button("Save page", () => flowSave(entry, false)),
    button("Accept page", () => flowSave(entry, true)));
  head.querySelector("button:last-child").className = "accept";
  const section = element("section", {className: "flow-page"}, head);
  const retired = entry.agent?.retired ?? [];
  if (retired.length) section.append(element("details", {className: "retired-items"},
    element("summary", {textContent: retired.length + " removed or joined items"}),
    agentLine(entry, retired, true)));
  if (!page.items) {
    section.append(element("p", {className: "hint",
      textContent: "This page lists blocks without a flow. Edit it in the page view."}));
    return section;
  }
  page.items.forEach((item, index) => section.append(flowItem(entry, item, index)));
  section.append(element("hr", {className: "page-break", title: "Page break"}));
  return section;
}

function folioField(entry) {
  const input = element("input", {value: entry.page.printed_page ?? "", placeholder: "unnumbered"});
  input.addEventListener("change", () => {
    entry.page.printed_page = input.value.trim() || null;
    touch(entry);
  });
  return element("label", {className: "inline"}, "Printed page ", input);
}

function agentLine(entry, ids, retired = false) {
  const verdicts = (entry.agent?.verdicts ?? []).filter(v => ids.includes(v.item_id));
  const line = element("span", {className: "agent"});
  if (!entry.agent) return line;
  for (const verdict of verdicts) line.append(verdictLabel(entry, verdict, retired));
  return line;
}

function verdictLabel(entry, verdict, retired) {
  const textContent = (retired ? verdict.item_id + " " : "") +
    verdict.field + ": " + verdict.verdict + (verdict.reason ? " - " + verdict.reason : "");
  const className = "verdict " + verdict.verdict;
  return verdict.evidence
    ? element("details", {className}, element("summary", {textContent}),
      scanCrop(entry, verdict.evidence, "Scan evidence"))
    : element("span", {className, textContent});
}

function flowItem(entry, item, index) {
  const items = entry.page.items;
  const kind = element("select", {}, ...FLOW_KINDS.map(name => option(name, name)));
  kind.value = item.kind;
  kind.addEventListener("change", () => { item.kind = kind.value; touch(entry); });
  const notes = item.blocks.flatMap(block => entry.flags.get(block.block_id) ?? []);
  const scans = element("div", {className: "crops", hidden: item.kind !== "figure"});
  const tools = element("div", {className: "item-tools"}, kind,
    button("Up", () => moveItem(entry, index, -1), "Move this item up"),
    button("Down", () => moveItem(entry, index, 1), "Move this item down"),
    button("Join next", () => joinItem(entry, index), "Join the next item into this one"),
    button("Scan", () => { scans.hidden = !scans.hidden; }, "Show the scan of each fragment"),
    agentLine(entry, [item.item_id]));
  tools.children[1].disabled = index === 0;
  tools.children[2].disabled = tools.children[3].disabled = index === items.length - 1;
  const article = element("article", {className: "flow-item " + item.kind}, tools);
  if (notes.length) article.append(element("ul", {className: "notes"},
    ...notes.map(text => element("li", {textContent: text}))));
  item.blocks.forEach((block, at) => {
    if (at) article.append(button("Split here", () => splitItem(entry, index, at),
      "Start a new item at this fragment"));
    article.append(fragmentField(entry, block));
    scans.append(scanCrop(entry, block.region, block.block_id));
  });
  article.append(scans);
  return article;
}

function fragmentField(entry, block) {
  const field = (value, rows, store) => {
    const area = element("textarea", {value: value ?? "", rows, spellcheck: false});
    area.addEventListener("input", () => { store(area.value); entry.dirty = true; flowProgress(); });
    area.addEventListener("change", () => rerender(entry));
    return area;
  };
  const wrap = element("div", {className: "fragment", title: block.kind + " " + block.block_id});
  if (block.kind === "formula") {
    wrap.append(field(block.latex, 2, value => { block.latex = value || null; }));
  } else if (block.kind === "table") {
    const draft = entry.tableEdits[block.block_id] ?? JSON.stringify(block.table?.rows ?? []);
    wrap.append(field(draft, 3, value => { entry.tableEdits[block.block_id] = value; }));
  } else if (block.kind !== "figure") {
    const lines = Math.max(1, Math.ceil((block.text || "").length / 90));
    wrap.append(field(block.text, lines, value => { block.text = value; }));
  } else {
    const captions = entry.page.items.flatMap(item => item.blocks)
      .filter(other => other.kind === "caption");
    const link = element("select", {}, option("", "No linked caption"),
      ...captions.map(other => option(other.block_id, other.text.slice(0, 80))));
    link.value = block.caption_id ?? "";
    link.addEventListener("change", () => { block.caption_id = link.value || null; touch(entry); });
    wrap.append(element("label", {className: "inline"}, "Caption ", link));
  }
  return wrap;
}

function scanCrop(entry, {x0, y0, x1, y1}, title) {
  const width = Math.min(640, Math.max(1, x1 - x0));
  const scale = width / Math.max(1, x1 - x0);
  const view = element("div", {className: "crop", title});
  Object.assign(view.style, {
    width: width + "px", height: Math.max(1, (y1 - y0) * scale) + "px",
    backgroundImage: "url(/scan/" + entry.row.id + ")",
    backgroundSize: entry.page.width * scale + "px " + entry.page.height * scale + "px",
    backgroundPosition: -x0 * scale + "px " + -y0 * scale + "px"
  });
  view.classList.toggle("inverted", entry.row.orientation === 180);
  return view;
}

function moveItem(entry, index, step) {
  const items = entry.page.items;
  const [item] = items.splice(index, 1);
  items.splice(index + step, 0, item);
  touch(entry);
}

function joinItem(entry, index) {
  const items = entry.page.items;
  const [next] = items.splice(index + 1, 1);
  items[index].blocks.push(...next.blocks);
  touch(entry);
}

function splitItem(entry, index, at) {
  const item = entry.page.items[index];
  const tail = item.blocks.splice(at);
  const lead = ITEM_KIND[tail[0].kind] ?? "aside";
  const kind = ASSET_KINDS.includes(item.kind) || ASSET_KINDS.includes(lead) ? lead : item.kind;
  entry.page.items.splice(index + 1, 0, {item_id: newItemId(), kind, blocks: tail});
  touch(entry);
}

function flowPayload(entry, accept) {
  const page = structuredClone(entry.page);
  if (!accept && Object.keys(entry.tableEdits).length) page.table_edits = entry.tableEdits;
  if (accept) for (const block of blocksOf(page).filter(item => item.kind === "table")) {
    const edit = entry.tableEdits[block.block_id];
    if (edit === undefined) continue;
    try {
      block.table = {rows: JSON.parse(edit)};
    } catch {
      throw new Error("Invalid table rows JSON in block " + block.block_id + ".");
    }
  }
  return page;
}

async function flowSave(entry, accept) {
  try {
    const reviewer = byId("flow-reviewer").value.trim();
    if (accept && !confirm("Accept PDF " + entry.row.number + "? Confirm you read the whole " +
        "page against its scan: order, splits, joins, text, formulas, tables, figures, " +
        "captions, and the printed page.")) return;
    const result = await api("/api/page/" + entry.row.id, {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({page: flowPayload(entry, accept), reviewer, accept, base: entry.version})
    });
    entry.version = result.version;
    entry.accepted = entry.row.accepted = accept;
    entry.dirty = false;
    if (accept) entry.tableEdits = {};
    localStorage.setItem("pilot-reviewer", reviewer);
    rerender(entry);
    flowMessage((accept ? "Accepted" : "Saved") + " PDF " + entry.row.number + ".");
  } catch (error) {
    flowMessage(error.message, true);
  }
}

function setView(showFlow) {
  flow.open = showFlow;
  byId("flow-view").hidden = !showFlow;
  byId("workspace").hidden = showFlow;
  byId("show-flow").setAttribute("aria-pressed", showFlow);
  byId("show-page").setAttribute("aria-pressed", !showFlow);
  for (const id of ["previous", "next", "pending", "pages"]) byId(id).disabled = showFlow;
}

async function openPageView(index) {
  if (flow.pages.some(entry => entry.dirty) &&
      !confirm("Leave the flow view with unsaved pages? Their edits are discarded.")) return;
  setView(false);
  await action(() => load(index));
}

on("show-flow", "click", () => action(async () => {
  await openFlow();
  setView(true);
}));
on("show-page", "click", () => openPageView(Math.max(0, state.index)));
window.addEventListener("beforeunload", event => {
  if (flow.pages.some(entry => entry.dirty)) event.preventDefault();
});
