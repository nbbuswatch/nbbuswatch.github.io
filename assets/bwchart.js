// Bus Watch charts (17 Dec 2026). Plain SVG, no library, so pages stay fast.
// Bars and lines with hover and tap tooltips, keyboard arrows, a light grow-in animation
// (skipped for people who turn motion off) and sizes that suit a phone.
// Used by the main page (BWChart.bars / BWChart.lines) and the route pages (static SVG + BWChart.enhance).
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const f1 = v => +v.toFixed(1);

  // Round axis steps: 1, 2, 2.5, 5 x 10^n, aiming for about `want` gridlines.
  function niceTop(vmax, want) {
    const raw = vmax / want, p = Math.pow(10, Math.floor(Math.log10(raw || 1))), m = raw / p;
    const step = (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * p;
    return {step, top: Math.ceil(vmax / step - 1e-9) * step || step};
  }
  const tickTxt = (v, unit) => (Math.abs(v) >= 1000 ? v.toLocaleString("en-AU") : String(+v.toFixed(1))) + (unit || "");

  // One tooltip per chart. Values lead, labels follow. Kept inside the chart box.
  function placeTip(tip, el, cx, topY) {
    tip.style.display = "block";
    const w = el.clientWidth, tw = tip.offsetWidth, th = tip.offsetHeight;
    tip.style.left = clamp(cx - tw / 2, 2, Math.max(2, w - tw - 2)) + "px";
    tip.style.top = Math.max(2, topY - th - 10) + "px";
  }

  // Shared pointer, tap and keyboard handling. pick(clientX) returns an index or -1.
  function wire(el, svg, tip, n, pick, show, hide) {
    let cur = -1, pinned = false;
    const go = i => { if (i < 0 || i >= n) return; cur = i; show(i); };
    const off = () => { cur = -1; pinned = false; hide(); };
    svg.addEventListener("pointermove", e => { if (e.pointerType === "mouse" || pinned) go(pick(e.clientX)); });
    svg.addEventListener("pointerdown", e => { pinned = true; go(pick(e.clientX)); });
    svg.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") off(); });
    svg.addEventListener("keydown", e => {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); go(clamp((cur < 0 ? n - 1 : cur + (e.key === "ArrowRight" ? 1 : -1)), 0, n - 1)); }
      else if (e.key === "Home") { e.preventDefault(); go(0); }
      else if (e.key === "End") { e.preventDefault(); go(n - 1); }
      else if (e.key === "Escape") off();
    });
    svg.addEventListener("focus", () => { if (cur < 0) go(n - 1); });
    svg.addEventListener("blur", off);
    if (el._bwOutside) document.removeEventListener("pointerdown", el._bwOutside);
    el._bwOutside = e => { if (pinned && !el.contains(e.target)) off(); };
    document.addEventListener("pointerdown", el._bwOutside);
  }

  // ---- bar chart -------------------------------------------------------------
  // labels[i]: short x label. vals[i]: number or null (not tracked). tipText(i): tooltip HTML (caller escapes).
  // opts: unit, minMax, shade[] (grey band, e.g. weekends), marks[] (amber band, marked days), partial (index of a
  // part-done bar, e.g. today so far), avg {v, label}, line {vals[], label} (e.g. 7-day average), label (aria), height.
  function bars(el, tip, labels, vals, tipText, every, opts = {}) {
    el.querySelector("svg")?.remove();
    const n = vals.length, w = Math.max(240, el.clientWidth || 600), phone = w < 520;
    const h = opts.height || (phone ? 210 : 240), fs = phone ? 12 : 12.5;
    const all = vals.concat(opts.line ? opts.line.vals : []).filter(v => v != null);
    const vmax = Math.max(opts.minMax || 4, ...all, opts.avg ? opts.avg.v : 0);
    const {step, top} = niceTop(vmax, phone ? 3 : 4);
    const yl = [];
    for (let v = 0; v <= top + 1e-9; v += step) yl.push(tickTxt(v, opts.unit));
    const p = {l: Math.max(26, 8 + Math.max(...yl.map(s => s.length)) * fs * 0.6), r: 8, t: opts.avg ? 26 : 16, b: 26};
    const pw = w - p.l - p.r, ph = h - p.t - p.b, bw = pw / n, base = h - p.b, Y = v => base - ph * v / top;
    const bwid = clamp(bw - (bw > 10 ? Math.max(2, bw * 0.22) : 1), 1, phone ? 30 : 38), r = Math.min(4, bwid / 2);
    const cx = i => p.l + i * bw + bw / 2;
    // x labels: right-aligned to the newest bar, spaced so they never collide
    const lw = Math.max(...labels.map(s => String(s).length)) * fs * 0.62 + 10;
    const ev = Math.max(every || 1, Math.ceil(lw / bw));
    const sig = JSON.stringify([vals, opts.unit, opts.line && opts.line.vals]);
    const anim = el._bwSig !== sig && !still();
    el._bwSig = sig;
    const stag = Math.min(18, 320 / Math.max(1, n));

    let g = "";
    for (let k = 0; k < yl.length; k++) {
      const yy = f1(Y(k * step));
      g += `<line x1="${p.l}" x2="${w - p.r}" y1="${yy}" y2="${yy}" stroke="var(--grid)"${k === 0 ? ' stroke-width="1.2"' : ""}/>`
        + `<text x="${p.l - 7}" y="${yy + 4}" text-anchor="end" class="bwax">${yl[k]}</text>`;
    }
    for (let i = 0; i < n; i++) {
      if (opts.shade && opts.shade[i]) g += `<rect x="${f1(p.l + i * bw)}" y="${p.t}" width="${f1(bw)}" height="${ph}" class="bwshade"/>`;
      if (opts.marks && opts.marks[i]) g += `<rect x="${f1(p.l + i * bw)}" y="${p.t}" width="${f1(bw)}" height="${ph}" class="bwmark"/>`;
    }
    g += `<rect class="bwcol" y="${p.t - 6}" height="${ph + 6}" width="${f1(bw)}" x="-999" rx="6"/>`;
    g += `<g class="bwbars">`;
    vals.forEach((v, i) => {
      const x0 = f1(p.l + i * bw + (bw - bwid) / 2), part = (opts.partial === i ? " part" : "") + (opts.hi && opts.hi[i] ? " hi" : "");
      if (v == null) { g += `<rect class="bwnull" x="${x0}" y="${base - 2}" width="${f1(bwid)}" height="2" data-i="${i}"/>`; return; }
      const hh = Math.max(v > 0 ? 2 : 0, ph * v / top), y0 = base - hh, rr = Math.min(r, hh);
      if (hh > 0) g += `<path class="bwb${part}" data-i="${i}" style="${anim ? `animation-delay:${Math.round(i * stag)}ms` : ""}" d="M${x0},${base}V${f1(y0 + rr)}Q${x0},${f1(y0)} ${f1(+x0 + rr)},${f1(y0)}H${f1(+x0 + bwid - rr)}Q${f1(+x0 + bwid)},${f1(y0)} ${f1(+x0 + bwid)},${f1(y0 + rr)}V${base}Z"/>`;
    });
    g += `</g>`;
    if (opts.line) {
      let d = "", on = false;
      opts.line.vals.forEach((v, i) => { if (v == null) { on = false; return; } d += `${on ? "L" : "M"}${f1(cx(i))},${f1(Y(v))}`; on = true; });
      if (d) g += `<path class="bwtrend${anim ? " draw" : ""}" d="${d}" pathLength="1"/>`;
    }
    if (opts.avg && opts.avg.v != null) {
      const ay = f1(Y(opts.avg.v));
      // Label sits above the plot at the top right, with a dashed key, so it never covers a bar (24 Dec 2026)
      const lx = f1(w - p.r - opts.avg.label.length * fs * 0.56 - 6), ly = p.t - 10;
      g += `<line class="bwavg" x1="${p.l}" x2="${w - p.r}" y1="${ay}" y2="${ay}"/>`
        + `<line class="bwavg" x1="${f1(lx - 16)}" x2="${lx - 2}" y1="${ly - 4}" y2="${ly - 4}"/>`
        + `<text class="bwavgt" x="${w - p.r}" y="${ly}" text-anchor="end">${opts.avg.label}</text>`;
    }
    for (let i = n - 1; i >= 0; i -= ev) { const end = cx(i) + lw / 2 - 5 > w; g += `<text x="${f1(end ? w - 2 : cx(i))}" y="${h - 7}" text-anchor="${end ? "end" : "middle"}" class="bwax">${labels[i]}</text>`; }
    g += `<circle class="bwdot" r="4.5" cx="-99" cy="-99"/>`;

    el.insertAdjacentHTML("afterbegin", `<svg class="bwc${anim ? " anim" : ""}" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" tabindex="0" role="img" aria-label="${opts.label || "Bar chart"}. Use the arrow keys to read each bar.">${g}</svg>`);
    const svg = el.querySelector("svg"), col = svg.querySelector(".bwcol"), dot = svg.querySelector(".bwdot");
    const pick = clientX => { const b = svg.getBoundingClientRect(); return clamp(Math.floor((clientX - b.left - p.l) / bw), 0, n - 1); };
    const show = i => {
      svg.classList.add("hov");
      svg.querySelectorAll(".on").forEach(x => x.classList.remove("on"));
      svg.querySelector(`[data-i="${i}"]`)?.classList.add("on");
      col.setAttribute("x", f1(p.l + i * bw));
      const lv = opts.line && opts.line.vals[i];
      if (lv != null) { dot.setAttribute("cx", f1(cx(i))); dot.setAttribute("cy", f1(Y(lv))); } else dot.setAttribute("cx", -99);
      tip.innerHTML = tipText(i);
      const tops = [vals[i] != null ? Y(vals[i]) : base, lv != null ? Y(lv) : base];
      placeTip(tip, el, cx(i), Math.min(...tops));
    };
    const hide = () => { svg.classList.remove("hov"); col.setAttribute("x", -999); dot.setAttribute("cx", -99); tip.style.display = "none"; };
    wire(el, svg, tip, n, pick, show, hide);
  }

  // ---- line chart ------------------------------------------------------------
  // rows[i]: data row. series: [{key, name, cls}] drawn in that order (last on top). xLabel(row), tipText(i).
  // opts: unit, lo, hi (fixed range), marker {i, label}, label (aria), height.
  function lines(el, tip, rows, series, xLabel, tipText, opts = {}) {
    el.querySelector("svg")?.remove();
    const n = rows.length, w = Math.max(240, el.clientWidth || 600), phone = w < 520, h = opts.height || (phone ? 220 : 250), fs = 12.5;
    const vals = rows.flatMap(r => series.map(s => r[s.key])).filter(v => v != null);
    if (!vals.length) return;
    let lo = opts.lo ?? Math.min(...vals), hi = opts.hi ?? Math.max(...vals);
    const {step} = niceTop(Math.max(1, hi - lo), phone ? 3 : 4);
    lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step; if (hi === lo) hi = lo + step;
    const yl = []; for (let v = lo; v <= hi + 1e-9; v += step) yl.push(v);
    const lastW = Math.max(...series.map(s => s.short.length)) * fs * 0.6 + 14;
    const p = {l: 8 + Math.max(...yl.map(v => tickTxt(v, opts.unit).length)) * fs * 0.6, r: phone ? 10 : lastW, t: 18, b: 26};
    const pw = w - p.l - p.r, ph = h - p.t - p.b;
    const X = i => p.l + (n < 2 ? pw / 2 : i * pw / (n - 1)), Y = v => p.t + ph * (1 - (v - lo) / (hi - lo));
    const anim = el._bwSig !== JSON.stringify([n, rows[0], rows[n - 1]]) && !still();
    el._bwSig = JSON.stringify([n, rows[0], rows[n - 1]]);
    let g = "";
    yl.forEach(v => { const yy = f1(Y(v)); g += `<line x1="${p.l}" x2="${w - p.r}" y1="${yy}" y2="${yy}" stroke="var(--grid)"/><text x="${p.l - 7}" y="${yy + 4}" text-anchor="end" class="bwax">${tickTxt(v, opts.unit)}</text>`; });
    if (opts.marker && opts.marker.i > 0) { const mx = f1(X(opts.marker.i)); g += `<line class="bwmk" x1="${mx}" x2="${mx}" y1="${p.t - 4}" y2="${h - p.b}"/><text class="bwax" x="${mx + 5}" y="${p.t + 8}">${opts.marker.label}</text>`; }
    const lastPt = [];
    series.forEach(s => {
      let d = "", on = false, last = null;
      rows.forEach((r, i) => { const v = r[s.key]; if (v == null) { on = false; return; } d += `${on ? "L" : "M"}${f1(X(i))},${f1(Y(v))}`; on = true; last = [X(i), Y(v)]; });
      g += `<path class="bwl ${s.cls}${anim ? " draw" : ""}" d="${d}" pathLength="1"/>`;
      if (last) lastPt.push([s, last]);
    });
    // direct labels at the line ends (desktop), nudged apart so they never sit on each other
    if (!phone && lastPt.length) {
      lastPt.sort((a, b) => a[1][1] - b[1][1]);
      for (let k = 1; k < lastPt.length; k++) if (lastPt[k][1][1] - lastPt[k - 1][1][1] < 15) lastPt[k][1] = [lastPt[k][1][0], lastPt[k - 1][1][1] + 15];
      lastPt.forEach(([s, [lx, ly]]) => { g += `<text class="bwend ${s.cls}" x="${f1(w - p.r + 6)}" y="${f1(ly + 4)}">${s.short}</text>`; });
    }
    // x labels: at the rows opts.tickAt picks (e.g. each January), thinned so they never collide
    const gapPx = phone ? 58 : 54, cand = [];
    for (let i = n - 1; i >= 0; i--) if (!opts.tickAt || opts.tickAt(rows[i], i)) cand.push(i);
    let lastX = 1e9;
    cand.forEach(i => { const x = X(i); if (lastX - x < gapPx || x < p.l + 14) return; lastX = x; g += `<text x="${f1(x)}" y="${h - 7}" text-anchor="${x > w - p.r - 20 ? "end" : "middle"}" class="bwax">${xLabel(rows[i])}</text>`; });
    g += `<line class="bwx" y1="${p.t}" y2="${h - p.b}" x1="-99" x2="-99"/>` + series.map(s => `<circle class="bwpt ${s.cls}" r="4.5" cx="-99" cy="-99"/>`).join("");
    el.insertAdjacentHTML("afterbegin", `<svg class="bwc${anim ? " anim" : ""}" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" tabindex="0" role="img" aria-label="${opts.label || "Line chart"}. Use the arrow keys to read each month.">${g}</svg>`);
    const svg = el.querySelector("svg"), xh = svg.querySelector(".bwx"), pts = svg.querySelectorAll(".bwpt");
    const pick = clientX => { const b = svg.getBoundingClientRect(); return clamp(Math.round((clientX - b.left - p.l) / (pw / Math.max(1, n - 1))), 0, n - 1); };
    const show = i => {
      const x = f1(X(i)); xh.setAttribute("x1", x); xh.setAttribute("x2", x);
      let top = h;
      series.forEach((s, k) => { const v = rows[i][s.key]; if (v == null) { pts[k].setAttribute("cx", -99); return; } pts[k].setAttribute("cx", x); pts[k].setAttribute("cy", f1(Y(v))); top = Math.min(top, Y(v)); });
      tip.innerHTML = tipText(i);
      placeTip(tip, el, X(i), Math.min(top, p.t + 60));
    };
    const hide = () => { xh.setAttribute("x1", -99); xh.setAttribute("x2", -99); pts.forEach(c => c.setAttribute("cx", -99)); tip.style.display = "none"; };
    wire(el, svg, tip, n, pick, show, hide);
  }

  // ---- route pages: the chart is drawn by Python as plain SVG (works with no script); this adds the
  // grow-in, hover and tap tooltips to it. Each day is a <g class="d" data-tip="..."> with a hit rect.
  function enhance(box) {
    const svg = box.querySelector("svg"); if (!svg || svg._bw) return; svg._bw = 1;
    const days = [...svg.querySelectorAll("g.d")]; if (!days.length) return;
    const tip = document.createElement("div"); tip.className = "bwtip"; box.style.position = "relative"; box.appendChild(tip);
    svg.setAttribute("tabindex", "0");
    if (!still()) { svg.classList.add("anim"); days.forEach((d, i) => { const b = d.querySelector(".bwb"); if (b) b.style.animationDelay = Math.round(i * 22) + "ms"; }); }
    const vb = svg.viewBox.baseVal;
    const pick = clientX => { const r = svg.getBoundingClientRect(), x = (clientX - r.left) * vb.width / r.width; let best = -1, bd = 1e9; days.forEach((d, i) => { const hr = d.querySelector(".hit"), c = +hr.getAttribute("x") + +hr.getAttribute("width") / 2; if (Math.abs(c - x) < bd) { bd = Math.abs(c - x); best = i; } }); return best; };
    const show = i => {
      const d = days[i], hr = d.querySelector(".hit"), b = d.querySelector(".bwb"), r = svg.getBoundingClientRect(), br = box.getBoundingClientRect(), k = r.width / vb.width;
      svg.classList.add("hov"); days.forEach(x => x.classList.toggle("on", x === d));
      const parts = (d.dataset.tip || "").split("|");
      tip.textContent = ""; parts.forEach((s, j) => { const e = document.createElement("div"); e.className = j === 0 ? "tt" : j === 1 ? "tv" : "ts"; e.textContent = s; tip.appendChild(e); });
      const cxp = (r.left - br.left) + (+hr.getAttribute("x") + +hr.getAttribute("width") / 2) * k;
      const topY = (r.top - br.top) + (b ? +b.getAttribute("y") : vb.height - 22) * k;
      placeTip(tip, box, cxp, topY);
    };
    const hide = () => { svg.classList.remove("hov"); days.forEach(x => x.classList.remove("on")); tip.style.display = "none"; };
    wire(box, svg, tip, days.length, pick, show, hide);
  }
  const auto = () => document.querySelectorAll(".chart[data-bw]").forEach(enhance);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", auto); else auto();

  window.BWChart = {bars, lines, enhance};
})();
