// Tip game (12 Dec 2026). A free, just-for-fun points game: tip how many Keolis (Region 8) trips will be
// cancelled in a time slot, for the whole network or one route. Points ("Wheel Nuts") are kept on this phone
// or computer only (localStorage). Nothing is sent anywhere, there's no real money, nothing can be bought
// and there are no prizes.
// Tips are only ever on the whole network or a route in a time slot, never one bus or one trip.
// Odds: data/tip_odds.json (tools/tip_odds.py, daily). Results: data/cancellations.csv, counted the site's way.
// Uses globals from the main page script: $, S, nf, dfmt, loadShareAssets, SHARE_RATINGS.
(function () {
  const KEY = "bwTip.v1", START = 1000, TOPUP = 100, MIN_STAKE = 10, MAX_OPEN = 20;
  const LEAD = 900;   // tips close 15 hours before the slot's first bus: cancellations often show in the live feed hours ahead
  // Slots by scheduled start time at the first stop (minutes after midnight of the service day; after-midnight trips run
  // to 27:59 and count in the evening). from/to must match WINDOWS in tools/tip_odds.py.
  // open = when the slot's buses start (tips close LEAD before this); settle = when results are counted.
  const WINDOWS = [
    {id: "day", label: "Whole day", from: 0, to: 2880, open: 240, settle: 1710},
    {id: "am", label: "6–9am", from: 360, to: 540, open: 360, settle: 600},
    {id: "mid", label: "9am–4pm", from: 540, to: 960, open: 540, settle: 1020},
    {id: "pm", label: "4–7pm", from: 960, to: 1140, open: 960, settle: 1200},
    {id: "eve", label: "After 7pm", from: 1140, to: 2880, open: 1140, settle: 1710},
  ];
  const WIN = Object.fromEntries(WINDOWS.map(w => [w.id, w]));
  let ODDS = null, oddsP = null, CX = null, cxAt = 0, ui = {day: null, w: null, kind: "net", route: null, pick: null}, timer = null, flash = "";

  // ---- time (Sydney), as "absolute minutes" so sums across midnight are easy
  const sydNow = () => {
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", {timeZone: "Australia/Sydney", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23"})
      .formatToParts(new Date()).map(x => [x.type, x.value]));
    return {date: `${p.year}-${p.month}-${p.day}`, min: (+p.hour % 24) * 60 + +p.minute};
  };
  const eday = d => Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)) / 864e5;
  const abs = (d, m) => eday(d) * 1440 + m;
  const nowAbs = () => { const n = sydNow(); return abs(n.date, n.min); };
  const isoAbs = iso => {   // an ISO time with offset -> Sydney absolute minutes
    if (!iso) return 0;
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", {timeZone: "Australia/Sydney", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23"})
      .formatToParts(new Date(iso)).map(x => [x.type, x.value]));
    return abs(`${p.year}-${p.month}-${p.day}`, (+p.hour % 24) * 60 + +p.minute);
  };
  const addDays = (d, n) => new Date((eday(d) + n) * 864e5).toISOString().slice(0, 10);
  const serviceDay = () => { const a = nowAbs() - 240; return new Date(Math.floor(a / 1440) * 864e5).toISOString().slice(0, 10); };
  const fmtAbs = a => {   // "3pm Sat"
    const d = new Date(Math.floor(a / 1440) * 864e5), m = ((a % 1440) + 1440) % 1440, h = Math.floor(m / 60), mm = m % 60;
    const t = `${h % 12 || 12}${mm ? ":" + String(mm).padStart(2, "0") : ""}${h < 12 ? "am" : "pm"}`;
    return `${t} ${d.toLocaleDateString("en-AU", {weekday: "short", timeZone: "UTC"})}`;
  };
  const dayName = d => {
    const t = serviceDay();
    if (d === t) return "Today";
    if (d === addDays(t, 1)) return "Tomorrow";
    return dfmt(d, {weekday: "long", day: "numeric", month: "short"});
  };
  const closeAt = (d, w) => abs(d, WIN[w].open) - LEAD;
  const settleAt = (d, w) => abs(d, WIN[w].settle);
  const dayType = d => {
    if (ODDS && (ODDS.holidays || []).includes(d)) return "sun";
    const wd = new Date(eday(d) * 864e5).getUTCDay();
    return wd === 6 ? "sat" : wd === 0 ? "sun" : "wk";
  };

  // ---- saved state (this device only)
  const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || null; } catch (e) { return null; } };
  const save = st => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} };
  function state() {
    let st = load();
    const today = sydNow().date;
    if (!st) { st = {bal: START, top: today, tips: [], best: null}; save(st); flash = `Welcome! You've got ${nf(START)} free Wheel Nuts to start.`; }
    else if (st.top !== today) { st.bal += TOPUP; st.top = today; save(st); flash = `Daily top-up: +${TOPUP} Wheel Nuts.`; }
    return st;
  }

  // ---- data
  const getOdds = () => oddsP || (oddsP = fetch("data/tip_odds.json?v=" + Math.floor(Date.now() / 3600000)).then(r => r.ok ? r.json() : null).then(j => (ODDS = j)).catch(() => (oddsP = null)));
  async function getCx() {
    if (CX && Date.now() - cxAt < 5 * 60000) return CX;
    try {
      const t = await fetch("data/cancellations.csv?v=" + Math.floor(Date.now() / 300000)).then(r => r.ok ? r.text() : "");
      const [h, ...ls] = t.trim().split(/\r?\n/), k = h.split(",").map(x => x.trim());
      CX = ls.map(l => { const v = l.trim().split(","); const o = {}; k.forEach((n, i) => o[n] = v[i] || ""); return o; });
      cxAt = Date.now();
    } catch (e) {}
    return CX;
  }
  const mins = s => { const [h, m] = (s || "0:0").split(":"); return +h * 60 + +m; };
  const countFor = (rows, t) => {
    const w = WIN[t.w];
    return rows.filter(r => r.service_date === t.day && !r.school && !r.reinstated && (t.kind !== "route" || r.route === t.route)
      && mins(r.start_time) >= w.from && mins(r.start_time) < w.to).length;
  };

  // ---- settling: once the slot is over and the site's data has caught up past it
  async function settle(st) {
    const now = nowAbs(), due = st.tips.filter(t => t.st === "open" && now >= settleAt(t.day, t.w));
    if (!due.length) return false;
    const upd = isoAbs(S && S.updated), rows = await getCx();
    if (!rows) return false;
    let changed = false;
    for (const t of due) {
      const day = ((S && S.daily) || []).find(x => x.date === t.day);
      const caught = upd >= settleAt(t.day, t.w);
      if (caught && day && day.scheduled > 0) {
        const n = countFor(rows, t);
        const win = t.kind === "net" ? (t.side === "over" ? n > t.line : n < t.line) : (t.side === "yes" ? n >= 1 : n === 0);
        t.n = n; t.st = win ? "won" : "lost"; t.pay = win ? Math.round(t.stake * t.odds) : 0;
        if (win) { st.bal += t.pay; if (!st.best || t.pay - t.stake > st.best.gain) st.best = {gain: t.pay - t.stake, what: label(t, true)}; }
        changed = true;
      } else if ((caught && (!day || !day.scheduled)) || now > settleAt(t.day, t.w) + 3 * 1440) {
        t.st = "void"; t.pay = t.stake; st.bal += t.stake; changed = true;   // no data for that day: stake handed back
      }
    }
    if (changed) save(st);
    return changed;
  }

  // ---- markets
  function openDays() {
    if (!ODDS) return [];
    const now = nowAbs(), out = [];
    for (let i = 0; i < 4 && out.length < 3; i++) {
      const d = addDays(serviceDay(), i), ty = ODDS.types && ODDS.types[dayType(d)];
      if (!ty) continue;
      const ws = WINDOWS.filter(w => closeAt(d, w.id) > now);
      if (ws.length) out.push({d, ws, ty});
    }
    return out;
  }
  const lineTxt = (line, side) => side === "over" ? `${Math.ceil(line)} or more cancelled` : `${Math.floor(line)} or fewer cancelled`;
  function label(t, short) {
    const w = WIN[t.w].label, when = short ? `${w} ${dfmt(t.day, {weekday: "short", day: "numeric", month: "short"})}` : `${dayName(t.day)}, ${w.toLowerCase() === "whole day" ? "whole day" : w}`;
    if (t.kind === "net") return `Whole network: ${lineTxt(t.line, t.side)} (${when})`;
    return `Route ${t.route}: ${t.side === "yes" ? "1 or more trips cancelled" : "no trips cancelled"} (${when})`;
  }

  // ---- drawing
  const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  const routeSort = (a, b) => (parseInt(a) || 9999) - (parseInt(b) || 9999) || a.localeCompare(b);
  function render() {
    const el = $("tipApp"); if (!el) return;
    const st = state();
    if (!ODDS) { el.innerHTML = `<div class="card"><p class="empty">Loading the Tip game…</p></div>`; return; }
    const days = openDays(), open = st.tips.filter(t => t.st === "open"), done = st.tips.filter(t => t.st !== "open").slice(-12).reverse();
    const won = st.tips.filter(t => t.st === "won").length, lost = st.tips.filter(t => t.st === "lost").length;
    if (!days.some(x => x.d === ui.day)) { ui.day = days[0] && days[0].d; ui.w = null; }
    const D = days.find(x => x.d === ui.day);
    if (D && !D.ws.some(w => w.id === ui.w)) ui.w = D.ws[0].id;
    const ty = D && D.ty, net = ty && ty.net[ui.w];
    const routes = ty ? Object.keys(ty.routes).filter(r => ty.routes[r][ui.w]).sort(routeSort) : [];
    if (ui.kind === "route" && !routes.includes(ui.route)) ui.route = routes[0] || null;
    const ro = ui.route && ty && ty.routes[ui.route] && ty.routes[ui.route][ui.w];
    const opts = ui.kind === "net" && net ? [["over", lineTxt(net.line, "over"), net.over], ["under", lineTxt(net.line, "under"), net.under]]
      : ui.kind === "route" && ro ? [["yes", `1 or more trips cancelled`, ro.yes], ["no", `No trips cancelled`, ro.no]] : [];
    if (!opts.some(o => o[0] === ui.pick)) ui.pick = null;
    const pick = opts.find(o => o[0] === ui.pick);
    const stakeV = Math.min(st.bal, Math.max(MIN_STAKE, +(($("tipStake") || {}).value) || 50));
    const btn = (k, v, lab, on) => `<button type="button" data-${k}="${esc(v)}" aria-pressed="${on}">${lab}</button>`;
    el.innerHTML = `
    <div class="card tip-score">
      <div class="tip-bal"><span class="tip-num">${nf(st.bal)}</span><span class="tip-unit">Wheel Nuts</span></div>
      <p class="sub" style="margin:4px 0 0">${won + lost ? `${won} of ${won + lost} tips won` : "No tips settled yet"}${open.length ? ` · ${open.length} open` : ""} · +${TOPUP} free every day you visit</p>
      ${flash ? `<p class="tip-flash">${esc(flash)}</p>` : ""}
      <div class="steps" style="margin-top:10px"><button class="btn" type="button" id="tipShare">Share my score</button><button class="btn" type="button" id="tipHow">How it works</button></div>
      <div id="tipHowBox" hidden class="note">
        Pick a day and a time slot, then tip on the whole network or one route. If you're right, you get your stake back times the odds.
        Odds are worked out from past days of the same kind (weekday, Saturday, or Sunday and public holidays), with recent days counting more.
        Tips close 15 hours before the slot's first bus, because cancellations often show up in the live feed hours ahead.
        Results are counted the same way as the rest of this site (school trips left out, trips put back on not counted), once the slot is over and the figures have caught up.
        If there's no data for a day, your stake comes back.
      </div>
      <div id="tipShareOut" hidden style="margin-top:12px">
        <canvas id="tipCanvas" style="width:100%;max-width:420px;border-radius:12px;display:block"></canvas>
        <textarea id="tipText" readonly style="margin-top:8px"></textarea>
        <div class="steps" style="margin-top:8px"><button class="btn primary" type="button" id="tipDl">Download image</button><button class="btn" type="button" id="tipCopy">Copy text</button></div>
      </div>
    </div>
    <div class="card">
      <h2>Make a tip</h2>
      ${D ? `
      <div class="seg" id="tipDays">${days.map(x => btn("day", x.d, dayName(x.d), x.d === ui.day)).join("")}</div>
      <div class="seg" id="tipWins">${D.ws.map(w => btn("w", w.id, w.label, w.id === ui.w)).join("")}</div>
      <p class="sub" style="margin:-4px 0 8px">Tips for this slot close at ${fmtAbs(closeAt(ui.day, ui.w))}.</p>
      <div class="seg" id="tipKind">${btn("kind", "net", "Whole network", ui.kind === "net")}${btn("kind", "route", "One route", ui.kind === "route")}</div>
      ${ui.kind === "route" ? `<div class="form" style="margin-top:0"><label>Route<select id="tipRoute">${routes.map(r => `<option${r === ui.route ? " selected" : ""}>${esc(r)}</option>`).join("")}</select></label></div>` : ""}
      <p class="tip-q">${ui.kind === "net" ? `How many Keolis trips will be cancelled across the network?` : `Will route ${esc(ui.route || "")} have a trip cancelled?`}</p>
      <div class="tip-opts">${opts.map(([k, txt, o]) => `<button type="button" class="tip-opt" data-pick="${k}" aria-pressed="${k === ui.pick}"><span>${esc(txt)}</span><b>${o.toFixed(2)}</b></button>`).join("")}</div>
      <div class="tip-stake">
        <label class="sub" for="tipStake">Stake</label>
        <input id="tipStake" type="number" inputmode="numeric" min="${MIN_STAKE}" max="${st.bal}" step="10" value="${stakeV}">
        <div class="seg" style="margin:0">${[10, 50, 100].map(v => `<button type="button" data-stake="${v}">${v}</button>`).join("")}<button type="button" data-stake="all">All in</button></div>
      </div>
      <p class="sub" id="tipWin">${pick ? `Win ${nf(Math.round(stakeV * pick[2]))} Wheel Nuts if you're right.` : "Pick one of the two answers."}</p>
      <button class="btn primary" type="button" id="tipGo" ${pick && st.bal >= MIN_STAKE && open.length < MAX_OPEN ? "" : "disabled"}>Place tip</button>
      ${st.bal < MIN_STAKE ? `<p class="sub">You're out of Wheel Nuts for now. Come back tomorrow for your free top-up.</p>` : ""}
      ${open.length >= MAX_OPEN ? `<p class="sub">You've got ${MAX_OPEN} tips open, the most at once. Wait for some to finish.</p>` : ""}
      ` : `<p class="empty">No tips are open right now. Check back soon.</p>`}
    </div>
    <div class="card">
      <h2>Your tips</h2>
      ${open.length ? `<ul class="tip-list">${open.map(t => `<li><span>${esc(label(t, true))}</span><span class="sub">${nf(t.stake)} at ${t.odds.toFixed(2)} · result after ${fmtAbs(settleAt(t.day, t.w))}</span></li>`).join("")}</ul>` : `<p class="empty">No open tips.</p>`}
      ${done.length ? `<h3 style="margin:12px 0 4px;font-size:14px">Finished</h3><ul class="tip-list">${done.map(t => `<li class="tip-${t.st}"><span>${esc(label(t, true))}</span><span class="sub">${t.st === "won" ? `Won ${nf(t.pay)}` : t.st === "lost" ? `Lost ${nf(t.stake)}` : `No data, ${nf(t.stake)} back`}${t.n != null ? ` · ${t.n} cancelled` : ""}</span></li>`).join("")}</ul>` : ""}
    </div>
    <p class="sub" style="margin:12px 2px 0">Just for fun. Wheel Nuts are free points kept on this device only. They have no cash value and can't be bought, sold or swapped, and there are no prizes. Not affiliated with or endorsed by Keolis Downer or Transport for NSW.</p>`;
    flash = "";
  }

  // ---- actions
  function place() {
    const st = state(), D = openDays().find(x => x.d === ui.day);
    if (!D || closeAt(ui.day, ui.w) <= nowAbs()) { render(); return; }
    const ty = D.ty, stake = Math.floor(+$("tipStake").value || 0);
    if (stake < MIN_STAKE || stake > st.bal) { $("tipWin").textContent = `Stake between ${MIN_STAKE} and ${nf(st.bal)}.`; return; }
    let t;
    if (ui.kind === "net") { const n = ty.net[ui.w]; t = {kind: "net", line: n.line, side: ui.pick, odds: n[ui.pick]}; }
    else { const r = ty.routes[ui.route][ui.w]; t = {kind: "route", route: ui.route, side: ui.pick, odds: r[ui.pick]}; }
    Object.assign(t, {id: Date.now().toString(36), at: new Date().toISOString(), day: ui.day, w: ui.w, stake, st: "open"});
    st.bal -= stake; st.tips.push(t); st.tips = st.tips.slice(-200); save(st);
    flash = `Tip placed: ${label(t, true)}.`; ui.pick = null;
    render();
    try { window.goatcounter && window.goatcounter.count && window.goatcounter.count({path: "tip-placed", title: "Tip placed", event: true}); } catch (e) {}
  }
  async function share() {
    const st = state(), faces = await loadShareAssets(), c = $("tipCanvas"), x = c.getContext("2d");
    const won = st.tips.filter(t => t.st === "won").length, lost = st.tips.filter(t => t.st === "lost").length, open = st.tips.filter(t => t.st === "open").length;
    const n = sydNow(), ref = `BW-${n.date.slice(8, 10)}${n.date.slice(5, 7)}${n.date.slice(2, 4)}-${String(Math.floor(n.min / 60)).padStart(2, "0")}${String(n.min % 60).padStart(2, "0")}-SITE-TIP`;
    const W = 1080, H = 1350, NAVY = "#0f2747", GREY = "#4a5a6e", MUTED = "#7c8a9a", ACC = "#1f5fbf", PAPER = "#fffdf7";
    c.width = W; c.height = H;
    const F = (w, px) => `${w} ${px}px BWInter, system-ui, sans-serif`;
    const txt = (t, X, Y, w, px, col, align = "left", max = 9999) => { x.font = F(w, px); while (px > 16 && x.measureText(t).width > max) { px -= 2; x.font = F(w, px); } x.fillStyle = col; x.textAlign = align; x.textBaseline = "middle"; x.fillText(t, X, Y); };
    const line = (Y, a = .15) => { x.strokeStyle = `rgba(15,39,71,${a})`; x.lineWidth = 3; x.beginPath(); x.moveTo(115, Y); x.lineTo(965, Y); x.stroke(); };
    const rr = (X, Y, w, h, r) => { x.beginPath(); x.roundRect ? x.roundRect(X, Y, w, h, r) : x.rect(X, Y, w, h); };
    x.fillStyle = "#cfe4ff"; x.fillRect(0, 0, W, H);
    x.strokeStyle = "rgba(255,255,255,.35)"; x.lineWidth = 14;
    for (let y = 0; y < W + H; y += 60) { x.beginPath(); x.moveTo(0, y); x.lineTo(y, 0); x.stroke(); }
    const x0 = 60, y0 = 50, x1 = 1020, y1 = 1150;
    x.save(); x.shadowColor = "rgba(15,39,71,.18)"; x.shadowBlur = 30; x.shadowOffsetY = 10; x.fillStyle = PAPER; rr(x0, y0, x1 - x0, y1 - y0, 36); x.fill(); x.restore();
    x.save(); rr(x0, y0, x1 - x0, y1 - y0, 36); x.clip(); x.fillStyle = ACC; x.fillRect(x0, y0, x1 - x0, 110); x.restore();
    x.fillStyle = "#fff"; rr(x0 + 45, y0 + 33, 62, 38, 9); x.fill();
    x.fillStyle = ACC; for (let k = 0; k < 4; k++) { rr(x0 + 51 + k * 14, y0 + 39, 11, 13, 2); x.fill(); }
    x.fillStyle = "#fff"; x.beginPath(); x.arc(x0 + 60, y0 + 74, 6, 0, 7); x.arc(x0 + 93, y0 + 74, 6, 0, 7); x.fill();
    txt("NORTHERN BEACHES BUSES", x0 + 130, y0 + 55, "900", 38, "#fff", "left", 760);
    txt("My Bus Watch tipping score", 540, y0 + 170, "900", 52, NAVY, "center", 860);
    txt("Free points game · no real money", 540, y0 + 228, "600", 30, GREY, "center", 860);
    line(y0 + 265);
    const dayTime = new Date().toLocaleDateString("en-AU", {weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Australia/Sydney"}).replace(",", "")
      + " · " + new Date().toLocaleTimeString("en-AU", {hour: "numeric", minute: "2-digit", timeZone: "Australia/Sydney"}).replace(" ", "").toLowerCase();
    let yd = y0 + 310;
    txt("DAY & TIME", 115, yd, "700", 26, MUTED); txt(dayTime, 965, yd, "800", 34, NAVY, "right", 600); line(yd + 38, .08); yd += 72;
    txt("WHEEL NUTS", 540, yd + 10, "700", 30, MUTED, "center");
    const up = st.bal >= START, col = up ? "#2e9e3e" : "#f08a00", face = faces[up ? 0 : 2], fs = 150, num = nf(st.bal);
    let bp = 170; x.font = F("900", bp); let wn = x.measureText(num).width;
    while (wn > 860 - fs - 20 && bp > 100) { bp -= 10; x.font = F("900", bp); wn = x.measureText(num).width; }
    const gx = 540 - (wn + fs + 20) / 2, base = yd + 170;
    x.textBaseline = "alphabetic"; x.textAlign = "left"; x.fillStyle = col; x.fillText(num, gx, base);
    if (face) x.drawImage(face, gx + wn + 20, base - fs + 18, fs, fs);
    txt(up ? `Up ${nf(st.bal - START)} on the ${nf(START)} start` : `${nf(START - st.bal)} under the ${nf(START)} start`, 540, base + 55, "800", 40, NAVY, "center", 860);
    line(base + 105);
    const rows = [["TIPS WON", won + lost ? `${won} of ${won + lost}` : "None settled yet"]];
    if (st.best) rows.push(["BEST WIN", `+${nf(st.best.gain)}: ${st.best.what}`]);
    rows.push(["OPEN TIPS", String(open)]);
    let yr = base + 150;
    for (const [lab, val] of rows) { txt(lab, 115, yr, "700", 26, MUTED); txt(val, 115, yr + 46, "800", 40, NAVY, "left", 850); yr += 112; }
    line(y1 - 80); txt("REF", 115, y1 - 40, "700", 28, MUTED); txt(ref, 965, y1 - 40, "900", 32, MUTED, "right", 700);
    x.fillStyle = ACC; rr(150, 1180, 780, 80, 40); x.fill();
    txt("Play free: " + location.host + "/#tip", 540, 1220, "800", 36, "#fff", "center", 720);
    txt("Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW", 540, 1300, "600", 22, "#2a4a7a", "center", 1000);
    // BETA TESTING watermark (12 Dec 2026, while the game is tested)
    x.save(); x.translate(540, 700); x.rotate(-Math.PI / 6); x.globalAlpha = .13; x.fillStyle = NAVY;
    x.font = F("900", 92); x.textAlign = "center"; x.textBaseline = "middle"; x.fillText("BETA TESTING", 0, 0); x.restore();
    x.textAlign = "left"; x.textBaseline = "alphabetic";
    const link = location.href.split("#")[0].split("?")[0] + "#tip";
    $("tipText").value = `I'm on ${nf(st.bal)} Wheel Nuts in the Northern Beaches Bus Watch tipping game (beta)${won + lost ? ` (${won} of ${won + lost} tips won)` : ""}. Tip how many local buses get cancelled. Free points, no real money. Have a go: ${link} (Ref ${ref})`;
    $("tipShareOut").hidden = false;
    $("tipDl").onclick = () => { const a = document.createElement("a"); a.download = `nb-buses-${ref}.png`; a.href = c.toDataURL("image/png"); a.click(); };
    $("tipCopy").onclick = async () => { try { await navigator.clipboard.writeText($("tipText").value); $("tipCopy").textContent = "Copied"; setTimeout(() => $("tipCopy").textContent = "Copy text", 1500); } catch (e) { $("tipText").select(); } };
    $("tipShareOut").scrollIntoView({behavior: "smooth", block: "nearest"});
  }

  function wire() {
    const el = $("tipApp");
    if (!el || el.dataset.wired) return;
    el.dataset.wired = "1";
    el.addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.day) { ui.day = b.dataset.day; ui.w = null; ui.pick = null; render(); }
      else if (b.dataset.w) { ui.w = b.dataset.w; ui.pick = null; render(); }
      else if (b.dataset.kind) { ui.kind = b.dataset.kind; ui.pick = null; render(); }
      else if (b.dataset.pick) { ui.pick = b.dataset.pick; render(); }
      else if (b.dataset.stake) { const st = load() || {bal: 0}; $("tipStake").value = b.dataset.stake === "all" ? st.bal : Math.min(st.bal, +b.dataset.stake); render(); }
      else if (b.id === "tipGo") place();
      else if (b.id === "tipShare") share();
      else if (b.id === "tipHow") { const h = $("tipHowBox"); h.hidden = !h.hidden; }
    });
    el.addEventListener("input", e => {
      if (e.target.id !== "tipStake") return;
      const st = load() || {bal: 0}, v = Math.floor(+e.target.value || 0), o = el.querySelector('.tip-opt[aria-pressed="true"] b');
      $("tipWin").textContent = v < MIN_STAKE || v > st.bal ? `Stake between ${MIN_STAKE} and ${nf(st.bal)}.` : o ? `Win ${nf(Math.round(v * +o.textContent))} Wheel Nuts if you're right.` : "Pick one of the two answers.";
    });
    el.addEventListener("change", e => { if (e.target.id === "tipRoute") { ui.route = e.target.value; ui.pick = null; render(); } });
  }

  window.tipInit = async function () {
    wire();
    render();
    await getOdds();
    const st = state();
    await settle(st);
    render();
    clearInterval(timer);
    timer = setInterval(async () => {
      if (document.hidden || document.body.dataset.tab !== "tip") { clearInterval(timer); return; }
      const keepStake = ($("tipStake") || {}).value, focus = document.activeElement && document.activeElement.id;
      if (await settle(state())) render();
      else if (!["tipStake", "tipRoute"].includes(focus)) render();   // tips close as time passes
      if (keepStake && $("tipStake")) $("tipStake").value = keepStake;
    }, 60000);
  };
})();
