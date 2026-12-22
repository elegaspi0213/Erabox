'use strict';
/* Erabox gallery UI */

const KEY = new URLSearchParams(location.search).get('k') || '';
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pad = n => String(n).padStart(2, '0');

const svg = (inner, extra = '') => `<svg viewBox="0 0 24 24" ${extra}>${inner}</svg>`;
const I = {
  images: svg('<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="2"/><path d="m21 15-4.5-4.5L6 21"/>'),
  heart: svg('<path d="M19.5 12.6 12 20l-7.5-7.4A4.9 4.9 0 0 1 12 6.1a4.9 4.9 0 0 1 7.5 6.5Z"/>'),
  video: svg('<rect x="2.5" y="5" width="14" height="14" rx="2.5"/><path d="m16.5 10 5-3v10l-5-3"/>'),
  play: svg('<path d="M7 4.5v15l12.5-7.5Z"/>'),
  phone: svg('<rect x="6" y="2.5" width="12" height="19" rx="2.5"/><path d="M11 18h2"/>'),
  clock: svg('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'),
  copy: svg('<rect x="8" y="8" width="13" height="13" rx="2.5"/><path d="M16 8V5.5A2.5 2.5 0 0 0 13.5 3h-8A2.5 2.5 0 0 0 3 5.5v8A2.5 2.5 0 0 0 5.5 16H8"/>'),
  zap: svg('<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>'),
  album: svg('<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/>'),
  albumAdd: svg('<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M12 7v7M8.5 10.5h7"/>'),
  folder: svg('<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.5h7.5A2.5 2.5 0 0 1 21 10v7.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/>'),
  sort: svg('<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.5h7.5A2.5 2.5 0 0 1 21 10v7.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/><path d="M9 14h6m-2.5-2.5L15 14l-2.5 2.5"/>'),
  plus: svg('<path d="M12 5v14M5 12h14"/>'),
  x: svg('<path d="M6 6l12 12M18 6 6 18"/>'),
  trash: svg('<path d="M4 7h16M10 11v6M14 11v6M6 7l1 12.5A2 2 0 0 0 9 21h6a2 2 0 0 0 2-1.5L18 7M9 7V4h6v3"/>'),
  info: svg('<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>'),
  search: svg('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>'),
  check: svg('<path d="m5 12.5 4.5 4.5L19 7.5"/>'),
  left: svg('<path d="m15 5-7 7 7 7"/>'),
  right: svg('<path d="m9 5 7 7-7 7"/>'),
  refresh: svg('<path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7"/>'),
  minus: svg('<path d="M5 12h14"/>'),
  edit: svg('<path d="M4 20h4L19 9l-4-4L4 16z"/>'),
  cloud: svg('<path d="M7 18.5a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 8.2a4.2 4.2 0 0 1-.5 10.3z"/>'),
  cloudUp: svg('<path d="M7 18.5a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 8.2a4.2 4.2 0 0 1-.5 10.3z"/><path d="M12 16v-5m-2.2 2.2L12 11l2.2 2.2"/>'),
  cloudOk: svg('<path d="M7 18.5a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 8.2a4.2 4.2 0 0 1-.5 10.3z"/><path d="m9.3 13.6 1.9 1.9 3.6-3.8"/>'),
  disk: svg('<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M3 14h18M7 17h.01"/>'),
  pause: svg('<path d="M9 5v14M15 5v14"/>'),
  ext: svg('<path d="M14 4h6v6M20 4l-9 9M18 14v4.5A1.5 1.5 0 0 1 16.5 20h-11A1.5 1.5 0 0 1 4 18.5v-11A1.5 1.5 0 0 1 5.5 6H10"/>'),
  warn: svg('<path d="M12 3 2.5 20h19z"/><path d="M12 10v4.5M12 17.5v.01"/>'),
  palette: svg('<path d="M12 3a9 9 0 1 0 0 18c1.1 0 1.8-.8 1.8-1.8 0-.5-.2-.9-.5-1.2-.3-.3-.5-.7-.5-1.2 0-1 .8-1.8 1.8-1.8H17a4 4 0 0 0 4-4C21 6.6 17 3 12 3Z"/><circle cx="7.5" cy="11" r="1.1"/><circle cx="10" cy="7" r="1.1"/><circle cx="14.5" cy="7" r="1.1"/>'),
  coffee: svg('<path d="M4 9h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z"/><path d="M17 10.5h1.5a2.5 2.5 0 0 1 0 5H17M8 2.5c-.6.8-.6 1.7 0 2.5M12 2.5c-.6.8-.6 1.7 0 2.5"/>'),
  big: svg('<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 16V8l4 5 4-5v8"/>'),
  person: svg('<circle cx="12" cy="8" r="4"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/>'),
  personX: svg('<circle cx="10" cy="8" r="4"/><path d="M3 21a7 7 0 0 1 11.5-5.4M16.5 15.5l5 5m0-5-5 5"/>'),
  eyeOff: svg('<path d="M3 3l18 18M10.6 5.1A9.8 9.8 0 0 1 12 5c5 0 9 4.5 10 7a13 13 0 0 1-2.6 3.7M6.6 6.6C4.4 8 2.8 10.2 2 12c1 2.5 5 7 10 7 1.9 0 3.6-.6 5-1.5M9.9 9.9a3 3 0 0 0 4.2 4.2"/>'),
};

const S = {
  view: 'all', q: '', items: [], index: new Map(), sel: new Set(), anchor: -1,
  status: null, version: -1, stale: false, lastLoad: 0, scrolledAt: 0, groups: [],
  vIdx: -1, quick: false, dirty: false, recv: null,
};

/* ---------------- helpers ---------------- */
async function api(path, body) {
  const r = await fetch('/api/' + path, {
    method: body ? 'POST' : 'GET',
    headers: { 'X-Key': KEY, 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
const thumbURL = it => `/thumb/${it.id}?k=${KEY}&v=${it.size}`;
const viewURL = it => `/view/${it.id}?k=${KEY}&v=${it.size}`;
const toItem = a => ({ id: a[0], taken: a[1], w: a[2], h: a[3], kind: a[4], fav: a[5], name: a[6], size: a[7], added: a[8], thumb: a[9], cloud: a[10] });
const fmtSize = b => { const u = ['B', 'KB', 'MB', 'GB']; let i = 0; while (b >= 1024 && i < 3) { b /= 1024; i++; } return (i ? b.toFixed(1) : b) + ' ' + u[i]; };
const ext = n => (n.match(/\.(\w+)$/) || ['', ''])[1];
const F_MONTH = new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' });
const F_DAY = new Intl.DateTimeFormat(undefined, { weekday: 'short', month: 'short', day: 'numeric' });
const F_DAYY = new Intl.DateTimeFormat(undefined, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
const F_FULL = new Intl.DateTimeFormat(undefined, { dateStyle: 'full', timeStyle: 'short' });
const dayKey = t => { const d = new Date(t * 1000); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const dayLabel = d => (d.getFullYear() === new Date().getFullYear() ? F_DAY : F_DAYY).format(d);
const plural = (n, w) => `${n.toLocaleString()} ${w}${n === 1 ? '' : 's'}`;

function toast(msg, bad = false, action = null) {
  const t = document.createElement('div');
  t.className = 'toast' + (bad ? ' bad' : '');
  t.textContent = msg;
  if (action) {
    const b = document.createElement('button');
    b.textContent = action.label;
    b.onclick = () => { t.remove(); action.run(); };
    t.appendChild(b);
  }
  $('#toasts').appendChild(t);
  setTimeout(() => t.remove(), action ? 12000 : bad ? 6000 : 3200);
}
async function safe(fn) {
  try { return await fn(); } catch (e) { toast(e.message || String(e), true); }
}

/* ---------------- modal ---------------- */
let modalClose = null;
function openModal(html, cls = '') {
  const c = $('#modalCard');
  c.className = cls; c.innerHTML = html;
  $('#modal').hidden = false;
  return c;
}
function closeModal(result) {
  $('#modal').hidden = true;
  $('#modalCard').innerHTML = '';
  S.recv = null; S.usb = null;
  if (S.status) renderUsbChip();
  const f = modalClose; modalClose = null;
  if (f) f(result);
}
$('#modal').addEventListener('mousedown', e => { if (e.target.id === 'modal') closeModal(null); });

// Show in folder. When the file isn't there (its external drive is unplugged, or it was moved
// outside Erabox), say where it should be instead of opening some other folder.
async function revealFile(id) { revealResult(await api('reveal', { id })); }
function revealResult(r) {
  if (!r.missing) return;
  const off = !r.drive_connected;
  const c = openModal(`<h2>${off ? (r.drive ? `Drive ${esc(r.drive)} isn't connected` : "This drive isn't connected") : `This ${r.what === 'folder' ? 'folder' : 'file'} isn't where it was`}</h2>
    <p class="muted">${off
      ? `This ${r.what || 'photo'} is on ${r.drive ? `drive <b>${esc(r.drive)}</b>` : 'a drive'}, which isn't plugged in right now. Plug the drive in, then try again.`
      : `Erabox can't find this ${r.what === 'folder' ? 'folder' : 'file'} anymore. It may have been moved, renamed or deleted outside Erabox. If you moved it, add its new folder with <b>+</b> next to Folders.`}</p>
    <label class="field"><span>Location</span><input readonly value="${esc(r.path)}"></label>
    <div class="mbtns"><button data-r="copy">Copy location</button><button class="primary" data-r="ok">OK</button></div>`);
  c.querySelector('[data-r="ok"]').onclick = () => closeModal();
  c.querySelector('[data-r="copy"]').onclick = () => { navigator.clipboard?.writeText(r.path); toast('Location copied'); };
  c.querySelector('[data-r="ok"]').focus();
}
function confirmBox(title, html, ok = 'OK', danger = false) {
  return new Promise(res => {
    const c = openModal(`<h2>${esc(title)}</h2><p>${html}</p><div class="mbtns"><button data-r="0">Cancel</button><button class="primary" data-r="1" ${danger ? 'style="background:var(--danger);border-color:var(--danger)"' : ''}>${esc(ok)}</button></div>`);
    modalClose = res;
    c.querySelectorAll('[data-r]').forEach(b => b.onclick = () => closeModal(b.dataset.r === '1'));
    c.querySelector('[data-r="1"]').focus();
  });
}
function promptBox(title, label, value = '', ok = 'Save') {
  return new Promise(res => {
    const c = openModal(`<h2>${esc(title)}</h2><label class="field"><span>${esc(label)}</span><input id="pIn" value="${esc(value)}"></label><div class="mbtns"><button data-r="0">Cancel</button><button class="primary" data-r="1">${esc(ok)}</button></div>`);
    modalClose = res;
    const inp = c.querySelector('#pIn');
    const done = v => closeModal(v ? inp.value.trim() || null : null);
    c.querySelector('[data-r="0"]').onclick = () => done(false);
    c.querySelector('[data-r="1"]').onclick = () => done(true);
    inp.onkeydown = e => { if (e.key === 'Enter') done(true); };
    inp.focus(); inp.select();
  });
}

/* ---------------- status / sidebar ---------------- */
const VIEWS = {
  all: ['All photos', 'images'], favorites: ['Favorites', 'heart'], videos: ['Videos', 'video'],
  screenshots: ['Screenshots', 'phone'], recent: ['Recently added', 'clock'], duplicates: ['Duplicates', 'copy'],
  largest: ['Largest files', 'big'], notbacked: ['Not backed up yet', 'cloud'],
  drive: ['Google Drive', 'cloud'], storage: ['Storage', 'disk'], people: ['People', 'person'],
};
const PAGES = new Set(['drive', 'storage', 'people']);
const faceURL = fid => `/face/${fid}.jpg?k=${KEY}`;
function viewTitle() {
  if (VIEWS[S.view]) return VIEWS[S.view][0];
  const [kind, id] = S.view.split(':');
  if (kind === 'person') return S.person?.id === +id ? (S.person.name || 'Unnamed person') : 'Person';
  const list = kind === 'album' ? S.status?.albums : S.status?.folders;
  return list?.find(x => String(x.id) === id)?.name || (kind === 'album' ? 'Album' : 'Folder');
}

function renderNav() {
  const st = S.status; if (!st) return;
  const c = st.counts;
  const item = (v, icon, label, n, extra = '', title = '') =>
    `<button class="nav ${S.view === v ? 'on' : ''}" data-view="${esc(v)}" ${title ? `title="${esc(title)}"` : ''}>${I[icon]}<span>${esc(label)}</span>${extra}${n != null ? `<em>${n.toLocaleString()}</em>` : ''}</button>`;
  let h = '<div class="navh">Library</div>'
    + item('all', 'images', 'All photos', c.all) + item('favorites', 'heart', 'Favorites', c.favorites)
    + item('videos', 'video', 'Videos', c.videos) + item('screenshots', 'phone', 'Screenshots', c.screenshots)
    + item('recent', 'clock', 'Recently added', c.recent)
    + (st.people?.enabled !== false ? item('people', 'person', 'People', st.people?.count || null,
      st.people?.progress?.total ? `<i class="dstate" title="Looking for faces">${Math.floor(st.people.progress.done / st.people.progress.total * 100)}%</i>` : '') : '')
    + '<div class="navh">Cleanup</div>' + item('duplicates', 'copy', 'Duplicates', null)
    + item('largest', 'big', 'Largest files', null)
    + `<button class="nav" data-act="quick">${I.zap}<span>Quick sort</span></button>`
    + (st.sort_undo && Date.now() / 1000 - st.sort_undo.at < 30 * 86400
      ? `<button class="nav" data-act="undoSort" title="Put the files of the last Sort into folders back where they were">${I.refresh}<span>Undo last sort</span><em>${st.sort_undo.count.toLocaleString()}</em></button>` : '')
    + '<div class="navh">Backup</div>' + driveNavItem()
    + item('storage', 'disk', 'Storage', null)
    + `<div class="navh">Albums<button class="mini" data-act="newAlbum" title="New album">${I.plus}</button></div>`
    + (st.albums.length ? st.albums.map(a => item('album:' + a.id, 'album', a.name, a.count)).join('')
      : '<div class="navempty">Select photos, then “Add to album”.</div>')
    + `<div id="dropNewAlbum" class="nav dropnew">${I.plus}<span>Drop here: new album</span></div>`
    + `<div class="navh">Folders<button class="mini" data-act="addFolder" title="Add a folder from this PC">${I.plus}</button></div>`
    + st.folders.map(f => item('folder:' + f.id, 'folder', f.name, f.count, f.online ? '' : `<i class="off" title="${f.drive ? 'Folder not found' : 'Drive not connected. Plug it in to see these photos again.'}">!</i>`, f.path + (f.online ? '' : f.drive ? ' (folder not found)' : ' (drive not connected)'))).join('');
  $('#nav').innerHTML = h;
}
function driveNavItem() {
  const d = S.status.drive, c = S.status.counts.cloud;
  let extra = '';
  if (d.connected) {
    if (d.paused) extra = '<i class="dstate">paused</i>';
    else if (c.queued) extra = `<i class="dstate up">${I.cloudUp}${c.queued.toLocaleString()}</i>`;
    else if (c.error) extra = `<i class="off" title="Some uploads failed">!</i>`;
    else extra = `<i class="dstate ok" title="All queued photos are backed up">${I.cloudOk}</i>`;
  } else extra = '<i class="dstate">off</i>';
  return `<button class="nav ${S.view === 'drive' ? 'on' : ''}" data-view="drive">${I.cloud}<span>Google Drive</span>${extra}</button>`;
}
function renderStorageCard() {
  const st = S.status, el = $('#storageCard');
  const d = st.disk;
  if (!d) { el.hidden = true; return; }
  const usedPct = (1 - d.free / d.total) * 100, low = d.free / d.total < 0.1;
  el.hidden = false;
  el.classList.toggle('on', S.view === 'storage');
  el.innerHTML = `<div class="sc-top"><span>${I.disk}${esc(d.label)} drive</span><b class="${low ? 'low' : ''}">${fmtSize(d.free)} free</b></div>
    <div class="meter sm"><i style="width:${usedPct.toFixed(1)}%" class="${low ? 'low' : ''}"></i></div>
    <div class="sc-bot">Library ${fmtSize(st.counts.bytes)} · ${st.counts.all.toLocaleString()} items</div>`;
}
let moveWasRunning = false;
function renderIndexing() {
  const mv = S.status.move || {}, el = $('#indexing');
  if (mv.running) {
    moveWasRunning = true; el.hidden = false;
    const pct = mv.total_bytes ? mv.bytes / mv.total_bytes * 100 : (mv.total ? mv.done / mv.total * 100 : 0);
    el.innerHTML = `Moving ${esc(mv.src.split(/[\\/]/).pop())} · ${mv.done.toLocaleString()} / ${mv.total.toLocaleString()} files (${fmtSize(mv.bytes)} of ${fmtSize(mv.total_bytes)})<div class="bar"><i style="width:${pct.toFixed(1)}%"></i></div>`;
    return;
  }
  if (moveWasRunning && mv.finished) {
    moveWasRunning = false;
    if (mv.errors?.length) toast(`Moved to ${mv.target}, but ${plural(mv.errors.length, 'file')} couldn't move (they stay in the old folder): ${mv.errors[0]}`, true);
    else toast(`Moved to ${mv.target}`);
    refreshAll();
  }
  const p = S.status.indexing;
  if (!p.total) { el.hidden = true; return; }
  el.hidden = false;
  el.innerHTML = `Indexing ${p.done.toLocaleString()} / ${p.total.toLocaleString()}…<div class="bar"><i style="width:${(p.done / p.total * 100).toFixed(1)}%"></i></div>`;
}

function renderUsbChip() {
  const u = S.status.usb, el = $('#usbChip');
  if (!el) return;
  if (!u || u.stage !== 'copying' || S.usb) { el.hidden = true; return; }
  el.hidden = false;
  const pct = u.bytes ? u.copied_bytes / u.bytes * 100 : 0;
  el.innerHTML = `<span>${I.phone}Copying from phone<em>${Math.floor(pct)}%</em></span><div class="ubar"><i style="width:${pct.toFixed(1)}%"></i></div><small>${(u.copied + u.failed).toLocaleString()} of ${u.total.toLocaleString()}</small>`;
}
$('#usbChip').onclick = () => openUsb();
async function poll() {
  try {
    const st = await api('status');
    const first = !S.status;
    S.status = st;
    if (first) applyTheme(st.theme, false);
    askSaveDir();
    renderNav(); renderIndexing(); renderStorageCard(); renderUsbChip();
    if (S.recv) drawReceive();
    if (S.usb) drawUsb();
    if (S.view === 'drive' && $('#viewer').hidden) renderPage();
    if (S.view === 'people') drawFaceProgress();
    if (first) { S.version = st.version; await load(); }
    else if (st.version !== S.version) { S.version = st.version; S.stale = true; }
    const busy = st.indexing.total > 0;
    const importing = st.usb && st.usb.stage === 'copying';
    // A full rebuild of a big gallery takes a moment, so during imports refresh it less often there,
    // and never while you're scrolling.
    const big = S.items.length > 5000;
    const wait = S.view === 'storage' ? 8000 : importing ? (big ? 20000 : 12000) : busy ? (big ? 15000 : 5000) : 900;
    if (S.stale && $('#viewer').hidden && Date.now() - S.scrolledAt > 1200 && S.view !== 'duplicates' && S.view !== 'drive' && Date.now() - S.lastLoad > wait) {
      S.stale = false; load(true);
    }
  } catch (e) { /* app is closing or busy */ }
  setTimeout(poll, 1500);
}

/* ---------------- loading & rendering ---------------- */
async function load(keepScroll = false) {
  const sc = $('#content').scrollTop;  // pages only
  S.lastLoad = Date.now();
  if (PAGES.has(S.view)) {
    S.items = []; S.index = new Map();
    if (S.view === 'storage') S.stats = await api('stats');
    if (S.view === 'people') S.people = await api('people' + (S.showHidden ? '?hidden=1' : ''));
    renderPage();
    if (keepScroll) $('#content').scrollTop = sc;
    return;
  }
  let items, groups = null;
  if (S.view === 'duplicates') {
    const [d, all] = await Promise.all([api('duplicates'), api('photos?view=all')]);
    const byId = new Map(all.items.map(a => [a[0], toItem(a)]));
    groups = d.groups.map(g => ({ ...g, ids: g.ids.filter(id => byId.has(id)) })).filter(g => g.ids.length > 1);
    items = groups.flatMap(g => g.ids.map(id => byId.get(id)));
  } else {
    const view = S.view;
    const [r, ppl] = await Promise.all([
      api(`photos?view=${encodeURIComponent(view)}&q=${encodeURIComponent(S.q)}`),
      view.startsWith('person:') ? api('people?hidden=1') : null]);
    if (ppl) S.person = ppl.people.find(p => p.id === +view.split(':')[1]) || { id: +view.split(':')[1], name: '' };
    items = r.items.map(toItem);
  }
  // Remember which photo is at the top of the view (after the fetch, so scrolling meanwhile counts),
  // then put that same photo back in the same place. New photos arriving above it don't move you.
  if (keepScroll && !groups && patchTiles(items)) return;
  const anchor = keepScroll ? topTile() : null;
  S.items = items; if (groups) S.groups = groups;
  const sc2 = $('#content').scrollTop;
  S.index = new Map(S.items.map((it, i) => [it.id, i]));
  for (const id of [...S.sel]) if (!S.index.has(id)) S.sel.delete(id);
  render();
  if (!keepScroll) { $('#content').scrollTop = 0; return; }
  $('#content').scrollTop = sc2;
  if (anchor) restoreTile(anchor);
}
/* Same photos in the same order (the usual case while People or video thumbnails are being worked
   on in the background): update only the tiles that changed instead of rebuilding the whole
   gallery, which froze the window for a moment in big libraries. */
const SAME_PLACE = ['id', 'taken', 'added', 'kind'];
const SAME_LOOK = ['thumb', 'fav', 'cloud', 'name', 'size', 'w', 'h'];
function patchTiles(items) {
  const old = S.items;
  if (!old.length || old.length !== items.length || !$('#content .tile')) return false;
  for (let i = 0; i < items.length; i++) if (SAME_PLACE.some(k => old[i][k] !== items[i][k])) return false;
  const c = $('#content');
  for (let i = 0; i < items.length; i++) {
    const it = items[i];
    if (SAME_LOOK.every(k => old[i][k] === it[k])) continue;
    const el = c.querySelector(`.tile[data-i="${i}"]`);
    if (el) el.outerHTML = tile(it, i, S.view === 'largest' ? flatCap(it) : '');
  }
  S.items = items;
  updateSel();
  return true;
}
function topTile() {
  const c = $('#content'), top = c.getBoundingClientRect().top;
  if (c.scrollTop < 5) return { atTop: true };
  for (const el of c.querySelectorAll('.tile')) {
    const r = el.getBoundingClientRect();
    if (r.bottom > top + 2) {
      const it = S.items[+el.dataset.i];
      return it ? { id: it.id, off: r.top - top } : null;
    }
  }
  return null;
}
function restoreTile(a) {
  const c = $('#content');
  if (a.atTop) { c.scrollTop = 0; return; }
  const i = S.index.get(a.id); if (i === undefined) return;
  const el = c.querySelector(`.tile[data-i="${i}"]`); if (!el) return;
  // Months off screen are sized by estimate until drawn, so settle in two passes.
  for (let k = 0; k < 2; k++) c.scrollTop += el.getBoundingClientRect().top - c.getBoundingClientRect().top - a.off;
}

function render() {
  $('#viewTitle').textContent = viewTitle();
  $('#viewCount').textContent = S.view === 'duplicates'
    ? (S.groups.length ? plural(S.groups.length, 'group') : '')
    : plural(S.items.length, 'item');
  renderViewActions();
  const el = $('#content');
  if (!S.items.length) el.innerHTML = emptyState();
  else el.innerHTML = S.view === 'duplicates' ? renderDupes() : S.view === 'largest' ? renderFlat() : renderTimeline();
  sizeMonths();
  updateSel();
}

/* Months off screen aren't drawn (content-visibility), so the browser needs their height up front.
   A flat guess made the scrollbar wrong in big libraries: dragging to the bottom drew the real,
   taller months and threw you back to the middle. Work out each month's height from its days
   instead, the same way the CSS lays them out. Called again when the tile size or window changes. */
function sizeMonths(forget = false) {
  const c = $('#content'), months = c.querySelectorAll('.month[data-days]');
  if (!months.length) return;
  const cs = getComputedStyle(c);
  const W = c.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  const T = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--tile')) || 190;
  const first = months[0], h2 = first.querySelector('h2'), h3 = first.querySelector('.day h3');
  const H2 = h2 ? h2.offsetHeight : 50, H3 = h3 ? h3.offsetHeight + 14 : 36;  // h3 margins 6 + 8
  if (W <= 0) return;
  const perRow = Math.max(1, Math.floor((W + 4) / (T + 4)));
  for (const m of months) {
    let h = H2, lineW = -1, lineH = 0, lines = 0;
    for (const n of m.dataset.days.split(',')) {
      const k = +n, rows = Math.ceil(k / perRow);
      const dw = Math.min(W, Math.min(k, perRow) * (T + 4) - 4), dh = H3 + rows * (T + 4) - 4 + 10;
      if (lineW >= 0 && lineW + 18 + dw <= W + 0.5) { lineW += 18 + dw; lineH = Math.max(lineH, dh); continue; }
      if (lineW >= 0) { h += lineH; lines++; }
      lineW = dw; lineH = dh;
    }
    h += lineH + lines * 6;
    const v = Math.round(h) + 'px';
    // "auto" lets the browser keep a month's real height once it has drawn it. After a zoom or
    // resize those remembered heights are stale, so drop them first (forget) and re-add auto later.
    m.style.containIntrinsicSize = forget ? v : 'auto ' + v;
  }
  if (forget) requestAnimationFrame(() => requestAnimationFrame(() => sizeMonths()));
}
let sizeTimer = 0;
function resizeMonths() { clearTimeout(sizeTimer); sizeTimer = setTimeout(() => sizeMonths(true), 120); }

function tile(it, i, cap = '') {
  const media = it.kind === 'video' && !it.thumb
    ? `<div class="ph">${I.video}<small>${esc(ext(it.name))}</small></div>`
    : it.thumb ? `<img loading="lazy" decoding="async" draggable="false" src="${thumbURL(it)}" alt="">`
      : `<div class="ph">${I.images}<small>${esc(ext(it.name))}</small></div>`;
  return `<div class="tile${S.sel.has(it.id) ? ' sel' : ''}" data-i="${i}" title="${esc(it.name)}">${media}`
    + (it.kind === 'video' ? `<span class="badge vid">${I.play}</span>` : '')
    + (it.fav ? `<span class="badge fav">${I.heart}</span>` : '')
    + (it.cloud === 'done' ? `<span class="badge cl" title="Backed up to Google Drive">${I.cloudOk}</span>`
      : it.cloud === 'queued' ? `<span class="badge cl q" title="Waiting to upload">${I.cloudUp}</span>`
      : it.cloud === 'error' ? `<span class="badge cl err" title="Upload failed">${I.warn}</span>` : '')
    + `<button class="chk" tabindex="-1">${I.check}</button>${cap}</div>`;
}

function renderTimeline() {
  const useAdded = S.view === 'recent';
  const tOf = it => (useAdded ? it.added : it.taken) || 0;
  const monthCount = new Map(), monthDays = new Map();
  for (const it of S.items) {
    const t = tOf(it), d = new Date(t * 1000), k = d.getFullYear() * 100 + d.getMonth(), dk = dayKey(t);
    monthCount.set(k, (monthCount.get(k) || 0) + 1);
    const days = monthDays.get(k) || monthDays.set(k, []).get(k), last = days[days.length - 1];
    if (last && last[0] === dk) last[1]++; else days.push([dk, 1]);
  }
  let h = '', curM = null, curD = null;
  S.items.forEach((it, i) => {
    const t = tOf(it), d = new Date(t * 1000), mk = d.getFullYear() * 100 + d.getMonth(), dk = dayKey(t);
    if (mk !== curM) {
      if (curD !== null) h += '</div></div>';
      if (curM !== null) h += '</div></section>';
      h += `<section class="month" data-days="${monthDays.get(mk).map(x => x[1]).join(',')}"><h2>${esc(F_MONTH.format(d))}<span>${plural(monthCount.get(mk), 'item')}</span></h2><div class="days">`;
      curM = mk; curD = null;
    }
    if (dk !== curD) {
      if (curD !== null) h += '</div></div>';
      h += `<div class="day"><h3><button class="daysel" title="Select this day">${I.check}</button><span>${esc(dayLabel(d))}</span>${useAdded ? '<small>· added</small>' : ''}</h3><div class="grid">`;
      curD = dk;
    }
    h += tile(it, i);
  });
  return h + '</div></div></div></section>';
}

const flatCap = it => `<div class="cap"><b class="sz">${fmtSize(it.size)}</b>${it.w ? ` · ${it.w}×${it.h}` : ''}</div>`;
function renderFlat() {
  const total = S.items.reduce((n, it) => n + (it.size || 0), 0);
  let h = `<div class="dupehead"><div>Your biggest files first. Together these ${plural(S.items.length, 'item')} take <b>${fmtSize(total)}</b>. Big videos are usually the fastest way to free up space.</div></div><div class="grid">`;
  S.items.forEach((it, i) => { h += tile(it, i, flatCap(it)); });
  return h + '</div>';
}

function renderDupes() {
  const extras = S.groups.reduce((n, g) => n + g.ids.length - 1, 0);
  let h = `<div class="dupehead"><div><b>${plural(S.groups.length, 'group')}</b> of duplicates or look-alikes · <b>${plural(extras, 'extra copy').replace('copys', 'copies')}</b> you could remove. The best version of each (highest resolution, favorites first) is marked.</div><button class="primary" data-act="selectExtras">${I.check}Select extras</button></div>`;
  let i = 0;
  for (const g of S.groups) {
    h += `<div class="dupe"><h3><span class="tag ${g.kind}">${g.kind === 'exact' ? 'Exact copies' : 'Look alike'}</span>${esc(dayLabel(new Date(g.taken * 1000)))} · ${g.ids.length} photos</h3><div class="grid">`;
    g.ids.forEach((_, k) => {
      const it = S.items[i];
      h += tile(it, i, `<div class="cap">${k === 0 ? '<b>Best</b> · ' : ''}${it.w && it.h ? `${it.w}×${it.h} · ` : ''}${fmtSize(it.size)}</div>`);
      i++;
    });
    h += '</div></div>';
  }
  return h;
}

function emptyState() {
  const box = (icon, title, text, btns = '') => `<div class="empty"><div class="big">${I[icon]}</div><h2>${esc(title)}</h2><p>${text}</p><div class="row">${btns}</div></div>`;
  if (S.q) return box('search', 'No matches', `Nothing matches “${esc(S.q)}”. Try a file name, a date like <code>2024-05</code>, a month like <code>December</code>, a camera or an album name.`);
  const recv = `<button class="primary" data-act="receive">${I.phone}Receive from phone</button>`;
  const add = `<button data-act="addFolder">${I.folder}Add a folder</button>`;
  switch (S.view) {
    case 'favorites': return box('heart', 'No favorites yet', 'Open a photo and press <kbd>F</kbd>, or select photos and click Favorite.');
    case 'videos': return box('video', 'No videos', 'Videos you receive or add from folders show up here.');
    case 'screenshots': return box('phone', 'No screenshots', 'Screenshots are detected automatically, so they\'re easy to clean up in bulk.');
    case 'recent': return box('clock', 'Nothing new', 'Photos added in the last 30 days appear here.', recv);
    case 'duplicates': return box('check', 'No duplicates found', 'Your library has no exact copies or look-alike photos right now.');
  }
  if (S.view.startsWith('person:')) return box('person', 'No photos', 'This person has no photos left in your library.', `<button data-view="people">${I.person}All people</button>`);
  if (S.view.startsWith('album:')) return box('album', 'This album is empty', 'Select photos anywhere in your library, then choose “Add to album”.');
  if (S.status?.indexing.total) return box('refresh', 'Indexing your photos…', 'Thumbnails appear here as they\'re ready.');
  return box('images', 'No photos yet', 'Send photos from your iPhone or Android phone, or add a folder that already has photos on this PC.', recv + add);
}

function renderViewActions() {
  const v = S.view; let h = '';
  if (v === 'storage') h = `<button class="ghost" data-act="reloadDupes">${I.refresh}Refresh</button>`;
  else if (v.startsWith('album:')) h = `<button class="ghost" data-act="renameAlbum">${I.edit}Rename</button><button class="ghost danger" data-act="deleteAlbum">${I.trash}Delete album</button>`;
  else if (v.startsWith('person:')) h = `<button class="ghost" data-view="people">${I.left}People</button><button class="ghost" data-act="namePerson">${I.edit}${S.person?.name ? 'Rename' : 'Add a name'}</button><button class="ghost" data-act="hidePerson">${I.eyeOff}${S.person?.hidden ? 'Show in People' : 'Hide'}</button>`;
  else if (v === 'people') h = `<button class="ghost" data-act="peopleHidden">${I.eyeOff}${S.showHidden ? 'Hide hidden people' : 'Show hidden people'}</button>`;
  else if (v.startsWith('folder:')) h = `<button class="ghost" data-act="rescan">${I.refresh}Rescan</button><button class="ghost" data-act="subfolders">${I.folder}Choose subfolders</button><button class="ghost" data-act="removeFolder">${I.minus}Remove from library</button>`;
  else if (v === 'duplicates') h = `<button class="ghost" data-act="reloadDupes">${I.refresh}Refresh</button>`;
  $('#viewActions').innerHTML = h;
}

/* ---------------- selection ---------------- */
function toggle(i, shift) {
  const it = S.items[i]; if (!it) return;
  if (shift && S.anchor >= 0) {
    const [a, b] = [Math.min(S.anchor, i), Math.max(S.anchor, i)];
    for (let k = a; k <= b; k++) S.sel.add(S.items[k].id);
  } else {
    S.sel.has(it.id) ? S.sel.delete(it.id) : S.sel.add(it.id);
    S.anchor = i;
  }
  updateSel();
}
function updateSel() {
  for (const t of $$('#content .tile')) {
    const on = S.sel.has(S.items[+t.dataset.i]?.id);
    t.classList.toggle('sel', on);
    t.draggable = on; // selected photos can be dragged onto an album, Favorites or Google Drive
  }
  for (const d of $$('#content .day')) {
    const ts = d.querySelectorAll('.tile');
    d.classList.toggle('allsel', ts.length > 0 && [...ts].every(t => t.classList.contains('sel')));
  }
  const n = S.sel.size;
  document.body.classList.toggle('selecting', n > 0);
  $('#selbar').hidden = !n;
  let bytes = 0;
  for (const id of S.sel) bytes += S.items[S.index.get(id)]?.size || 0;
  $('#selCount').innerHTML = `${n.toLocaleString()} selected <small>${fmtSize(bytes)}</small>`;
  const allFav = n && [...S.sel].every(id => S.items[S.index.get(id)]?.fav);
  $('[data-sel="fav"]').innerHTML = `${I.heart}${allFav ? 'Unfavorite' : 'Favorite'}`;
  $('[data-sel="unalbum"]').hidden = !S.view.startsWith('album:');
  $('[data-sel="notperson"]').hidden = !S.view.startsWith('person:');
}
function selectDay(dayEl) {
  const idx = [...dayEl.querySelectorAll('.tile')].map(t => +t.dataset.i);
  const all = idx.every(i => S.sel.has(S.items[i].id));
  idx.forEach(i => all ? S.sel.delete(S.items[i].id) : S.sel.add(S.items[i].id));
  updateSel();
}
function clearSel() { S.sel.clear(); S.anchor = -1; updateSel(); }

/* ---------------- actions ---------------- */
async function refreshAll() { await load(true); }

async function setFav(ids, value) {
  await api('fav', { ids, value });
  ids.forEach(id => { const it = S.items[S.index.get(id)]; if (it) it.fav = value ? 1 : 0; });
}
async function trashIds(ids, ask = true) {
  if (!ids.length) return false;
  if (ask && !await confirmBox('Move to Recycle Bin?', `${plural(ids.length, 'item')} will be moved to the Windows Recycle Bin. You can restore them from there.`, 'Move to Recycle Bin', true)) return false;
  const r = await api('trash', { ids });
  toast(`Moved ${plural(r.trashed, 'item')} to the Recycle Bin` + (r.errors.length ? ` · ${r.errors.length} failed` : ''), !!r.errors.length);
  return r.trashed > 0;
}
function albumPicker(ids) {
  const albums = S.status.albums;
  const c = openModal(`<h2>Add ${plural(ids.length, 'item')} to an album</h2>
    ${albums.length ? `<div class="alist">${albums.map(a => `<button class="arow" data-aid="${a.id}">${I.album}<span>${esc(a.name)}</span><em>${a.count}</em></button>`).join('')}</div>` : '<p>No albums yet. Create your first one:</p>'}
    <div class="newrow"><input id="naName" placeholder="New album name"><button class="primary" id="naBtn">${I.plus}Create</button></div>
    <div class="mbtns"><button data-r="0">Cancel</button></div>`);
  c.querySelector('[data-r="0"]').onclick = () => closeModal();
  c.querySelectorAll('[data-aid]').forEach(b => b.onclick = () => safe(async () => {
    await api('albums/add', { album: +b.dataset.aid, ids });
    closeModal(); toast(`Added to “${albums.find(a => a.id === +b.dataset.aid).name}”`); refreshAll();
  }));
  const create = () => safe(async () => {
    const name = c.querySelector('#naName').value.trim(); if (!name) return;
    await api('albums/create', { name, ids });
    closeModal(); toast(`Created “${name}” with ${plural(ids.length, 'item')}`); refreshAll();
  });
  c.querySelector('#naBtn').onclick = create;
  c.querySelector('#naName').onkeydown = e => { if (e.key === 'Enter') create(); };
  if (!albums.length) c.querySelector('#naName').focus();
}
// Asks which folders to sort. Folders the person named themselves start unticked.
function sortBox(groups, unread) {
  return new Promise(res => {
    const row = (g, i) => `<label class="ckrow"><input type="checkbox" data-g="${i}" ${g.named ? '' : 'checked'}><span><b>${esc(g.named ? g.path.split(/[\\/]/).pop() : 'Loose photos and date folders')}</b><small>${esc(g.path)}</small></span><em>${g.count.toLocaleString()}</em></label>`;
    const named = groups.some(g => g.named);
    const c = openModal(`<h2>Sort into Year / Month folders?</h2>
      <p>This moves files on disk into Year / Month folders. Albums and favorites stay as they are, and you can undo it.</p>
      ${named ? '<p class="muted">Folders with a name of their own are left alone. Tick one only if you want its photos taken out of it.</p>' : ''}
      <div class="cklist">${groups.map(row).join('')}</div>
      ${unread ? `<p class="muted">${plural(unread, 'photo')} will stay put, because the year folder ${unread === 1 ? 'it' : 'they'} would go into is one Erabox is set not to read.</p>` : ''}
      <p class="muted" id="sortEx"></p>
      <div class="mbtns"><button data-r="0">Cancel</button><button class="primary" data-r="1"></button></div>`);
    modalClose = res;
    const go = c.querySelector('[data-r="1"]');
    const picked = () => [...c.querySelectorAll('[data-g]:checked')].map(b => groups[+b.dataset.g]);
    const draw = () => {
      const p = picked(), n = p.reduce((a, g) => a + g.count, 0);
      go.disabled = !n;
      go.textContent = n ? `Move ${plural(n, 'file')}` : 'Nothing ticked';
      c.querySelector('#sortEx').innerHTML = n ? `For example: <code>${esc(p[0].example)}</code>` : '';
    };
    c.querySelector('.cklist').onchange = draw; draw();
    c.querySelector('[data-r="0"]').onclick = () => closeModal(null);
    go.onclick = () => closeModal(picked().map(g => g.path));
  });
}
async function organizeIds(ids) {
  const plan = await api('organize', { ids, dry_run: true });
  if (!plan.groups.length) { toast(plan.unread ? 'Nothing moved: these photos would go into a year folder that Erabox is set not to read.' : 'Already sorted. Nothing to move.'); return; }
  const groups = await sortBox(plan.groups, plan.unread);
  if (!groups) return;
  const r = await api('organize', { ids, dry_run: false, groups });
  toast(`Moved ${plural(r.moved, 'file')}` + (r.errors.length ? ` · ${r.errors.length} failed: ${r.errors[0]}` : ''), !!r.errors.length,
    r.moved ? { label: 'Undo', run: () => undoSort(false) } : null);
  await poll1(); refreshAll();
}
function undoSort(ask = true) {
  return safe(async () => {
    const n = S.status.sort_undo?.count || 0;
    if (ask && !await confirmBox('Undo the last sort?', `This puts <b>${plural(n, 'file')}</b> back in the folders they were in before.`, 'Put files back')) return;
    const r = await api('organize/undo', {});
    toast(`Put ${plural(r.moved, 'file')} back` + (r.errors.length ? ` · ${r.errors.length} not put back: ${r.errors[0]}` : ''), !!r.errors.length);
    await poll1(); refreshAll();
  });
}
// Checklist of the subfolders Erabox reads. Resolves to the paths NOT to read, or null.
// first: folders/tree of the library folder itself (or of one about to be added).
function subfolderBox(first, ok) {
  return new Promise(res => {
    const key = p => p.toLowerCase();
    const skip = new Map(first.skips.map(p => [key(p), p]));
    const rows = list => list.map(f => {
      const off = skip.has(key(f.path));
      return `<div class="ckitem"><div class="ckline">
        <button class="ckmore" data-more="${esc(f.path)}" aria-label="Show folders inside" aria-expanded="false" ${f.more && !f.own ? '' : 'style="visibility:hidden"'} ${off ? 'disabled' : ''}>${I.right}</button>
        <label class="ckrow"><input type="checkbox" data-p="${esc(f.path)}" ${off ? '' : 'checked'} ${f.own ? 'disabled' : ''}><span><b>${esc(f.name)}</b>${f.own ? '<small>Added to Folders by itself</small>' : ''}</span>${f.count ? `<em>${f.count.toLocaleString()}</em>` : ''}</label>
      </div><div class="cksub" hidden></div></div>`;
    }).join('');
    const c = openModal(`<h2>Which folders should Erabox read?</h2>
      <p class="muted">Untick a folder to keep its photos out of Erabox. Your files aren't moved or deleted. Photos directly in <b>${esc(first.root)}</b> are always read, and so are folders you make there later.</p>
      <div class="ckall"><button class="ghost" data-all="1">Tick all</button><button class="ghost" data-all="0">Untick all</button></div>
      <div class="cklist">${rows(first.folders)}</div>
      <div class="mbtns"><button data-r="0">Cancel</button><button class="primary" data-r="1">${esc(ok)}</button></div>`);
    modalClose = res;
    const set = (b, on) => {
      const p = b.dataset.p, item = b.closest('.ckitem'), more = item.querySelector('.ckmore'), sub = item.querySelector('.cksub');
      b.checked = on;
      for (const k of [...skip.keys()]) if (k === key(p) || k.startsWith(key(p) + '/') || k.startsWith(key(p) + '\\')) skip.delete(k);
      if (!on) skip.set(key(p), p);
      more.disabled = !on;
      more.setAttribute('aria-expanded', 'false');
      sub.hidden = true; sub.innerHTML = '';
    };
    const list = c.querySelector('.cklist');
    list.onchange = e => { if (e.target.dataset.p) set(e.target, e.target.checked); };
    list.onclick = e => {
      const m = e.target.closest('[data-more]'); if (!m || m.disabled) return;
      safe(async () => {
        const sub = m.closest('.ckitem').querySelector('.cksub');
        const open = m.getAttribute('aria-expanded') !== 'true';
        if (open && !sub.innerHTML) sub.innerHTML = rows((await api('folders/tree', { root: first.root, path: m.dataset.more })).folders);
        if (m.disabled) { sub.innerHTML = ''; return; } // unticked while loading
        m.setAttribute('aria-expanded', open); sub.hidden = !open;
      });
    };
    c.querySelectorAll('[data-all]').forEach(a => a.onclick = () =>
      list.querySelectorAll(':scope > .ckitem > .ckline [data-p]:not(:disabled)').forEach(b => set(b, a.dataset.all === '1')));
    c.querySelector('[data-r="0"]').onclick = () => closeModal(null);
    c.querySelector('[data-r="1"]').onclick = () => closeModal([...skip.values()]);
  });
}
async function chooseSubfolders(path) {
  const t = await api('folders/tree', { root: path });
  if (!t.folders.length) { toast('There are no folders inside this one.'); return; }
  const skip = await subfolderBox(t, 'Save'); if (!skip) return;
  const d = await api('folders/choose', { id: t.id, skip });
  if (d.marked && !await confirmBox('Keep these photos out of Erabox?', `<b>${plural(d.marked, 'photo')}</b> in the folders you unticked ${d.marked === 1 ? 'is a favorite or in an album' : 'are favorites or in albums'}. They leave your favorites and albums, and ticking the folder again doesn't bring that back. The files stay where they are.`, 'Continue')) return;
  await api('folders/choose', { id: t.id, skip, dry_run: false });
  toast('Saved. Updating your library…'); await poll1(); refreshAll();
}
// Where received and imported photos go. Any drive works, external drives too.
function changeSaveDir() {
  return safe(async () => {
    const p = await pickFolderPath('Save new photos to (any drive, external drives too)'); if (!p) return;
    const r = await api('phone/savedir', { path: p }); await poll1();
    toast(`New photos will be saved to ${r.path || p}`);
    if (S.view === 'storage') { S.stats = await api('stats'); renderPage(); }
    if (r.added && $('#modal').hidden) await askSubfolders(r.path);
  });
}
// "Save to" picker for each import: the current folder, folders used before (other drives,
// external drives), Pictures\Erabox, or any other folder.
function fillSaveSelect(sel) {
  if (!sel || document.activeElement === sel) return;
  const p = S.status.phone;
  const opts = (p.save_choices || []).map(c => `<option value="${esc(c.path)}"${c.path === p.save_wanted ? ' selected' : ''}${c.online ? '' : ' disabled'}>${esc(c.path)}  ·  ${c.online ? (c.free != null ? fmtSize(c.free) + ' free' : '') : 'not connected'}</option>`).join('')
    + '<option value="__pick">Another folder or drive…</option>';
  if (sel.dataset.sig !== opts) { sel.innerHTML = opts; sel.dataset.sig = opts; }
  sel.onchange = () => safe(async () => {
    const v = sel.value;
    sel.dataset.sig = '';
    sel.blur();
    if (v === '__pick') await changeSaveDir();
    else { await api('phone/savedir', { path: v }); await poll1(); toast(`Saving to ${v}`); }
    fillSaveSelect(sel);
  });
}
// First time Erabox opens: ask where photos from the phone should go.
let askedSaveDir = false;
function askSaveDir() {
  const p = S.status.phone;
  if (askedSaveDir || !p.ask_save_dir || !$('#modal').hidden) return;
  askedSaveDir = true;
  const here = (p.save_choices || []).find(c => c.path === p.save_wanted);
  const c = openModal(`<h2>Where should Erabox save your photos?</h2>
    <p class="muted">Photos you move off your phone (over Wi-Fi or with a cable) are saved in this folder. You can pick another drive or an external drive, and you can change it every time you import.</p>
    <div class="savepick">
      <button class="savech" data-sp="here">${I.disk}<span><b>This PC</b><small>${esc(p.save_wanted)}${here?.free != null ? ` · ${fmtSize(here.free)} free` : ''}</small></span></button>
      <button class="savech" data-sp="pick">${I.folder}<span><b>Choose a folder</b><small>Another drive or an external hard drive</small></span></button>
    </div>`);
  c.querySelector('[data-sp="here"]').onclick = () => safe(async () => { await api('phone/savedir', { path: p.save_wanted }); closeModal(); await poll1(); });
  c.querySelector('[data-sp="pick"]').onclick = () => safe(async () => {
    const f = await pickFolderPath('Save photos to'); if (!f) return;
    const r = await api('phone/savedir', { path: f }); closeModal(); await poll1();
    toast(`Photos will be saved to ${r.path || f}`);
    if (r.added) await askSubfolders(r.path);
  });
}
// The save folder also joins the library. When it already holds folders (a whole drive, say), ask which to read.
async function askSubfolders(path) {
  if ((await api('folders/tree', { root: path })).folders.length) await chooseSubfolders(path);
}
function saveOfflineNote() {
  const p = S.status.phone;
  return p.save_offline ? `<div class="note">${I.warn}<span><b>${esc(p.save_wanted)}</b> isn't connected right now, so new photos go to <b>${esc(p.save_dir)}</b> on this PC. Plug the drive back in and Erabox switches back by itself.</span></div>` : '';
}
async function pickFolderPath(title) {
  const r = await api('folders/pick', {});
  if (r.native) return r.path || null;
  return promptBox(title, 'Paste the full folder path, e.g. C:\\Users\\you\\Pictures');
}

const actions = {
  receive: openReceive,
  quick: () => startQuick(),
  async newAlbum() {
    const name = await promptBox('New album', 'Album name', '', 'Create');
    if (!name) return;
    const r = await api('albums/create', { name, ids: [...S.sel] });
    toast(`Created “${name}”`); await poll1(); go('album:' + r.id);
  },
  changeSaveDir,
  async addFolder() {
    const p = await pickFolderPath('Add a folder');
    if (!p) return;
    const t = await api('folders/tree', { root: p });
    if (t.id != null) return chooseSubfolders(t.root); // already here: change what it reads
    const skip = t.folders.length ? await subfolderBox(t, 'Add folder') : [];
    if (!skip) return;
    await api('folders/add', { path: p, skip });
    toast('Folder added. Indexing photos…'); await poll1();
  },
  async renameAlbum() {
    const id = +S.view.split(':')[1];
    const name = await promptBox('Rename album', 'Album name', viewTitle());
    if (!name) return;
    await api('albums/rename', { album: id, name }); await poll1(); render();
  },
  async deleteAlbum() {
    const id = +S.view.split(':')[1];
    if (!await confirmBox('Delete album?', `“${esc(viewTitle())}” will be deleted. The photos stay in your library.`, 'Delete album', true)) return;
    await api('albums/delete', { album: id }); toast('Album deleted'); await poll1(); go('all');
  },
  undoSort: () => undoSort(),
  async subfolders() {
    const f = S.status.folders.find(x => 'folder:' + x.id === S.view);
    if (f) await chooseSubfolders(f.path);
  },
  async removeFolder() {
    const id = +S.view.split(':')[1];
    if (!await confirmBox('Remove folder from library?', `“${esc(viewTitle())}” will no longer show in Erabox. <b>The files stay on your PC.</b>`, 'Remove')) return;
    await api('folders/remove', { id }); toast('Folder removed from library'); await poll1(); go('all');
  },
  async namePerson() {
    const p = S.person; if (!p) return;
    await renamePerson(p);
  },
  async hidePerson() {
    const p = S.person; if (!p) return;
    await api('people/hide', { person: p.id, value: !p.hidden });
    toast(p.hidden ? 'Back in People' : 'Hidden from People. Show it again from People › Show hidden people.');
    if (!p.hidden) go('people'); else { p.hidden = false; renderViewActions(); }
  },
  async peopleHidden() { S.showHidden = !S.showHidden; await load(true); },
  async peopleToggle() {
    const on = !S.people?.enabled;
    if (!on && !await confirmBox('Turn off People?', 'Erabox stops looking for faces in new photos. The people you already have stay until you choose “Forget all faces”.', 'Turn off')) return;
    await api('people/enabled', { value: on }); await poll1(); await load(true);
  },
  async peopleForget() {
    if (!await confirmBox('Forget all faces?', 'This deletes every face, name and person group Erabox made. Your photos are not touched. If People is on, Erabox starts looking for faces again from scratch.', 'Forget all faces', true)) return;
    await api('people/forget', {}); toast('All faces forgotten'); S.showHidden = false; await poll1(); await load(true);
  },
  async rescan() { await api('rescan', {}); toast('Rescanning…'); },
  async reloadDupes() { await load(true); },
  selectExtras() {
    let i = 0;
    for (const g of S.groups) { g.ids.forEach((_, k) => { if (k > 0) S.sel.add(S.items[i].id); i++; }); }
    updateSel();
    toast(`Selected ${plural(S.sel.size, 'extra')}. Review, then click Recycle Bin.`);
  },
};
async function poll1() {
  S.status = await api('status'); renderNav(); renderIndexing();
}
function go(view) {
  if (view === S.view) return;
  S.view = view; S.sel.clear(); S.anchor = -1;
  if (view === 'duplicates') { S.q = ''; $('#search').value = ''; }
  renderNav();
  $('#content').innerHTML = '';
  safe(() => load());
}

const selActions = {
  fav: () => safe(async () => {
    const ids = [...S.sel]; const allFav = ids.every(id => S.items[S.index.get(id)]?.fav);
    await setFav(ids, !allFav);
    toast(allFav ? 'Removed from favorites' : `Added ${plural(ids.length, 'item')} to favorites`);
    refreshAll();
  }),
  album: () => albumPicker([...S.sel]),
  unalbum: () => safe(async () => {
    const ids = [...S.sel];
    await api('albums/remove', { album: +S.view.split(':')[1], ids });
    toast(`Removed ${plural(ids.length, 'item')} from the album`); clearSel(); refreshAll();
  }),
  organize: () => safe(() => organizeIds([...S.sel])),
  drive: () => safe(async () => {
    if (!S.status.drive.connected) { go('drive'); toast('Connect Google Drive first, then upload.'); return; }
    const ids = [...S.sel];
    const r = await api('drive/upload', { ids });
    toast(`Uploading ${plural(ids.length, 'item')} to My Drive › Erabox (sorted by year & month)`);
    clearSel(); refreshAll();
  }),
  trash: () => safe(async () => { if (await trashIds([...S.sel])) { clearSel(); refreshAll(); } }),
  notperson: () => safe(async () => {
    const ids = [...S.sel];
    await api('people/remove', { person: +S.view.split(':')[1], ids });
    toast(`Took ${plural(ids.length, 'photo')} out. Erabox won't put them back here.`); clearSel(); refreshAll();
  }),
  clear: clearSel,
};

/* ---------------- viewer ---------------- */
function openViewer(i, quick = false) {
  if (!S.items[i]) return;
  S.vIdx = i; S.quick = quick;
  $('#viewer').hidden = false; $('#vHint').hidden = !quick;
  showViewer();
}
function startQuick() {
  if (!S.items.length) { toast('No photos in this view to sort.'); return; }
  openViewer(0, true);
}
function closeViewer() {
  // Stop converting the video that was open, so ffmpeg doesn't keep running in the background.
  const cur = S.items[S.vIdx];
  if (cur?.kind === 'video' && $('#vMedia .vconv, #vMedia .vlive')) api('video/' + cur.id + '/cancel', {}).catch(() => {});
  $('#viewer').hidden = true; S.quick = false; $('#vMedia').innerHTML = '';
  if (S.dirty) { S.dirty = false; refreshAll(); }
}
function showViewer() {
  const it = S.items[S.vIdx];
  if (!it) { closeViewer(); return; }
  $('#vName').textContent = it.name;
  $('#vDate').textContent = F_FULL.format(new Date(it.taken * 1000));
  $('#vCounter').textContent = `${(S.vIdx + 1).toLocaleString()} / ${S.items.length.toLocaleString()}`;
  $('#vFav').classList.toggle('on', !!it.fav);
  $('.vnav.prev').style.visibility = S.vIdx > 0 ? '' : 'hidden';
  $('.vnav.next').style.visibility = S.vIdx < S.items.length - 1 ? '' : 'hidden';
  const m = $('#vMedia');
  m.dataset.vid = it.id;
  if (it.kind === 'video') {
    m.innerHTML = '';
    playVideo(m, it);
  } else {
    m.innerHTML = (it.thumb ? `<img class="lo" src="${thumbURL(it)}" alt="">` : '') + `<img class="hi" src="${viewURL(it)}" alt="">`;
    const hi = m.querySelector('.hi');
    hi.onload = () => m.querySelector('.lo')?.remove();
    hi.onerror = async () => {
      if (await showOffline(m, it)) return;
      m.querySelector('.lo') || (m.innerHTML = `<div class="verr">${I.images}<div>Can't display this file</div><button data-vact="reveal">${I.folder}Show in folder</button></div>`);
    };
  }
  for (const d of [1, -1, 2]) { const n = S.items[S.vIdx + d]; if (n && n.kind === 'image') new Image().src = viewURL(n); }
  if (!$('#vPanel').hidden) loadInfo(it);
}
// Videos: play the file as it is when this PC can. iPhone HEVC videos need Windows' paid
// HEVC codec, so for those Erabox makes a playable H.264 copy once (see video.py) and plays that.
// A photo on an external drive that isn't plugged in: keep its thumbnail and say where it is.
async function showOffline(m, it) {
  const d = await api('photo/' + it.id).catch(() => null);
  if (!d || d.online !== false || !stillShowing(m, it)) return false;
  const where = d.drive ? `drive ${esc(d.drive)}` : 'a drive';
  const msg = `This is on ${where}, which isn't connected. Plug it in to see it.`;
  m.querySelector('.hi')?.remove();
  if (m.querySelector('.lo')) m.insertAdjacentHTML('beforeend', `<div class="vlive">${msg}</div>`);
  else m.innerHTML = `<div class="verr">${I.disk}<div>${msg}</div></div>`;
  return true;
}
const HEVC_OK = (() => { try { return MediaSource.isTypeSupported('video/mp4; codecs="hvc1.2.4.L153.B0"'); } catch { return false; } })();
const stillShowing = (m, it) => m.dataset.vid == it.id && !$('#viewer').hidden;
const videoError = (m, msg) => {
  m.innerHTML = `<div class="verr">${I.video}<div>This video can't play inside Erabox${msg ? `<br><small>${esc(msg)}</small>` : ''}</div><button data-vact="reveal">${I.folder}Show in folder</button></div>`;
  const it = S.items[S.vIdx];
  if (it) showOffline(m, it);  // its drive is unplugged: say so instead
};
async function playVideo(m, it) {
  const info = await api('video/' + it.id).catch(() => null);
  if (!stillShowing(m, it)) return;
  if (info?.ready) return playConverted(m, it);
  if (info?.hevc && !HEVC_OK && info.can_convert) return convertVideo(m, it);
  m.innerHTML = `<video src="${viewURL(it)}"${it.thumb ? ` poster="${thumbURL(it)}"` : ""} controls autoplay playsinline></video>`;
  const v = m.querySelector('video');
  const fallback = () => { if (stillShowing(m, it) && m.contains(v)) info?.can_convert ? convertVideo(m, it) : videoError(m); };
  v.onerror = fallback;
  v.onloadedmetadata = () => { if (!v.videoWidth) fallback(); };  // sound but no picture
}
// Once this video plays, get the next one in the list ready in the background.
async function prepareNext(it) {
  const i = S.items.findIndex(x => x.id === it.id), n = S.items[i + 1];
  if (!n || n.kind !== 'video' || HEVC_OK) return;
  const info = await api('video/' + n.id).catch(() => null);
  if (info?.hevc && info.can_convert && !info.ready && info.state !== 'running') api('video/' + n.id + '/convert', { prepare: 1 }).catch(() => {});
}
function playConverted(m, it) {
  prepareNext(it);
  m.innerHTML = `<video src="/play/${it.id}?k=${KEY}&v=${it.size}" controls autoplay playsinline></video>`;
  m.querySelector('video').onerror = () => stillShowing(m, it) && videoError(m);
}
function showConverting(m) {
  m.innerHTML = `<div class="verr vconv">${I.video}<div>Getting this video ready to play…<br><small>This PC can't play iPhone (HEVC) videos by itself, so Erabox makes a playable copy once.<br>Your original video isn't changed.</small></div>
    <div class="vbar"><i></i></div><small class="vpct">Starting…</small></div>`;
}
async function convertVideo(m, it) {
  showConverting(m);
  let liveFailed = false;  // if playing while converting fails, wait for the finished copy instead
  let r = await api('video/' + it.id + '/convert', {}).catch(e => ({ state: 'error', error: e.message }));
  let v = null;
  while (r.state === 'running') {
    if (!stillShowing(m, it)) return;  // it keeps converting in the background
    if (r.playable && !liveFailed && (!v || v.dataset.attempt != r.attempt)) {
      v = playLive(m, it, r.attempt, () => { liveFailed = true; v = null; showConverting(m); });
    }  // start watching while the rest converts
    const bar = m.querySelector('.vbar i'), pct = m.querySelector('.vpct');
    if (bar) bar.style.width = Math.round(r.progress * 100) + '%';
    if (pct) pct.textContent = r.progress >= 0.01 ? Math.round(r.progress * 100) + '%' : 'Starting…';
    await new Promise(res => setTimeout(res, 400));
    r = await api('video/' + it.id).catch(() => r);
  }
  if (!stillShowing(m, it)) return;
  if (r.state !== 'done' && !r.ready) return videoError(m, r.error);
  if (!v || !m.contains(v)) return playConverted(m, it);
  prepareNext(it);
  // Finished while playing: move to the finished copy at the same moment, so seeking works.
  const t = v.currentTime, paused = v.paused || v.ended;
  v.dataset.final = 1;
  m.querySelector('.vlive')?.remove();
  v.src = `/play/${it.id}?k=${KEY}&v=${it.size}`;
  v.addEventListener('loadedmetadata', () => { v.currentTime = Math.min(t, v.duration || t); if (!paused) v.play().catch(() => {}); }, { once: true });
  v.onerror = () => stillShowing(m, it) && m.contains(v) && videoError(m);
}
function playLive(m, it, attempt, onFail) {
  m.innerHTML = `<video src="/play/${it.id}?k=${KEY}&v=${it.size}&live=${attempt}" controls autoplay playsinline></video>
    <div class="vlive">Still preparing <span class="vpct"></span>: you can skip ahead once it's done</div>`;
  const v = m.querySelector('video');
  v.dataset.attempt = attempt;
  v.onerror = () => {
    if (!stillShowing(m, it) || !m.contains(v) || v.dataset.final) return;
    onFail();
  };
  return v;
}
function step(d) {
  const n = S.vIdx + d;
  if (n < 0) return;
  if (n >= S.items.length) {
    if (S.quick) { toast('All done! You reached the end of this view.'); closeViewer(); }
    return;
  }
  S.vIdx = n; showViewer();
}
async function loadInfo(it) {
  const p = $('#vPanel');
  const d = await api('photo/' + it.id).catch(() => null);
  if (!d || S.items[S.vIdx]?.id !== it.id) return;
  S.vFaces = d.faces || [];
  const row = (k, v) => v ? `<div><dt>${k}</dt><dd>${v}</dd></div>` : '';
  p.innerHTML = `<h4>Details</h4><dl>
    ${row('Taken', esc(F_FULL.format(new Date(d.taken * 1000))))}
    ${row('File', esc(d.name))}
    ${row('Size', `${fmtSize(d.size)}${d.width ? ` · ${d.width} × ${d.height}` : ''}${d.width ? ` · ${(d.width * d.height / 1e6).toFixed(1)} MP` : ''}`)}
    ${row('Camera', esc([d.make, d.model].filter(Boolean).join(' ')))}
    ${row('People', d.faces?.length ? `<div class="chips">${d.faces.map(f => `<button class="chip face${f.name ? '' : ' unnamed'}" data-face="${f.id}" data-fname="${esc(f.name)}" title="${f.name ? 'Change who this is' : 'Name this person'}"><img src="${faceURL(f.id)}" alt="">${esc(f.name || 'Add name')}</button>`).join('')}</div>` : '')}
    ${row('Albums', d.albums.length ? `<div class="chips">${d.albums.map(a => `<span class="chip">${esc(a.name)}</span>`).join('')}</div>` : '')}
    ${row('Location', `<code>${esc(d.path)}</code>`)}
    ${row('Added', d.source === 'phone' ? 'Received from phone' : 'Found in folder')}
    ${row('Google Drive', d.cloud_state === 'done' ? `Backed up to<br><span class="dpath">Erabox › ${driveRel(d.taken)}</span> · <a href="#" data-drive-file="${esc(d.cloud_id)}">open in Drive</a>`
      : d.cloud_state === 'queued' ? 'Waiting to upload' : d.cloud_state === 'error' ? `Failed: ${esc(d.cloud_error || '')}` : 'Not backed up')}
  </dl><div class="mbtns" style="justify-content:flex-start"><button data-vact="reveal">${I.folder}Show in folder</button></div>`;
}
const vActions = {
  async fav() {
    const it = S.items[S.vIdx]; if (!it) return;
    await setFav([it.id], !it.fav); S.dirty = true;
    $('#vFav').classList.toggle('on', !!it.fav);
    if (S.quick && it.fav) step(1);
  },
  async trash() {
    const it = S.items[S.vIdx]; if (!it) return;
    if (!await trashIds([it.id], false)) return;
    S.items.splice(S.vIdx, 1); S.sel.delete(it.id);
    S.index = new Map(S.items.map((x, i) => [x.id, i]));
    S.dirty = true;
    if (S.vIdx >= S.items.length) S.vIdx = S.items.length - 1;
    if (S.vIdx < 0) closeViewer(); else showViewer();
  },
  album() { const it = S.items[S.vIdx]; if (it) albumPicker([it.id]); },
  info() {
    const p = $('#vPanel'); p.hidden = !p.hidden;
    if (!p.hidden) loadInfo(S.items[S.vIdx]);
  },
  reveal() { const it = S.items[S.vIdx]; if (it) revealFile(it.id); },
};

/* ---------------- receive from phone ---------------- */
function openReceive() {
  const st = S.status.phone;
  openModal(`<div class="recv"><div class="qrbox"><canvas id="qr" width="250" height="250"></canvas></div><div class="rinfo">
    <h2>Send photos from your phone</h2>
    <ol><li>Connect the phone to the <b>same Wi-Fi</b> as this PC.</li>
    <li>Scan the code with the camera (iPhone or Android).</li>
    <li>Tap <b>Choose photos &amp; videos</b> and pick from your gallery.</li></ol>
    <div class="usbcta">${I.phone}<span><b>Moving hundreds of photos?</b> Use a USB cable instead. It's faster and needs no free space on the phone.</span><button class="primary" id="rUsb">Use a cable</button></div>
    <div class="urlrow"><input id="rUrl" readonly><button id="rCopy">Copy</button></div>
    <div class="rrow">Network <select id="rIp"></select><button class="ghost" id="rNew" title="Make a new link; the old one stops working">New link</button></div>
    <label class="rrow saverow">Save to <select id="rDir"></select></label>
    <div id="rOff"></div>
    <div id="rState" class="rstate"></div>
    <div class="small">Phone not connecting? Make sure Windows treats your Wi-Fi as a <b>Private</b> network, and that Erabox is allowed through the firewall.</div>
  </div></div><div class="mbtns"><button id="rDone">Done</button></div>`, 'wide');
  S.recv = { base: st.received, visits: st.visits, url: null };
  $('#rDone').onclick = () => closeModal();
  $('#rUsb').onclick = () => openUsb();
  $('#rCopy').onclick = () => { navigator.clipboard?.writeText($('#rUrl').value); toast('Link copied'); };
  $('#rIp').onchange = e => safe(async () => { await api('phone/ip', { ip: e.target.value }); await poll1(); drawReceive(); });
  $('#rNew').onclick = () => safe(async () => { await api('phone/newlink', {}); await poll1(); drawReceive(); toast('New link made. Scan the new code.'); });
  drawReceive();
}
async function drawReceive() {
  const R = S.recv; if (!R || !$('#qr')) return;
  const p = S.status.phone;
  if (R.url !== p.url) {
    R.url = p.url;
    $('#rUrl').value = p.url;
    $('#rIp').innerHTML = p.ips.map(ip => `<option ${ip === p.ip ? 'selected' : ''}>${esc(ip)}</option>`).join('');
    const r = await api('qr?text=' + encodeURIComponent(p.url)).catch(() => ({}));
    drawQR($('#qr'), r.matrix);
  }
  fillSaveSelect($('#rDir'));
  $('#rOff').innerHTML = saveOfflineNote();
  const st = $('#rState'), got = p.received - R.base;
  if (p.error && got <= 0) { st.className = 'rstate bad'; st.textContent = 'Problem: ' + p.error; }
  else if (got > 0) { st.className = 'rstate ok'; st.innerHTML = `${I.check} Received ${plural(got, 'file')}. They're in your library now.`; }
  else if (p.visits > R.visits) { st.className = 'rstate ok'; st.innerHTML = `<span class="pulse"></span>${esc(p.device || 'Phone')} connected. Choose photos on the phone.`; }
  else { st.className = 'rstate'; st.innerHTML = '<span class="pulse"></span>Waiting for your phone…'; }
}
/* ---------------- import over USB cable ---------------- */
function openUsb() {
  openModal(`<h2>Import from your phone with a USB cable</h2><div id="usbBody"></div><label class="rrow saverow" id="uSaveRow">Save to <select id="uDir"></select></label><div id="uOff"></div><div class="mbtns" id="usbBtns"></div>`, 'wide');
  S.usb = { sel: null, open: new Set(), drawn: '' };
  renderUsbChip();
  drawUsb();
}
const monthName = m => m === 'unknown' ? 'Unknown date' : F_MONTH.format(new Date(+m.slice(0, 4), +m.slice(5, 7) - 1, 1));
function usbPickSummary(groups) {
  let n = 0, b = 0;
  for (const g of groups) if (S.usb.sel.has(g.month)) { n += g.new; b += g.new_bytes; }
  return { n, b };
}
function drawUsb(force) {
  const U = S.usb, body = $('#usbBody'); if (!U || !body) return;
  const copying = S.status.usb?.stage === 'copying';
  $('#uSaveRow').hidden = copying;
  fillSaveSelect($('#uDir'));
  $('#uOff').innerHTML = copying ? '' : saveOfflineNote();
  const st = S.status.usb || { stage: 'idle' };
  const btns = $('#usbBtns');
  const sig = st.stage + (st.stage === 'ready' ? st.total : '');
  if (st.stage === 'idle') {
    if (U.drawn === sig && !force) return; U.drawn = sig;
    body.innerHTML = `<ol class="usbsteps">
      <li>Plug your phone into this PC with its cable.</li>
      <li>Unlock the phone. On iPhone tap <b>Trust</b> (and enter your passcode). On Android choose <b>File transfer</b>.</li>
      <li>Click <b>Find my phone</b>.</li></ol>
      <div class="small"><b>Tips for iPhone.</b> For the quickest, full-quality copy, set <b>Settings → Photos → Transfer to Mac or PC</b> to <b>Keep Originals</b>.
      If Windows doesn't see the iPhone, install the free <b>Apple Devices</b> app from the Microsoft Store, then plug it in again.
      While it copies, close any File Explorer window showing the phone, and the Photos and Apple Devices apps, so they don't hold the phone.
      Only photos that are actually stored on the phone show up. Photos kept only in iCloud (with Optimize iPhone Storage) stay in iCloud.</div>`;
    btns.innerHTML = `<button id="uClose">Close</button><button class="primary" id="uScan">Find my phone</button>`;
    $('#uClose').onclick = () => closeModal();
    $('#uScan').onclick = () => safe(async () => { await api('usb/scan', {}); await poll1(); drawUsb(); });
    return;
  }
  if (st.stage === 'scanning') {
    body.innerHTML = `<div class="rstate"><span class="pulse"></span>Reading your phone… ${st.found ? plural(st.found, 'item') + ' found so far' : ''}</div>
      <div class="small">Keep the phone unlocked. The first read after you plug the phone in is slow, about 25 items a second, so a phone with 20,000 photos takes around 15 minutes.
      This is a Windows limit, not Erabox: Windows has to ask the phone about every file one by one.
      Erabox remembers what it read, so next time it only reads folders that changed (usually just the newest month), even after you unplug. If you cancel, what's been read so far is kept too.</div>`;
    if (U.drawn !== sig) { U.drawn = sig; btns.innerHTML = `<button id="uCancel">Cancel</button>`; $('#uCancel').onclick = () => safe(async () => { await api('usb/cancel', {}); await poll1(); drawUsb(); }); }
    return;
  }
  if (st.stage === 'error') {
    if (U.drawn === sig + st.error && !force) return; U.drawn = sig + st.error;
    body.innerHTML = `<div class="rstate bad">${esc(st.error)}</div>
      ${st.seen ? `<details class="small useen"><summary>What Windows sees (for support)</summary><pre id="uSeen">${esc(st.seen.length ? [...new Set(st.seen)].join('\n') : 'Nothing at all under This PC.')}</pre><button id="uCopySeen">Copy</button></details>` : ''}
      <div class="small">Check that the cable is plugged in, the phone is unlocked, and you tapped <b>Trust</b> on the iPhone. If Windows still doesn't see an iPhone, install the free <b>Apple Devices</b> app from the Microsoft Store.</div>`;
    btns.innerHTML = `<button id="uClose">Close</button><button class="primary" id="uScan">Try again</button>`;
    $('#uClose').onclick = () => closeModal();
    $('#uScan').onclick = () => safe(async () => { await api('usb/scan', {}); await poll1(); drawUsb(); });
    if ($('#uCopySeen')) $('#uCopySeen').onclick = () => { navigator.clipboard?.writeText(st.error + '\n' + $('#uSeen').textContent); toast('Copied'); };
    return;
  }
  if (st.stage === 'ready') {
    const groups = st.groups || [];
    if (!U.sel) U.sel = new Set(groups.filter(g => g.new > 0).map(g => g.month));
    if (U.drawn === sig && !force) return; U.drawn = sig;
    const years = [];
    for (const g of groups) {
      const y = g.month === 'unknown' ? 'Unknown' : g.month.slice(0, 4);
      let Y = years.find(x => x.y === y); if (!Y) { Y = { y, months: [] }; years.push(Y); }
      Y.months.push(g);
    }
    const sum = (ms, k) => ms.reduce((a, g) => a + g[k], 0);
    const allNew = groups.filter(g => g.new > 0);
    const allOn = allNew.length && allNew.every(g => U.sel.has(g.month));
    const box = (on, some) => `<span class="ucb ${on ? 'on' : some ? 'some' : ''}">${on ? I.check : ''}</span>`;
    const { n, b } = usbPickSummary(groups);
    body.innerHTML = `<p>${esc(st.devices.join(', '))}: ${st.total.toLocaleString()} photos and videos. Pick the years or months to copy to this PC.</p>
      <div class="ulist">
        <button class="urow uall" data-all>${box(allOn, allNew.some(g => U.sel.has(g.month)))}<span><b>Everything new</b></span><em>${plural(sum(groups, 'new'), 'item')} · ${fmtSize(sum(groups, 'new_bytes'))}</em></button>
        ${years.map(Y => {
          const yn = Y.months.filter(g => g.new > 0), on = yn.length && yn.every(g => U.sel.has(g.month)), some = yn.some(g => U.sel.has(g.month));
          const open = U.open.has(Y.y);
          return `<div class="uyear"><button class="urow" data-uyear="${Y.y}">${box(on, some)}<span><b>${esc(Y.y)}</b></span><em>${uCount(sum(Y.months, 'new'), sum(Y.months, 'count'))} · ${fmtSize(sum(Y.months, 'new_bytes'))}</em></button><button class="ghost utog" data-tog="${Y.y}" title="Show months">${open ? '▾' : '▸'}</button></div>
            ${open ? Y.months.map(g => `<button class="urow umonth" data-umonth="${g.month}" ${g.new ? '' : 'disabled'}>${box(U.sel.has(g.month) && g.new, false)}<span>${esc(monthName(g.month))}</span><em>${uCount(g.new, g.count)}${g.videos ? ' · ' + plural(g.videos, 'video') : ''} · ${fmtSize(g.new_bytes)}</em></button>`).join('') : ''}`;
        }).join('')}
      </div>
      <div class="small">Copies stay on your phone. Photos you already imported are skipped. After the import, check them in Erabox, then delete them on your phone to free up space (and empty <b>Recently Deleted</b> in Photos).</div>`;
    btns.innerHTML = `<button id="uClose">Close</button><button class="ghost" id="uRescan">Read phone again</button><button class="primary" id="uGo" ${n ? '' : 'disabled'}>Import ${plural(n, 'item')} (${fmtSize(b)})</button>`;
    $('#uClose').onclick = () => closeModal();
    $('#uRescan').onclick = () => safe(async () => { U.sel = null; await api('usb/scan', {}); await poll1(); drawUsb(); });
    $('#uGo').onclick = () => safe(async () => { await api('usb/start', { months: [...U.sel] }); await poll1(); drawUsb(); });
    const toggle = (ms) => { const on = ms.every(m => U.sel.has(m)); ms.forEach(m => on ? U.sel.delete(m) : U.sel.add(m)); drawUsb(true); };
    body.querySelector('[data-all]').onclick = () => toggle(allNew.map(g => g.month));
    body.querySelectorAll('[data-uyear]').forEach(el => el.onclick = () => {
      const Y = years.find(x => x.y === el.dataset.uyear); const ms = Y.months.filter(g => g.new > 0).map(g => g.month);
      if (ms.length) toggle(ms);
    });
    body.querySelectorAll('[data-umonth]').forEach(el => el.onclick = () => toggle([el.dataset.umonth]));
    body.querySelectorAll('[data-tog]').forEach(el => el.onclick = () => { const y = el.dataset.tog; U.open.has(y) ? U.open.delete(y) : U.open.add(y); drawUsb(true); });
    return;
  }
  if (st.stage === 'copying') {
    const pct = st.bytes ? st.copied_bytes / st.bytes * 100 : 0;
    const rate = st.elapsed > 20 && st.copied_bytes ? st.copied_bytes / st.elapsed : 0;
    const left = rate ? (st.bytes - st.copied_bytes) / rate : 0;
    const fmtLeft = t => t < 90 ? 'about a minute' : t < 5400 ? `about ${Math.round(t / 60)} minutes` : `about ${(t / 3600).toFixed(1)} hours`;
    body.innerHTML = `<p><b>Copying ${(st.copied + st.failed).toLocaleString()} of ${st.total.toLocaleString()}</b> · ${fmtSize(st.copied_bytes)} of ${fmtSize(st.bytes)}${rate ? ` · ${fmtSize(rate)}/s · ${fmtLeft(left)} left` : ''}${st.failed ? ` · <span class="bad">${st.failed} failed</span>` : ''}</p>
      <div class="ubar"><i style="width:${pct.toFixed(1)}%"></i></div>
      <div class="small">${st.current ? 'Now: ' + esc(st.current) + '. ' : ''}Keep the phone plugged in and unlocked. You can keep using Erabox. New photos show up in your library as they arrive.</div>`;
    if (U.drawn !== sig) { U.drawn = sig; btns.innerHTML = `<button id="uHide">Hide</button><button id="uCancel">Stop</button>`;
      $('#uHide').onclick = () => closeModal();
      $('#uCancel').onclick = () => safe(async () => { await api('usb/cancel', {}); await poll1(); drawUsb(); }); }
    return;
  }
  if (st.stage === 'done') {
    const key = sig + st.copied + '/' + st.failed; if (U.drawn === key && !force) return; U.drawn = key;
    body.innerHTML = `<div class="rstate ${st.copied ? 'ok' : 'bad'}">${st.copied ? I.check : ''} ${st.cancelled ? 'Stopped. ' : ''}Imported ${plural(st.copied, 'item')} (${fmtSize(st.copied_bytes)}).${st.failed ? ` ${st.failed} couldn't be copied.` : ''}</div>
      ${st.errors && st.errors.length ? `<div class="small uerr">${st.errors.slice(0, 6).map(esc).join('<br>')}</div>` : ''}
      <p style="margin-top:14px"><b>Free up space on your phone:</b> check the photos in Erabox (they're under <b>Recently added</b>), then delete them in the Photos app on your phone and empty <b>Recently Deleted</b>.</p>`;
    btns.innerHTML = `<button id="uClose">Done</button><button class="primary" id="uMore">Import more</button>`;
    $('#uClose').onclick = () => { api('usb/reset', {}).catch(() => {}); closeModal(); };
    $('#uMore').onclick = () => safe(async () => { U.sel = null; await api('usb/scan', {}); await poll1(); drawUsb(); });
  }
}
const uCount = (n, total) => n === total ? plural(n, 'item') : n ? `${n.toLocaleString()} new of ${total.toLocaleString()}` : `all ${total.toLocaleString()} imported`;
function drawQR(canvas, m) {
  const ctx = canvas.getContext('2d'), size = canvas.width;
  ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, size, size);
  if (!m) { ctx.fillStyle = '#333'; ctx.font = '14px Segoe UI'; ctx.fillText('QR unavailable: use the link', 18, size / 2); return; }
  const n = m.length, cell = Math.floor(size / n), off = Math.floor((size - cell * n) / 2);
  ctx.fillStyle = '#000';
  m.forEach((row, y) => row.forEach((v, x) => { if (v) ctx.fillRect(off + x * cell, off + y * cell, cell, cell); }));
}

/* ---------------- themes ---------------- */
const THEMES = [
  ['dark', 'Dark', '#0e0f11', '#15171a', '#5b8cff', '#e9eaec'],
  ['light', 'Light', '#f4f5f7', '#ffffff', '#3e6ae6', '#16181c'],
  ['purple', 'Purple', '#110c1b', '#221a33', '#9a6bff', '#efeafb'],
  ['blue', 'Blue', '#0a111e', '#142139', '#3a9bff', '#e6eefb'],
  ['yellow', 'Yellow', '#fbf7ec', '#f5eedb', '#f2b200', '#2a2413'],
];
function applyTheme(t, save = true) {
  if (!THEMES.some(x => x[0] === t)) t = 'dark';
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('erabox.theme', t); } catch (e) { /* no storage */ }
  if (save) api('settings/theme', { theme: t }).catch(() => {});
}
function openThemes() {
  const cur = document.documentElement.dataset.theme || 'dark';
  const c = openModal(`<h2>Theme</h2><p>Pick how Erabox looks. The photo viewer always stays dark so photos look their best.</p>
    <div class="themes">${THEMES.map(([id, name, bg, panel, accent, text]) => `
      <button class="theme-opt ${cur === id ? 'on' : ''}" data-theme-id="${id}">
        <span class="sw3" style="background:${bg}"><i style="background:${text}"></i><i style="background:${panel === bg ? text : panel}"></i><b style="background:${accent}"></b></span>${name}</button>`).join('')}</div>
    <div class="mbtns"><button class="primary" data-r="1">Done</button></div>`);
  c.querySelector('[data-r="1"]').onclick = () => closeModal();
  c.querySelectorAll('[data-theme-id]').forEach(b => b.onclick = () => {
    applyTheme(b.dataset.themeId);
    c.querySelectorAll('.theme-opt').forEach(x => x.classList.toggle('on', x === b));
  });
}

/* ---------------- donate ---------------- */
const DONATE_URL = 'https://buymeacoffee.com/erabox';
function openDonate() {
  const c = openModal(`<h2>Support Erabox</h2><p>Erabox is free. If it helps you, you can buy me a coffee or send a tip through GCash. Thank you!</p>
    <div class="donate">
      <button class="bmc" data-open="${DONATE_URL}">${I.coffee}Buy me a coffee</button>
      <div class="gcash"><b>GCash</b><span>Scan with the GCash app (or any InstaPay app)</span><img src="/ui/gcash-qr.png" alt="GCash QR code"></div>
    </div>
    <div class="mbtns"><button class="primary" data-r="1">Close</button></div>`);
  c.querySelector('[data-r="1"]').onclick = () => closeModal();
}

/* ---------------- events ---------------- */
$('#recvBtn').innerHTML = `${I.phone}Receive from phone`;
$('#themeBtn').innerHTML = I.palette;
$('#themeBtn').onclick = openThemes;
$('#donateBtn').innerHTML = I.coffee;
$('#donateBtn').onclick = openDonate;
$('#searchIcon').innerHTML = I.search;
$('#quickBtn').innerHTML = `${I.zap}Quick sort`;
$('[data-sel="album"]').innerHTML = `${I.albumAdd}Add to album`;
$('[data-sel="unalbum"]').innerHTML = `${I.minus}Remove from album`;
$('[data-sel="notperson"]').innerHTML = `${I.personX}Not this person`;
$('[data-sel="organize"]').innerHTML = `${I.sort}Sort into folders`;
$('[data-sel="drive"]').innerHTML = `${I.cloudUp}Upload to Drive`;
$('[data-sel="trash"]').innerHTML = `${I.trash}Recycle Bin`;
$('[data-sel="clear"]').innerHTML = I.x;
$('#vFav').innerHTML = I.heart; $('#vAlbum').innerHTML = I.albumAdd; $('#vInfo').innerHTML = I.info;
$('#vTrash').innerHTML = I.trash; $('#vClose').innerHTML = I.x;
$('.vnav.prev').innerHTML = I.left; $('.vnav.next').innerHTML = I.right;

$('#recvBtn').onclick = openReceive;
$('#quickBtn').onclick = startQuick;
document.body.addEventListener('click', e => {
  const a = e.target.closest('[data-act]');
  if (a) { e.preventDefault(); safe(() => actions[a.dataset.act]?.(a)); return; }
  const v = e.target.closest('[data-view]');
  if (v) { go(v.dataset.view); return; }
  const s = e.target.closest('[data-sel]');
  if (s) { selActions[s.dataset.sel]?.(); return; }
  const va = e.target.closest('[data-vact]');
  if (va) { safe(() => vActions[va.dataset.vact]?.()); return; }
  const df = e.target.closest('[data-drive-file]');
  if (df) { e.preventDefault(); api('open_url', { url: `https://drive.google.com/file/d/${df.dataset.driveFile}/view` }); return; }
  const da = e.target.closest('[data-dact]');
  if (da) { if (da.type !== 'checkbox') e.preventDefault(); safe(() => driveActions[da.dataset.dact](da)); return; }
  const ou = e.target.closest('[data-open]');
  if (ou) { e.preventDefault(); api('open_url', { url: ou.dataset.open }); }
});
$('#content').addEventListener('click', e => {
  if (DND.suppressClick) return;
  if (e.target.closest('[data-act]')) return;
  const ds = e.target.closest('.daysel');
  if (ds) { selectDay(ds.closest('.day')); return; }
  const t = e.target.closest('.tile'); if (!t) return;
  const i = +t.dataset.i;
  if (e.target.closest('.chk') || S.sel.size || e.ctrlKey || e.metaKey || e.shiftKey) { toggle(i, e.shiftKey); return; }
  openViewer(i);
});
$('#vPanel').addEventListener('click', e => {
  const b = e.target.closest('[data-face]'); if (!b) return;
  safe(async () => {
    const name = await namePrompt(b.dataset.fname ? 'Who is this?' : 'Name this person', b.dataset.fname, true);
    if (name === null) return;
    await api('faces/name', { face: +b.dataset.face, name });
    toast(name ? `Saved as ${name}` : 'Removed the name from this face');
    S.dirty = true; loadInfo(S.items[S.vIdx]); poll1();
  });
});
const faceBox = (b, on) => {
  const img = $('#vMedia img'); let box = $('#vMedia .facebox');
  if (!on || !img) { box?.remove(); return; }
  const f = (S.vFaces || []).find(x => x.id === +b.dataset.face); if (!f) return;
  const r = img.getBoundingClientRect(), m = $('#vMedia').getBoundingClientRect();
  const s = Math.min(r.width / img.naturalWidth, r.height / img.naturalHeight);
  const w = img.naturalWidth * s, h = img.naturalHeight * s, x0 = r.left + (r.width - w) / 2 - m.left, y0 = r.top + (r.height - h) / 2 - m.top;
  if (!box) { box = document.createElement('div'); box.className = 'facebox'; $('#vMedia').appendChild(box); }
  Object.assign(box.style, { left: x0 + f.x * w + 'px', top: y0 + f.y * h + 'px', width: f.w * w + 'px', height: f.h * h + 'px' });
};
$('#vPanel').addEventListener('mouseover', e => { const b = e.target.closest('[data-face]'); if (b) faceBox(b, true); });
$('#vPanel').addEventListener('mouseout', e => { const b = e.target.closest('[data-face]'); if (b) faceBox(b, false); });
$('#content').addEventListener('error', e => {
  if (e.target.tagName === 'IMG') e.target.outerHTML = `<div class="ph">${I.images}</div>`;
}, true);
$('#vFav').onclick = () => safe(vActions.fav);
$('#vTrash').onclick = () => safe(vActions.trash);
$('#vAlbum').onclick = vActions.album;
$('#vInfo').onclick = vActions.info;
$('#vClose').onclick = closeViewer;
$('.vnav.prev').onclick = () => step(-1);
$('.vnav.next').onclick = () => step(1);

let searchT;
$('#search').addEventListener('input', e => {
  clearTimeout(searchT);
  searchT = setTimeout(() => {
    S.q = e.target.value.trim();
    if (S.view === 'duplicates') S.view = 'all', renderNav();
    safe(() => load());
  }, 250);
});
const zoom = $('#zoom');
try { const z = localStorage.getItem('pd.zoom'); if (z) zoom.value = z; } catch (e) { /* no storage */ }
const applyZoom = () => document.documentElement.style.setProperty('--tile', zoom.value + 'px');
zoom.addEventListener('input', () => { applyZoom(); resizeMonths(); try { localStorage.setItem('pd.zoom', zoom.value); } catch (e) { /* ignore */ } });
applyZoom();

document.addEventListener('keydown', e => {
  if (!$('#modal').hidden) { if (e.key === 'Escape') closeModal(null); return; }
  if (!$('#viewer').hidden) {
    const k = e.key.toLowerCase();
    const map = {
      arrowright: () => step(1), arrowleft: () => step(-1), escape: closeViewer,
      f: () => safe(vActions.fav), x: () => safe(vActions.trash), delete: () => safe(vActions.trash),
      i: vActions.info, a: vActions.album, ' ': () => step(1),
    };
    if (map[k]) { e.preventDefault(); map[k](); }
    return;
  }
  if (e.target.matches('input, select, textarea')) { if (e.key === 'Escape') e.target.blur(); return; }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'a') {
    e.preventDefault(); S.items.forEach(it => S.sel.add(it.id)); updateSel();
  } else if (e.key === 'Escape') clearSel();
  else if (e.key === 'Delete' && S.sel.size) selActions.trash();
  else if (e.key === '/') { e.preventDefault(); $('#search').focus(); }
});


/* ---------------- drag to select, drag to albums, right-click menu ---------------- */
const DND = { sweep: null, suppressClick: false, dragIds: null, raf: 0 };

// Press on a photo that isn't selected and drag: sweep-select (like the iPhone gallery).
// Press on a selected photo and drag: carry the selection to an album, Favorites or Google Drive.
$('#content').addEventListener('mousedown', e => {
  if (e.button !== 0 || e.target.closest('[data-act], .daysel')) return;
  const t = e.target.closest('.tile'); if (!t) return;
  const i = +t.dataset.i, it = S.items[i]; if (!it) return;
  if (S.sel.has(it.id)) return; // native drag (see dragstart)
  if (e.shiftKey || e.ctrlKey || e.metaKey) return;
  e.preventDefault(); // no native image drag or text selection
  DND.sweep = { start: i, cur: i, base: new Set(S.sel), active: false, x: e.clientX, y: e.clientY, lx: e.clientX, ly: e.clientY };
});
document.addEventListener('mousemove', e => {
  const sw = DND.sweep; if (!sw) return;
  if (!(e.buttons & 1)) { endSweep(); return; }
  sw.lx = e.clientX; sw.ly = e.clientY;
  if (!sw.active) {
    if (Math.hypot(e.clientX - sw.x, e.clientY - sw.y) < 8) return;
    sw.active = true;
    document.body.classList.add('sweeping');
    sweepTo(sw.start);
    DND.raf = requestAnimationFrame(sweepScroll);
  }
  const el = document.elementFromPoint(e.clientX, e.clientY)?.closest('#content .tile');
  if (el) sweepTo(+el.dataset.i);
});
document.addEventListener('mouseup', endSweep);
function sweepTo(i) {
  const sw = DND.sweep; if (!sw || (i === sw.cur && sw.cur !== sw.start)) return;
  sw.cur = i;
  const [a, b] = [Math.min(sw.start, i), Math.max(sw.start, i)];
  S.sel = new Set(sw.base);
  for (let k = a; k <= b; k++) if (S.items[k]) S.sel.add(S.items[k].id);
  S.anchor = sw.start;
  updateSel();
}
function sweepScroll() {
  const sw = DND.sweep; if (!sw || !sw.active) return;
  const c = $('#content'), r = c.getBoundingClientRect(), edge = 70;
  let dy = 0;
  if (sw.ly < r.top + edge) dy = -Math.ceil((r.top + edge - sw.ly) / 4);
  else if (sw.ly > r.bottom - edge) dy = Math.ceil((sw.ly - (r.bottom - edge)) / 4);
  if (dy) {
    c.scrollTop += dy;
    const el = document.elementFromPoint(sw.lx, Math.min(Math.max(sw.ly, r.top + 5), r.bottom - 5))?.closest('#content .tile');
    if (el) sweepTo(+el.dataset.i);
  }
  DND.raf = requestAnimationFrame(sweepScroll);
}
function endSweep() {
  const sw = DND.sweep; if (!sw) return;
  DND.sweep = null;
  cancelAnimationFrame(DND.raf);
  document.body.classList.remove('sweeping');
  if (sw.active) { DND.suppressClick = true; setTimeout(() => { DND.suppressClick = false; }, 0); }
}

// Drag selected photos onto the sidebar
$('#content').addEventListener('dragstart', e => {
  const t = e.target.closest?.('.tile');
  const it = t && S.items[+t.dataset.i];
  if (!it || !S.sel.has(it.id)) { e.preventDefault(); return; }
  DND.dragIds = [...S.sel];
  e.dataTransfer.effectAllowed = 'copy';
  e.dataTransfer.setData('text/plain', `${DND.dragIds.length} photos`);
  const g = document.createElement('div');
  g.className = 'dragghost';
  g.innerHTML = (it.thumb ? `<img src="${thumbURL(it)}" alt="">` : `<span>${I.images}</span>`)
    + `<b>${DND.dragIds.length}</b>`;
  document.body.appendChild(g);
  e.dataTransfer.setDragImage(g, 36, 36);
  setTimeout(() => g.remove(), 0);
  document.body.classList.add('dragging-photos');
});
document.addEventListener('dragend', () => {
  DND.dragIds = null;
  document.body.classList.remove('dragging-photos');
  $$('.droptarget').forEach(x => x.classList.remove('droptarget'));
});
const dropTargetOf = el => el?.closest?.('.nav[data-view^="album:"], .nav[data-view="favorites"], .nav[data-view="drive"], #dropNewAlbum');
$('#nav').addEventListener('dragover', e => {
  if (!DND.dragIds) return;
  const t = dropTargetOf(e.target); if (!t) return;
  e.preventDefault();
  e.dataTransfer.dropEffect = 'copy';
  $$('.droptarget').forEach(x => x !== t && x.classList.remove('droptarget'));
  t.classList.add('droptarget');
});
$('#nav').addEventListener('dragleave', e => {
  const t = dropTargetOf(e.target);
  if (t && !t.contains(e.relatedTarget)) t.classList.remove('droptarget');
});
$('#nav').addEventListener('drop', e => {
  const t = dropTargetOf(e.target), ids = DND.dragIds;
  if (!t || !ids) return;
  e.preventDefault();
  t.classList.remove('droptarget');
  safe(() => dropPhotos(t, ids));
});
async function dropPhotos(t, ids) {
  const n = plural(ids.length, 'photo');
  if (t.id === 'dropNewAlbum') {
    const name = await promptBox('New album', `Album name for ${n}`, '', 'Create');
    if (!name) return;
    await api('albums/create', { name, ids });
    toast(`Created “${name}” with ${n}`);
  } else if (t.dataset.view === 'favorites') {
    await setFav(ids, true);
    toast(`Added ${n} to Favorites`);
  } else if (t.dataset.view === 'drive') {
    if (!S.status.drive.connected) { go('drive'); toast('Connect Google Drive first.'); return; }
    await api('drive/upload', { ids });
    toast(`Uploading ${n} to My Drive › Erabox`);
  } else {
    const aid = +t.dataset.view.split(':')[1];
    await api('albums/add', { album: aid, ids });
    toast(`Added ${n} to “${S.status.albums.find(a => a.id === aid)?.name || 'album'}”`);
  }
  await poll1();
  refreshAll();
}

// Right-click on a folder in the sidebar: open it, move it (e.g. to an external drive), remove it.
$('#nav').addEventListener('contextmenu', e => {
  const b = e.target.closest('.nav[data-view^="folder:"]'); if (!b) return;
  e.preventDefault(); closeMenu();
  const f = S.status.folders.find(x => 'folder:' + x.id === b.dataset.view); if (!f) return;
  const m = document.createElement('div');
  m.id = 'ctxmenu';
  m.innerHTML = `<div class="cm-head">${esc(f.name)}</div>
    <button data-fm="open">${I.images}Open in Erabox</button>
    <button data-fm="reveal">${I.folder}Show in File Explorer</button>
    <button data-fm="move" ${f.online && !S.status.move?.running ? '' : 'disabled'}>${I.copy}Move to another location…</button>
    <button data-fm="sub" ${f.online ? '' : 'disabled'}>${I.folder}Choose subfolders…</button>
    <button data-fm="rescan" ${f.online ? '' : 'disabled'}>${I.refresh}Rescan</button>
    <div class="cm-sep"></div>
    <button data-fm="remove">${I.minus}Remove from Erabox</button>`;
  document.body.appendChild(m);
  DND.menuAt = Date.now();
  const r = m.getBoundingClientRect();
  m.style.left = Math.min(e.clientX, innerWidth - r.width - 8) + 'px';
  m.style.top = Math.min(e.clientY, innerHeight - r.height - 8) + 'px';
  m.addEventListener('click', ev => {
    const x = ev.target.closest('[data-fm]'); if (!x || x.disabled) return;
    closeMenu();
    safe(async () => {
      const act = x.dataset.fm;
      if (act === 'open') return go('folder:' + f.id);
      if (act === 'reveal') return revealResult({ ...await api('folders/reveal', { id: f.id }), what: 'folder' });
      if (act === 'rescan') { await api('rescan', {}); return toast('Rescanning…'); }
      if (act === 'sub') return chooseSubfolders(f.path);
      if (act === 'move') return moveFolder(f);
      if (act === 'remove') {
        if (!await confirmBox('Remove folder from Erabox?', `“${esc(f.name)}” will no longer show in Erabox. <b>The files stay where they are.</b>`, 'Remove')) return;
        await api('folders/remove', { id: f.id }); toast('Folder removed from Erabox'); await poll1();
        if (S.view === 'folder:' + f.id) go('all');
      }
    });
  });
});
async function moveFolder(f) {
  const ok = await confirmBox(`Move “${f.name}”`, `Erabox moves the whole folder and everything in it to the place you pick next, for example an external drive. Albums, favorites and people stay as they are.<br><br><span class="muted">Now at: ${esc(f.path)}</span>`, 'Choose where…');
  if (!ok) return;
  const dest = await pickFolderPath(`Move “${f.name}” into…`); if (!dest) return;
  const r = await api('folders/move', { id: f.id, dest });
  toast(`Moving ${plural(r.files, 'file')} (${fmtSize(r.bytes)}) to ${r.target}…`);
  await poll1();
}

// Right-click menu
function closeMenu() {
  $('#ctxmenu')?.remove();
  $$('.tile.ctx').forEach(t => t.classList.remove('ctx'));
}
$('#content').addEventListener('contextmenu', e => {
  const t = e.target.closest('.tile'); if (!t) return;
  e.preventDefault();
  const i = +t.dataset.i, it = S.items[i]; if (!it) return;
  let ids;
  if (S.sel.has(it.id)) ids = [...S.sel];
  else if (S.sel.size) { S.sel = new Set([it.id]); S.anchor = i; updateSel(); ids = [it.id]; }
  else { ids = [it.id]; t.classList.add('ctx'); }
  openMenu(e.clientX, e.clientY, ids, i);
});
function openMenu(x, y, ids, i) {
  closeMenu();
  const one = ids.length === 1, items = ids.map(id => S.items[S.index.get(id)]).filter(Boolean);
  const allFav = items.every(it => it.fav);
  const inAlbum = S.view.startsWith('album:');
  const albums = S.status.albums;
  const m = document.createElement('div');
  m.id = 'ctxmenu';
  m.innerHTML = `${one ? '' : `<div class="cm-head">${plural(ids.length, 'photo')} selected</div>`}
    ${one ? `<button data-cm="open">${I.images}Open</button>` : ''}
    <button data-cm="fav">${I.heart}${allFav ? 'Remove from favorites' : 'Add to favorites'}</button>
    <div class="cm-item has-sub"><button>${I.albumAdd}Add to album<span class="cm-arrow">${I.right}</span></button>
      <div class="cm-sub">${albums.map(a => `<button data-cm="album" data-aid="${a.id}">${I.album}<span>${esc(a.name)}</span><em>${a.count}</em></button>`).join('')}
        ${albums.length ? '<div class="cm-sep"></div>' : ''}<button data-cm="newalbum">${I.plus}New album…</button></div></div>
    ${inAlbum ? `<button data-cm="unalbum">${I.minus}Remove from this album</button>` : ''}
    ${S.view.startsWith('person:') ? `<button data-cm="notperson">${I.personX}Not this person</button>` : ''}
    <button data-cm="drive">${I.cloudUp}Upload to Google Drive</button>
    ${one ? `<button data-cm="reveal">${I.folder}Show in folder</button>` : ''}
    <button data-cm="organize">${I.sort}Sort into Year/Month folders</button>
    <div class="cm-sep"></div>
    <button data-cm="trash" class="danger">${I.trash}Move to Recycle Bin</button>`;
  document.body.appendChild(m);
  DND.menuAt = Date.now();
  const r = m.getBoundingClientRect(), W = innerWidth, H = innerHeight;
  m.style.left = Math.min(x, W - r.width - 8) + 'px';
  m.style.top = Math.min(y, H - r.height - 8) + 'px';
  if (x + r.width + 240 > W) m.classList.add('flip');
  const sub = m.querySelector('.cm-sub');
  if (sub) sub.style.maxHeight = Math.max(160, H - 40) + 'px';
  m.addEventListener('click', ev => {
    const b = ev.target.closest('[data-cm]'); if (!b) return;
    const act = b.dataset.cm, aid = +b.dataset.aid;
    closeMenu();
    safe(async () => {
      if (act === 'open') return openViewer(i);
      if (act === 'fav') { await setFav(ids, !allFav); toast(allFav ? 'Removed from favorites' : `Added ${plural(ids.length, 'photo')} to Favorites`); }
      else if (act === 'album') { await api('albums/add', { album: aid, ids }); toast(`Added to “${albums.find(a => a.id === aid)?.name}”`); }
      else if (act === 'newalbum') {
        const name = await promptBox('New album', 'Album name', '', 'Create'); if (!name) return;
        await api('albums/create', { name, ids }); toast(`Created “${name}”`);
      }
      else if (act === 'notperson') { await api('people/remove', { person: +S.view.split(':')[1], ids }); toast('Taken out of this person'); clearSel(); }
      else if (act === 'unalbum') { await api('albums/remove', { album: +S.view.split(':')[1], ids }); toast('Removed from the album'); clearSel(); }
      else if (act === 'drive') {
        if (!S.status.drive.connected) { go('drive'); toast('Connect Google Drive first.'); return; }
        await api('drive/upload', { ids }); toast(`Uploading ${plural(ids.length, 'photo')} to My Drive › Erabox`);
      }
      else if (act === 'reveal') { await revealFile(ids[0]); return; }
      else if (act === 'organize') { await organizeIds(ids); return; }
      else if (act === 'trash') { if (!await trashIds(ids)) return; clearSel(); }
      await poll1();
      refreshAll();
    });
  });
}
document.addEventListener('mousedown', e => { if (!e.target.closest('#ctxmenu')) closeMenu(); });
$('#content').addEventListener('scroll', () => { S.scrolledAt = Date.now(); if (Date.now() - (DND.menuAt || 0) > 250) closeMenu(); }, { passive: true });
addEventListener('blur', closeMenu);
addEventListener('resize', closeMenu);
addEventListener('resize', resizeMonths);
document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('#ctxmenu')) { e.stopImmediatePropagation(); closeMenu(); } }, true);

poll();

/* ---------------- pages: Google Drive & Storage ---------------- */
function renderPage() {
  $('#viewTitle').textContent = viewTitle();
  $('#viewCount').textContent = '';
  renderViewActions();
  updateSel();
  const el = $('#content');
  const sc = el.scrollTop;
  el.innerHTML = `<div class="page">${S.view === 'drive' ? drivePage() : S.view === 'people' ? peoplePage() : storagePage()}</div>`;
  el.scrollTop = sc;
}
const meter = (parts, cls = '') => `<div class="meter ${cls}">${parts.map(p => `<i class="${p.c || ''}" style="width:${Math.max(0, Math.min(100, p.pct)).toFixed(2)}%" title="${esc(p.t || '')}"></i>`).join('')}</div>`;

function driveRel(t) {
  const d = new Date(t * 1000);
  return `${d.getFullYear()} › ${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
}
function whereCard(d) {
  const now = new Date(), y = now.getFullYear(), ym = `${y}-${pad(now.getMonth() + 1)}`;
  const crumb = (label, url, cls = '') => url
    ? `<button class="crumb ${cls}" data-open="${esc(url)}" title="Open in Google Drive">${label}</button>`
    : `<span class="crumb ${cls}">${label}</span>`;
  const tree = d.tree || [];
  const treeHtml = tree.length ? `<div class="dtree">${tree.map(yr => `
      <div class="dyear">${crumb(`${I.folder}<b>${esc(yr.year)}</b><em>${yr.count.toLocaleString()}</em>`, yr.url, 'yr')}
        <div class="dmonths">${yr.months.map(m => crumb(`${I.folder}${esc(m.name)}<em>${m.count.toLocaleString()}</em>`, m.url)).join('')}</div></div>`).join('')}</div>`
    : `<p class="muted small">Nothing uploaded yet. Your folders appear here after the first backup.</p>`;
  return `<div class="card where"><div class="where-top"><div>
      <h3>${I.folder}Where your photos are in Google Drive</h3>
      <div class="dbread">${crumb('My Drive', 'https://drive.google.com/drive/my-drive', 'root')}<span class="sep">›</span>${crumb(`${I.cloud}Erabox`, d.folder_url, 'main')}<span class="sep">›</span><span class="crumb ghost">Year</span><span class="sep">›</span><span class="crumb ghost">Year-Month</span></div>
      <p class="muted small">Each photo goes into the folder for the date it was <b>taken</b>. A photo from today lands in <code>Erabox › ${y} › ${ym}</code>.</p>
    </div><button class="primary" data-open="${esc(d.folder_url)}">${I.ext}Open in Google Drive</button></div>
    ${treeHtml}</div>`;
}
function drivePage() {
  const d = S.status.drive, c = S.status.counts.cloud, total = S.status.counts.all;
  const errBox = d.error ? `<div class="note bad">${I.warn}<span>${esc(d.error)}</span></div>` : '';
  if (!d.configured) {
    return `<div class="hero">${I.cloud}<div><h2>Back up your photos to Google Drive</h2>
      <p>Erabox uploads into a <b>Erabox</b> folder in your Drive, sorted by year and month. It can only see the files it uploads, never the rest of your Drive.</p></div></div>
      ${errBox}
      <div class="card"><h3>One-time setup (about 5 minutes)</h3>
      <p class="muted">Google requires every app that uploads to Drive to have its own sign-in key. You create it once in your Google account, and it stays private to you.</p>
      <ol class="steps">
        <li>Open <a href="#" data-open="https://console.cloud.google.com/projectcreate">Google Cloud Console</a> and create a project, e.g. <b>Erabox</b>.</li>
        <li>Turn on the <a href="#" data-open="https://console.cloud.google.com/apis/library/drive.googleapis.com">Google Drive API</a> for that project.</li>
        <li>Under <a href="#" data-open="https://console.cloud.google.com/auth/overview">Google Auth Platform</a>, click <b>Get started</b>, fill in the app name and your email, and choose <b>External</b>.</li>
        <li>Open <a href="#" data-open="https://console.cloud.google.com/auth/audience">Audience</a>, scroll to <b>Test users</b> → <b>+ Add users</b> → enter <b>your Gmail address</b> → <b>Save</b>. <span class="muted">Skipping this gives “Error 403: access_denied”.</span></li>
        <li>Go to <a href="#" data-open="https://console.cloud.google.com/auth/clients">Clients</a> → <b>Create client</b> → type <b>Desktop app</b> → <b>Create</b> → <b>Download JSON</b>.</li>
        <li>Load that file here:</li>
      </ol>
      <div class="row"><button class="primary" data-dact="pickClient">${I.folder}Choose the JSON file…</button><button class="ghost" data-dact="pasteClient">Paste it instead</button></div>
      <p class="muted small" style="margin-top:14px">While your Google app is in <b>Testing</b>, Google signs Erabox out every 7 days. Just click <b>Connect</b> again when that happens. Queued uploads wait and continue. To avoid it, publish the app under Audience (Google asks for a homepage and privacy policy link first).</p></div>`;
  }
  if (!d.connected) {
    return `<div class="hero">${I.cloud}<div><h2>Connect your Google account</h2>
      <p>Your browser will open so you can sign in to Google and allow Erabox to add files to your Drive.</p></div></div>
      ${errBox}
      <div class="card">${d.connecting
        ? `<div class="note"><span class="pulse"></span><span>Finish signing in in your browser, then come back here.</span></div>
           <div class="row" style="margin-top:12px"><button data-dact="connect">Open the sign-in page again</button></div>`
        : `<div class="row"><button class="primary" data-dact="connect">${I.cloud}Connect Google Drive</button>
           ${d.builtin ? '' : '<button class="ghost" data-dact="pickClient">Change sign-in key</button>'}</div>`}
      ${d.builtin ? '' : `<p class="muted small">Got <b>“Error 403: access_denied”</b> or “app is being tested”? Add your Gmail under <a href="#" data-open="https://console.cloud.google.com/auth/audience">Audience → Test users</a>, then connect again.</p>`}
      ${d.builtin ? '' : `<p class="muted small">Sign-in key loaded: <code>${esc(d.client_id)}</code>. Google may warn that the app isn't verified. That's expected, because the key is your own: click <b>Advanced → Go to Erabox</b>.</p>`}</div>`;
  }
  const q = d.quota, acct = d.account || {};
  const pct = total ? c.done / total * 100 : 0;
  const cur = d.current;
  const curHtml = cur ? `<div class="upnow"><div class="kv"><span>${I.cloudUp}Uploading <b>${esc(cur.name)}</b></span><span>${fmtSize(cur.sent)} / ${fmtSize(cur.total)}</span></div>${meter([{ pct: cur.total ? cur.sent / cur.total * 100 : 0 }], 'sm')}</div>` : '';
  const stateLine = d.paused ? `<span class="pill warn">${I.pause}Paused</span>`
    : c.queued ? `<span class="pill up">${I.cloudUp}Uploading · ${plural(c.queued, 'item')} left (${fmtSize(c.queued_bytes)})</span>`
      : `<span class="pill ok">${I.cloudOk}Up to date</span>`;
  const left = total - c.done - c.queued;
  return whereCard(d) + `<div class="cards two">
    <div class="card"><div class="acct"><div class="avatar">${esc((acct.name || acct.email || '?').slice(0, 1).toUpperCase())}</div>
      <div><b>${esc(acct.name || 'Google account')}</b><div class="muted">${esc(acct.email || '')}</div></div>
      <button class="ghost" data-dact="disconnect" style="margin-left:auto">Disconnect</button></div>
      ${q && q.limit ? `<div class="kv"><span>Google storage</span><span>${fmtSize(q.usage)} of ${fmtSize(q.limit)} used</span></div>${meter([{ pct: q.usage / q.limit * 100, c: q.usage / q.limit > 0.9 ? 'low' : 'lib' }])}
        <div class="muted small">${fmtSize(q.limit - q.usage)} free in your Google account (shared with Gmail and Photos)</div>` : q ? `<div class="kv"><span>Google storage</span><span>${fmtSize(q.usage)} used</span></div>` : ''}
    </div>
    <div class="card"><div class="kv big"><span>Backed up</span><span><b>${c.done.toLocaleString()}</b> of ${total.toLocaleString()}</span></div>
      ${meter([{ pct, c: 'ok' }])}
      <div class="kv" style="margin-top:12px"><span>${stateLine}</span>${c.error ? `<span class="pill err">${I.warn}${c.error} failed</span>` : ''}</div>
      ${curHtml}
      <div class="row wrap" style="margin-top:14px">
        ${left > 0 ? `<button class="primary" data-dact="backupAll">${I.cloudUp}Back up everything (${left.toLocaleString()} left)</button>` : ''}
        ${d.paused ? `<button data-dact="resume">${I.play}Resume</button>` : c.queued ? `<button data-dact="pause">${I.pause}Pause</button>` : ''}
        ${c.queued ? `<button class="ghost" data-dact="cancel">Clear queue</button>` : ''}
        ${c.error ? `<button data-dact="retry">${I.refresh}Retry failed</button>` : ''}
        ${left + c.queued + c.error > 0 ? `<button class="ghost" data-view="notbacked">Show what's not backed up</button>` : ''}
      </div></div></div>
    ${errBox}
    <div class="card"><label class="toggle"><input type="checkbox" data-dact="auto" ${d.auto ? 'checked' : ''}><span class="sw"></span>
      <span><b>Automatically upload photos received from my phone</b><br><span class="muted">New photos are backed up as soon as they arrive.</span></span></label>
      <p class="muted small" style="margin-top:14px">Moving a photo to the Recycle Bin on this PC doesn't delete it from Drive. To upload specific photos, select them anywhere and click <b>Upload to Drive</b>.</p></div>`;
}
const driveActions = {
  async pickClient() {
    const r = await api('drive/client', { pick: true });
    if (!r.native) return driveActions.pasteClient();
    if (r.cancelled) return;
    toast('Sign-in key loaded'); await poll1(); renderPage();
  },
  pasteClient() {
    const c = openModal(`<h2>Paste the client JSON</h2><p>Open the downloaded <code>client_secret_….json</code> file in Notepad, copy everything, and paste it here.</p>
      <textarea id="cj" rows="8" placeholder='{"installed":{"client_id":"…"}}'></textarea>
      <div class="mbtns"><button data-r="0">Cancel</button><button class="primary" data-r="1">Save</button></div>`);
    c.querySelector('[data-r="0"]').onclick = () => closeModal();
    c.querySelector('[data-r="1"]').onclick = () => safe(async () => {
      await api('drive/client', { json: c.querySelector('#cj').value });
      closeModal(); toast('Sign-in key saved'); await poll1(); renderPage();
    });
    c.querySelector('#cj').focus();
  },
  async connect() { await api('drive/connect', {}); toast('Your browser opened. Sign in to Google there.'); await poll1(); renderPage(); },
  async disconnect() {
    if (!await confirmBox('Disconnect Google Drive?', 'Erabox will stop backing up and forget the sign-in. Files already in your Drive stay there.', 'Disconnect')) return;
    await api('drive/disconnect', {}); await poll1(); renderPage();
  },
  async backupAll() { await api('drive/backup_all', {}); toast('Backing up your whole library. You can keep using Erabox.'); await poll1(); renderPage(); },
  async pause() { await api('drive/pause', { value: true }); await poll1(); renderPage(); },
  async resume() { await api('drive/pause', { value: false }); await poll1(); renderPage(); },
  async cancel() { await api('drive/cancel', {}); toast('Queue cleared'); await poll1(); renderPage(); },
  async retry() { await api('drive/retry', {}); await poll1(); renderPage(); },
  async auto(el) { await api('drive/auto', { value: el.checked }); await poll1(); },
};

function storagePage() {
  const st = S.stats; if (!st) return '';
  const statCard = (icon, label, big, sub, view, cls = '') => `<${view ? `button data-view="${view}"` : 'div'} class="stat ${cls}">
    <span class="sl">${I[icon]}${esc(label)}</span><b>${big}</b><span class="ss">${sub}</span></${view ? 'button' : 'div'}>`;
  const d = st.duplicates;
  let h = `<div class="stats">
    ${statCard('images', 'Library', fmtSize(st.bytes), plural(st.items, 'item'), 'all')}
    ${statCard('images', 'Photos', st.photos.count.toLocaleString(), fmtSize(st.photos.bytes), null)}
    ${statCard('video', 'Videos', st.videos.count.toLocaleString(), fmtSize(st.videos.bytes), 'videos')}
    ${statCard('phone', 'Screenshots', st.screenshots.count.toLocaleString(), fmtSize(st.screenshots.bytes), 'screenshots')}
    ${statCard('heart', 'Favorites', st.favorites.count.toLocaleString(), fmtSize(st.favorites.bytes), 'favorites')}
    ${statCard('album', 'Albums', st.albums.toLocaleString(), st.albums ? 'listed in the sidebar' : 'none yet', null)}
    ${statCard('copy', 'Duplicate copies', d.extra.toLocaleString(), d.extra ? `${fmtSize(d.bytes)} you could free` : 'none found', 'duplicates', d.extra ? 'hl' : '')}
    ${statCard('cloudOk', 'In Google Drive', st.backed.count.toLocaleString(), S.status.drive.connected ? fmtSize(st.backed.bytes) : 'not connected', 'drive')}
  </div>`;
  const P = S.status.phone;
  h += `<div class="card savecard"><h3>${I.folder}Where new photos are saved</h3>
    <div class="kv"><span><code>${esc(st.save_dir || P.save_wanted)}</code></span><button class="ghost" data-act="changeSaveDir">Change</button></div>
    ${saveOfflineNote()}
    <div class="muted small">Photos from your phone (Wi-Fi or cable) go here. Pick any folder: another drive, or an external drive. Photos already in your library stay where they are. To show photos that are already on another drive, use <b>+</b> next to Folders in the sidebar.</div></div>`;
  h += '<div class="cards two">';
  h += `<div class="card"><h3>Disk space</h3>` + st.disks.map(k => {
    if (k.offline) return `<div class="disk"><div class="kv"><span><b>${esc(k.label)}</b> <span class="muted">${esc(k.folders.join(', '))}</span></span><span class="muted">Not connected</span></div>
      <div class="muted small">${fmtSize(k.library)} of photos on this drive. Plug it in to see them again. Albums, favorites and people are kept.</div></div>`;
    const other = Math.max(0, k.used - k.library), low = k.free / k.total < 0.1;
    return `<div class="disk"><div class="kv"><span><b>${esc(k.label)}</b> <span class="muted">${esc(k.folders.join(', '))}</span></span><span class="${low ? 'lowt' : ''}"><b>${fmtSize(k.free)}</b> free of ${fmtSize(k.total)}</span></div>
      ${meter([{ pct: k.library / k.total * 100, c: 'lib', t: `Erabox library: ${fmtSize(k.library)}` }, { pct: other / k.total * 100, c: 'other', t: `Other files: ${fmtSize(other)}` }])}
      <div class="legend"><span><i class="lib"></i>Erabox library ${fmtSize(k.library)}</span><span><i class="other"></i>Other files ${fmtSize(other)}</span><span><i></i>Free ${fmtSize(k.free)}</span></div>
      ${low ? `<div class="note bad">${I.warn}<span>This drive is almost full. Check Duplicates and Largest files, or back up to Google Drive.</span></div>` : ''}</div>`;
  }).join('') + `<div class="muted small">Thumbnail cache: ${fmtSize(st.cache_bytes)} (in Erabox's app data)</div></div>`;
  const q = st.drive_quota;
  h += `<div class="card"><h3>Google Drive</h3>${q && q.limit
    ? `<div class="kv"><span>${fmtSize(q.usage)} used</span><span><b>${fmtSize(q.limit - q.usage)}</b> free of ${fmtSize(q.limit)}</span></div>${meter([{ pct: q.usage / q.limit * 100, c: 'lib' }])}
       <div class="kv" style="margin-top:14px"><span>Backed up from this PC</span><span>${plural(st.backed.count, 'item')} · ${fmtSize(st.backed.bytes)}</span></div>
       ${st.queued.count ? `<div class="kv"><span>Waiting to upload</span><span>${plural(st.queued.count, 'item')} · ${fmtSize(st.queued.bytes)}</span></div>` : ''}`
    : `<p class="muted">Not connected. Back up your library, then you can free space on this PC safely.</p><button data-view="drive">${I.cloud}Set up Google Drive</button>`}</div>`;
  h += '</div>';
  const maxB = Math.max(1, ...st.years.map(y => y.bytes));
  h += `<div class="card"><h3>By year <span class="muted small">click a year to see its photos</span></h3><div class="bars">${st.years.map(y => `
    <button class="bar" data-year="${esc(y.year)}" title="${esc(y.year)}: ${plural(y.count, 'item')}, ${fmtSize(y.bytes)}">
      <span class="by">${esc(y.year)}</span><span class="bt"><i style="width:${(y.bytes / maxB * 100).toFixed(2)}%"></i></span>
      <span class="bv">${fmtSize(y.bytes)} <span class="muted">· ${plural(y.count, 'item')}</span></span></button>`).join('')}</div></div>
    <div class="row"><button data-view="largest">${I.big}See largest files</button><button data-view="duplicates">${I.copy}Review duplicates</button></div>`;
  return h;
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-year]');
  if (!b) return;
  S.view = 'all'; S.q = b.dataset.year; $('#search').value = S.q; S.sel.clear(); renderNav(); safe(() => load());
});

/* ---------------- People (faces) ---------------- */
async function namePrompt(title, value = '', allowEmpty = false) {
  const names = (await api('people?hidden=1').catch(() => ({ people: [] }))).people.map(p => p.name).filter(Boolean);
  return new Promise(res => {
    const c = openModal(`<h2>${esc(title)}</h2><label class="field"><span>Name</span><input id="pIn" list="pplNames" value="${esc(value)}" placeholder="e.g. Mom" autocomplete="off"></label>
      <datalist id="pplNames">${[...new Set(names)].map(n => `<option value="${esc(n)}">`).join('')}</datalist>
      <p class="muted small">Type a name you already used to put them together.</p>
      <div class="mbtns"><button data-r="0">Cancel</button><button class="primary" data-r="1">Save</button></div>`);
    modalClose = res;
    const inp = c.querySelector('#pIn');
    const done = ok => { const v = inp.value.trim(); if (ok && !v && !allowEmpty) return; closeModal(ok ? v : null); };
    c.querySelector('[data-r="0"]').onclick = () => done(false);
    c.querySelector('[data-r="1"]').onclick = () => done(true);
    inp.onkeydown = e => { if (e.key === 'Enter') done(true); };
    inp.focus(); inp.select();
  });
}
async function renamePerson(p) {
  const name = await namePrompt(p.name ? 'Rename' : 'Who is this?', p.name);
  if (!name || name === p.name) return;
  const all = (await api('people?hidden=1')).people;
  const other = all.find(o => o.id !== p.id && o.name.toLowerCase() === name.toLowerCase());
  if (other && !await confirmBox(`Same person as ${other.name}?`, `There is already someone called <b>${esc(other.name)}</b>. Their photos and these will be put together as one person.`, 'Put together')) return;
  const r = await api('people/name', { person: p.id, name });
  toast(r.merged ? `Put together with ${other.name}` : `Named ${name}`);
  await poll1();
  if (S.view === 'person:' + p.id && r.id !== p.id) go('person:' + r.id); else await load(true);
}
function faceProgressHtml(P) {
  const pr = P.progress || {};
  if (!P.enabled) return '';
  if (pr.total) return `<div class="fprog"><span>${I.person}Looking for faces · ${pr.done.toLocaleString()} of ${pr.total.toLocaleString()} photos</span><div class="bar"><i style="width:${(pr.done / pr.total * 100).toFixed(1)}%"></i></div></div>`;
  return '';
}
function drawFaceProgress() {
  const el = $('#facesProg'), st = S.status?.people; if (!el || !st) return;
  el.innerHTML = faceProgressHtml(st);
  if (S.people && !st.progress.total && S.people.progress?.total) { S.people.progress = st.progress; load(true); }
}
function peoplePage() {
  const P = S.people || { people: [], enabled: true, available: true, progress: {} };
  if (!P.available) return `<div class="card"><h3>${I.warn}People isn't available</h3><p class="muted">The face models that come with Erabox are missing. Reinstall Erabox to get People back.</p></div>`;
  if (!P.enabled) return `<div class="card"><h3>${I.person}People is off</h3><p class="muted">Turn it on and Erabox looks for faces in your photos and groups the photos of each person, like the People album on an iPhone. It all happens on this PC. Photos and faces are never uploaded.</p><div class="mbtns" style="justify-content:flex-start"><button class="primary" data-act="peopleToggle">${I.person}Turn on People</button></div></div>`;
  const card = p => `<button class="person${p.hidden ? ' hid' : ''}" data-view="person:${p.id}"><span class="face">${p.face ? `<img loading="lazy" src="${faceURL(p.face)}" alt="">` : I.person}</span><b>${p.name ? esc(p.name) : '<i>Add a name</i>'}</b><small>${plural(p.count, 'photo')}</small></button>`;
  const named = P.people.filter(p => p.name), unnamed = P.people.filter(p => !p.name);
  let h = `<div id="facesProg">${faceProgressHtml(P)}</div>`;
  if (!P.people.length) {
    h += `<div class="empty"><div class="big">${I.person}</div><h2>${P.progress?.total ? 'Finding people…' : 'No people yet'}</h2><p>${P.progress?.total
      ? 'Erabox is looking at your photos one by one. People show up here once someone is in 3 or more photos.'
      : P.images ? 'Nobody shows up in 3 or more of your photos yet. As you add photos, people appear here.' : 'Add photos first. Erabox finds the people in them by itself.'}</p></div>`;
  } else {
    if (named.length) h += `<section><h2 class="phead">Named<span>${named.length}</span></h2><div class="pgrid">${named.map(card).join('')}</div></section>`;
    if (unnamed.length) h += `<section><h2 class="phead">${named.length ? 'Who are they?' : 'People in your photos'}<span>${unnamed.length}</span></h2><p class="muted small">Click someone, then “Add a name”. Give two groups the same name to put them together.</p><div class="pgrid">${unnamed.map(card).join('')}</div></section>`;
  }
  h += `<div class="card pfoot"><div><b>${I.check}Private</b><p class="muted small">Faces are found and matched on this PC. Your photos and faces are never uploaded anywhere.${P.images ? ` Looked at ${P.looked.toLocaleString()} of ${plural(P.images, 'photo')}.` : ''}</p></div>
    <div class="row"><button class="ghost" data-act="peopleToggle">Turn off People</button><button class="ghost danger" data-act="peopleForget">${I.trash}Forget all faces</button></div></div>`;
  return h;
}
