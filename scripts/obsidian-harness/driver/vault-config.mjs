// The vault's .obsidian/ for one harness session: core plugins, the pinned community plugins,
// and plugin settings that keep every network feature off.
import fs from 'node:fs';
import path from 'node:path';

const CORE_PLUGINS = [
  'file-explorer', 'global-search', 'switcher', 'graph', 'backlink', 'outgoing-link', 'tag-pane',
  'page-preview', 'properties', 'outline', 'bases', 'canvas',
];
const PLUGIN_FILES = ['main.js', 'manifest.json', 'styles.css'];
// The filter the review guide has the reader type, so the graph shows notes, not files. It is
// anchored to the folders: a bare -path:source also hides every note whose name holds "source".
const GRAPH_FILTER = '-path:/^(assets|review|metadata|source)\\//';

// Settings each plugin reads at load. Open Ontologies runs the engine pinned in the
// environment instead of downloading one; nothing else here may reach the network.
function pluginSettings(id, envDir, pins) {
  if (id === 'open-ontologies') {
    return { enginePath: path.join(envDir, 'engines', pins.engines['open-ontologies'].file) };
  }
  return null;
}

export function configureVault({ configDir, envDir, pins, plugins }) {
  fs.mkdirSync(configDir, { recursive: true });
  const core = Object.fromEntries(CORE_PLUGINS.map((id) => [id, true]));
  fs.writeFileSync(path.join(configDir, 'core-plugins.json'), JSON.stringify(core, null, 2));
  fs.writeFileSync(path.join(configDir, 'community-plugins.json'), JSON.stringify(plugins, null, 2));
  fs.writeFileSync(path.join(configDir, 'app.json'), JSON.stringify({ livePreview: false, defaultViewMode: 'preview' }, null, 2));
  fs.writeFileSync(path.join(configDir, 'graph.json'), JSON.stringify({ search: GRAPH_FILTER }, null, 2));
  for (const id of plugins) {
    const target = path.join(configDir, 'plugins', id);
    fs.mkdirSync(target, { recursive: true });
    for (const name of PLUGIN_FILES) {
      fs.copyFileSync(path.join(envDir, 'plugins', id, name), path.join(target, name));
    }
    const settings = pluginSettings(id, envDir, pins);
    if (settings) fs.writeFileSync(path.join(target, 'data.json'), JSON.stringify(settings, null, 2));
  }
}

// Leave restricted mode and enable the vault's community plugins, as a person does once after
// trusting the vault. Returns each plugin's loaded version, or the load error.
export async function enablePlugins(session, plugins) {
  return session.eval(async (ids) => {
    // A person answers the first-open dialog with "Trust author and enable plugins"; do the same,
    // so no dialog stays over the views the screenshots show.
    // Obsidian then loads the plugins itself; enable only what it has not, and never twice.
    const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
    let trusted = false;
    for (let i = 0; i < 20 && !trusted; i += 1) {
      const trust = [...document.querySelectorAll('.modal-container button')].find((b) => /Trust author/.test(b.innerText));
      if (trust) {
        trust.click();
        trusted = true;
      } else {
        await wait(250);
      }
    }
    for (let i = 0; trusted && i < 80 && !ids.every((id) => app.plugins.plugins[id]?._loaded); i += 1) await wait(250);
    if (!app.plugins.isEnabled()) await app.plugins.setEnable(true);
    const out = {};
    for (const id of ids) {
      try {
        if (!app.plugins.enabledPlugins.has(id)) await app.plugins.enablePluginAndSave(id);
        const loaded = app.plugins.plugins[id];
        out[id] = loaded ? { version: loaded.manifest.version } : { error: 'not loaded' };
      } catch (error) {
        out[id] = { error: String(error) };
      }
    }
    return out;
  }, plugins);
}
