// The no-install arche page: reads owner/repo from the box or the address (#owner/repo),
// runs worker.js and shows the map it returns.
export const TEXT = {
  en: {
    go: 'Draw the map', stop: 'Stop', home: 'Back to the start page',
    title: 'Paste a repository, get a map of its code',
    lede: 'Your browser downloads the files from GitHub and draws the map on this page. You do not install anything or sign in.',
    step1: 'Get the list of files', step2: 'Download the files', step3: 'Start Python in your browser', step4: 'Read the code and draw',
    tries: 'Tap an example to draw it',
    try1: 'Data flow: the tables the SQL reads and builds', try2: 'Parts: the folders and what each one uses', try3: 'Hotspots: the files to review first',
    notes: 'What this page does not read',
    note1: 'You can map public repositories here. For private ones, install arche.',
    note2: 'arche skips images, archives and files over 1 MB. It reads up to 3,000 files, code first.',
    note3: 'It does not download the Git history, so hotspots leave out how often a file changes.',
    note4: 'GitHub answers 60 requests an hour from a signed-out browser. One map takes 3.',
    note5: 'Your first map also downloads Python, about 13 MB. The browser keeps it for the next one.',
    gate: 'For private code, run arche on your machine',
    gatetext: 'In Claude Code, your agent names the parts and writes what each one does.',
    gallery: 'See maps with agent-written names', install: 'Install guide',
    bad: 'Type owner/repo, for example pallets/click.',
    drawing: name => `Drawing ${name}`, tab: name => `${name}, mapped by arche`,
    found: n => `${n} found`, first: 'about 13 MB the first time', reading: n => `${n} files`,
    done: (n, s) => `${n} files, ${s} s`, map: 'Map', report: 'Report',
    cut: 'Only part of this repository was read: it has more than 3,000 files or 40 MB.', failed: n => `${n} files did not download.`,
    errors: {
      limit: t => 'This browser has used the 60 requests an hour GitHub allows without signing in.' + (t ? ' Try again after ' + new Date(t).toLocaleTimeString() + '.' : ''),
      missing: () => 'GitHub has no public repository or branch by that name.',
      network: () => 'Could not reach GitHub. Check the connection and try again.',
      github: c => 'GitHub answered ' + c + '. Try again in a moment.',
      empty: () => 'This repository has no files arche can read.',
      engine: () => 'Could not load arche on this page. Reload and try again.',
      crash: d => 'arche stopped: ' + d,
    },
  },
  ko: {
    go: '지도 그리기', stop: '그만하기', home: '첫 화면으로',
    title: '저장소 주소를 넣으면 코드 지도가 나옵니다',
    lede: '브라우저가 GitHub에서 파일을 받아 이 페이지에서 지도를 그립니다. 설치나 가입은 필요 없습니다.',
    step1: '파일 목록 가져오기', step2: '파일 내려받기', step3: '브라우저에서 Python 켜기', step4: '코드 읽고 지도 그리기',
    tries: '예시를 눌러 그려 보세요',
    try1: '데이터 흐름: SQL이 읽는 테이블과 만드는 테이블', try2: '부품: 폴더와 그 폴더가 쓰는 폴더', try3: '핫스팟: 먼저 살펴볼 파일',
    notes: '이 페이지가 읽지 않는 것',
    note1: '공개 저장소만 그릴 수 있습니다. 비공개 저장소는 arche를 설치해서 그리세요.',
    note2: '이미지와 압축 파일, 1MB가 넘는 파일은 건너뜁니다. 파일은 코드부터 3,000개까지 읽습니다.',
    note3: 'Git 기록은 받지 않으므로 핫스팟에 변경 횟수가 들어가지 않습니다.',
    note4: 'GitHub은 로그인하지 않은 브라우저의 요청을 한 시간에 60번까지 받습니다. 지도 한 장에 3번을 씁니다.',
    note5: '첫 지도를 그릴 때는 Python 약 13MB도 함께 받습니다. 다음부터는 브라우저에 남아 있습니다.',
    gate: '비공개 코드는 내\u00a0컴퓨터에서 그리세요',
    gatetext: 'Claude Code에 설치하면 에이전트가 부품마다 이름과 하는 일을 써\u00a0줍니다.',
    gallery: '에이전트가 이름을 붙인 지도 보기', install: '설치 안내',
    bad: 'owner/repo 형식으로 넣어 주세요. 예: pallets/click',
    drawing: name => `${name} 지도를 그리는 중`, tab: name => `${name} 지도, arche`,
    found: n => `${n}개`, first: '처음 한 번은 약 13MB를 받습니다', reading: n => `파일 ${n}개`,
    done: (n, s) => `파일 ${n}개, ${s}초`, map: '지도', report: '리포트',
    cut: '파일이 3,000개 또는 40MB를 넘어 저장소 일부만 읽었습니다.', failed: n => `파일 ${n}개를 받지 못했습니다.`,
    errors: {
      limit: t => '로그인하지 않은 브라우저에 GitHub이 허용하는 시간당 요청 60번을 다 썼습니다.' + (t ? ' ' + new Date(t).toLocaleTimeString() + ' 이후에 다시 해 보세요.' : ''),
      missing: () => '그 이름의 공개 저장소나 브랜치가 GitHub에 없습니다.',
      network: () => 'GitHub에 연결하지 못했습니다. 연결을 확인하고 다시 해 보세요.',
      github: c => 'GitHub이 ' + c + ' 오류로 답했습니다. 잠시 뒤에 다시 해 보세요.',
      empty: () => '이 저장소에는 arche가 읽을 파일이 없습니다.',
      engine: () => '이 페이지에서 arche를 불러오지 못했습니다. 새로 고친 뒤 다시 해 보세요.',
      crash: d => 'arche가 멈췄습니다: ' + d,
    },
  },
};

const PAGE = typeof document !== 'undefined';
const params = new URLSearchParams(PAGE ? location.search : '');
const LANG = (params.get('lang') || (PAGE ? navigator.language || '' : '').slice(0, 2)) === 'ko' ? 'ko' : 'en';
const T = TEXT[LANG];
const HOME = !PAGE ? '' : LANG === 'ko' ? 'arche 웹: 설치 없이 공개 GitHub 저장소 지도 보기' : document.title;
const $ = id => document.getElementById(id);
let worker = null, urls = [], view = '';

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

// idle, busy, done or error: web.css decides what each one shows.
function enter(name, title) {
  document.body.dataset.state = name;
  // A long owner/repo breaks after its slash, not at a hyphen.
  $('title').textContent = (title || T.title).replace(/\//g, '/\u200b').replace(/-/g, '\u2011');
  if (name !== 'done') $('frame').replaceChildren();
}
// Marks the steps before `at` as passed and writes a note beside the current one.
function step(at, note) {
  [...$('steps').children].forEach((item, i) => {
    item.className = i < at ? 'was' : i === at ? 'now' : '';
    if (i === at) item.setAttribute('aria-current', 'step');
    else item.removeAttribute('aria-current');
    if (i === at) item.querySelector('small').textContent = note || '';
    else if (i > at) item.querySelector('small').textContent = '';
  });
}
function reset() {
  if (worker) worker.terminate();
  worker = null;
  urls.forEach(URL.revokeObjectURL);
  urls = [];
}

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
  reset();
  const label = target.owner + '/' + target.name + (target.ref ? '@' + target.ref : '');
  const opened = view;
  view = '';
  const fail = text => {
    enter('error');
    show(el('span', label + ': ' + text, {className: 'bad'}));
  };
  let count = 0;
  enter('busy', T.drawing(label));
  document.title = T.drawing(label);
  scrollTo(0, 0);
  step(0);
  show(T.step1);
  worker = new Worker('worker.js', {type: 'module'});
  worker.onmessage = ({data}) => {
    if (data.type === 'listed') {
      count = data.count;
      step(0, T.found(data.total));
      step(1, '0 / ' + count);
      show(T.step2);
    } else if (data.type === 'download') {
      step(1, data.done + ' / ' + data.total);
    } else if (data.type === 'loading') {
      step(2, T.first);
      show(T.step3);
    } else if (data.type === 'scan') {
      step(3, T.reading(count));
      show(T.step4);
    } else if (data.type === 'done') {
      finish(data, label, opened);
    } else if (data.type === 'error') {
      fail((T.errors[data.code] || T.errors.crash)(data.detail));
    }
  };
  worker.onerror = event => fail(T.errors.crash(event.message || ''));
  const base = new URL('./', location.href).href;
  worker.postMessage({...target, lang: LANG, base});
}

function finish(data, label, opened) {
  enter('done');
  document.title = T.tab(label);
  const [map, report] = urls = pages(data);
  const frame = el('iframe', '', {src: map + (opened ? '#' + opened : ''), title: label});
  const tabs = el('span', '', {className: 'tabs'});
  const tab = (text, url) => {
    const link = el('a', text, {href: url});
    link.addEventListener('click', event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey) return;
      event.preventDefault();
      frame.src = url;
    });
    return link;
  };
  tabs.append(tab(T.map, map), tab(T.report, report));
  frame.addEventListener('load', () => {
    connect(frame, map, report);
    const at = frame.contentWindow.location.href.split('#')[0];
    for (const link of tabs.children) {
      if (link.href === at) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
  });
  $('frame').replaceChildren(frame);
  const source = el('a', data.sha.slice(0, 7), {href: 'https://github.com/' + data.owner + '/' + data.name + '/tree/' + data.sha,
    title: 'GitHub ' + data.owner + '/' + data.name + ' @ ' + data.sha.slice(0, 7)});
  const seconds = Math.max(1, Math.round(data.seconds.download + data.seconds.scan));
  show(tabs, el('span', T.done(data.summary.analyzed, seconds)), source, el('span', 'arche ' + data.version, {className: 'version'}),
    data.failed ? el('span', T.failed(data.failed), {className: 'bad'}) : '',
    data.partial ? el('span', T.cut, {className: 'bad'}) : '');
}

function fromHash() {
  let text = location.hash.slice(1);
  try { text = decodeURIComponent(text); } catch (error) { /* a stray %: read it as typed */ }
  const target = parse(text);
  $('lang').href = '?lang=' + (LANG === 'ko' ? 'en' : 'ko') + location.hash;
  if (target) {
    $('repo').value = target.owner + '/' + target.name + (target.ref ? '/tree/' + target.ref : '');
    start(target);
  } else {
    reset();
    enter('idle');
    show();
    document.title = HOME;
  }
}

if (PAGE && $('form')) {
  document.documentElement.lang = LANG;
  document.querySelectorAll('[data-t]').forEach(node => { node.textContent = T[node.dataset.t]; });
  Object.assign($('home'), {href: '?lang=' + LANG, title: T.home});
  $('home').setAttribute('aria-label', T.home);
  document.querySelectorAll('[data-shot]').forEach(node => { node.src = 'img/' + node.dataset.shot + '-' + LANG + '.webp'; });
  if (LANG === 'ko') {
    document.querySelectorAll('[data-site]').forEach(node => { node.href = '/ko' + node.dataset.site; });
    Object.assign($('lang'), {href: '?lang=en', textContent: 'English', lang: 'en'});
  }
  $('form').addEventListener('submit', event => {
    event.preventDefault();
    const target = parse($('repo').value);
    if (!target) {
      if (document.body.dataset.state === 'done') {  // a typo must not close the open map
        $('repo').setCustomValidity(T.bad);
        return $('repo').reportValidity();
      }
      enter('error');
      return show(el('span', T.bad, {className: 'bad'}));
    }
    const hash = '#' + target.owner + '/' + target.name + (target.ref ? '/tree/' + target.ref : '');
    if (location.hash === hash) start(target);
    else location.hash = hash;
  });
  $('repo').addEventListener('input', () => $('repo').setCustomValidity(''));
  // An example opens on the view its picture shows.
  document.querySelectorAll('.try').forEach(link => link.addEventListener('click', () => { view = link.dataset.view; }));
  $('stop').addEventListener('click', () => {
    history.pushState(null, '', location.pathname + location.search);
    fromHash();
    $('repo').focus();
  });
  addEventListener('hashchange', fromHash);
  fromHash();
}
