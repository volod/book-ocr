// Prepare phase: bind each target vault by digest, give each session a hardlinked copy with
// its own .obsidian/, and write plan.json. Runs before the app starts; no network.
// Usage: node prepare.mjs <run-dir>   (settings in the HARNESS_* environment)
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { configureVault } from './vault-config.mjs';

const BASE_FILE = '_harness/concepts.base';
const BASE_TEXT = 'filters:\n  and:\n    - bocr_kind == "concept"\nviews:\n  - type: table\n    name: Concepts\n';
const PROFILE_PLUGINS = {
  core: ['knowledge-graph-analysis'], 'tag-ontology': ['tag-ontology'],
  'open-ontologies': ['open-ontologies'], ontomark: ['ontomark'], corpus: [],
};
const PLANT_PLUGINS = { 'core-plant': [], 'tag-cycle': ['tag-ontology'], 'oo-badturtle': ['open-ontologies'], 'onto-unquoted': ['ontomark'] };

function walk(root, rel = '') {
  const out = [];
  for (const entry of fs.readdirSync(path.join(root, rel), { withFileTypes: true })) {
    const child = rel ? `${rel}/${entry.name}` : entry.name;
    if (entry.isDirectory()) out.push(...walk(root, child));
    else out.push({ rel: child, entry });
  }
  return out;
}

const sha = (file) => crypto.createHash('sha256').update(fs.readFileSync(file));

// The two checklists' digest methods, as each states it in digest_method.
// The app checklist sorts path strings; the view checklist sorts as Python's Path does, by parts.
const byString = (a, b) => (a.rel < b.rel ? -1 : a.rel > b.rel ? 1 : 0);
function byParts(a, b) {
  const x = a.rel.split('/');
  const y = b.rel.split('/');
  for (let i = 0; i < Math.min(x.length, y.length); i += 1) {
    if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
  }
  return x.length - y.length;
}

function digests(root) {
  const files = walk(root).filter(({ rel }) => rel.split('/')[0] !== '.obsidian');
  const hashes = new Map();
  const fileDigest = (rel) => {
    if (!hashes.has(rel)) hashes.set(rel, sha(path.join(root, rel)).digest());
    return hashes.get(rel);
  };
  const app = crypto.createHash('sha256');
  let appFiles = 0;
  for (const { rel, entry } of [...files].sort(byString)) {
    if (entry.isSymbolicLink() || rel.split('/').some((part) => part.startsWith('.'))) continue;
    app.update(`${rel}\t${fileDigest(rel).toString('hex')}\n`);
    appFiles += 1;
  }
  const view = crypto.createHash('sha256');
  for (const { rel, entry } of [...files].sort(byParts)) {
    if (entry.isSymbolicLink() && !fs.statSync(path.join(root, rel), { throwIfNoEntry: false })?.isFile()) continue;
    view.update(rel).update(fileDigest(rel));
  }
  return { app: app.digest('hex'), view: view.digest('hex'), files: appFiles };
}

function linkCopy(source, dest) {
  fs.rmSync(dest, { recursive: true, force: true });
  for (const { rel, entry } of walk(source)) {
    if (rel.split('/')[0] === '.obsidian') continue;
    const target = path.join(dest, rel);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    if (entry.isSymbolicLink()) fs.symlinkSync(fs.readlinkSync(path.join(source, rel)), target);
    else fs.linkSync(path.join(source, rel), target);
  }
}

function session(name, vault, plugins, items, extra = {}) {
  return { name, vault, plugins, items, ...extra };
}

function targetSessions(env, app, view) {
  const viewItems = (profile) => view.items.filter((i) => i.profile === profile).map((i) => ({ ...i, checklist: 'view' }));
  const appItems = app.items.map((i) => ({ ...i, checklist: 'app' }));
  const core = path.join(env.HARNESS_PROFILES, 'core');
  const sameVault = path.resolve(env.HARNESS_APP_VAULT) === path.resolve(core);
  const sessions = [session('core', core, PROFILE_PLUGINS.core, [...(sameVault ? appItems : []), ...viewItems('core')])];
  if (!sameVault) sessions.unshift(session('app', env.HARNESS_APP_VAULT, [], appItems));
  for (const profile of ['tag-ontology', 'open-ontologies', 'ontomark']) {
    sessions.push(session(profile, path.join(env.HARNESS_PROFILES, profile), PROFILE_PLUGINS[profile], viewItems(profile)));
  }
  if (env.HARNESS_CORPUS) sessions.push(session('corpus', env.HARNESS_CORPUS, [], viewItems('corpus')));
  return sessions;
}

function main() {
  const run = path.resolve(process.argv[2]);
  const env = process.env;
  const read = (file) => JSON.parse(fs.readFileSync(file, 'utf8'));
  const pins = read(env.HARNESS_PINS);
  const app = read(path.join(env.HARNESS_SAMPLES, 'obsidian-app-checklist.json'));
  const view = read(path.join(env.HARNESS_SAMPLES, 'ontology-view-checklist.json'));
  const plants = read(path.join(run, 'plants', 'plants.json'));
  const sessions = targetSessions(env, app, view);
  for (const spec of sessions) {
    console.log(`binding ${spec.name}: ${spec.vault}`);
    spec.source = spec.vault;
    spec.digests = digests(spec.vault);
    spec.vault = path.join(run, 'vaults', spec.name);
    linkCopy(spec.source, spec.vault);
    if (spec.name === 'core' || spec.name === 'app') {
      fs.mkdirSync(path.join(spec.vault, path.dirname(BASE_FILE)), { recursive: true });
      fs.writeFileSync(path.join(spec.vault, BASE_FILE), BASE_TEXT);
    }
  }
  for (const [name, vault] of Object.entries(plants.sessions)) {
    const items = plants.items.filter((i) => i.session === name);
    sessions.push(session(name, vault, PLANT_PLUGINS[name], items, { plant: true }));
  }
  for (const spec of sessions) {
    configureVault({ configDir: path.join(spec.vault, '.obsidian'), envDir: env.HARNESS_ENV, pins, plugins: spec.plugins });
  }
  const unchecked = view.items.filter((i) => !PROFILE_PLUGINS[i.profile]).map((i) => ({ id: i.id, kind: i.kind, reason: 'judgement, not an app state' }));
  const plan = { obsidian_dir: path.join(env.HARNESS_ENV, `obsidian-${pins.obsidian.version}`), pins, sessions, unchecked };
  fs.mkdirSync(path.join(run, 'out'), { recursive: true });
  fs.writeFileSync(path.join(run, 'out', 'plan.json'), JSON.stringify(plan, null, 2));
  fs.writeFileSync(path.join(run, 'out', 'mounts.txt'), `${sessions.map((s) => path.join(s.vault, '.obsidian')).join('\n')}\n`);
  console.log(`${sessions.length} session(s), ${sessions.reduce((n, s) => n + s.items.length, 0)} item(s)`);
}

main();
