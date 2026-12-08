'use strict';
/* Handwriting Biometrics Lab — Identify (which of 40 writers?) and Compare (same writer?).
   Every number shown comes from the backend (demo_app/server.py). A step is only shown once the backend has
   streamed that step's result; until then it is marked "computing". */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pct = (v, d = 1) => (100 * v).toFixed(d) + '%';
const kb = (b) => (b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1e3)) + ' KB');
const NS = 'http://www.w3.org/2000/svg';
const svgEl = (tag, attrs = {}) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
const G = { info: null, writers: [], pace: 1 };
const sleep = (ms, tok, owner) => new Promise((res) => {
  let left = ms / G.pace;
  const tick = () => { if (owner && tok !== owner.token) return res(); left -= 50; if (left <= 0) return res(); setTimeout(tick, 50); };
  tick();
});
function wColor(w) { const i = Math.max(0, G.writers.indexOf(w)); return `hsl(${Math.round((i * 137.508) % 360)} 55% 40%)`; }
function toast(t) { const el = $('#toast'); el.textContent = t; el.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove('on'), 3200); }
function openModal(node) { const b = $('#modalBody'); b.innerHTML = ''; b.append(node); $('#modal').classList.remove('hidden'); }
function closeModal() { $('#modal').classList.add('hidden'); }
function readURL(file) { return new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = rej; r.readAsDataURL(file); }); }
async function sampleFile(page) {
  const b = await (await fetch('/api/sample?page=' + encodeURIComponent(page))).blob();
  return new File([b], page.replace('/', '_') + (b.type === 'image/png' ? '.png' : '.jpg'), { type: b.type || 'image/jpeg' });
}
function checkFile(file) {
  const ext = (file.name.split('.').pop() || '').toLowerCase();
  if (!['jpg', 'jpeg', 'png'].includes(ext) || (file.type && !['image/jpeg', 'image/png'].includes(file.type))) return `Unsupported format (.${ext || '?'}) — use JPG, JPEG or PNG.`;
  if (!file.size) return 'Empty file.';
  return null;
}
async function streamPost(url, body, onEvent) {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error('server answered ' + res.status);
  const rd = res.body.getReader(); const dec = new TextDecoder(); let buf = '';
  for (;;) {
    const { value, done } = await rd.read(); if (done) break;
    buf += dec.decode(value, { stream: true });
    let i; while ((i = buf.indexOf('\n')) >= 0) { const line = buf.slice(0, i); buf = buf.slice(i + 1); if (line.trim()) onEvent(JSON.parse(line)); }
  }
}
function countUp(el, target, fmt, ms = 900) {
  const n = 18; let k = 0;
  const step = () => { k++; el.textContent = fmt(target * (1 - Math.pow(1 - k / n, 3))); if (k < n) setTimeout(step, ms / n); };
  step();
}
function bars(rows, max, top, fmt) {
  const el = h(`<div class="bars">${rows.map(([n, v]) => `<div class="bar${n === top ? ' top' : ''}"><b>${esc(n)}</b>
    <div class="tr"><div class="fl" data-w="${max ? (100 * v) / max : 0}"></div></div><span class="v">${fmt(v)}</span></div>`).join('')}</div>`);
  setTimeout(() => $$('.fl', el).forEach((f) => { f.style.width = f.dataset.w + '%'; }), 60);
  return el;
}
const topK = (arr, k) => arr.map((v, i) => [G.writers[i], v]).sort((a, b) => b[1] - a[1]).slice(0, k);
function datasetNote(m, label = 'identification') {
  if (!m) return `<div class="note new">🆕 <b>New page</b> — not in the dataset, so the true writer is unknown.</div>`;
  if (label === 'identification') {
    return m.split === 'test'
      ? `<div class="note test">✅ <b>Dataset test page ${esc(m.page)}</b> — never used for training. True writer: <b>${esc(m.writer)}</b>.</div>`
      : `<div class="note train">⚠️ <b>Dataset training page ${esc(m.page)}</b> — the classifier has already seen it; not a fair test.</div>`;
  }
  return '';
}

/* ═════════════════════════ tabs + intro ═════════════════════════ */
const INTRO = {
  identify: ['Who wrote this page?', 'Give the lab a handwritten page. It cuts the page into 224×224 squares of handwriting, lets AlexNet and a trained classifier read every square, and the squares vote for one of the 40 known writers.'],
  compare: ['Same hand, or two hands?', 'Give the lab two pages. Each becomes a handwriting fingerprint — the average of its patches\' fingerprints — and the two fingerprints are compared. The verifier was tested on writers it had never seen.'],
};
function setTab(name) {
  $$('.tab').forEach((t) => { const on = t.dataset.tab === name; t.classList.toggle('on', on); t.setAttribute('aria-selected', on); });
  $$('.pane').forEach((p) => p.classList.toggle('hidden', p.id !== 'tab-' + name));
  const on = $(`.tab[data-tab="${name}"]`), ink = $('.tab-ink');
  ink.style.left = on.offsetLeft + 'px'; ink.style.width = on.offsetWidth + 'px';
  $('#introTitle').textContent = INTRO[name][0]; $('#introText').textContent = INTRO[name][1];
  const p = $('.intro .stroke path'); p.style.animation = 'none'; void p.offsetWidth; p.style.animation = '';
  renderFacts(name);
  G.tab = name;
}
function renderFacts(name) {
  const f = $('#facts'); f.innerHTML = '';
  if (!G.info) return;
  const m = G.info.metrics, v = G.info.verify.metrics;
  const list = name === 'identify'
    ? [[`${m.test_pages_correct_averaging}/${m.test_pages}`, 'unseen test pages identified'], [pct(m.test_patch_accuracy), 'single patches right'],
       [m.train_pages, 'training pages'], [G.writers.length, 'known writers']]
    : [[v.auc.toFixed(3), 'ROC-AUC'], [pct(v.eer), 'equal error rate'], [`${pct(v.far)} · ${pct(v.frr)}`, 'FAR · FRR'],
       [`${G.info.verify.holdout_writers.length} writers`, `never seen · ${v.genuine_pairs + v.impostor_pairs} pairs`]];
  list.forEach(([b, t], i) => f.append(h(`<div class="fact" style="animation-delay:${i * 0.08}s"><b>${esc(b)}</b>${esc(t)}</div>`)));
}
async function loadInfo() {
  try {
    G.info = await (await fetch('/api/info')).json();
    G.writers = G.info.writers;
    $('#status').className = 'status ok';
    $('#statusText').textContent = `model ready · ${G.info.device.toUpperCase()}`;
    const m = G.info.metrics, v = G.info.verify.metrics;
    $('#idAcc').textContent = `${m.test_pages_correct_averaging}/${m.test_pages} pages by mean probability, ${m.test_pages_correct_voting}/${m.test_pages} by majority voting; a single patch alone ${pct(m.test_patch_accuracy)}.`;
    $('#cmpAcc').textContent = `ROC-AUC ${v.auc.toFixed(3)}, equal error rate ${pct(v.eer)}; at the threshold ${G.info.verify.threshold.toFixed(3)}: FAR ${pct(v.far)} (different writers accepted), FRR ${pct(v.frr)} (same writer rejected), balanced accuracy ${pct(v.balanced_accuracy)}.`;
    renderFacts(G.tab || 'identify');
  } catch (e) {
    $('#status').className = 'status bad';
    $('#statusText').textContent = 'model server not reachable';
    toast('Start the server: venv/Scripts/python.exe demo_app/server.py');
  }
}

/* ═════════════════════════ IDENTIFY ═════════════════════════ */
const STEPS = [
  { key: 'upload', title: 'The page arrives', cap: 'The page as it was uploaded.' },
  { key: 'ink', title: 'Finding the ink', cap: 'Emerald = handwriting kept · coral = printed ruled lines removed.' },
  { key: 'grid', title: 'Choosing the squares', cap: '224 × 224 grid on the full-resolution page · teal = kept · dark = almost blank · sand = not in the top 20.' },
  { key: 'patches', title: 'Lifting the patches', cap: 'The kept squares become patches, cut at their real size.' },
  { key: 'preprocess', title: 'Getting ready for AlexNet', cap: 'Each patch becomes a 3 × 224 × 224 tensor (no resizing).' },
  { key: 'model', title: 'Every patch votes', cap: 'Layer sizes are real · FC7, PCA and the 40 writer outputs light up with this patch\'s real values · conv activations are illustrative.' },
  { key: 'page', title: 'The verdict', cap: 'Teal squares agree with the verdict, coral squares voted for someone else.' },
];
const ID = { files: [], recs: [], page: 0, step: 0, auto: true, token: 0, running: false, seq: 0 };

function addIdFiles(list, page) {
  if (ID.running) return;
  for (const file of list) {
    if (ID.files.length >= 10) { toast('Up to 10 pages per batch.'); break; }
    const f = { id: ++ID.seq, file, name: file.name, size: file.size, url: URL.createObjectURL(file), page: page || null, bad: checkFile(file) };
    if (!f.bad) { const im = new Image(); im.onerror = () => { f.bad = 'Corrupted or unreadable image.'; renderIdFiles(); }; im.src = f.url; }
    ID.files.push(f);
  }
  renderIdFiles();
}
function renderIdFiles() {
  const box = $('#idFiles'); box.innerHTML = '';
  ID.files.forEach((f, i) => {
    const el = h(`<div class="fchip${f.bad ? ' bad' : ''}" style="animation-delay:${i * 0.05}s">
      ${f.bad ? '<div style="height:110px;display:grid;place-items:center;font-size:34px">✖</div>' : `<img src="${f.url}" alt="">`}
      ${f.bad ? '<span class="badge">will be skipped</span>' : f.page ? '<span class="badge">unseen test page</span>' : ''}
      <button type="button" class="x" title="Remove" ${ID.running ? 'disabled' : ''}>✕</button>
      <div class="t"><b title="${esc(f.name)}">${esc(f.name)}</b>${f.bad ? `<span style="color:var(--danger)">${esc(f.bad)}</span>` : kb(f.size)}</div></div>`);
    $('.x', el).onclick = () => { URL.revokeObjectURL(f.url); ID.files = ID.files.filter((x) => x !== f); renderIdFiles(); };
    box.append(el);
  });
  const ok = ID.files.filter((f) => !f.bad).length;
  $('#idStart').disabled = !ok || ID.running;
  $('#idClear').disabled = !ID.files.length || ID.running;
  $('#idMsg').textContent = ID.files.length ? `${ID.files.length} page(s) · ${ok} ready` : '';
  $('#idMsg').className = 'msg';
}
function pickPages({ title, text, pages, max, onDone, single }) {
  const chosen = new Set();
  const body = h(`<div><h2>${title}</h2><p class="hint">${text}</p><div class="picker"></div>
    <div class="row-between"><span class="hint" id="pkCount"></span><button type="button" class="btn main" disabled>${single ? 'Use this page' : 'Add pages'}</button></div></div>`);
  const btn = $('.btn', body);
  pages.forEach((p, i) => {
    const t = h(`<div class="pick" style="animation:dealIn .45s ${i * 0.015}s var(--spring) both"><img src="/api/thumb?page=${encodeURIComponent(p)}" alt="" loading="lazy"><span>${esc(p)}</span></div>`);
    t.onclick = () => {
      if (single) { chosen.clear(); $$('.pick', body).forEach((x) => x.classList.remove('sel')); }
      if (chosen.has(p)) chosen.delete(p); else if (chosen.size < max) chosen.add(p);
      t.classList.toggle('sel', chosen.has(p));
      btn.disabled = !chosen.size; $('#pkCount', body).textContent = chosen.size ? `${chosen.size} selected` : '';
    };
    $('.picker', body).append(t);
  });
  btn.onclick = async () => { btn.disabled = true; btn.textContent = 'Fetching…'; const sel = [...chosen]; const files = await Promise.all(sel.map(sampleFile)); closeModal(); onDone(files, sel); };
  openModal(body);
}

/* processing */
function startIdentify() {
  const valid = ID.files.filter((f) => !f.bad);
  if (!valid.length) return;
  ID.token++;
  ID.recs = ID.files.map((f, i) => ({ i, name: f.name, url: f.bad ? '' : f.url, file: f.file, data: {}, error: f.bad, done: !!f.bad, waiters: [] }));
  ID.running = true; ID.page = 0; ID.step = 0; ID.auto = true; renderIdFiles();
  $('#studio').classList.remove('hidden'); $('#batch').classList.add('hidden');
  $('#studio').scrollIntoView({ behavior: 'smooth', block: 'start' });
  renderFilm();
  (async () => { for (const r of ID.recs) await processRec(r); ID.running = false; renderIdFiles(); $('#idStart').textContent = 'Read again →'; maybeBatch(); })();
  autoTell(0, 0);
}
function notify(r) { const w = r.waiters; r.waiters = []; w.forEach((f) => f()); }
function waitFor(r, key) { return new Promise((res) => { const c = () => (r.data[key] || r.error || r.done ? res() : r.waiters.push(c)); c(); }); }
async function processRec(r) {
  if (r.done) return;
  try {
    const data = await readURL(r.file);
    await streamPost('/api/process', { name: r.name, data }, (ev) => {
      if (ev.stage === 'error') { r.error = ev.message; r.done = true; }
      else if (ev.stage === 'done') r.done = true;
      else r.data[ev.stage] = ev.data;
      notify(r); renderFilm(); if (ID.recs[ID.page] === r) markSteps();
    });
    if (!r.done) { r.error = 'The server stopped before this page was finished.'; r.done = true; }
  } catch (e) { r.error = 'Could not reach the model server (' + e.message + ').'; r.done = true; }
  notify(r); renderFilm(); if (ID.recs[ID.page] === r) markSteps();
}

/* filmstrip */
function renderFilm() {
  const box = $('#filmstrip'); box.innerHTML = '';
  ID.recs.forEach((r, i) => {
    const got = STEPS.filter((s) => r.data[s.key]).length;
    const v = r.data.page ? `<span class="verdict">→ ${esc(r.data.page.winner)}</span>` : r.error ? '<span style="color:var(--danger)">skipped</span>' : `${Math.round((100 * got) / STEPS.length)}%`;
    const el = h(`<div class="film${i === ID.page ? ' on' : ''}"><div class="ring${r.error ? ' bad' : ''}" style="--p:${(100 * got) / STEPS.length}">
      ${r.url ? `<img src="${r.url}" alt="">` : '✖'}</div><div class="ft"><b>Page ${i + 1}</b>${v}</div></div>`);
    el.onclick = () => { stopAuto(); showPage(i, r.data.page ? STEPS.length - 1 : 0); };
    box.append(el);
  });
}

/* story */
function buildStory(r) {
  const ol = $('#story'); ol.innerHTML = '';
  STEPS.forEach((s, k) => {
    const li = h(`<li class="step"><header><h3>${s.title}</h3><span class="state"></span></header><div class="body"><div><div class="inner"></div></div></div></li>`);
    $('header', li).onclick = () => { stopAuto(); showStep(k); };
    ol.append(li);
  });
  markSteps();
}
function markSteps() {
  const r = ID.recs[ID.page]; if (!r) return;
  $$('#story .step').forEach((li, k) => {
    const s = STEPS[k], ready = !!r.data[s.key];
    li.classList.toggle('ready', ready); li.classList.toggle('pending', !ready && !r.error);
    li.classList.toggle('seen', ready && k < ID.step);
    $('.state', li).textContent = ready ? `${r.data[s.key].ms ?? ''}${r.data[s.key].ms !== undefined ? ' ms' : ''}` : r.error ? '—' : 'computing';
  });
}
function showPage(i, step = 0) {
  ID.page = i; renderFilm(); buildStory(ID.recs[i]); return showStep(step);
}
async function showStep(k, tok = ID.token) {
  const r = ID.recs[ID.page]; ID.step = k;
  $$('#story .step').forEach((li, j) => li.classList.toggle('on', j === k));
  markSteps();
  const s = STEPS[k], li = $$('#story .step')[k], inner = $('.inner', li);
  if (!r.data[s.key] && !r.error) {
    inner.innerHTML = '<p class="hint">The backend is still computing this step for this page…</p>';
    deskWait(s); await waitFor(r, s.key);
    if (tok !== ID.token && ID.auto) return false;
    if (ID.step !== k || ID.recs[ID.page] !== r) return false;
  }
  if (!r.data[s.key]) { deskError(r); inner.innerHTML = `<div class="note warn">This page was skipped: ${esc(r.error)}</div>`; return false; }
  inner.innerHTML = ''; inner.append(stepBody(r, s.key));
  setTimeout(() => li.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 250);
  renderDesk(r, s.key);
  $('#deskCap').textContent = s.cap;
  markSteps();
  return true;
}
const DWELL = { upload: 2600, ink: 3600, grid: 3800, patches: 3600, preprocess: 3400, model: 6200, page: 5200 };
async function autoTell(page, step) {
  const tok = ++ID.token; ID.auto = true; setAutoBtn();
  for (let p = page; p < ID.recs.length; p++) {
    if (p !== ID.page || !$('#story .step')) { ID.page = p; renderFilm(); buildStory(ID.recs[p]); }
    for (let k = p === page ? step : 0; k < STEPS.length; k++) {
      const ok = await showStep(k, tok);
      if (tok !== ID.token) return;
      if (!ok) break;
      const n = ID.recs[p].data.patches ? ID.recs[p].data.patches.patches.length : 20;
      await sleep(STEPS[k].key === 'model' ? NN_PER * n + 3500 : DWELL[STEPS[k].key], tok, ID);
      if (tok !== ID.token) return;
    }
    if (ID.recs[p].error) await sleep(2200, tok, ID);
  }
  ID.auto = false; setAutoBtn(); maybeBatch(true);
}
function stopAuto() { if (ID.auto) { ID.auto = false; ID.token++; setAutoBtn(); } }
function setAutoBtn() { const b = $('#stAuto'); b.setAttribute('aria-pressed', ID.auto); b.textContent = ID.auto ? '⏸ Auto-tell' : '▶ Auto-tell'; }
function move(d) {
  stopAuto();
  let p = ID.page, k = ID.step + d;
  if (k >= STEPS.length) { if (p < ID.recs.length - 1) { p++; k = 0; } else return maybeBatch(true); }
  if (k < 0) { if (p > 0) { p--; k = STEPS.length - 1; } else k = 0; }
  if (p !== ID.page) showPage(p, k); else showStep(k);
}

/* desk */
function deskSheet(u, desk) {
  const k = Math.min((desk.clientWidth - 40) / u.dw, (desk.clientHeight - 40) / u.dh);
  return h(`<div class="sheet-pg" style="width:${Math.round(u.dw * k)}px;height:${Math.round(u.dh * k)}px"><img src="${u.display}" alt=""></div>`);
}
function deskWait(s) {
  const d = $('#desk'); d.innerHTML = ''; ID.nn = null;
  document.body.classList.toggle('nn-hot', s.key === 'model');
  d.append(h(`<div class="wait"><div><div class="quill"></div>Computing <b>${s.title.toLowerCase()}</b> on the model server…<br>
    <small style="opacity:.75">Shown only once the real computation has finished.</small></div></div>`));
  $('#deskCap').textContent = '';
}
function deskError(r) {
  const d = $('#desk'); d.innerHTML = '';
  d.append(h(`<div class="stamp no" style="font-size:34px">Skipped<small>${esc(r.error)}</small></div>`));
  $('#deskCap').textContent = 'The other pages are processed normally.';
}
function gridSvg(u, g, mode, r) {
  const svg = svgEl('svg', { viewBox: `0 0 ${u.width} ${u.height}`, preserveAspectRatio: 'none' });
  const border = svgEl('rect', { x: g.margin, y: g.margin, width: u.width - 2 * g.margin, height: u.height - 2 * g.margin, class: 'gborder' });
  svg.append(border);
  const preds = r.data.model ? r.data.model.patches : null, ps = r.data.patches ? r.data.patches.patches : [];
  const predAt = {}; ps.forEach((p, i) => { predAt[p.left + ',' + p.top] = preds ? preds[i].pred : null; });
  const winner = r.data.page && r.data.page.winner;
  const cells = g.cells.map((c, i) => {
    const rect = svgEl('rect', { x: c.left, y: c.top, width: g.patch, height: g.patch, class: 'gcell' });
    const line = svgEl('rect', { x: c.left, y: c.top, width: g.patch, height: g.patch, class: 'gline' });
    line.style.transitionDelay = (i * 0.03) / G.pace + 's';
    svg.append(rect, line);
    let label = null;
    if (c.status === 'kept') {
      const txt = mode === 'votes' || mode === 'verdict' ? predAt[c.left + ',' + c.top] : '#' + (c.rank + 1);
      label = svgEl('text', { x: c.left + 14, y: c.top + 66, class: 'glabel' }); label.textContent = txt || ''; svg.append(label);
    }
    return { c, rect, line, label, pred: predAt[c.left + ',' + c.top] };
  });
  const play = (draw) => {
    border.classList.add('on');
    cells.forEach((o) => {
      if (draw) o.line.classList.add('on');
      const cls = mode === 'verdict' && o.c.status === 'kept' ? (o.pred === winner ? 'agree' : 'disagree')
        : o.c.status === 'kept' ? 'kept' : o.c.status === 'blank' ? 'blank' : 'nottop';
      o.rect.classList.add(cls);
      if (o.label) o.label.classList.add('on');
    });
  };
  return { svg, play, cells };
}
const NN_PER = 1100;  // ms per patch in the network view (at pace 1)
function renderDesk(r, key) {
  const d = $('#desk'); d.innerHTML = ''; ID.nn = null;
  document.body.classList.toggle('nn-hot', key === 'model');
  const u = r.data.upload; if (!u) return;
  const sh = deskSheet(u, d); d.append(sh);
  if (key === 'upload') { sh.classList.add('bloom'); return; }
  if (key === 'ink') {
    const ov = h(`<img class="layer inkdrop" src="${r.data.ink.overlay}" alt="">`); sh.append(ov);
    setTimeout(() => ov.classList.add('on'), 350 / G.pace); return;
  }
  if (key === 'model') {
    d.innerHTML = '';
    const stage = h('<div class="nn-stage"></div>'); d.append(stage);
    ID.nn = new NNView(stage, r.data.patches.patches, r.data.model.patches, G.writers, {
      perPatch: () => NN_PER / G.pace, onDone: (i) => r.vote && r.vote(i),
    });
    return;
  }
  const mode = key === 'page' ? 'verdict' : 'rank';
  const { svg, play, cells } = gridSvg(u, r.data.grid, mode, r);
  sh.append(svg);
  if (key === 'grid') {
    setTimeout(() => cells.forEach((o) => o.line.classList.add('on')), 80);
    setTimeout(() => play(false), (cells.length * 30 + 1100) / G.pace);
  } else {
    play(false);
  }
  if (key === 'page') {
    const p = r.data.page, m = u.dataset;
    const ok = !m || p.winner === m.writer;
    setTimeout(() => d.append(h(`<div class="stamp ${ok ? 'ok' : 'no'}">Writer ${esc(p.winner)}<small>mean probability ${pct(p.confidence)} · ${p.agree}/${p.n} votes${m ? (ok ? ' · ✔ correct' : ` · ✘ true writer ${esc(m.writer)}`) : ''}</small></div>`)), 700 / G.pace);
  }
}

/* step bodies */
function stepBody(r, key) {
  const d = r.data[key], wrap = h('<div class="rise"></div>');
  if (key === 'upload') {
    wrap.innerHTML = `<dl class="kv"><dt>File</dt><dd>${esc(d.name)}</dd><dt>Format</dt><dd>${esc(d.format)}</dd>
      <dt>Size</dt><dd>${d.width} × ${d.height} px · ${kb(d.bytes)}</dd><dt>Batch</dt><dd>page ${r.i + 1} of ${ID.recs.length}</dd></dl>${datasetNote(d.dataset)}`;
  } else if (key === 'ink') {
    wrap.innerHTML = `<p>Dark pixels (grey below ${d.ink_level}) are ink. Long horizontal runs (${d.line_len}+ px) are the printed ruled lines and are
      removed — what remains is the handwriting, exactly as when the training patches were made.</p>
      <div class="nums"><div class="num"><div class="v">0</div><div class="k">dark ink</div></div><div class="num"><div class="v">0</div><div class="k">ruled lines removed</div></div>
      <div class="num"><div class="v">0</div><div class="k">handwriting kept</div></div></div>
      <div class="legend"><span><i style="background:#36D1A4"></i>handwriting</span><span><i style="background:#F2705E"></i>ruled lines</span></div>`;
    const v = $$('.num .v', wrap); [d.ink_pct, d.lines_pct, d.hand_pct].forEach((x, i) => countUp(v[i], x, (t) => pct(t)));
  } else if (key === 'grid') {
    const nb = d.cells.filter((c) => c.status === 'blank').length, nt = d.cells.filter((c) => c.status === 'not top').length;
    wrap.innerHTML = `<p>A grid of <b>${d.patch} × ${d.patch}</b> squares is laid on the <b>full-resolution</b> page — nothing is shrunk — skipping a
      ${pct(d.margin_pct, 0)} border. The <b>${d.max_patches}</b> squares with the most handwriting (at least ${pct(d.min_ink, 0)} ink) are kept.</p>
      <div class="nums"><div class="num"><div class="v">0</div><div class="k">squares</div></div><div class="num"><div class="v">0</div><div class="k">kept</div></div>
      <div class="num"><div class="v">0</div><div class="k">almost blank</div></div><div class="num"><div class="v">0</div><div class="k">not in the top ${d.max_patches}</div></div></div>`;
    const v = $$('.num .v', wrap); [d.cells.length, d.kept, nb, nt].forEach((x, i) => countUp(v[i], x, (t) => Math.round(t)));
  } else if (key === 'patches') {
    wrap.innerHTML = `<p><b>${d.patches.length} patches</b> of 224 × 224 px, cut at the handwriting's real size — about 20 samples from one page.</p><div class="deck"></div>`;
    const deck = $('.deck', wrap);
    d.patches.forEach((p, i) => deck.append(h(`<div class="card3d dealt" style="animation-delay:${(i * 0.06) / G.pace}s"><div class="face"><img src="${p.img}" alt=""></div></div>`)));
  } else if (key === 'preprocess') {
    const f2 = (x) => Number(x).toFixed(2), p0 = r.data.patches.patches[0].img;
    wrap.innerHTML = `<p>The same preprocessing as for the training features (<code>extract_alexnet_patches.py</code>): <b>no resizing</b>, then
      ToTensor and ImageNet normalisation — ${d.n} patches become 3 × 224 × 224 tensors.</p>
      <div class="pipe"><div><img src="${p0}" alt=""><h4>Patch</h4>uint8 · ${d.shape_in.join('×')}<br>${d.range_in[0]}–${d.range_in[1]}</div>
      <div class="arrow">→</div><div><img src="${p0}" alt=""><h4>ToTensor</h4>${d.shape_out.join('×')}<br>${f2(d.range_01[0])}–${f2(d.range_01[1])}</div>
      <div class="arrow">→</div><div><div class="ch">${d.channels.map((c, i) => `<div><img src="${c}" alt="">${'RGB'[i]}: ${f2(d.chan_range_after[i][0])}…${f2(d.chan_range_after[i][1])}</div>`).join('')}</div>
      <h4>Normalize</h4>(x − mean) / std<br>mean ${d.mean.map(f2).join(', ')}</div></div>`;
  } else if (key === 'model') {
    const ps = r.data.patches.patches;
    wrap.innerHTML = `<p>Every patch goes through the frozen, pre-trained <b>AlexNet</b> (FC7: ${d.fc7_dim.toLocaleString()} values), then
      <b>StandardScaler → PCA ${d.pca_dim} → Logistic Regression</b>, which gives 40 writer probabilities. Its top writer is its <b>vote</b>.
      The desk shows each patch passing through the network; hover a card to send that patch through again, click it for its numbers. <span class="hint">(${esc(d.device.toUpperCase())}, ${d.ms} ms)</span></p><div class="deck"></div>
      <h4 style="margin-top:14px">Ballot board</h4><div class="ballot"></div><div style="height:26px"></div>`;
    const deck = $('.deck', wrap);
    d.patches.forEach((m, i) => {
      const c = h(`<div class="card3d"><div class="face"><img src="${ps[i].img}" alt=""></div>
        <div class="face back" style="background:${wColor(m.pred)}"><div><b>${esc(m.pred)}</b><br><small>${pct(m.conf, 0)}</small></div></div></div>`);
      c.onclick = () => patchModal(r, i);
      c.onmouseenter = () => { if (ID.nn) { ID.nn.show(i); $$('.card3d.hov', deck).forEach((x) => x.classList.toggle('hov', false)); c.classList.add('hov'); } };
      c.onmouseleave = () => { if (ID.nn) ID.nn.release(); c.classList.toggle('hov', false); };
      deck.append(c);
    });
    const counts = {}; d.patches.forEach((m) => { counts[m.pred] = (counts[m.pred] || 0) + 1; });
    const order = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    const ballot = $('.ballot', wrap), cols = {};
    order.forEach(([w], j) => { const col = h(`<div class="bcol${j === 0 ? ' win' : ''}"><span class="lbl">${esc(w)}</span></div>`); cols[w] = col; ballot.append(col); });
    const cards = $$('.card3d', deck); let flipped = 0;
    r.vote = (i) => {                       // called by the network view when patch i has passed through
      if (!cards[i] || cards[i].classList.contains('flip')) return;
      cards[i].classList.add('flip'); cols[d.patches[i].pred].append(h(`<div class="token" style="background:${wColor(d.patches[i].pred)}"></div>`));
      if (++flipped === d.patches.length) setTimeout(() => order.forEach(([w, n]) => cols[w].append(h(`<span class="cnt rise">${n}</span>`))), 300);
    };
  } else if (key === 'page') {
    const m = r.data.upload.dataset;
    const truth = m ? (d.winner === m.writer ? '<span class="tag ok">✔ correct</span>' : `<span class="tag no">✘ true writer ${esc(m.writer)}</span>`) : '<span class="tag">true writer unknown</span>';
    wrap.innerHTML = `<div class="verdict-line">Written by <em>Writer ${esc(d.winner)}</em></div>
      <div class="row">${truth}${m && m.split === 'train' ? '<span class="tag warn">training page</span>' : ''}<span class="hint">${d.agree} of ${d.n} patches voted ${esc(d.winner)}</span></div>
      <h4 style="margin:14px 0 6px">Mean probability over the ${d.n} patches <span class="hint">— the decision</span></h4><div class="b1"></div>
      <p class="hint" style="margin-top:10px">Majority voting (1 vote per patch) says <b>${d.vote_winner ? 'Writer ' + esc(d.vote_winner) : 'tie: ' + d.vote_tie.map(esc).join(' / ')}</b>.
      Runner-up by mean probability: ${esc(d.runner_up)} (${pct(d.confidence - d.margin)}). Correct patches agree, wrong ones scatter — that is why a page is
      identified more reliably than a single patch.</p>`;
    $('.b1', wrap).append(bars(topK(d.avg, 6), d.confidence, d.winner, (v) => pct(v)));
  }
  return wrap;
}
function patchModal(r, i) {
  const p = r.data.patches.patches[i], m = r.data.model.patches[i];
  const top = topK(m.probs, 6), mx = Math.max(...m.fc7);
  const body = h(`<div><h2>Patch #${p.rank + 1} of page ${r.i + 1}</h2>
    <div class="result-grid" style="margin-top:12px"><img src="${p.img}" style="width:100%;max-width:300px;border-radius:12px" alt="">
    <div><div class="verdict-line" style="font-size:26px">votes <em>Writer ${esc(m.pred)}</em></div>
    <p class="hint">probability ${pct(m.conf)} · handwriting ${pct(p.ink)} of the patch · position (${p.left}, ${p.top})</p>
    <h4>FC7 features <span class="hint">(4,096 values as 64 groups)</span></h4>
    <div style="display:flex;align-items:flex-end;gap:1px;height:44px;margin:6px 0 12px">${m.fc7.map((v) => `<span style="flex:1;height:${Math.max(4, (100 * v) / mx)}%;background:var(--teal);border-radius:1px"></span>`).join('')}</div>
    <h4>Top 6 of 40 writer probabilities</h4><div class="bb"></div></div></div>
    <h4 style="margin-top:14px">This patch through the network <span class="hint">(replays)</span></h4><div class="nn-mini"></div></div>`);
  $('.bb', body).append(bars(top, top[0][1], m.pred, (v) => pct(v)));
  openModal(body);
  new NNView($('.nn-mini', body), r.data.patches.patches, r.data.model.patches, G.writers, { order: [i], only: i, compact: true, perPatch: () => 3800 });
}

/* batch */
function maybeBatch(force) {
  if (!ID.recs.length || ID.recs.some((r) => !r.done)) return;
  if (!force && !$('#batch').classList.contains('hidden')) return;
  const ok = ID.recs.filter((r) => r.data.page), bad = ID.recs.filter((r) => r.error);
  const same = $('#sameWriter').checked;
  const known = ok.filter((r) => r.data.upload.dataset), right = known.filter((r) => r.data.page.winner === r.data.upload.dataset.writer).length;
  let hero, side = '';
  if (!ok.length) hero = `<div class="batch-hero"><div class="k">No page could be read</div><div class="w">—</div></div>`;
  else if (same) {
    const avg = G.writers.map((_, i) => ok.reduce((a, r) => a + r.data.page.avg[i], 0) / ok.length);
    const top = topK(avg, 6), win = top[0][0], agree = ok.filter((r) => r.data.page.winner === win).length;
    hero = `<div class="batch-hero"><div class="k">${ok.length} page(s) combined</div><div class="w">Writer ${esc(win)}</div>
      <div>mean probability ${pct(top[0][1])} · ${agree} of ${ok.length} pages agree on their own</div></div>`;
    side = '<h4 style="margin-bottom:8px">Average writer probabilities over the pages</h4>';
    setTimeout(() => $('#batchBars') && $('#batchBars').append(bars(top, top[0][1], win, (v) => pct(v))), 50);
  } else {
    const g = {}; ok.forEach((r) => { (g[r.data.page.winner] = g[r.data.page.winner] || []).push(r.i + 1); });
    hero = `<div class="batch-hero"><div class="k">${ok.length} page(s) read independently</div>
      <div class="w" style="font-size:34px">${Object.entries(g).map(([w, ps]) => `${esc(w)}${ps.length > 1 ? ' ×' + ps.length : ''}`).join(' · ')}</div>
      <div>Switch on “All my pages are by one writer” to combine them.</div></div>`;
  }
  const rows = ID.recs.map((r) => r.error
    ? `<tr data-i="${r.i}"><td>${r.i + 1}</td><td>${esc(r.name)}</td><td colspan="3"><span class="tag no">skipped</span> ${esc(r.error)}</td></tr>`
    : `<tr data-i="${r.i}"><td>${r.i + 1}</td><td>${esc(r.name)}</td><td><b style="color:${wColor(r.data.page.winner)}">Writer ${esc(r.data.page.winner)}</b></td>
       <td>${pct(r.data.page.confidence)} · ${r.data.page.agree}/${r.data.page.n}</td>
       <td>${r.data.upload.dataset ? (r.data.page.winner === r.data.upload.dataset.writer ? '<span class="tag ok">✔</span>' : `<span class="tag no">✘ ${esc(r.data.upload.dataset.writer)}</span>`) : '<span class="tag">unknown</span>'}</td></tr>`).join('');
  const b = $('#batch');
  b.innerHTML = `<div class="panel-head"><h2>The batch</h2><span class="hint">${ok.length} read · ${bad.length} skipped${known.length ? ` · ${right}/${known.length} dataset pages correct` : ''}</span></div>
    <div class="batch-grid"><div>${hero}</div><div>${side}<div id="batchBars"></div>
    <table class="ptable"><thead><tr><th>#</th><th>File</th><th>Verdict</th><th>Mean prob. · votes</th><th>Truth</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
  $$('tbody tr', b).forEach((tr) => { tr.onclick = () => { stopAuto(); showPage(+tr.dataset.i, ID.recs[+tr.dataset.i].data.page ? STEPS.length - 1 : 0); $('#studio').scrollIntoView({ behavior: 'smooth' }); }; });
  b.classList.remove('hidden');
}

/* ═════════════════════════ COMPARE ═════════════════════════ */
const CP = { a: null, b: null, running: false };
function setSlot(tag, file, page) {
  const bad = checkFile(file);
  if (bad) { toast(bad); return; }
  if (CP[tag]) URL.revokeObjectURL(CP[tag].url);
  CP[tag] = { file, name: file.name, url: URL.createObjectURL(file), page: page || null };
  renderSlot(tag);
}
function renderSlot(tag) {
  const el = $(tag === 'a' ? '#slotA' : '#slotB'), f = CP[tag], body = $('.slot-body', el);
  el.classList.toggle('filled', !!f);
  body.innerHTML = f ? `<div><img src="${f.url}" alt=""><div class="hint" style="margin-top:6px">${esc(f.name)}${f.page ? ' · unseen writer' : ''}</div></div>`
    : `<div><div style="font-size:42px">✍️</div>Drop page ${tag.toUpperCase()} here</div>`;
  $('#cmpStart').disabled = !(CP.a && CP.b) || CP.running;
}
const LANE = ['upload', 'ink', 'grid', 'patches', 'preprocess', 'embed'];
const LANE_LABEL = { upload: 'read', ink: 'ink', grid: 'grid', patches: 'patches', preprocess: 'tensors', embed: 'fingerprint' };
async function startCompare() {
  if (!(CP.a && CP.b)) return;
  CP.running = true; renderSlot('a'); $('#cmpMsg').textContent = ''; $('#cmpMsg').className = 'msg';
  const lanes = $('#lanes'); lanes.classList.remove('hidden');
  lanes.innerHTML = ['a', 'b'].map((t) => `<div class="lane"><b style="color:${t === 'a' ? 'var(--teal)' : 'var(--coral)'}">Page ${t.toUpperCase()}</b>
    <div class="ticks" data-lane="${t}">${LANE.map((s) => `<span class="tick" data-s="${s}">${LANE_LABEL[s]}</span>`).join('')}</div></div>`).join('');
  $('#cmpResult').classList.add('hidden');
  document.body.classList.add('nn-hot');
  const data = { a: {}, b: {} }, errors = {};
  try {
    const [da, db] = await Promise.all([readURL(CP.a.file), readURL(CP.b.file)]);
    await streamPost('/api/compare', { a: { name: CP.a.name, data: da }, b: { name: CP.b.name, data: db } }, (ev) => {
      if (ev.stage === 'compare') renderCompare(ev.data, data);
      else if (ev.stage === 'error') {
        errors[ev.page || 'x'] = ev.message;
        if (ev.page) $$(`[data-lane="${ev.page}"] .tick:not(.done)`).forEach((t) => t.classList.add('bad'));
        $('#cmpMsg').textContent = (ev.page ? `Page ${ev.page.toUpperCase()}: ` : '') + ev.message; $('#cmpMsg').className = 'msg err';
      } else if (ev.page) {
        data[ev.page][ev.stage] = ev.data;
        const t = $(`[data-lane="${ev.page}"] [data-s="${ev.stage}"]`); if (t) t.classList.add('done');
      }
    });
  } catch (e) { $('#cmpMsg').textContent = 'Could not reach the model server (' + e.message + ').'; $('#cmpMsg').className = 'msg err'; }
  CP.running = false; renderSlot('a'); document.body.classList.toggle('nn-hot', false);
}
function pageWithPatches(d, color) {
  const u = d.upload, fig = h(`<figure></figure>`);
  const sh = h(`<div class="sheet-pg" style="aspect-ratio:${u.dw}/${u.dh}"><img src="${u.display}" alt=""></div>`);
  const svg = svgEl('svg', { viewBox: `0 0 ${u.width} ${u.height}`, preserveAspectRatio: 'none' });
  d.patches.patches.forEach((p) => svg.append(svgEl('rect', { x: p.left, y: p.top, width: 224, height: 224, fill: color + '40', stroke: color, 'stroke-width': 7 })));
  sh.append(svg); fig.append(sh);
  fig.append(h(`<figcaption>${esc(u.name)} · ${d.patches.patches.length} patches</figcaption>`));
  return fig;
}
function gauge(sim, thr) {
  const cx = 220, cy = 220, R = 180, ang = (v) => -90 + ((v + 1) / 2) * 180;
  const pt = (a, r = R) => { const t = ((a - 90) * Math.PI) / 180; return [cx + r * Math.cos(t), cy + r * Math.sin(t)]; };
  const arc = (a0, a1) => { const [x0, y0] = pt(a0), [x1, y1] = pt(a1); return `M${x0} ${y0} A${R} ${R} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1} ${y1}`; };
  const svg = svgEl('svg', { viewBox: '0 0 440 250', class: 'gauge' });
  const defs = svgEl('defs'); defs.innerHTML = `<linearGradient id="gd" x1="0" x2="1"><stop offset="0" stop-color="#FF7B67"/><stop offset="1" stop-color="#F9A66C"/></linearGradient>
    <linearGradient id="gs" x1="0" x2="1"><stop offset="0" stop-color="#3FE0E8"/><stop offset="1" stop-color="#4DF5A6"/></linearGradient>`;
  svg.append(defs);
  svg.append(svgEl('path', { d: arc(-90, ang(thr)), class: 'arc', stroke: 'url(#gd)' }));
  svg.append(svgEl('path', { d: arc(ang(thr), 90), class: 'arc', stroke: 'url(#gs)' }));
  const [tx0, ty0] = pt(ang(thr), R - 22), [tx1, ty1] = pt(ang(thr), R + 22);
  svg.append(svgEl('line', { x1: tx0, y1: ty0, x2: tx1, y2: ty1, class: 'thr' }));
  const tl = svgEl('text', { x: tx1, y: ty1 - 6, 'text-anchor': 'middle' }); tl.textContent = `threshold ${thr.toFixed(2)}`; svg.append(tl);
  [[-1, '−1'], [0, '0'], [1, '+1']].forEach(([v, s]) => { const [x, y] = pt(ang(v), R + 22); const t = svgEl('text', { x, y: y + 4, 'text-anchor': 'middle' }); t.textContent = s; svg.append(t); });
  [['different writers', 60, 245], ['same writer', 380, 245]].forEach(([s, x, y]) => { const t = svgEl('text', { x, y, 'text-anchor': 'middle' }); t.textContent = s; svg.append(t); });
  const g = svgEl('g', { class: 'needle' });
  g.append(svgEl('line', { x1: cx, y1: cy, x2: cx, y2: cy - R + 30, stroke: '#C4FAFF', 'stroke-width': 5, 'stroke-linecap': 'round', style: 'filter:drop-shadow(0 0 6px #3FE0E8)' }));
  g.append(svgEl('circle', { cx, cy, r: 12, fill: '#3FE0E8', stroke: '#060A12', 'stroke-width': 3 }));
  g.style.transform = 'rotate(-90deg)';
  svg.append(g);
  setTimeout(() => { g.style.transform = `rotate(${ang(sim)}deg)`; }, 120);
  return svg;
}
function fingerprintMap(res) {
  const W = 400, H = 296, P = 26, X = (v) => P + ((v + 1) / 2) * (W - 2 * P), Y = (v) => P + ((1 - v) / 2) * (H - 2 * P);
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'map' });
  svg.append(svgEl('line', { x1: X(res.fp_a[0]), y1: Y(res.fp_a[1]), x2: X(res.fp_b[0]), y2: Y(res.fp_b[1]), stroke: '#3FE0E8', 'stroke-width': 1.5, 'stroke-dasharray': '5 5' }));
  const dot = (xy, col, r, i) => { const c = svgEl('circle', { cx: X(xy[0]), cy: Y(xy[1]), r, fill: col, 'fill-opacity': 0.75, class: 'pt' }); c.style.animationDelay = i * 0.03 + 's'; return c; };
  res.xy_a.forEach((xy, i) => svg.append(dot(xy, '#4DF5A6', 6, i)));
  res.xy_b.forEach((xy, i) => svg.append(dot(xy, '#FF7B67', 6, i + res.xy_a.length)));
  [['A', res.fp_a, '#4DF5A6'], ['B', res.fp_b, '#FF7B67']].forEach(([s, xy, col], k) => {
    const c = svgEl('circle', { cx: X(xy[0]), cy: Y(xy[1]), r: 14, fill: '#060A12', stroke: col, 'stroke-width': 4, class: 'pt' }); c.style.animationDelay = 1.3 + k * 0.15 + 's';
    const t = svgEl('text', { x: X(xy[0]), y: Y(xy[1]) + 5, 'text-anchor': 'middle', 'font-weight': 800, 'font-size': 14, fill: col, class: 'pt' }); t.textContent = s; t.style.animationDelay = c.style.animationDelay;
    svg.append(c, t);
  });
  return svg;
}
function heatColor(v) {
  const mix = (a, b, t) => a.map((x, i) => Math.round(x + (b[i] - x) * t));
  const mid = [16, 24, 38], pos = [79, 227, 193], neg = [255, 123, 103];
  const c = v >= 0 ? mix(mid, pos, Math.min(1, v)) : mix(mid, neg, Math.min(1, -v));
  return `rgb(${c.join(',')})`;
}
function histogram(res) {
  const { bins, genuine, impostor } = res.hist, W = 400, H = 170, P = 22, n = genuine.length;
  const gs = genuine.reduce((a, b) => a + b, 0), is = impostor.reduce((a, b) => a + b, 0);
  const g = genuine.map((v) => v / gs), im = impostor.map((v) => v / is), mx = Math.max(...g, ...im);
  const X = (v) => P + ((v + 1) / 2) * (W - 2 * P), bw = (W - 2 * P) / n;
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H + 24}`, class: 'map', style: 'aspect-ratio:auto' });
  for (let i = 0; i < n; i++) {
    [[im[i], '#FF7B67'], [g[i], '#4DF5A6']].forEach(([v, col]) => {
      const bh = (v / mx) * (H - P);
      const r = svgEl('rect', { x: X(bins[i]) + 1, y: H - bh, width: bw - 2, height: bh, fill: col, 'fill-opacity': 0.55, class: 'pt' });
      r.style.animationDelay = i * 0.012 + 's'; svg.append(r);
    });
  }
  svg.append(svgEl('line', { x1: X(res.threshold), x2: X(res.threshold), y1: 8, y2: H, stroke: '#C4FAFF', 'stroke-dasharray': '4 4' }));
  svg.append(svgEl('line', { x1: X(res.similarity), x2: X(res.similarity), y1: 2, y2: H, stroke: '#3FE0E8', 'stroke-width': 4, style: 'filter:drop-shadow(0 0 5px #3FE0E8)' }));
  const lab = svgEl('text', { x: X(res.similarity), y: H + 18, 'text-anchor': 'middle', 'font-size': 12, 'font-weight': 800, fill: '#C4FAFF' }); lab.textContent = `this pair ${res.similarity.toFixed(2)}`;
  svg.append(lab, svgEl('line', { x1: P, x2: W - P, y1: H, y2: H, stroke: 'rgba(63,224,232,.6)' }));
  return svg;
}
function renderCompare(res, data) {
  const box = $('#cmpResult'); box.classList.remove('hidden'); box.innerHTML = '';
  const same = res.same, t = res.truth;
  let truth = '<span class="tag">true answer unknown (new pages)</span>';
  if (t) {
    const right = t.same === same;
    truth = `<span class="tag ${right ? 'ok' : 'no'}">${right ? '✔ correct' : '✘ wrong'}: ${esc(t.writer_a)} vs ${esc(t.writer_b)} — ${t.same ? 'same writer' : 'different writers'}</span>`
      + (t.seen_a || t.seen_b ? ' <span class="tag warn">writer seen in training</span>' : ' <span class="tag ok">unseen writers</span>');
  }
  box.append(h(`<div class="panel-head"><h2>The verdict</h2><span class="hint">similarity ${res.similarity.toFixed(3)} · threshold ${res.threshold.toFixed(3)} · margin ${res.margin >= 0 ? '+' : ''}${res.margin.toFixed(3)}</span></div>`));
  const grid = h('<div class="result-grid"></div>'), left = h('<div></div>'), right = h('<div class="gauge-wrap"></div>');
  const two = h('<div class="twopages"></div>'); two.append(pageWithPatches(data.a, '#18A07C'), pageWithPatches(data.b, '#FF5A43'));
  left.append(two);
  left.append(h(`<div class="nums" style="margin-top:12px">
    <div class="num"><div class="v">${res.within_a.toFixed(2)}</div><div class="k">A's patches agree with each other</div></div>
    <div class="num"><div class="v">${res.within_b.toFixed(2)}</div><div class="k">B's patches agree with each other</div></div>
    <div class="num"><div class="v">${res.mean_cross.toFixed(2)}</div><div class="k">A's patches vs B's patches</div></div></div>`));
  left.append(h(`<div class="row" style="margin-top:12px">${truth}</div>`));
  if (res.identical) left.append(h('<div class="note warn">These are the same file twice — of course they match.</div>'));
  right.append(gauge(res.similarity, res.threshold));
  right.append(h(`<div class="score">${(Math.abs(res.similarity) < 0.005 ? 0 : res.similarity).toFixed(2)}<small>cosine similarity of the two page fingerprints</small></div>`));
  const st = h(`<div class="cmp-stamp"></div>`);
  setTimeout(() => st.append(h(`<div class="stamp ${same ? 'ok' : 'no'}">${same ? 'Same writer' : 'Different writers'}<small>${Math.abs(res.margin) < 0.08 ? 'close to the threshold — borderline' : Math.abs(res.margin) < 0.2 ? 'fairly clear' : 'clear'}</small></div>`)), 1500);
  right.append(st);
  grid.append(left, right); box.append(grid);

  const g2 = h('<div class="result-grid" style="margin-top:8px"></div>');
  const mapBox = h(`<div><h3 class="subh">Fingerprint map <span>each dot is a patch · rings are the page fingerprints · nearby = similar style</span></h3></div>`);
  mapBox.append(fingerprintMap(res));
  mapBox.append(h(`<div class="legend"><span><i style="background:#4DF5A6"></i>patches of A</span><span><i style="background:#FF7B67"></i>patches of B</span></div>`));
  const heatBox = h(`<div><h3 class="subh">Patch × patch similarity <span>rows = A, columns = B · hover a cell</span></h3></div>`);
  const nb = res.matrix[0].length, heat = h(`<div class="heat" style="grid-template-columns:repeat(${nb},1fr)"></div>`);
  const peek = h('<div class="heat-peek">Hover a cell to see the two patches it compares.</div>');
  res.matrix.forEach((row, i) => row.forEach((v, j) => {
    const c = h(`<i style="background:${heatColor(v)};animation-delay:${(i + j) * 0.018}s"></i>`);
    c.onmouseenter = () => { peek.innerHTML = `<img src="${data.a.patches.patches[i].img}" alt=""><img src="${data.b.patches.patches[j].img}" alt="">
      <span>A #${i + 1} vs B #${j + 1}<br><b style="font-size:18px;color:var(--ink)">${v.toFixed(2)}</b></span>`; };
    heat.append(c);
  }));
  heatBox.append(heat, peek);
  g2.append(mapBox, heatBox); box.append(g2);
  const histBox = h(`<div><h3 class="subh">How unusual is this score? <span>similarities of ${(G.info.verify.metrics.genuine_pairs + G.info.verify.metrics.impostor_pairs).toLocaleString()} page pairs from the ${G.info.verify.holdout_writers.length} unseen writers · teal = same writer, coral = different writers</span></h3></div>`);
  histBox.append(histogram(res));
  box.append(histBox);
  box.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

/* ═════════════════════════ wiring ═════════════════════════ */
function wireDrop(zone, onFiles) {
  ['dragenter', 'dragover'].forEach((e) => zone.addEventListener(e, (ev) => { ev.preventDefault(); zone.classList.add('over'); }));
  ['dragleave', 'drop'].forEach((e) => zone.addEventListener(e, (ev) => { ev.preventDefault(); zone.classList.remove('over'); }));
  zone.addEventListener('drop', (ev) => onFiles([...ev.dataTransfer.files]));
}
document.addEventListener('DOMContentLoaded', () => {
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) { new NNBackground($('#nnbg')); new OrganicWeb($('#webArt')); }
  $$('.tab').forEach((t) => { t.onclick = () => setTab(t.dataset.tab); });
  setTab('identify');
  const placeInk = () => { const on = $('.tab.on'), ink = $('.tab-ink'); if (on) { ink.style.left = on.offsetLeft + 'px'; ink.style.width = on.offsetWidth + 'px'; } };
  new ResizeObserver(placeInk).observe($('nav.tabs')); window.addEventListener('resize', placeInk);
  if (document.fonts) document.fonts.ready.then(placeInk);
  loadInfo();

  const idIn = $('#idInput');
  $('#idBrowse').onclick = (e) => { e.stopPropagation(); idIn.click(); };
  $('#idDrop').onclick = (e) => { if (e.target.closest('button')) return; idIn.click(); };
  $('#idDrop').onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); idIn.click(); } };
  idIn.onchange = () => { addIdFiles([...idIn.files]); idIn.value = ''; };
  wireDrop($('#idDrop'), (fs) => addIdFiles(fs));
  $('#idPick').onclick = (e) => {
    e.stopPropagation();
    if (!G.info) return toast('The model server is not reachable.');
    pickPages({ title: 'Unseen test pages', text: 'One page per writer, never used to train the classifier — a fair live test.', pages: G.info.test_pages,
      max: 10 - ID.files.length, onDone: (files, pages) => files.forEach((f, i) => addIdFiles([f], pages[i])) });
  };
  $('#idClear').onclick = () => { ID.files.forEach((f) => URL.revokeObjectURL(f.url)); ID.files = []; renderIdFiles(); };
  $('#idStart').onclick = startIdentify;
  $('#stAuto').onclick = () => (ID.auto ? stopAuto() : autoTell(ID.page, ID.step));
  $('#stPrev').onclick = () => move(-1);
  $('#stNext').onclick = () => move(1);
  $('#pace').oninput = (e) => { G.pace = +e.target.value; };
  $('#sameWriter').onchange = () => maybeBatch(true);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
    if (G.tab !== 'identify' || $('#studio').classList.contains('hidden') || /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) return;
    if (e.key === 'ArrowRight') move(1); if (e.key === 'ArrowLeft') move(-1);
  });

  ['a', 'b'].forEach((tag) => {
    const slot = $(tag === 'a' ? '#slotA' : '#slotB'), inp = $('input', slot);
    $('[data-act="browse"]', slot).onclick = (e) => { e.stopPropagation(); inp.click(); };
    $('[data-act="pick"]', slot).onclick = (e) => {
      e.stopPropagation();
      if (!G.info) return toast('The model server is not reachable.');
      pickPages({ title: `Choose page ${tag.toUpperCase()}`, single: true, max: 1, pages: G.info.verify.holdout_pages,
        text: `Pages of the ${G.info.verify.holdout_writers.length} writers the verifier never saw (${G.info.verify.holdout_writers.join(', ')}). Pick two pages of the same writer, or of two different writers.`,
        onDone: (files, pages) => setSlot(tag, files[0], pages[0]) });
    };
    slot.onclick = (e) => { if (!e.target.closest('button')) inp.click(); };
    slot.onkeydown = (e) => { if (e.key === 'Enter') inp.click(); };
    inp.onchange = () => { if (inp.files[0]) setSlot(tag, inp.files[0]); inp.value = ''; };
    wireDrop(slot, (fs) => fs[0] && setSlot(tag, fs[0]));
    renderSlot(tag);
  });
  $('#swap').onclick = () => { [CP.a, CP.b] = [CP.b, CP.a]; renderSlot('a'); renderSlot('b'); };
  $('#cmpStart').onclick = startCompare;
  $('#modalClose').onclick = closeModal;
  $('#modal').onclick = (e) => { if (e.target.id === 'modal') closeModal(); };
  renderIdFiles();
});
