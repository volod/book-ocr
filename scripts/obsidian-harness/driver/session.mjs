// One Obsidian session: a virtual display, the pinned app on one vault, and a DevTools
// Protocol connection to its window. Runs inside the harness container, network off.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const DISPLAY = ':99';
const SCREEN = '1600x1000x24';
const DEBUG_PORT = 9222;
const LAUNCH_TIMEOUT_MS = 90_000;
const EVAL_TIMEOUT_MS = 300_000;
const VAULT_ID = '0b0c0d0e0f101112';

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function waitFor(probe, timeoutMs, what) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const value = await probe().catch(() => undefined);
    if (value) return value;
    await sleep(250);
  }
  throw new Error(`timed out waiting for ${what}`);
}

export async function startDisplay() {
  const xvfb = spawn('Xvfb', [DISPLAY, '-screen', '0', SCREEN, '-nolisten', 'tcp'], { stdio: 'ignore' });
  await waitFor(async () => fs.existsSync(`/tmp/.X11-unix/X${DISPLAY.slice(1)}`), 10_000, 'Xvfb');
  process.env.DISPLAY = DISPLAY;
  return xvfb;
}

class Cdp {
  constructor(socket) {
    this.socket = socket;
    this.nextId = 0;
    this.pending = new Map();
    this.console = [];
    socket.onmessage = (message) => this.receive(JSON.parse(message.data));
  }

  receive(data) {
    if (data.id && this.pending.has(data.id)) {
      this.pending.get(data.id)(data);
      this.pending.delete(data.id);
    } else if (data.method === 'Runtime.consoleAPICalled') {
      const text = data.params.args.map((a) => a.value ?? a.description ?? '').join(' ');
      this.console.push({ level: data.params.type, text: text.slice(0, 500) });
    } else if (data.method === 'Runtime.exceptionThrown') {
      const detail = data.params.exceptionDetails;
      this.console.push({ level: 'exception', text: (detail.exception?.description ?? detail.text).slice(0, 500) });
    }
  }

  send(method, params = {}) {
    this.nextId += 1;
    const id = this.nextId;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`${method} timed out`)), EVAL_TIMEOUT_MS);
      this.pending.set(id, (data) => {
        clearTimeout(timer);
        if (data.error) reject(new Error(`${method}: ${data.error.message}`));
        else resolve(data.result);
      });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }
}

export class Session {
  constructor({ obsidianDir, vaultDir, homeDir, log }) {
    this.obsidianDir = obsidianDir;
    this.vaultDir = vaultDir;
    this.homeDir = homeDir;
    this.log = log;
  }

  async open() {
    const configDir = path.join(this.homeDir, '.config', 'obsidian');
    fs.mkdirSync(configDir, { recursive: true });
    const vaults = { [VAULT_ID]: { path: this.vaultDir, ts: Date.now(), open: true } };
    fs.writeFileSync(path.join(configDir, 'obsidian.json'), JSON.stringify({ vaults }));
    const args = ['--no-sandbox', '--disable-gpu', `--remote-debugging-port=${DEBUG_PORT}`];
    this.app = spawn(path.join(this.obsidianDir, 'obsidian'), args, {
      stdio: ['ignore', 'pipe', 'pipe'],
      env: { ...process.env, HOME: this.homeDir },
    });
    this.appLog = [];
    const keep = (chunk) => this.appLog.push(...String(chunk).split('\n').filter(Boolean));
    this.app.stdout.on('data', keep);
    this.app.stderr.on('data', keep);
    const page = await waitFor(async () => {
      const targets = await (await fetch(`http://127.0.0.1:${DEBUG_PORT}/json/list`)).json();
      return targets.find((t) => t.type === 'page' && t.url.startsWith('app://obsidian.md/'));
    }, LAUNCH_TIMEOUT_MS, 'the Obsidian window');
    const socket = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
    this.cdp = new Cdp(socket);
    await this.cdp.send('Runtime.enable');
    await this.cdp.send('Page.enable');
    await waitFor(() => this.eval(() => Boolean(window.app?.workspace?.layoutReady && app.metadataCache.resolved !== false)),
      LAUNCH_TIMEOUT_MS, 'the workspace layout');
    await this.waitForIndex();
  }

  // Obsidian indexes every note before its link and block caches are complete.
  async waitForIndex() {
    await waitFor(() => this.eval(() => new Promise((resolve) => {
      const files = app.vault.getMarkdownFiles();
      const pending = files.filter((f) => !app.metadataCache.getFileCache(f)).length;
      if (pending === 0 && app.metadataCache.resolvedLinks) resolve(true);
      else setTimeout(() => resolve(false), 500);
    })), LAUNCH_TIMEOUT_MS * 4, 'the metadata index');
  }

  // Evaluate fn(...args) in the app window; fn must be self-contained and return JSON.
  async eval(fn, ...args) {
    return this.evalExpression(`(${fn.toString()})(...${JSON.stringify(args)})`);
  }

  // Install modules as one script in the window: their exports become window[name].
  async install(name, sources) {
    const body = sources.map((s) => s.replace(/^export (async function|function|const) /gm, '$1 ')).join('\n');
    const names = [...sources.join('\n').matchAll(/^export (?:async function|function|const) (\w+)/gm)].map((m) => m[1]);
    return this.evalExpression(`(() => { ${body}\n window.${name} = { ${names.join(', ')} }; return ${names.length}; })()`);
  }

  async evalExpression(expression) {
    const result = await this.cdp.send('Runtime.evaluate', {
      expression, awaitPromise: true, returnByValue: true, userGesture: true,
    });
    if (result.exceptionDetails) {
      const detail = result.exceptionDetails;
      throw new Error(detail.exception?.description ?? detail.text);
    }
    return result.result.value;
  }

  async screenshot(file, clip) {
    const params = { format: 'png' };
    if (clip) params.clip = { ...clip, scale: 1 };
    const shot = await this.cdp.send('Page.captureScreenshot', params);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, Buffer.from(shot.data, 'base64'));
    return path.basename(file);
  }

  async close() {
    if (this.app && this.app.exitCode === null) {
      this.app.kill('SIGTERM');
      await waitFor(async () => this.app.exitCode !== null, 10_000, 'Obsidian to exit').catch(() => this.app.kill('SIGKILL'));
    }
  }
}
