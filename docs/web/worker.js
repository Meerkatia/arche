// Runs arche inside the browser. GitHub's API names a public repository's files at one commit,
// raw.githubusercontent.com serves them, and Pyodide (Python compiled to WebAssembly, served from
// this site) runs arche's own scripts over that copy. Nothing is sent anywhere but GitHub.
const say = (type, data) => postMessage({type, ...data});
// Files arche never opens: images, archives, fonts, media, data and model files, lock files. They are
// not downloaded; an empty file stands in, so a reference to one still finds it.
const MEDIA = /\.(png|jpe?g|gif|webp|avif|bmp|ico|icns|svgz|pdf|zip|gz|tgz|bz2|xz|zst|7z|rar|jar|war|class|so|dylib|dll|exe|bin|wasm|woff2?|ttf|otf|eot|mp[34]|m4a|mov|avi|mkv|webm|wav|ogg|flac|psd|sketch|fig|parquet|avro|orc|db|sqlite3?|pkl|pt|onnx|h5|npy|npz|lock)$/i;
// Read first, so that a very large repository is cut in its documents before its code.
const CODE = /\.(py|tsx?|mts|cts|jsx?|mjs|cjs|dart|go|rs|java|kts?|sql|hql|jsonnet|libsonnet|tf|tftpl|ya?ml)$/i;
const CONFIG = /(\.(json|toml|cfg|mod|csv|xml|properties|gradle)|(^|\/)[^./]+)$/i;
const rank = path => CODE.test(path) ? 0 : CONFIG.test(path) ? 1 : 2;
const MAX_FILE = 1000 * 1000, MAX_FILES = 3000, MAX_BYTES = 40 * 1024 * 1024, PARALLEL = 16;

class Stop extends Error {
  constructor(code, detail) { super(code); this.code = code; this.detail = detail || ''; }
}

async function api(path) {
  let res;
  try {
    res = await fetch('https://api.github.com/' + path, {headers: {Accept: 'application/vnd.github+json'}});
  } catch (error) {
    throw new Stop('network');
  }
  if ((res.status === 403 || res.status === 429) && res.headers.get('x-ratelimit-remaining') === '0') {
    const reset = Number(res.headers.get('x-ratelimit-reset')) * 1000;
    throw new Stop('limit', reset ? new Date(reset).toISOString() : '');
  }
  if (res.status === 404 || res.status === 422) throw new Stop('missing');  // 422: no such branch or commit
  if (res.status === 409) throw new Stop('empty');  // a repository with no commits
  if (!res.ok) throw new Stop('github', String(res.status));
  return res.json();
}

function choose(tree) {
  // A symlink's blob holds the path it points to, and a submodule is another repository.
  const blobs = tree.filter(item => item.type === 'blob' && item.mode !== '120000');
  const media = blobs.filter(item => MEDIA.test(item.path));
  const rest = blobs.filter(item => !MEDIA.test(item.path) && item.size <= MAX_FILE);
  rest.sort((a, b) => rank(a.path) - rank(b.path));  // stable: the tree's order within a rank
  const wanted = [];
  let bytes = 0, over = 0;
  for (const item of rest) {
    if (wanted.length >= MAX_FILES || bytes + item.size > MAX_BYTES) { over += 1; continue; }
    wanted.push(item);
    bytes += item.size;
  }
  return {total: blobs.length, wanted, media, over, bytes};
}

async function engine(base) {
  let py;
  // Pyodide leaves its promise open when its .wasm file does not load, and reports it only here.
  const lost = new Promise((resolve, reject) => addEventListener('unhandledrejection', event => reject(event.reason)));
  lost.catch(() => {});
  try {
    const {loadPyodide} = await import(base + 'pyodide/pyodide.mjs');
    py = await Promise.race([loadPyodide({indexURL: base + 'pyodide/'}), lost]);
    const zip = await fetch(base + 'arche-engine.zip');
    if (!zip.ok) throw new Error('arche-engine.zip: ' + zip.status);
    py.unpackArchive(await zip.arrayBuffer(), 'zip', {extractDir: '/arche'});
  } catch (error) {
    throw new Stop('engine', String(error && error.message || error));
  }
  py.runPython('import sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, "/arche/skill/scripts")');
  return py;
}

// The file's bytes, or null when GitHub does not give them after three tries.
async function download(url) {
  for (let attempt = 0; attempt < 3; attempt++) {
    if (attempt) await new Promise(resolve => setTimeout(resolve, 1000 * attempt * attempt + Math.random() * 500));
    try {
      const res = await fetch(url);
      if (res.ok) return new Uint8Array(await res.arrayBuffer());
      if (res.status !== 429 && res.status < 500) return null;
    } catch (error) { /* a dropped connection: try again */ }
  }
  return null;
}

async function run({owner, name, ref, lang, base}) {
  const started = performance.now();
  // Pyodide and the arche scripts load while the files download.
  const pyReady = engine(base);
  pyReady.catch(() => {});
  const repo = await api('repos/' + owner + '/' + name);
  owner = repo.owner.login;
  name = repo.name;
  const commit = await api('repos/' + owner + '/' + name + '/commits/' + encodeURIComponent(ref || repo.default_branch));
  const sha = commit.sha;
  const tree = await api('repos/' + owner + '/' + name + '/git/trees/' + sha + '?recursive=1');
  const picked = choose(tree.tree);
  say('listed', {owner, name, sha, ref: ref || repo.default_branch, total: picked.total, count: picked.wanted.length,
    bytes: picked.bytes});
  if (!picked.wanted.length) throw new Stop('empty');

  const root = '/repo/' + name;
  const files = new Array(picked.wanted.length);
  let next = 0, done = 0, failed = 0;
  const fetchOne = async () => {
    while (next < picked.wanted.length) {
      const index = next++, item = picked.wanted[index];
      const url = 'https://raw.githubusercontent.com/' + owner + '/' + name + '/' + sha + '/' +
        item.path.split('/').map(encodeURIComponent).join('/');
      files[index] = await download(url);
      if (!files[index]) failed += 1;
      done += 1;
      if (done % 20 === 0 || done === picked.wanted.length) say('download', {done, total: picked.wanted.length});
    }
  };
  await Promise.all(Array.from({length: PARALLEL}, fetchOne));
  if (failed === files.length) throw new Stop('network');
  say('loading', {});
  const py = await pyReady;
  const write = (item, bytes) => {
    const path = root + '/' + item.path;
    py.FS.mkdirTree(path.slice(0, path.lastIndexOf('/')));
    py.FS.writeFile(path, bytes);
  };
  picked.wanted.forEach((item, index) => { if (files[index]) write(item, files[index]); });
  picked.media.forEach(item => write(item, new Uint8Array(0)));
  const downloaded = performance.now();
  say('scan', {});
  py.globals.set('ARGS', py.toPy([root, '--out', '/out', '--lang', lang]));
  const summary = JSON.parse(py.runPython('import json, arche\njson.dumps(arche.main(list(ARGS)))'));
  const read = path => py.FS.readFile(path, {encoding: 'utf8'});
  say('done', {
    owner, name, sha, failed, summary, partial: picked.over > 0 || !!tree.truncated,
    map: read('/out/map.html'), report: read('/out/report.html'),
    version: py.runPython('from arche_lib import __version__\n__version__'),
    seconds: {download: (downloaded - started) / 1000, scan: (performance.now() - downloaded) / 1000},
  });
}

onmessage = event => run(event.data).catch(error => {
  if (error instanceof Stop) say('error', {code: error.code, detail: error.detail});
  else say('error', {code: 'crash', detail: String(error && error.message || error).slice(-600)});
});
