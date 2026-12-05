// Summary phase: compare the app's verdicts with the recorded checklist verdicts and the planted
// failures with what each must get; print the committed verdict file. It holds counts, anchors,
// labels, and redacted paths, never the book's text; full evidence stays beside the run.
// Usage: node summarize.mjs <out-dir> > obsidian-harness-verdicts.json
import fs from 'node:fs';
import path from 'node:path';

const CHECKLISTS = { app: 'obsidian-app-checklist.json', view: 'ontology-view-checklist.json' };
const METHOD = 'Each item ran in the pinned Obsidian on a hardlinked copy of the vault, read-only but for its own .obsidian/, '
  + 'in a container with --network none under Xvfb, driven over the DevTools protocol. A verdict comes from the app\'s own state: '
  + 'the metadata cache\'s links and block anchors, the reading view\'s rendered sections (MathJax output, tables, loaded images), '
  + 'the workspace after a link is followed (the PDF viewer\'s page, the image view, the flashed anchor), the graph renderer, '
  + 'the Bases controller, and each plugin\'s loaded model, validation result, or index.';

// Note and concept file names carry the book's titles and terms: keep only their numbers.
function redact(value) {
  if (typeof value === 'string') {
    return value
      .replace(/(content\/\d{4})_[^\s#"]*/g, '$1_...')
      .replace(/(^|\/)(concepts)\/[^\s#"]+/g, '$1$2/...')
      .replace(/(assets\/)[^/\s"]+\/([^/\s"]+)/g, '$1.../$2')
      .replace(/(source\/)[^/\s"]+\.pdf/g, '$1<scan>.pdf');
  }
  if (Array.isArray(value)) return value.map(redact);
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, redact(v)]));
  return value;
}

function itemRow(result, recorded) {
  const row = { id: result.id, kind: result.kind, recorded: recorded ?? null, app: result.verdict };
  if (recorded) row.agrees = recorded === result.verdict;
  row.evidence = redact(result.evidence ?? {});
  if (result.screenshot) row.screenshot = true;
  return row;
}

function sessionRow(session, plan) {
  const spec = plan.sessions.find((s) => s.name === session.name);
  return redact({
    name: session.name, plant: Boolean(spec?.plant), digests: spec?.digests ?? null,
    obsidian_version: session.obsidian_version ?? null, plugins: session.plugins ?? {},
    index_ms: session.index_ms ?? null, ms: session.ms, error: session.error ?? null,
    // Obsidian probes case sensitivity by writing .OBSIDIANTEST; the vault is read-only by design.
    console_errors: (session.console_errors ?? []).filter((c) => !/EROFS.*\.OBSIDIANTEST/.test(c.text)).length,
    network_refused: session.network_refused,
    anchor_audit: session.anchor_audit ?? null,
  });
}

function main() {
  const out = path.resolve(process.argv[2]);
  const read = (file) => JSON.parse(fs.readFileSync(file, 'utf8'));
  const plan = read(path.join(out, 'plan.json'));
  const results = read(path.join(out, 'results.json'));
  const lists = Object.fromEntries(Object.entries(CHECKLISTS).map(([k, f]) => [k, read(path.join('/samples', f))]));
  const recorded = (list, id) => lists[list].items.find((i) => i.id === id)?.verdict;
  const rows = { app: [], view: [], plants: [] };
  for (const session of results.sessions) {
    const spec = plan.sessions.find((s) => s.name === session.name);
    for (const result of session.items) {
      const item = spec.items.find((i) => i.id === result.id);
      if (spec.plant) {
        // A planted failure counts only with the evidence its plant produces, not for another reason.
        const because = !item.reason || JSON.stringify(result.evidence ?? {}).includes(item.reason);
        rows.plants.push({ ...itemRow(result), plant: item.plant ?? null, expect: item.expect, caught: result.verdict === item.expect && because });
      } else {
        rows[item.checklist].push({ session: session.name, ...itemRow(result, recorded(item.checklist, item.id)) });
      }
    }
  }
  const checked = [...rows.app, ...rows.view];
  const summary = {
    items_checked: checked.length,
    agree: checked.filter((r) => r.agrees).length,
    disagree: checked.filter((r) => r.agrees === false).map((r) => `${r.id}: recorded ${r.recorded}, app ${r.app}`),
    not_app_checkable: plan.unchecked,
    plants: rows.plants.length,
    plants_as_expected: rows.plants.filter((r) => r.caught).length,
    planted_failures_reported: rows.plants.filter((r) => r.expect === 'fail' && r.caught).map((r) => r.plant),
  };
  const document = {
    harness: {
      obsidian: plan.pins.obsidian.version,
      plugins: Object.fromEntries(Object.entries(plan.pins.plugins).map(([id, p]) => [id, p.version])),
      engines: { 'open-ontologies': plan.pins.engines['open-ontologies'].version },
      network: 'none (container --network none; the app\'s update check is refused)',
      started: results.started, finished: results.finished ?? null,
      reviewer: 'agent, through the app (scripts/obsidian-harness)',
      method: METHOD,
    },
    checklists: {
      [CHECKLISTS.app]: { recorded_digest: lists.app.vault_digest, items: rows.app },
      [CHECKLISTS.view]: { recorded_digests: lists.view.vault_digests, items: rows.view },
    },
    plants: rows.plants,
    summary,
    sessions: results.sessions.map((s) => sessionRow(s, plan)),
  };
  process.stdout.write(`${JSON.stringify(document, null, 2)}\n`);
}

main();
