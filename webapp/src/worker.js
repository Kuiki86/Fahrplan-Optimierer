/* Runs the unchanged Python engine inside Pyodide, off the UI thread.
   Progress messages: {progress, pct, stage: 'boot'|'mupdf'|'import', bytes, total, done, count, name} */
/* Pyodide sources in order of preference: the artifact's own files first (same origin, not blocked
   by school filters or the viewer's network rules), the public CDN as fallback. */
const SOURCES = __PYODIDE_SOURCES__.map(u => new URL(u, self.location).href);
let INDEX = SOURCES[0], py = null, ready = null, mupdf = null, lockP = null, source = '';
self.addEventListener('unhandledrejection', e => postMessage({ diag: 'Unbehandelter Fehler: ' + String(e.reason && e.reason.message || e.reason) }));
self.addEventListener('error', e => postMessage({ diag: 'Fehler: ' + String(e.message || e) }));

/* The artifact viewer does not serve archive files, so the build stores *.zip and *.whl
   as *.zip.wasm / *.whl.wasm (identical bytes; the viewer serves .wasm). Requests for them are redirected here. */
const LOCAL = SOURCES.find(u => !u.includes('cdn.jsdelivr'));
const realFetch = self.fetch.bind(self);
self.fetch = (input, init) => {
  const url = input instanceof Request ? input.url : String(input);
  if (LOCAL && url && url.startsWith(LOCAL) && /\.(zip|whl)$/.test(url.split('?')[0])) return realFetch(url + '.wasm', init);
  return realFetch(input, init);
};

async function pickSource() {
  const tried = [];
  for (const u of SOURCES) {
    try {
      const r = await fetch(u + 'pyodide-lock.json', { cache: 'force-cache' });
      if (r.ok) { INDEX = u; source = u.includes('cdn.jsdelivr') ? 'CDN' : 'Artefakt'; lockP = r.json(); return; }
      tried.push(u + ' (HTTP ' + r.status + ')');
    } catch (e) { tried.push(u + ' (' + (e.message || e) + ')'); }
  }
  throw new Error('Python-Laufzeit nicht erreichbar: ' + tried.join('; '));
}

function progress(stage, text, pct, extra) { postMessage(Object.assign({ progress: text, pct, stage }, extra || {})); }

async function fetchJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ': HTTP ' + r.status);
  return r.json();
}

/* Download files with byte progress. They land in the browser's HTTP cache, from which
   loadPyodide/loadPackage then read them. A failed prefetch is harmless: Pyodide loads normally. */
async function prefetch(files, stage, text, from, to) {
  let got = 0, total = 0, last = 0;
  const resps = await Promise.all(files.map(f => fetch(INDEX + f, { cache: 'force-cache' }).catch(() => null)));
  for (const r of resps) if (r && r.ok) total += +r.headers.get('content-length') || 0;
  await Promise.all(resps.map(async r => {
    if (!r || !r.ok || !r.body) return;
    const rd = r.body.getReader();
    for (;;) {
      const { done, value } = await rd.read();
      if (done) break;
      got += value.length;
      const now = Date.now();
      if (now - last > 150) { last = now; progress(stage, text, from + (to - from) * (total ? Math.min(1, got / total) : 0), { bytes: got, total }); }
    }
  }));
  progress(stage, text, to, { bytes: got, total: Math.max(total, got) });
}
async function wheels(names) {
  lockP = lockP || fetchJson(INDEX + 'pyodide-lock.json');
  const lk = (await lockP).packages, seen = new Set();
  const add = n => { if (seen.has(n) || !lk[n]) return; seen.add(n); (lk[n].depends || []).forEach(add); };
  names.forEach(add);
  return [...seen].map(n => lk[n].file_name);
}

async function boot() {
  progress('boot', 'Verbindung zur Python-Laufzeit wird geprüft', 1);
  await pickSource();
  progress('boot', 'Python-Laufzeit wird heruntergeladen', 2);
  await prefetch(['pyodide.asm.wasm', 'python_stdlib.zip', 'pyodide.asm.js'], 'boot', 'Python-Laufzeit wird heruntergeladen', 1, 20).catch(() => {});
  progress('boot', 'Python-Laufzeit wird gestartet', 21);
  try { importScripts(INDEX + 'pyodide.js'); }
  catch (e) { throw new Error('pyodide.js von ' + source + ' nicht ladbar: ' + (e.message || e)); }
  py = await loadPyodide({ indexURL: INDEX });
  progress('boot', 'Rechenbibliotheken (SciPy, NumPy) werden heruntergeladen', 25);
  await prefetch(await wheels(['numpy', 'scipy', 'pillow']), 'boot', 'Rechenbibliotheken (SciPy, NumPy) werden heruntergeladen', 25, 70).catch(() => {});
  progress('boot', 'Rechenbibliotheken werden entpackt', 75);
  await py.loadPackage(['numpy', 'scipy', 'pillow']);
  progress('boot', 'Engine V1.5.5 wird installiert', 85);
  const bundle = await fetchJson('engine_bundle.json');
  py.FS.mkdirTree('/engine');
  for (const [name, text] of Object.entries(bundle.files)) py.FS.writeFile('/engine/' + name, text);
  py.FS.writeFile('/engine/bridge.py', bundle.bridge);
  for (const [name, text] of Object.entries(bundle.extra || {})) py.FS.writeFile('/engine/' + name, text);
  progress('boot', 'PDF-Export (ReportLab) wird installiert', 90);
  const rl = await fetchJson('reportlab_bundle.json');
  for (const [path, text] of Object.entries(rl)) {
    const full = '/site/' + path;
    py.FS.mkdirTree(full.slice(0, full.lastIndexOf('/')));
    py.FS.writeFile(full, text);
  }
  await py.runPythonAsync(`
import sys
sys.path[:0] = ['/engine', '/site']
import bridge, json
`);
  progress('boot', 'Prüfsummen werden geprüft', 97);
  py.globals.set('manifest_json', JSON.stringify(bundle.manifest));
  const integrity = JSON.parse(py.runPython(`json.dumps(bridge.integrity('/engine', json.loads(manifest_json)))`));
  return { integrity, example: bundle.example, profile: bundle.profile, versions: JSON.parse(py.runPython(
    `import numpy, scipy, reportlab, platform\njson.dumps(dict(python=platform.python_version(), numpy=numpy.__version__, scipy=scipy.__version__, reportlab=reportlab.Version))`)), source };
}

/* PDF reader (PyMuPDF, ~17 MB): preloaded in the background right after boot,
   so it is usually ready before the first upload. */
function loadMupdf() {
  mupdf = mupdf || (async () => {
    await prefetch(await wheels(['pymupdf']), 'mupdf', 'PDF-Leser wird geladen', 0, 90).catch(() => {});
    await py.loadPackage(['pymupdf']);
    progress('mupdf', 'PDF-Leser bereit', 100);
  })().catch(e => { mupdf = null; throw e; });
  return mupdf;
}

onmessage = async (e) => {
  const { id, fn, payload } = e.data;
  try {
    if (fn === 'boot') {
      ready = ready || boot();
      const v = await ready;
      postMessage({ id, ok: true, value: v });
      setTimeout(() => loadMupdf().catch(() => {}), 50);
      return;
    }
    await ready;
    let args = payload;
    if (fn === 'import') {
      await loadMupdf();
      const dir = '/uploads/' + Date.now();
      py.FS.mkdirTree(dir);
      const paths = [], names = [];
      payload.files.forEach((f, i) => {
        const safe = String(i) + (/\.zip$/i.test(f.name) ? '.zip' : /\.pdf$/i.test(f.name) ? '.pdf' : '.bin');
        py.FS.writeFile(dir + '/' + safe, new Uint8Array(f.buf));
        paths.push(dir + '/' + safe); names.push(f.name);
      });
      args = { paths, names, profile: payload.profile || null };
      progress('import', 'Stundenpläne werden gelesen', 0, { done: 0 });
    }
    const call = py.globals.get('bridge').call;
    const out = call(fn, JSON.stringify(args));
    call.destroy && call.destroy();
    postMessage({ id, raw: out });
  } catch (err) {
    postMessage({ id, ok: false, error: String(err && err.message || err) });
  }
};
