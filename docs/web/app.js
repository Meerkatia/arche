// The no-install arche page: reads owner/repo from the box or the address (#owner/repo),
// runs worker.js and shows the map it returns.
const TEXT = {
  en: {
    go: 'Draw the map', examples: 'Try',
    title: 'Map a public repository, no install',
    lede: 'Type the part of a GitHub address after github.com/. Your browser downloads the files from GitHub and runs arche on them, here, in Python compiled to WebAssembly. No server reads your request, and there is nothing to install.',
    what: 'You get the map arche run draws: parts and the imports between them, the data flow of SQL and dbt models, hotspots, and a report. Only the files are read, not the Git history, so hotspots do not count how often a file changes.',
    limits: 'Public repositories only. GitHub lets a browser that is not signed in make 60 API calls an hour, and a map takes 3. Images, archives and files over 1 MB are not read; a very large repository is cut at 3,000 files, code first. The first map also downloads the Python runtime (about 13 MB), which your browser then keeps.',
    more: 'Maps with agent-written part names and summaries:', gallery: 'gallery', install: 'install arche for private code',
    bad: 'Type owner/repo, for example pallets/click.',
    asking: 'Asking GitHub for the files of', listed: (n, all, kb) => `downloading ${n} of ${all} files (${kb} KB)`,
    loading: 'starting Python in your browser…', scan: n => `arche is reading ${n} files…`,
    done: (n, d, s) => `${n} files read · download ${d} s · analysis ${s} s`, map: 'Map', report: 'Report',
    cut: 'only part of this repository was read (more than 3,000 files or 40 MB)', failed: n => `${n} files did not download`,
    version: v => `arche ${v}`,
    errors: {
      limit: t => 'GitHub allows 60 API calls an hour to a browser that is not signed in, and this one has used them.' + (t ? ' Try again after ' + new Date(t).toLocaleTimeString() + '.' : ''),
      missing: () => 'GitHub has no public repository or branch by that name.',
      network: () => 'Could not reach GitHub. Check the connection and try again.',
      github: c => 'GitHub answered ' + c + '.',
      empty: () => 'This repository has no files arche can read.',
      engine: () => 'Could not load arche on this page. Reload and try again.',
      crash: d => 'arche stopped: ' + d,
    },
  },
  ko: {
    go: '지도 그리기', examples: '예시',
    title: '설치 없이 공개 저장소 지도 보기',
    lede: 'GitHub 주소에서 github.com/ 뒤를 넣으세요. 브라우저가 GitHub에서 파일을 받고, 이 페이지 안의 Python(WebAssembly)으로 arche를 돌립니다. 요청을 받는 서버도, 설치할 것도 없습니다.',
    what: 'arche run이 그리는 지도가 나옵니다. 부품과 그 사이 import, SQL·dbt 모델의 데이터 흐름, 핫스팟, 리포트까지. Git 기록은 받지 않고 파일만 읽으므로, 핫스팟에 변경 횟수는 들어가지 않습니다.',
    limits: '공개 저장소만 됩니다. GitHub은 로그인하지 않은 브라우저에 API 호출을 시간당 60번 허용하고, 지도 한 장에 3번을 씁니다. 이미지·압축 파일과 1MB가 넘는 파일은 읽지 않고, 아주 큰 저장소는 코드부터 3,000개까지만 읽습니다. 첫 지도에서는 Python 실행 환경(약 13MB)도 받고, 그다음부터는 브라우저에 남아 있습니다.',
    more: '에이전트가 부품 이름과 요약을 쓴 지도:', gallery: '갤러리', install: '비공개 코드는 arche 설치하기',
    bad: 'owner/repo 꼴로 넣어 주세요. 예: pallets/click',
    asking: 'GitHub에 파일 목록을 묻는 중:', listed: (n, all, kb) => `파일 ${all}개 중 ${n}개 받는 중 (${kb}KB)`,
    loading: '브라우저에서 Python을 켜는 중…', scan: n => `arche가 파일 ${n}개를 읽는 중…`,
    done: (n, d, s) => `읽은 파일 ${n}개 · 받기 ${d}초 · 분석 ${s}초`, map: '지도', report: '리포트',
    cut: '저장소 일부만 읽었습니다 (파일 3,000개 또는 40MB 초과)', failed: n => `파일 ${n}개를 받지 못했습니다`,
    version: v => `arche ${v}`,
    errors: {
      limit: t => '로그인하지 않은 브라우저에 GitHub이 허용하는 시간당 API 호출 60번을 다 썼습니다.' + (t ? ' ' + new Date(t).toLocaleTimeString() + ' 이후에 다시 해 보세요.' : ''),
      missing: () => '그 이름의 공개 저장소나 브랜치가 GitHub에 없습니다.',
      network: () => 'GitHub에 연결하지 못했습니다. 연결을 확인하고 다시 해 보세요.',
      github: c => 'GitHub이 ' + c + '로 답했습니다.',
      empty: () => '이 저장소에는 arche가 읽을 파일이 없습니다.',
      engine: () => '이 페이지에서 arche를 불러오지 못했습니다. 새로 고침 후 다시 해 보세요.',
      crash: d => 'arche가 멈췄습니다: ' + d,
    },
  },
};

const PAGE = typeof document !== 'undefined';
const params = new URLSearchParams(PAGE ? location.search : '');
const LANG = (params.get('lang') || (PAGE ? navigator.language || '' : '').slice(0, 2)) === 'ko' ? 'ko' : 'en';
const T = TEXT[LANG];
const $ = id => document.getElementById(id);
let worker = null, urls = [];

// owner/repo, owner/repo/tree/REF or a full github.com address.
export function parse(text) {
  const clean = String(text || '').trim().replace(/^https?:\/\//, '').replace(/^(www\.)?github\.com\//, '').replace(/[?#].*/, '');
  const match = clean.match(/^([A-Za-z0-9-]+)\/([A-Za-z0-9._-]+?)(?:\.git)?(?:\/tree\/([^/\s]+))?\/?$/);
  return match && match[2] !== '.' && match[2] !== '..' ? {owner: match[1], name: match[2], ref: match[3] || ''} : null;
}

function show(...parts) {
  $('status').replaceChildren(...parts.filter(part => part !== null && part !== '').map(part => typeof part === 'string' ? document.createTextNode(part) : part));
}
const el = (tag, text, attrs) => Object.assign(document.createElement(tag), {textContent: text || ''}, attrs || {});

// The two pages become blob: addresses. On disk they link to each other as map.html and report.html,
// which a blob: page cannot resolve, and a page opened from another one inherits its content security
// policy, which blocks the second page's script. So this page does the moving: the map is given
// #report.html as the report's address, and connect() turns that, and the report's links to
// map.html, into a new address for the frame.
const REPORT = '#report.html';
function pages(data) {
  const map = data.map.replace('"report":"report.html"', '"report":"' + REPORT + '"');
  return [map, data.report].map(html => URL.createObjectURL(new Blob([html], {type: 'text/html'})));
}
function connect(frame, map, report) {
  frame.contentWindow.addEventListener('hashchange', event => {
    const at = event.newURL.indexOf(REPORT);
    if (at >= 0) frame.src = report + event.newURL.slice(at + REPORT.length);
  });
  frame.contentDocument.addEventListener('click', event => {
    const link = event.target.closest && event.target.closest('a[href^="map.html"]');
    if (!link) return;
    event.preventDefault();
    frame.src = map + link.getAttribute('href').slice('map.html'.length);
  });
}

function start(target) {
  if (worker) worker.terminate();
  urls.forEach(URL.revokeObjectURL);
  urls = [];
  const label = target.owner + '/' + target.name + (target.ref ? '@' + target.ref : '');
  $('go').disabled = true;
  show(T.asking + ' ', el('b', label));
  let count = 0, listed = '';
  worker = new Worker('worker.js', {type: 'module'});
  worker.onmessage = ({data}) => {
    if (data.type === 'listed') {
      count = data.count;
      listed = T.listed(data.count, data.total, Math.round(data.bytes / 1024));
      show(el('b', label), ' · ', listed);
    } else if (data.type === 'download') {
      show(el('b', label), ' · ', listed, el('progress', '', {max: data.total, value: data.done}));
    } else if (data.type === 'loading') {
      show(el('b', label), ' · ', T.loading);
    } else if (data.type === 'scan') {
      show(el('b', label), ' · ', T.scan(count));
    } else if (data.type === 'done') {
      $('go').disabled = false;
      const [map, report] = urls = pages(data);
      const frame = el('iframe', '', {src: map, title: label});
      frame.addEventListener('load', () => connect(frame, map, report));
      $('main').replaceChildren(frame);
      const open = (text, url) => {
        const link = el('a', text, {href: url});
        link.addEventListener('click', event => {
          if (event.metaKey || event.ctrlKey || event.shiftKey) return;
          event.preventDefault();
          frame.src = url;
        });
        return link;
      };
      const source = el('a', data.owner + '/' + data.name + ' @ ' + data.sha.slice(0, 7), {href: 'https://github.com/' + data.owner + '/' + data.name + '/tree/' + data.sha});
      const s = data.summary;
      show(source, ' · ', T.done(s.analyzed, data.seconds.download.toFixed(1), data.seconds.scan.toFixed(1)), ' · ',
        open(T.map, map), ' · ', open(T.report, report), ' · ', T.version(data.version),
        data.failed ? el('span', ' · ' + T.failed(data.failed), {className: 'bad'}) : '',
        data.partial ? el('span', ' · ' + T.cut, {className: 'bad'}) : '');
    } else if (data.type === 'error') {
      $('go').disabled = false;
      show(el('b', label), ' · ', el('span', (T.errors[data.code] || T.errors.crash)(data.detail), {className: 'bad'}));
    }
  };
  worker.onerror = event => {
    $('go').disabled = false;
    show(el('b', label), ' · ', el('span', T.errors.crash(event.message || ''), {className: 'bad'}));
  };
  const base = new URL('./', location.href).href;
  worker.postMessage({...target, lang: LANG, base});
}

function fromHash() {
  let text = location.hash.slice(1);
  try { text = decodeURIComponent(text); } catch (error) { /* a stray %: read it as typed */ }
  const target = parse(text);
  $('lang').href = '?lang=' + (LANG === 'ko' ? 'en' : 'ko') + location.hash;
  if (target) {
    $('repo').value = target.owner + '/' + target.name + (target.ref ? '/tree/' + target.ref : '');
    start(target);
  }
}

if (PAGE && $('form')) {
  document.documentElement.lang = LANG;
  document.querySelectorAll('[data-t]').forEach(node => { node.textContent = T[node.dataset.t]; });
  if (LANG === 'ko') {
    document.title = 'arche 웹: 설치 없이 공개 GitHub 저장소 지도 보기';
    Object.assign($('lang'), {href: '?lang=en', textContent: 'English', lang: 'en'});
  }
  $('form').addEventListener('submit', event => {
    event.preventDefault();
    const target = parse($('repo').value);
    if (!target) return show(el('span', T.bad, {className: 'bad'}));
    const hash = '#' + target.owner + '/' + target.name + (target.ref ? '/tree/' + target.ref : '');
    if (location.hash === hash) start(target);
    else location.hash = hash;
  });
  addEventListener('hashchange', fromHash);
  fromHash();
}
