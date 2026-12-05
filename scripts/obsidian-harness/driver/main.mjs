// Check phase, inside the network-off container: open each planned vault in the pinned
// Obsidian, run its items through the app, and write results.json beside screenshots.
// Usage: node main.mjs <out-dir>   (reads <out-dir>/plan.json)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { installHelpers } from './page-helpers.mjs';
import { Session, sleep, startDisplay } from './session.mjs';
import { enablePlugins } from './vault-config.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CHECK_SOURCES = ['checks-app.mjs', 'checks-vault.mjs', 'checks-view.mjs'];
const PLUGIN_SETTLE_MS = 4000;

const APP_KINDS = {
  'pdf-page-link': 'pdfPageLink', 'display-math': 'displayMath', 'inline-math': 'inlineMath',
  'html-table': 'htmlTable', 'markdown-table': 'markdownTable', 'figure-embed': 'figureEmbed',
  'cross-reference': 'crossReference', navigation: 'navigation', contents: 'contents',
  'concept-note': 'conceptNote', 'graph-view': 'graphView', 'processing-report': 'processingReport',
  'page-fallback': 'pageFallback', 'formula-crop': 'formulaCrop', 'page-anchor': 'pageAnchor',
};
const VIEW_KINDS = {
  'concept-note': 'viewConceptNote', graph: 'viewGraph', bases: 'viewBases',
  dictionary: 'viewDictionary', 'concept-tags': 'viewConceptTags', turtle: 'viewTurtle',
  'typed-links': 'viewTypedLinks', classes: 'viewClasses', links: 'viewLinks', hubs: 'viewHubs',
};

function log(message) {
  process.stdout.write(`${new Date().toISOString()} ${message}\n`);
}

async function runItem(session, item, shots) {
  const fn = (item.checklist === 'app' ? APP_KINDS : VIEW_KINDS)[item.kind];
  const started = Date.now();
  let result;
  try {
    if (!fn) throw new Error(`no app check for kind ${item.kind}`);
    const call = item.anchor && item.checklist === 'app' ? `anchored(${JSON.stringify(fn)}, ` : `${fn}(`;
    result = await session.evalExpression(`window.__bocrChecks.${call}${JSON.stringify(item)})`);
  } catch (error) {
    result = { verdict: 'error', evidence: { error: String(error.message ?? error).slice(0, 500) } };
  }
  await sleep(300);
  result.screenshot = await session.screenshot(path.join(shots, `${item.id}.png`)).catch(() => null);
  return { id: item.id, kind: item.kind, ms: Date.now() - started, ...result };
}

async function runSession(plan, spec, out) {
  const session = new Session({
    obsidianDir: plan.obsidian_dir, vaultDir: spec.vault, homeDir: path.join(out, 'home', spec.name), log,
  });
  const started = Date.now();
  const record = { name: spec.name, vault_digests: spec.digests ?? null, items: [] };
  try {
    await session.open();
    record.obsidian_version = await session.eval(() => require('electron').ipcRenderer.sendSync('version'));
    record.plugins = await enablePlugins(session, spec.plugins);
    await sleep(spec.plugins.length ? PLUGIN_SETTLE_MS : 500);
    await session.eval(installHelpers);
    const sources = CHECK_SOURCES.map((name) => fs.readFileSync(path.join(HERE, name), 'utf8'));
    await session.install('__bocrChecks', sources);
    record.index_ms = Date.now() - started;
    record.anchor_audit = await session.evalExpression('window.__bocrChecks.anchorAudit()').catch((e) => ({ error: String(e) }));
    const shots = path.join(out, 'screenshots', spec.name);
    for (const item of spec.items) {
      const result = await runItem(session, item, shots);
      log(`${spec.name} ${item.id} ${item.kind}: ${result.verdict} (${result.ms} ms)`);
      record.items.push(result);
    }
  } catch (error) {
    record.error = String(error.message ?? error).slice(0, 1000);
    log(`${spec.name}: session failed: ${record.error}`);
  } finally {
    record.console_errors = (session.cdp?.console ?? []).filter((c) => ['error', 'exception'].includes(c.level));
    record.network_refused = (session.appLog ?? []).filter((l) => /ERR_INTERNET_DISCONNECTED|ERR_NAME_NOT_RESOLVED/.test(l)).length;
    await session.close();
  }
  record.ms = Date.now() - started;
  return record;
}

async function main() {
  const out = path.resolve(process.argv[2]);
  const plan = JSON.parse(fs.readFileSync(path.join(out, 'plan.json'), 'utf8'));
  const only = process.env.HARNESS_SESSIONS ? process.env.HARNESS_SESSIONS.split(',') : null;
  const xvfb = await startDisplay();
  const results = { started: new Date().toISOString(), sessions: [] };
  try {
    for (const spec of plan.sessions.filter((s) => !only || only.includes(s.name))) {
      log(`session ${spec.name}: ${spec.items.length} item(s), plugins [${spec.plugins.join(', ')}]`);
      results.sessions.push(await runSession(plan, spec, out));
      fs.writeFileSync(path.join(out, 'results.json'), JSON.stringify(results, null, 2));
    }
  } finally {
    xvfb.kill();
  }
  results.finished = new Date().toISOString();
  fs.writeFileSync(path.join(out, 'results.json'), JSON.stringify(results, null, 2));
}

await main();
