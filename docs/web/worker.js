// Runs arche inside the browser. GitHub's API names a public repository's files at one commit,
// raw.githubusercontent.com serves them, and Pyodide (Python compiled to WebAssembly, served from
// this site) runs arche's own scripts over that copy. Nothing is sent anywhere but GitHub.
const say = (type, data) => postMessage({type, ...data});
// Files arche never reads: images, archives, fonts, media, data and model files, lock files.
const SKIP = /\.(png|jpe?g|gif|webp|avif|bmp|ico|icns|svgz|pdf|zip|gz|tgz|bz2|xz|zst|7z|rar|jar|war|class|so|dylib|dll|exe|bin|wasm|woff2?|ttf|otf|eot|mp[34]|m4a|mov|avi|mkv|webm|wav|ogg|flac|psd|sketch|fig|parquet|avro|orc|db|sqlite3?|pkl|pt|onnx|h5|npy|npz|lock)$/i;
const MAX_FILE = 1024 * 1024, MAX_FILES = 3000, MAX_BYTES = 40 * 1024 * 1024, PARALLEL = 16;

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
  if (res.status === 404) throw new Stop('missing');
  if (!res.ok) throw new Stop('github', String(res.status));
  return res.json();
}

function choose(tree) {
  // A symlink's blob holds the path it points to, and a submodule is another repository.
  const blobs = tree.filter(item => item.type === 'blob' && item.mode !== '120000');
  const wanted = [], skipped = {media: 0, big: 0, over: 0};
  let bytes = 0;
  for (const item of blobs) {
    if (SKIP.test(item.path)) { skipped.media += 1; continue; }
    if (item.size > MAX_FILE) { skipped.big += 1; continue; }
    if (wanted.length >= MAX_FILES || bytes + item.size > MAX_BYTES) { skipped.over += 1; continue; }
    wanted.push(item);
    bytes += item.size;
  }
  return {total: blobs.length, wanted, skipped, bytes};
}

async function engine(base) {
  const {loadPyodide} = await import(base + 'pyodide/pyodide.mjs');
  const py = await loadPyodide({indexURL: base + 'pyodide/'});
  const zip = await fetch(base + 'arche-engine.zip');
  if (!zip.ok) throw new Stop('engine');
  py.unpackArchive(await zip.arrayBuffer(), 'zip', {extractDir: '/arche'});
  py.runPython('import sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, "/arche/skill/scripts")');
  return py;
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
    bytes: picked.bytes, skipped: picked.skipped, truncated: !!tree.truncated});
  if (!picked.wanted.length) throw new Stop('empty');

  const root = '/repo/' + name;
  const files = new Array(picked.wanted.length);
  let next = 0, done = 0, failed = 0;
  const fetchOne = async () => {
    while (next < picked.wanted.length) {
      const index = next++, item = picked.wanted[index];
      const url = 'https://raw.githubusercontent.com/' + owner + '/' + name + '/' + sha + '/' +
        item.path.split('/').map(encodeURIComponent).join('/');
      try {
        const res = await fetch(url);
        if (res.ok) files[index] = new Uint8Array(await res.arrayBuffer());
        else failed += 1;
      } catch (error) {
        failed += 1;
      }
      done += 1;
      if (done % 20 === 0 || done === picked.wanted.length) say('download', {done, total: picked.wanted.length});
    }
  };
  await Promise.all(Array.from({length: PARALLEL}, fetchOne));
  say('loading', {});
  const py = await pyReady;
  picked.wanted.forEach((item, index) => {
    if (!files[index]) return;
    const path = root + '/' + item.path;
    py.FS.mkdirTree(path.slice(0, path.lastIndexOf('/')));
    py.FS.writeFile(path, files[index]);
  });
  const downloaded = performance.now();
  say('scan', {});
  py.globals.set('ARGS', py.toPy([root, '--out', '/out', '--lang', lang]));
  const summary = JSON.parse(py.runPython('import json, arche\njson.dumps(arche.main(list(ARGS)))'));
  const read = path => py.FS.readFile(path, {encoding: 'utf8'});
  say('done', {
    owner, name, sha, failed, summary,
    map: read('/out/map.html'), report: read('/out/report.html'),
    version: py.runPython('from arche_lib import __version__\n__version__'),
    seconds: {download: (downloaded - started) / 1000, scan: (performance.now() - downloaded) / 1000},
  });
}

onmessage = event => run(event.data).catch(error => {
  if (error instanceof Stop) say('error', {code: error.code, detail: error.detail});
  else say('error', {code: 'crash', detail: String(error && error.message || error).slice(-600)});
});
