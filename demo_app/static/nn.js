'use strict';
/* Neural-network animations.
   NNView: draws AlexNet → FC7 → PCA → Logistic Regression for one patch at a time. Layer sizes are the real ones;
   the FC7, PCA and 40 writer-probability nodes use that patch's real numbers from the backend; the conv-layer nodes
   are an illustration (their activations are not sent to the browser).
   NNBackground: a faded, ever-running network behind the whole page; brighter while AlexNet is working. */

const NN_LAYERS = [
  { name: 'patch', dim: '224×224', col: '#3D8BFF' },
  { name: 'conv1', dim: '96', n: 5, col: '#3D8BFF' }, { name: 'conv2', dim: '256', n: 6, col: '#3FA9FF' },
  { name: 'conv3', dim: '384', n: 7, col: '#35CBEF' }, { name: 'conv4', dim: '384', n: 7, col: '#3FE0E8' },
  { name: 'conv5', dim: '256', n: 6, col: '#40EBC4' }, { name: 'FC6', dim: '4,096', n: 8, col: '#4DF5A6' },
  { name: 'FC7', dim: '4,096', n: 9, key: 'fc7', col: '#8CF56E' }, { name: 'PCA', dim: '64', n: 8, key: 'pca', col: '#6F8BFF' },
  { name: 'writer', dim: '40', n: 40, key: 'probs', col: '#9B6BFF' },
];
const nnRGB = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const nnRGBA = (hex, a) => `rgba(${nnRGB(hex).join(',')},${a})`;
function nnHash(a, b) { const x = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return x - Math.floor(x); }
function nnGroup(vals, n) {          // squeeze a real vector into n node activations in [0,1]
  const g = Array.from({ length: n }, (_, i) => {
    const s = Math.floor((i * vals.length) / n), e = Math.max(s + 1, Math.floor(((i + 1) * vals.length) / n));
    let m = 0; for (let k = s; k < e; k++) m = Math.max(m, Math.abs(vals[k])); return m;
  });
  const mx = Math.max(...g) || 1; return g.map((v) => v / mx);
}

class NNView {
  /* host: element to fill; patches: [{img}], model: [{pred, conf, probs, fc7, pca}]
     opts: { order: [i…] to play once, then loop; perPatch(ms) fn; onDone(i) after patch i; compact } */
  constructor(host, patches, model, writers, opts = {}) {
    this.host = host; this.P = patches; this.M = model; this.W = writers; this.o = opts;
    this.cv = document.createElement('canvas'); this.cv.className = 'nn'; host.append(this.cv);
    this.ctx = this.cv.getContext('2d');
    this.imgs = patches.map((p) => { const im = new Image(); im.src = p.img; return im; });
    this.queue = [...(opts.order || patches.map((_, i) => i))];
    this.loop = opts.loop !== false; this.cur = this.queue.shift(); this.t0 = performance.now(); this.over = null;
    this.act = this.cur != null ? this.acts(this.cur) : null;
    this.resize(); this.ro = new ResizeObserver(() => this.resize()); this.ro.observe(host);
    this.frame = this.frame.bind(this); requestAnimationFrame(this.frame);
  }
  acts(i) {
    const m = this.M[i];
    return NN_LAYERS.map((L, j) => {
      if (!L.n) return null;
      if (L.key === 'probs') { const mx = Math.max(...m.probs); return m.probs.map((v) => v / mx); }
      if (L.key) return nnGroup(m[L.key], L.n);
      return Array.from({ length: L.n }, (_, k) => 0.25 + 0.75 * nnHash(i + 1, j * 50 + k));   // illustrative
    });
  }
  show(i) { if (this.over == null && this.cur != null && this.cur !== i) this.queue.unshift(this.cur); this.over = i; this.t0 = performance.now(); this.cur = i; this.act = this.acts(i); }
  release() { this.over = null; }
  per() { return this.o.perPatch ? this.o.perPatch() : 900; }
  frame(now) {
    if (!this.cv.isConnected) { this.ro.disconnect(); return; }
    requestAnimationFrame(this.frame);
    if (this.cur == null) return;
    const per = this.per(), sweep = per * 0.8, ph = (now - this.t0) / sweep;
    if (this.over != null && now - this.t0 > Math.max(per, 900) + 700) this.t0 = now;   // keep replaying the hovered patch
    if (now - this.t0 > per && this.over == null) {
      const done = this.cur; if (this.o.onDone) this.o.onDone(done);
      if (!this.queue.length && this.loop) { this.queue = this.o.only != null ? [this.o.only] : this.P.map((_, i) => i); if (this.o.only == null) { this.o.onDone = null; this.o.perPatch = () => 2600; } }
      if (this.queue.length) { this.cur = this.queue.shift(); this.act = this.acts(this.cur); }
      this.t0 = now;
    }
    this.draw(Math.max(0, Math.min(ph, 1)) * (NN_LAYERS.length - 0.6), now);
  }
  resize() {
    const r = this.host.getBoundingClientRect(), d = devicePixelRatio || 1;
    if (!r.width || !r.height) return;
    this.w = r.width; this.h = r.height; this.cv.width = r.width * d; this.cv.height = r.height * d;
    this.ctx.setTransform(d, 0, 0, d, 0, 0);
    const c = !!this.o.compact, top = c ? 40 : 70, bot = this.h - (c ? 22 : 52);
    const x0 = c ? 100 : 150, x1 = this.w - (c ? 50 : 66);
    this.imgBox = { x: c ? 12 : 22, s: c ? 68 : 108 };
    this.cols = NN_LAYERS.map((L, j) => {
      if (!L.n) return { x: this.imgBox.x + this.imgBox.s / 2, ys: [], r: 0 };
      const x = x0 + ((j - 1) * (x1 - x0)) / (NN_LAYERS.length - 2);
      const gap = Math.min((bot - top) / (L.n - 1), c ? 24 : 50), span = gap * (L.n - 1), y0 = (top + bot) / 2 - span / 2;
      const colGap = (x1 - x0) / (NN_LAYERS.length - 2);
      return { x, r: Math.max(2.6, Math.min(c ? 7 : 12, gap * 0.3, colGap * 0.17)), ys: Array.from({ length: L.n }, (_, k) => y0 + k * gap) };
    });
    // static faint wiring, drawn once: every connection, coloured from one layer's hue to the next
    const off = document.createElement('canvas'); off.width = this.cv.width; off.height = this.cv.height;
    const g = off.getContext('2d'); g.setTransform(d, 0, 0, d, 0, 0); g.lineWidth = 1;
    for (let j = 1; j < this.cols.length - 1; j++) { g.strokeStyle = this.grad(g, j, 0.2); this.edges(g, j); }
    this.wires = off;
  }
  grad(g, j, a) {
    const A = this.cols[j], B = this.cols[j + 1], gr = g.createLinearGradient(A.x, 0, B.x, 0);
    gr.addColorStop(0, nnRGBA(NN_LAYERS[j].col, a)); gr.addColorStop(1, nnRGBA(NN_LAYERS[j + 1].col, a)); return gr;
  }
  edges(g, j, strong) {
    const A = this.cols[j], B = this.cols[j + 1];
    g.beginPath();
    A.ys.forEach((ya, a) => B.ys.forEach((yb, b) => {
      if (B.ys.length > 20 && (a + 2 * b) % 3) return;   // thin the fan into the 40 outputs
      if (strong) { const v = this.act[j][a] * this.act[j + 1][b]; if (v < 0.22) return; }
      g.moveTo(A.x + A.r, ya); g.lineTo(B.x - B.r, yb);
    }));
    g.stroke();
  }
  node(g, x, y, r, col, a, on, win) {
    if (on) {
      const glow = g.createRadialGradient(x, y, r * 0.4, x, y, r * (win ? 3.6 : 2.7));
      glow.addColorStop(0, nnRGBA(win ? '#C4FAFF' : col, (win ? 0.75 : 0.55) * a)); glow.addColorStop(1, nnRGBA(col, 0));
      g.fillStyle = glow; g.beginPath(); g.arc(x, y, r * (win ? 3.6 : 2.7), 0, 7); g.fill();
      g.fillStyle = win ? nnRGBA(col, 0.55) : 'rgba(4,10,20,.92)'; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
      g.strokeStyle = win ? '#FFFFFF' : nnRGBA(col, 0.55 + 0.45 * a); g.lineWidth = r > 6 ? 2.6 : 1.6; g.stroke();
      g.fillStyle = win ? '#FFFFFF' : nnRGBA('#E8FFFF', 0.25 + 0.75 * a); g.beginPath(); g.arc(x, y, Math.max(1, r * (0.2 + 0.35 * a)), 0, 7); g.fill();
    } else {
      g.fillStyle = 'rgba(10,16,28,.95)'; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
      g.strokeStyle = nnRGBA(col, 0.45); g.lineWidth = r > 6 ? 2 : 1.2; g.stroke();
    }
  }
  draw(wave, now) {
    if (!this.cols) return;
    const g = this.ctx, c = !!this.o.compact, m = this.M[this.cur], L = NN_LAYERS.length, seg = Math.floor(wave);
    g.clearRect(0, 0, this.w, this.h);
    g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(this.wires, 0, 0); g.restore();
    // input patch in a glowing frame
    const { x, s } = this.imgBox, iy = this.h / 2 - s / 2, im = this.imgs[this.cur], cx = x + s;
    g.save(); g.shadowColor = NN_LAYERS[0].col; g.shadowBlur = 10 + 16 * Math.max(0, 1 - wave);
    g.strokeStyle = nnRGBA(NN_LAYERS[0].col, 0.9); g.lineWidth = 2; g.fillStyle = '#F4EBD6'; g.fillRect(x - 3, iy - 3, s + 6, s + 6); g.strokeRect(x - 3, iy - 3, s + 6, s + 6); g.restore();
    if (im.complete && im.naturalWidth) g.drawImage(im, x, iy, s, s);
    if (wave < 1) { g.fillStyle = nnRGBA(NN_LAYERS[0].col, 0.5); g.fillRect(x, iy + s * wave, s, 3); }
    g.fillStyle = '#C9D2DA'; g.font = `600 ${c ? 10 : 12}px Segoe UI`; g.textAlign = 'center';
    g.fillText(`patch #${this.cur + 1}`, x + s / 2, iy + s + (c ? 15 : 22));
    // wiring that the signal has already passed, the live segment brighter and glowing
    g.save(); g.globalCompositeOperation = 'lighter';
    for (let j = 0; j <= Math.min(seg, L - 2); j++) {
      const lit = j === seg;
      if (j === 0) {
        const B = this.cols[1]; g.strokeStyle = nnRGBA(NN_LAYERS[1].col, lit ? 0.6 : 0.3); g.lineWidth = 1.4; g.beginPath();
        B.ys.forEach((yb) => { g.moveTo(cx + 4, this.h / 2); g.lineTo(B.x - B.r, yb); }); g.stroke(); continue;
      }
      if (lit) { g.lineWidth = 4; g.strokeStyle = this.grad(g, j, 0.1); this.edges(g, j, true); }
      g.lineWidth = lit ? 1.3 : 1; g.strokeStyle = this.grad(g, j, lit ? 0.75 : 0.34); this.edges(g, j, true);
    }
    // pulses travelling along the live segment
    if (seg < L - 1) {
      const f = wave - seg, A = this.cols[seg], B = this.cols[seg + 1], ya = seg === 0 ? [this.h / 2] : A.ys, ax = seg === 0 ? cx + 4 : A.x + A.r;
      const n = c ? 14 : 26;
      for (let k = 0; k < n; k++) {
        const a = ya[(k * 5) % ya.length], b = B.ys[(k * 7 + 3) % B.ys.length], bx = B.x - B.r, ff = Math.min(1, Math.max(0, f * 1.15 - (k % 4) * 0.05));
        const px = ax + (bx - ax) * ff, py = a + (b - a) * ff, tx = ax + (bx - ax) * Math.max(0, ff - 0.12), ty = a + (b - a) * Math.max(0, ff - 0.12);
        const tail = g.createLinearGradient(tx, ty, px, py); tail.addColorStop(0, nnRGBA(NN_LAYERS[seg + 1].col, 0)); tail.addColorStop(1, nnRGBA(NN_LAYERS[seg + 1].col, 0.9));
        g.strokeStyle = tail; g.lineWidth = c ? 1.6 : 2.4; g.beginPath(); g.moveTo(tx, ty); g.lineTo(px, py); g.stroke();
        g.fillStyle = '#E8FFFF'; g.beginPath(); g.arc(px, py, c ? 1.6 : 2.4, 0, 7); g.fill();
      }
    }
    g.restore();
    // nodes and layer titles
    for (let j = 1; j < L; j++) {
      const C = this.cols[j], col = NN_LAYERS[j].col, on = wave >= j, out = j === L - 1;
      const pop = on ? Math.max(0, 1 - (wave - j) * 2.5) : 0;            // a brief swell as the signal lands
      C.ys.forEach((y, k) => this.node(g, C.x, y, C.r * (1 + 0.25 * pop), col, this.act[j][k], on, out && on && this.W[k] === m.pred));
      g.textAlign = 'center'; g.font = `700 ${c ? 9.5 : 12.5}px Segoe UI`; g.fillStyle = on ? col : nnRGBA(col, 0.55);
      g.fillText(NN_LAYERS[j].name, C.x, c ? 16 : 28);
      g.font = `${c ? 8.5 : 10.5}px Segoe UI`; g.fillStyle = 'rgba(201,210,218,.65)'; g.fillText(NN_LAYERS[j].dim, C.x, c ? 27 : 44);
    }
    // group brackets, as in a textbook diagram
    if (!c) {
      const br = (j0, j1, t, col) => { const xa = this.cols[j0].x - 14, xb = this.cols[j1].x + 14, y = this.h - 26;
        g.strokeStyle = col; g.lineWidth = 1.2; g.beginPath(); g.moveTo(xa, y - 7); g.lineTo(xa, y); g.lineTo(xb, y); g.lineTo(xb, y - 7); g.stroke();
        g.fillStyle = col; g.font = '600 11.5px Segoe UI'; g.textAlign = 'center'; g.fillText(t, (xa + xb) / 2, y + 15); };
      br(1, 5, 'AlexNet convolutions', nnRGBA('#3FA9FF', 0.9)); br(6, 7, 'fully connected', nnRGBA('#4DF5A6', 0.9));
      br(8, 9, 'PCA → LogReg', nnRGBA('#9B6BFF', 0.95));
    }
    // the vote
    if (wave >= L - 1) {
      const C = this.cols[L - 1], k = this.W.indexOf(m.pred), y = C.ys[k];
      g.textAlign = 'left'; g.save(); g.shadowColor = '#3FE0E8'; g.shadowBlur = 12; g.fillStyle = '#C4FAFF'; g.font = `700 ${c ? 13 : 17}px Century Gothic, Segoe UI, sans-serif`;
      g.fillText(`${m.pred}`, C.x + C.r + 8, y + 5); g.restore();
      g.font = `${c ? 9 : 11}px Segoe UI`; g.fillStyle = '#C9D2DA'; g.fillText(`${(100 * m.conf).toFixed(0)}%`, C.x + C.r + 8, y + (c ? 16 : 20));
    }
  }
}

const nnMix = (a, b, t) => { const A = nnRGB(a), B = nnRGB(b); return A.map((v, i) => Math.round(v + (B[i] - v) * t)); };
const PLEX = ['#9B6BFF', '#5B7CFF', '#3FB8F0', '#3FE0E8', '#4DF5A6'];          // violet → blue → cyan → green, left → right
function plexColor(f) {
  f = Math.min(0.999, Math.max(0, f)) * (PLEX.length - 1); const i = Math.floor(f);
  return nnMix(PLEX[i], PLEX[i + 1], f - i);
}

class NNBackground {
  /* The page backdrop: a slowly drifting constellation network (points link up when they come close), coloured
     violet → blue → cyan → green across the screen, with faint binary digits and blinking data squares. The cursor
     pulls nearby points in and links to them; while the model is working, pulses run along the links. */
  constructor(cv) {
    this.cv = cv; this.g = cv.getContext('2d'); this.last = 0; this.pulses = [];
    this.mouse = { x: -9999, y: -9999, tx: -9999, ty: -9999, on: false };
    addEventListener('pointermove', (e) => { const M = this.mouse; M.tx = e.clientX; M.ty = e.clientY; if (!M.on) { M.x = M.tx; M.y = M.ty; } M.on = true; }, { passive: true });
    document.addEventListener('pointerleave', () => { this.mouse.on = false; });
    addEventListener('blur', () => { this.mouse.on = false; });
    this.resize(); addEventListener('resize', () => this.resize());
    this.frame = this.frame.bind(this); requestAnimationFrame(this.frame);
  }
  resize() {
    const d = Math.min(devicePixelRatio || 1, 1.5); this.w = innerWidth; this.h = innerHeight;
    this.cv.width = this.w * d; this.cv.height = this.h * d; this.g.setTransform(d, 0, 0, d, 0, 0);
    const n = Math.round(Math.min(420, Math.max(140, (this.w * this.h) / 3800)));
    this.pts = Array.from({ length: n }, (_, i) => {
      // denser along a diagonal band, like a nebula, sparser elsewhere
      const u = nnHash(i, 11), spread = i % 3 === 0, band = (nnHash(i, 12) - 0.5) * (spread ? 1.4 : 0.6), x = u * this.w, y = (spread ? 0.5 + band * 0.75 : 0.78 - 0.5 * u + band) * this.h;
      return { x, y, vx: (nnHash(i, 13) - 0.5) * 0.012, vy: (nnHash(i, 14) - 0.5) * 0.012, r: 0.9 + nnHash(i, 15) * 1.5, tw: nnHash(i, 16) * 6.3 };
    });
    this.pulses = [];
    const cw = 16, cols = Math.floor(this.w / 150);
    this.rain = Array.from({ length: cols }, (_, j) => ({ x: 40 + j * 150 + nnHash(j, 21) * 60, y: nnHash(j, 22) * this.h, sp: 0.006 + nnHash(j, 23) * 0.01,
      bits: Array.from({ length: 6 + Math.floor(nnHash(j, 24) * 8) }, (_, k) => (nnHash(j, 30 + k) > 0.5 ? '1' : '0')), cw }));
    this.squares = Array.from({ length: 26 }, (_, i) => ({ x: nnHash(i, 41) * this.w, y: nnHash(i, 42) * this.h, s: 4 + nnHash(i, 43) * 7, ph: nnHash(i, 44) * 6.3 }));
  }
  frame(now) {
    requestAnimationFrame(this.frame);
    if (now - this.last < 40) return;                                    // ~25 fps is plenty for a slow backdrop
    const dt = Math.min(100, now - this.last); this.last = now;
    const g = this.g, t = now / 1000, hot = document.body.classList.contains('nn-hot'), M = this.mouse, W = this.w, H = this.h;
    M.x += (M.tx - M.x) * 0.2; M.y += (M.ty - M.y) * 0.2;
    g.clearRect(0, 0, W, H);
    // binary digits drifting down + blinking data squares (very faint)
    g.font = '600 12px Consolas, monospace'; g.textAlign = 'center';
    this.rain.forEach((c) => {
      c.y += c.sp * dt; if (c.y - c.bits.length * c.cw > H) c.y = -10;
      const [r, gg, b] = plexColor(c.x / W);
      c.bits.forEach((ch, k) => { const a = 0.13 * (1 - k / c.bits.length); g.fillStyle = `rgba(${r},${gg},${b},${a})`; g.fillText(ch, c.x, c.y - k * c.cw); });
    });
    this.squares.forEach((s) => { const a = 0.05 + 0.12 * Math.max(0, Math.sin(t * 0.6 + s.ph)); const [r, gg, b] = plexColor(s.x / W);
      g.fillStyle = `rgba(${r},${gg},${b},${a})`; g.fillRect(s.x, s.y, s.s, s.s); });
    // drift; the cursor gently gathers nearby points
    const spd = hot ? 2.2 : 1, R = 180;
    this.pts.forEach((p) => {
      if (M.on) { const dx = M.x - p.x, dy = M.y - p.y, d = Math.hypot(dx, dy); if (d < R && d > 30) { p.vx += (dx / d) * 0.00025 * dt; p.vy += (dy / d) * 0.00025 * dt; } }
      p.vx *= 0.985; p.vy *= 0.985;
      const base = 0.006; if (Math.abs(p.vx) < base) p.vx += (Math.random() - 0.5) * 0.002; if (Math.abs(p.vy) < base) p.vy += (Math.random() - 0.5) * 0.002;
      p.x += p.vx * dt * spd; p.y += p.vy * dt * spd;
      if (p.x < -20) p.x = W + 20; if (p.x > W + 20) p.x = -20; if (p.y < -20) p.y = H + 20; if (p.y > H + 20) p.y = -20;
    });
    // links between close points
    // links are grouped into colour × strength buckets so each bucket is one stroke (far cheaper than one stroke per line)
    const L = 118, P = this.pts, links = [], NB = 10, NA = 4, bucket = Array.from({ length: NB * NA }, () => []);
    for (let i = 0; i < P.length; i++) for (let j = i + 1; j < P.length; j++) {
      const a = P[i], b = P[j], dx = a.x - b.x; if (dx > L || dx < -L) continue;
      const dy = a.y - b.y; if (dy > L || dy < -L) continue;
      const d2 = dx * dx + dy * dy; if (d2 > L * L) continue;
      const d = Math.sqrt(d2), cb = Math.min(NB - 1, Math.max(0, Math.floor(((a.x + b.x) / 2 / W) * NB))), ab = Math.min(NA - 1, Math.floor((1 - d / L) * NA));
      bucket[cb * NA + ab].push(a, b);
      if (d < L * 0.8) links.push([a, b]);
    }
    g.lineWidth = 0.8;
    bucket.forEach((seg, k) => { if (!seg.length) return;
      const [r, gg, bb] = plexColor((Math.floor(k / NA) + 0.5) / NB), al = ((k % NA) + 0.6) / NA * 0.42;
      g.strokeStyle = `rgba(${r},${gg},${bb},${al})`; g.beginPath();
      for (let i = 0; i < seg.length; i += 2) { g.moveTo(seg[i].x, seg[i].y); g.lineTo(seg[i + 1].x, seg[i + 1].y); }
      g.stroke(); });
    // the cursor joins the constellation
    if (M.on) {
      P.forEach((p) => { const d = Math.hypot(p.x - M.x, p.y - M.y); if (d > R) return;
        const [r, gg, b] = plexColor(p.x / W); g.strokeStyle = `rgba(${r},${gg},${b},${(1 - d / R) * 0.75})`; g.lineWidth = 1.1;
        g.beginPath(); g.moveTo(M.x, M.y); g.lineTo(p.x, p.y); g.stroke(); });
      const [r, gg, b] = plexColor(M.x / W), hl = g.createRadialGradient(M.x, M.y, 0, M.x, M.y, 110);
      hl.addColorStop(0, `rgba(${r},${gg},${b},.22)`); hl.addColorStop(1, `rgba(${r},${gg},${b},0)`); g.fillStyle = hl; g.beginPath(); g.arc(M.x, M.y, 110, 0, 7); g.fill();
      g.fillStyle = '#fff'; g.beginPath(); g.arc(M.x, M.y, 2.2, 0, 7); g.fill();
    }
    // pulses along links (often while the model is working, now and then otherwise)
    if (links.length && Math.random() < (hot ? 0.6 : 0.08)) { const [a, b] = links[Math.floor(Math.random() * links.length)]; this.pulses.push({ a, b, t: 0 }); }
    this.pulses = this.pulses.filter((q) => { q.t += dt / 1500; if (q.t >= 1) return false;
      const x = q.a.x + (q.b.x - q.a.x) * q.t, y = q.a.y + (q.b.y - q.a.y) * q.t, [r, gg, b] = plexColor(x / W);
      g.fillStyle = `rgba(${r},${gg},${b},.35)`; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill();
      g.fillStyle = '#F2FFFF'; g.beginPath(); g.arc(x, y, 1.8, 0, 7); g.fill(); return true; });
    // points: white cores with a coloured halo, twinkling
    const halos = Array.from({ length: 10 }, () => []);
    P.forEach((p) => { p.near = M.on ? Math.max(0, 1 - Math.hypot(p.x - M.x, p.y - M.y) / R) : 0; halos[Math.min(9, Math.max(0, Math.floor((p.x / W) * 10)))].push(p); });
    halos.forEach((hs, k) => { if (!hs.length) return; const [r, gg, b] = plexColor((k + 0.5) / 10);
      g.fillStyle = `rgba(${r},${gg},${b},.2)`; g.beginPath();
      hs.forEach((p) => { const rr = p.r * (3 + 2.5 * p.near); g.moveTo(p.x + rr, p.y); g.arc(p.x, p.y, rr, 0, 7); }); g.fill(); });
    g.fillStyle = 'rgba(255,255,255,.9)'; g.beginPath();
    P.forEach((p) => { const rr = p.r * (0.75 + 0.25 * Math.sin(t * 1.4 + p.tw) + 0.5 * p.near); g.moveTo(p.x + rr, p.y); g.arc(p.x, p.y, rr, 0, 7); }); g.fill();
  }
}

class OrganicWeb {
  /* Header art: rings woven from many thin white strands that slowly breathe, with fine tendrils sweeping out to the left. */
  constructor(cv) {
    this.cv = cv; this.g = cv.getContext('2d'); this.last = 0;
    this.ro = new ResizeObserver(() => this.resize()); this.ro.observe(cv.parentElement); this.resize();
    this.visible = true; this.io = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; }); this.io.observe(cv);
    this.frame = this.frame.bind(this); requestAnimationFrame(this.frame);
  }
  resize() {
    const r = this.cv.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 1.5);
    this.w = r.width; this.h = r.height; this.cv.width = r.width * d; this.cv.height = r.height * d; this.g.setTransform(d, 0, 0, d, 0, 0);
    const s = Math.min(this.w, this.h * 1.6) / 760;
    const cx = this.w * 0.7, cy = this.h * 0.52;
    this.rings = [[0, 0, 150], [-205, -95, 62], [170, -120, 48], [205, 70, 82], [-10, 175, 58], [-215, 110, 40], [95, 150, 30], [120, -10, 26]]
      .map(([x, y, R], i) => ({ x: cx + x * s, y: cy + y * s, R: R * s, ph: i * 1.7 }));
    this.tend = Array.from({ length: 22 }, (_, i) => ({ ring: this.rings[i % 3 === 0 ? 0 : 1 + (i % (this.rings.length - 1))], a: Math.PI * (0.55 + nnHash(i, 51) * 0.9),
      tx: this.w * (0.02 + nnHash(i, 52) * 0.42), ty: this.h * (0.05 + nnHash(i, 53) * 0.9), ph: nnHash(i, 54) * 6.3 }));
  }
  frame(now) {
    if (!this.cv.isConnected) { this.ro.disconnect(); return; }
    requestAnimationFrame(this.frame);
    if (now - this.last < 40 || !this.w || !this.visible) return; this.last = now;
    const g = this.g, t = now / 1000;
    g.clearRect(0, 0, this.w, this.h);
    g.save(); g.globalCompositeOperation = 'lighter';
    // tendrils fanning out to the left
    this.tend.forEach((d) => {
      const r = d.ring, a = d.a + 0.08 * Math.sin(t * 0.3 + d.ph), sx = r.x + Math.cos(a) * r.R, sy = r.y + Math.sin(a) * r.R;
      for (let k = 0; k < 4; k++) {
        const off = (k - 1.5) * 6;
        g.strokeStyle = `rgba(214,244,255,${0.07 + 0.03 * k})`; g.lineWidth = 0.6; g.beginPath(); g.moveTo(sx, sy);
        g.bezierCurveTo(sx - 60, sy + off * 3, d.tx + 80 + 30 * Math.sin(t * 0.25 + d.ph), d.ty - 40 + off * 4, d.tx, d.ty); g.stroke();
      }
      g.fillStyle = 'rgba(63,224,232,.75)'; g.fillRect(d.tx - 2, d.ty - 2, 4, 4);
    });
    // rings of strands
    this.rings.forEach((r) => {
      const strands = r.R > 60 ? 16 : 11, steps = r.R > 60 ? 64 : 40;
      for (let s = 0; s < strands; s++) {
        const p = s * 0.9 + r.ph, amp = 0.05 + 0.1 * (s / strands), thick = s % 5 === 0;
        g.strokeStyle = thick ? 'rgba(235,250,255,.30)' : 'rgba(214,244,255,.11)'; g.lineWidth = thick ? 1 : 0.6; g.beginPath();
        for (let i = 0; i <= steps; i++) {
          const th = (i / steps) * Math.PI * 2;
          const rr = r.R * (1 + amp * Math.sin(3 * th + p + t * 0.35) + amp * 0.6 * Math.sin(5 * th - p * 1.3 - t * 0.22) + 0.06 * (s / strands));
          const x = r.x + Math.cos(th) * rr, y = r.y + Math.sin(th) * rr; i ? g.lineTo(x, y) : g.moveTo(x, y);
        }
        g.stroke();
      }
    });
    g.restore();
  }
}
