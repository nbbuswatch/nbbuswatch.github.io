// Prediction League game (12 Dec 2026; was the Tip game, renamed 14 Dec 2026). A free, just-for-fun points game: tip how many Keolis (Region 8) trips will be
// cancelled in a time slot: the whole network, one route, two routes head to head, or the worst route of the day,
// singly or 2 to 3 picks together as a multi. Players pick a nickname (no email or real name);
// points ("Wheel Nuts"), tips and the leaderboards live on the game server (worker/, Cloudflare), whose address
// is in assets/tip_api.json. The phone keeps only the nickname and its secret code. No real money, nothing can be
// bought, no cash value and no prizes.
// Tips are only ever on the whole network or routes in a time slot (or the whole day), never one bus or one trip.
// Odds: data/tip_odds.json (tools/tip_odds.py, daily). Results are counted on the server from data/cancellations.csv,
// the site's way. The server checks every tip again, so nothing here can change a score.
// Uses globals from the main page script: $, S, nf, dfmt, loadShareAssets, SHARE_RATINGS.
(function () {
  const KEY = "bwTip.acct", START = 1000, TOPUP = 100, MIN_STAKE = 10, MAX_OPEN = 20, MULTI_MAX = 3, MULTI_CAP = 250;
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
  let placed = "", lastBal = null, ODDS = null, oddsP = null, API, ACCT = null, ME = null, ERR = "", busy = false, timer = null, flash = "";
  let ui = {day: null, w: null, kind: "net", route: null, pair: null, topOther: null, pick: null, join: "nick", board: "week", slip: [], slipMsg: ""};
  let PLAYERS = null, allPlayers = false;
  const BOARD = {}, RANK = {};   // leaderboards by period ("day", "week", "month", "all"), and this player's rank in each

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

  const getOdds = () => oddsP || (oddsP = fetch("data/tip_odds.json?v=" + Math.floor(Date.now() / 3600000)).then(r => r.ok ? r.json() : null).then(j => (ODDS = j)).catch(() => (oddsP = null)));

  // ---- the game server
  const loadAcct = () => { try { return JSON.parse(localStorage.getItem(KEY)) || null; } catch (e) { return null; } };
  const saveAcct = a => { try { a ? localStorage.setItem(KEY, JSON.stringify(a)) : localStorage.removeItem(KEY); } catch (e) {} };
  async function getApi() {
    if (API !== undefined) return API;
    try { const j = await fetch("assets/tip_api.json?v=" + Math.floor(Date.now() / 600000)).then(r => r.ok ? r.json() : null); API = j && j.url ? j.url.replace(/\/+$/, "") : null; }
    catch (e) { API = null; }
    return API;
  }
  async function call(path, opt = {}) {
    const h = {"Content-Type": "application/json"};
    if (ACCT && ACCT.token) h.Authorization = "Bearer " + ACCT.token;
    let r;
    try { r = await fetch(API + path, {method: opt.method || "GET", headers: h, body: opt.body ? JSON.stringify(opt.body) : undefined}); }
    catch (e) { return {error: "Can't reach the Prediction League right now. Try again soon.", offline: true}; }
    let j = null; try { j = await r.json(); } catch (e) {}
    if (!r.ok) return Object.assign({error: "Something went wrong. Try again in a minute."}, j || {});
    return j || {};
  }
  async function refresh() {
    if (!ACCT) return;
    const j = await call("/me");
    if (j.signedOut) { ACCT = null; saveAcct(null); ME = null; ERR = "That nickname isn't on the game any more. Pick a new one."; return; }
    if (j.error) { ERR = j.error; return; }
    ME = j; ERR = ""; if (j.flash) flash = j.flash;
    if (ACCT.nick !== j.nick) { ACCT.nick = j.nick; saveAcct(ACCT); }
  }
  async function loadPlayers() { const j = await call("/players"); if (j && !j.error && Array.isArray(j.nicks)) PLAYERS = j; }
  async function loadBoard(p) {
    const [now, prev] = await Promise.all([call(`/board?p=${p}`), p === "all" ? null : call(`/board?p=${p}&ago=1`)]);
    if (now && !now.error) { BOARD[p] = {now, prev: prev && !prev.error ? prev : null}; RANK[p] = now.me; }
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
  function legTxt(t) {
    if (t.kind === "net") return `Whole network: ${lineTxt(t.line, t.side)}`;
    if (t.kind === "route") return `Route ${t.route}: ${t.side === "yes" ? "1 or more trips cancelled" : "no trips cancelled"}`;
    if (t.kind === "ou") return `Route ${t.route}: ${lineTxt(t.line, t.side)}`;
    if (t.kind === "h2h") { const [a, b] = t.side === "a" ? [t.route, t.route2] : [t.route2, t.route]; return `Route ${a} loses more trips than ${b}`; }
    if (t.kind === "top") return `Route ${t.route} is the worst route of the day`;
    return "Prediction";
  }
  const whenTxt = (t, short) => { const w = WIN[t.w].label; return short ? `${w} ${dfmt(t.day, {weekday: "short", day: "numeric", month: "short"})}` : `${dayName(t.day)}, ${w.toLowerCase() === "whole day" ? "whole day" : w}`; };
  function label(t, short) {
    if (t.kind === "multi") return `${(t.legs || []).length}-pick multi`;
    return `${legTxt(t)} (${whenTxt(t, short)})`;
  }
  const legKey = l => [l.day, l.w, l.kind, l.route || "", l.route2 || "", l.side].join("|");
  const multiOdds = legs => Math.min(MULTI_CAP, Math.round(legs.reduce((m, l) => m * l.odds, 1) * 100) / 100);
  // Same rule as the server: picks in a multi can't lean on each other.
  function multiProblem(legs) {
    const seen = new Set();
    for (const l of legs) {
      const keys = l.kind === "net" ? [`${l.day}|net`] : l.kind === "top" ? [`${l.day}|top`, `${l.day}|r|${l.route}`]
        : l.kind === "h2h" ? [`${l.day}|r|${l.route}`, `${l.day}|r|${l.route2}`] : [`${l.day}|r|${l.route}`];
      for (const k of keys) { if (seen.has(k)) return "Each pick in a multi needs a different route, and one whole-network or worst-route pick per day."; seen.add(k); }
    }
    return null;
  }
  // The answers on offer for the chosen day, slot and kind of tip.
  function market(D) {
    const ty = D.ty, w = ui.w, base = {day: D.d, w}, out = {opts: [], q: "", note: "", field: ""};
    const mk = o => Object.assign(o, base, {key: legKey(Object.assign(o, base))});
    if (ui.kind === "net") {
      const n = ty.net && ty.net[w];
      out.q = "How many Keolis trips will be cancelled across the network?";
      if (n) out.opts = ["over", "under"].map(s => mk({kind: "net", line: n.line, side: s, odds: n[s], txt: lineTxt(n.line, s)}));
    } else if (ui.kind === "route") {
      const routes = Object.keys(ty.routes).filter(r => ty.routes[r][w]).sort(routeSort);
      if (!routes.includes(ui.route)) ui.route = routes[0] || null;
      const r = ui.route, ro = r && ty.routes[r][w], ou = r && ty.ou && ty.ou[r] && ty.ou[r][w];
      out.field = `<div class="form" style="margin-top:0"><label>Route<select id="tipRoute">${routes.map(x => `<option${x === r ? " selected" : ""}>${esc(x)}</option>`).join("")}</select></label></div>`;
      out.q = `Route ${esc(r || "")}: how many trips will be cancelled?`;
      if (ro) out.opts = [mk({kind: "route", route: r, side: "yes", odds: ro.yes, txt: "1 or more cancelled"}), mk({kind: "route", route: r, side: "no", odds: ro.no, txt: "None cancelled"})];
      if (ou) out.opts.push(...["over", "under"].map(s => mk({kind: "ou", route: r, line: ou.line, side: s, odds: ou[s], txt: lineTxt(ou.line, s)})));
    } else if (ui.kind === "h2h") {
      const pairs = (ty.h2h && ty.h2h[w]) || [], keyOf = p => `${p[0]}|${p[1]}`;
      if (!pairs.some(p => keyOf(p) === ui.pair)) ui.pair = pairs[0] ? keyOf(pairs[0]) : null;
      const pr = pairs.find(p => keyOf(p) === ui.pair);
      out.q = "Which route will lose more trips?";
      if (!pr) { out.note = "No head-to-head predictions in this slot."; return out; }
      out.field = `<div class="form" style="margin-top:0"><label>Routes<select id="tipPair">${pairs.map(p => `<option value="${esc(keyOf(p))}"${keyOf(p) === ui.pair ? " selected" : ""}>${esc(p[0])} v ${esc(p[1])}</option>`).join("")}</select></label></div>`;
      out.opts = [mk({kind: "h2h", route: pr[0], route2: pr[1], side: "a", odds: pr[2], txt: `Route ${pr[0]} loses more`}), mk({kind: "h2h", route: pr[0], route2: pr[1], side: "b", odds: pr[3], txt: `Route ${pr[1]} loses more`})];
      out.note = "If they're level, your stake comes back.";
    } else if (ui.kind === "top") {
      const list = Object.entries(ty.top || {}).sort((a, b) => a[1] - b[1] || routeSort(a[0], b[0]));
      const shown = list.filter(x => x[1] < 50).slice(0, 8), rest = list.filter(x => !shown.includes(x));   // long shots go in the list below
      out.q = "Which route will lose the most trips over the whole day?";
      out.opts = shown.map(([r, o]) => mk({kind: "top", route: r, side: "yes", odds: o, txt: `Route ${r}`}));
      const other = rest.find(x => x[0] === ui.topOther);
      if (other) out.opts.push(mk({kind: "top", route: other[0], side: "yes", odds: other[1], txt: `Route ${other[0]}`}));
      if (rest.length) out.field = `<div class="form" style="margin-top:0"><label>Other routes<select id="tipTopOther"><option value="">Pick another route</option>${rest.map(([r, o]) => `<option value="${esc(r)}"${r === ui.topOther ? " selected" : ""}>${esc(r)} · ${o.toFixed(2)}</option>`).join("")}</select></label></div>`;
      out.note = "If routes are level on top, the payout is split between them. A day with nothing cancelled gives stakes back.";
    }
    return out;
  }

  // ---- drawing
  const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  const routeSort = (a, b) => (parseInt(a) || 9999) - (parseInt(b) || 9999) || a.localeCompare(b);
  const PER = {day: ["Today", "Yesterday's"], week: ["This week", "Last week's"], month: ["This month", "Last month's"], all: ["All time", ""]};
  const signed = n => `${n > 0 ? "+" : ""}${nf(n)}`;
  // Odds carry a 10% house edge (tools/tip_odds.py MARGIN 0.9), so the chance behind them is about 0.9 / odds.
  const chance = o => Math.max(.01, Math.min(.97, .9 / o));
  const chanceWord = o => { const c = chance(o); return c >= .65 ? "Likely" : c >= .4 ? "Coin flip" : c >= .2 ? "Outside chance" : "Long shot"; };
  const NUT = `<svg class="tip-nut" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.6l9 5.2v10.4l-9 5.2-9-5.2V6.8z" fill="currentColor"/><circle cx="12" cy="12" r="4.2" fill="var(--nut-hole,#1b1d21)"/></svg>`;
  const ICON = {
    net: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M7 9l9 7 9-8M16 16v9M7 9l-1 13 10 3 10-5-1-12" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><g fill="currentColor"><circle cx="7" cy="9" r="3"/><circle cx="25" cy="8" r="3"/><circle cx="16" cy="16" r="3"/><circle cx="6" cy="22" r="2.4"/><circle cx="16" cy="25" r="2.4"/><circle cx="26" cy="20" r="2.4"/></g></svg>`,
    route: `<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="4" y="7" width="24" height="15" rx="3" fill="currentColor"/><text x="16" y="18.5" text-anchor="middle" font-size="10" font-weight="900" fill="var(--surface-1)" font-family="system-ui,sans-serif">199</text><path d="M16 22v7" stroke="currentColor" stroke-width="2.4"/></svg>`,
    h2h: `<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="2" y="9" width="11" height="14" rx="2.5" fill="currentColor"/><rect x="19" y="9" width="11" height="14" rx="2.5" fill="none" stroke="currentColor" stroke-width="2"/><text x="16" y="19.5" text-anchor="middle" font-size="7.5" font-weight="900" fill="currentColor" font-family="system-ui,sans-serif">v</text></svg>`,
    top: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M4 26h24" stroke="currentColor" stroke-width="2"/><rect x="5" y="17" width="5" height="9" rx="1" fill="currentColor" opacity=".45"/><rect x="13.5" y="6" width="5" height="20" rx="1" fill="currentColor"/><rect x="22" y="13" width="5" height="13" rx="1" fill="currentColor" opacity=".45"/><path d="M16 1.5l1.4 2.8 3 .4-2.2 2.1.5 3-2.7-1.4-2.7 1.4.5-3-2.2-2.1 3-.4z" fill="currentColor"/></svg>`,
  };
  const KIND = {
    net: ["Whole network", "Total cancelled on every route"],
    route: ["One route", "Will your route lose trips? How many?"],
    h2h: ["Head to head", "Which of two routes loses more?"],
    top: ["Worst route", "The route that loses the most all day"],
  };
  const pay = (stake, o) => nf(Math.round(stake * o));
  // When the next open tip gets its result, for the scoreboard. Results are counted once the slot is over.
  function nextTxt(open) {
    if (!open || !open.length) return "";
    const ts = open.map(t => settleAt(t.day, t.w)).sort((a, b) => a - b), now = nowAbs(), n = ts.filter(x => x === ts[0]).length;
    return ts[0] <= now ? "Results being counted now" : `Next result ${fmtAbs(ts[0])}${n > 1 ? ` (${n} predictions)` : ""}`;
  }
  function optBtn(o, on, stake) {
    const c = chance(o.odds);
    return `<button type="button" class="tip-opt" data-pick="${esc(o.key)}" data-odds="${o.odds}" aria-pressed="${on}">
      <span class="tip-opt-a">${esc(o.txt)}</span>
      <span class="tip-meter" aria-hidden="true"><i style="width:${Math.round(c * 100)}%"></i></span>
      <span class="tip-opt-c">${chanceWord(o.odds)}</span>
      <span class="tip-opt-o"><b>×${o.odds.toFixed(2)}</b><span class="tip-pay">${nf(stake)} wins ${pay(stake, o.odds)}</span></span>
    </button>`;
  }
  function sign(top, big, foot, rank, next) {
    return `<div class="tip-sign" role="group" aria-label="Scoreboard">
      <div class="tip-sign-row"><span class="led led-s">${esc(top)}</span>${rank ? `<span class="led led-s">${esc(rank)}</span>` : ""}</div>
      <div class="tip-sign-big"><span class="tip-dots">${NUT}<span class="led led-l" id="tipBal">${big}</span></span><span class="led led-s">Wheel Nuts</span></div>
      <div class="tip-sign-foot"><span class="led led-s${foot.length > 34 ? " tip-scroll" : ""}">${esc(foot)}</span></div>
      ${next ? `<div class="tip-sign-next"><span class="led led-s">${esc(next)}</span></div>` : ""}
    </div>`;
  }
  const FINE = `<p class="sub" style="margin:12px 2px 0">Just for fun. Wheel Nuts are free points. They have no cash value and can't be bought, sold or swapped, and there are no prizes. Nicknames are picked by players. Not affiliated with or endorsed by Keolis Downer or Transport for NSW.</p>`;
  const HOW = `<div id="tipHowBox" hidden class="tip-how">
        <div><b>What am I predicting?</b> How many Keolis trips get cancelled on the Northern Beaches, in a time slot or over the whole day. Never one bus or one driver.</div>
        <div><b>What do the odds mean?</b> Odds of ×2.50 mean 10 Wheel Nuts come back as 25 if you're right. Low odds are likely to come in, high odds are long shots that pay big. The bar under each answer shows the chance.</div>
        <div><b>Where do the odds come from?</b> Real cancellations from the last 6 weeks on the same kind of day (weekday, Saturday, or Sunday and holidays), recent days counting most. They're worked out again every morning, so they move as new days come in.</div>
        <div><b>Head to head and worst route</b> If two routes finish level in a head to head, your Wheel Nuts come back. If routes tie for worst, the payout is split between them.</div>
        <div><b>Multis</b> Put 2 or 3 picks on different routes into one multi. The odds multiply, but every pick has to come in.</div>
        <div><b>When do predictions close?</b> 15 hours before the slot's first bus, because cancellations often show up in the live feed hours ahead.</div>
        <div><b>When do I get paid?</b> Once the slot is over and the figures have caught up. Counted the same way as the rest of this site (school trips left out, trips put back on not counted). No data for a day means your stake comes back.</div>
        <div><b>Leaderboards</b> Ranked on Wheel Nuts won (winnings minus stakes) on predictions for days in that period. Weeks run Monday to Sunday.</div>
      </div>`;

  function joinCard() {
    const code = ui.join === "code";
    return `${sign("Prediction League", nf(START), "Pick a nickname to start", "")}<div class="card">
      <h2>${code ? "Use your code" : "Pick a nickname to play"}</h2>
      ${code ? `<p class="sub">Playing on another phone or computer? Paste the code from "Move to another device" there.</p>
      <div class="form" style="margin-top:0"><label>Your code<input id="tipCode" autocomplete="off" spellcheck="false" maxlength="64"></label></div>
      <button class="btn primary" type="button" id="tipUseCode">Carry on</button>`
      : `<p class="sub">Predict how many local buses get cancelled and win Wheel Nuts, free points with no real money. Your nickname shows on the leaderboards. No email or real name needed.</p>
      <div class="form" style="margin-top:0"><label>Nickname<input id="tipNick" autocomplete="nickname" maxlength="15" placeholder="3 to 15 letters or numbers"></label></div>
      <button class="btn primary" type="button" id="tipJoin">Start with ${nf(START)} Wheel Nuts</button>`}
      ${ERR ? `<p class="sub" style="color:#d62d20">${esc(ERR)}</p>` : ""}
      <p class="sub" style="margin-top:10px"><a href="#predictions" id="tipJoinSwap">${code ? "New player? Pick a nickname" : "Already playing on another device? Use your code"}</a></p>
    </div>${FINE}`;
  }

  function boardCard() {
    const b = BOARD[ui.board], P = PER[ui.board];
    const tabs = Object.keys(PER).map(k => `<button type="button" data-board="${k}" aria-pressed="${k === ui.board}">${PER[k][0]}</button>`).join("");
    let body = `<p class="empty">Loading…</p>`;
    if (b) {
      const n = b.now, rows = n.rows || [];
      body = rows.length ? `<ol class="tip-board">${rows.map(r => `<li${ME && r.nick === ME.nick ? ' class="me"' : ""}><span class="tip-rk${r.rank <= 3 ? " m" + r.rank : ""}">${r.rank}</span><span class="tip-nk">${esc(r.nick)}</span><span class="tip-pf ${r.profit >= 0 ? "up" : "down"}">${signed(r.profit)}</span><span class="sub">${r.won} of ${r.n} won</span></li>`).join("")}</ol>`
        : `<p class="empty">No results in yet${n.open ? `. ${nf(n.open)} prediction${n.open === 1 ? " is" : "s are"} waiting on results` : ""}.</p>`;
      if (n.me && !rows.some(r => r.nick === n.me.nick)) body += `<p class="sub" style="margin-top:8px">You're #${n.me.rank} of ${nf(n.players)} on ${signed(n.me.profit)}.</p>`;
      else if (n.me) body += `<p class="sub" style="margin-top:8px">You're #${n.me.rank} of ${nf(n.players)}.</p>`;
      else if (rows.length && ME) body += `<p class="sub" style="margin-top:8px">You'll show here once one of your predictions for ${ui.board === "all" ? "any day" : P[0].toLowerCase()} has a result.</p>`;
      const w = b.prev && b.prev.rows && b.prev.rows[0];
      if (w) body += `<p class="sub">${P[1]} winner: <b>${esc(w.nick)}</b> on ${signed(w.profit)}.</p>`;
      if (ui.board !== "all") body += `<p class="sub">${ui.board === "day" ? dfmt(n.from, {weekday: "long", day: "numeric", month: "short"}) : `${dfmt(n.from, {day: "numeric", month: "short"})} to ${dfmt(n.to, {day: "numeric", month: "short"})}`}. Ranked on Wheel Nuts won on predictions for those days.</p>`;
    }
    return `<div class="card"><h2>Leaderboard</h2><div class="seg" id="tipBoards">${tabs}</div>${body}</div>`;
  }

  function playersCard() {
    if (!PLAYERS) return "";
    const n = PLAYERS.nicks, cap = 30, shown = allPlayers ? n : n.slice(0, cap);
    return `<div class="card">
      <h2>Who's playing</h2>
      <p class="sub" style="margin:0 0 8px">${nf(PLAYERS.players)} player${PLAYERS.players === 1 ? "" : "s"} so far. Latest players first.</p>
      <ul class="tip-players">${shown.map(x => `<li${ME && x === ME.nick ? ' class="me"' : ""}>${esc(x)}</li>`).join("")}</ul>
      ${n.length > cap ? `<button class="btn" type="button" id="tipAllPlayers" style="margin-top:8px">${allPlayers ? "Show fewer" : `Show all ${nf(n.length)}`}</button>` : ""}
    </div>`;
  }
  function legsTxt(t) {
    if (t.kind !== "multi" || !t.legs) return "";
    const mark = {won: "In", lost: "Out", void: "No result"};
    return t.legs.map(l => `<span class="sub">· ${esc(legTxt(l))} (${esc(whenTxt(l, true))}) at ${l.odds.toFixed(2)}${l.st && mark[l.st] ? `: ${mark[l.st]}${l.n != null && l.kind !== "h2h" ? `, ${l.n} cancelled` : ""}` : ""}</span>`).join("");
  }
  function doneTxt(t) {
    const back = t.kind === "h2h" ? `Level, ${nf(t.stake)} back` : `No result, ${nf(t.stake)} back`;
    const head = t.st === "won" ? `Won ${nf(t.pay)}` : t.st === "lost" ? `Lost ${nf(t.stake)}` : back;
    if (t.kind === "multi") return `${head}${t.n != null && t.legs ? ` · ${t.n} of ${t.legs.length} picks in` : ""}`;
    return `${head}${t.n != null ? ` · ${t.n} cancelled` : ""}`;
  }
  function slipCard(st, open) {
    if (!ui.slip.length && !ui.slipMsg) return "";
    const o = multiOdds(ui.slip), ok = ui.slip.length >= 2, sv = Math.min(st.bal, Math.max(MIN_STAKE, +(($("tipMStake") || {}).value) || 20));
    return `<div class="card">
      <h2>Your multi</h2>
      ${ui.slip.length ? `<ul class="tip-list">${ui.slip.map((l, i) => `<li><span>${esc(legTxt(l))}</span><span class="sub">${esc(whenTxt(l, true))} · ${l.odds.toFixed(2)} · <a href="#predictions" data-unslip="${i}">Remove</a></span></li>`).join("")}</ul>` : ""}
      ${ui.slipMsg ? `<p class="sub" style="color:#d62d20">${esc(ui.slipMsg)}</p>` : ""}
      <p class="sub">${ok ? `Odds <b>${o.toFixed(2)}</b>. Every pick has to come in. A pick with no result, or a level head to head, counts as 1.` : `Add ${ui.slip.length ? "1 or 2 more picks" : "2 or 3 picks"} from "Make a prediction" to build a multi.`}</p>
      ${ok ? `<div class="tip-stake">
        <label class="sub" for="tipMStake">Stake</label>
        <input id="tipMStake" type="number" inputmode="numeric" min="${MIN_STAKE}" max="${st.bal}" step="10" value="${sv}">
        <div class="seg" style="margin:0">${[10, 20, 50].map(v => `<button type="button" data-mstake="${v}">${v}</button>`).join("")}</div>
      </div>
      <p class="sub" id="tipMWin">Win ${nf(Math.round(sv * o))} Wheel Nuts if every pick comes in.</p>` : ""}
      <div class="steps">
        ${ok ? `<button class="btn primary" type="button" id="tipMGo" ${st.bal >= MIN_STAKE && open.length < MAX_OPEN && !busy ? "" : "disabled"}>Place multi</button>` : ""}
        <button class="btn" type="button" id="tipMClear">Clear</button>
      </div>
    </div>`;
  }

  function render() {
    const el = $("tipApp"); if (!el) return;
    if (API === undefined || (API && !ODDS && oddsP)) { el.innerHTML = `<div class="card"><p class="empty">Loading the Prediction League…</p></div>`; return; }
    if (!API || !ODDS) { el.innerHTML = `<div class="card"><p class="empty">The Prediction League is nearly ready. Check back soon.</p></div>`; return; }
    if (!ACCT) { el.innerHTML = joinCard(); return; }
    if (!ME) { el.innerHTML = `<div class="card"><p class="empty">${esc(ERR || "Loading your predictions…")}</p></div>`; return; }
    const st = ME, days = openDays(), open = st.open, done = st.done;
    if (!days.some(x => x.d === ui.day)) { ui.day = days[0] && days[0].d; ui.w = null; }
    const D = days.find(x => x.d === ui.day);
    if (D && !D.ws.some(w => w.id === ui.w)) ui.w = D.ws[0].id;
    const kinds = [["net", "Whole network"], ["route", "One route"], ["h2h", "Head to head"]];
    if (D && ui.w === "day" && D.ty.top && Object.keys(D.ty.top).length) kinds.push(["top", "Worst route"]);
    if (!kinds.some(k => k[0] === ui.kind)) ui.kind = "net";
    const M = D ? market(D) : {opts: []}, opts = M.opts;
    if (!opts.some(o => o.key === ui.pick)) ui.pick = null;
    const pick = opts.find(o => o.key === ui.pick);
    const stakeV = Math.min(st.bal, Math.max(MIN_STAKE, +(($("tipStake") || {}).value) || 50));
    const btn = (k, v, lab, on) => `<button type="button" data-${k}="${esc(v)}" aria-pressed="${on}">${lab}</button>`;
    const now = nowAbs();
    ui.slip = ui.slip.filter(l => closeAt(l.day, l.w) > now);
    const wk = RANK.week;
    el.innerHTML = `
    ${sign(st.nick, nf(st.bal), flash || (st.won + st.lost ? `${st.won} of ${st.won + st.lost} predictions won${open.length ? `, ${open.length} open` : ""}` : open.length ? `${open.length} prediction${open.length > 1 ? "s" : ""} waiting on results` : "Make your first prediction below"), wk ? `#${wk.rank} this week` : "", nextTxt(open))}
    <div class="card tip-score">
      <p class="sub" style="margin:0">+${TOPUP} free Wheel Nuts every day you visit.</p>
      ${ERR ? `<p class="sub" style="color:#d62d20">${esc(ERR)}</p>` : ""}
      <div class="steps" style="margin-top:10px"><button class="btn" type="button" id="tipShare">Share my score</button><button class="btn" type="button" id="tipHow">How it works</button></div>
      ${HOW}
      <div id="tipShareOut" hidden style="margin-top:12px">
        <canvas id="tipCanvas" style="width:100%;max-width:420px;border-radius:12px;display:block"></canvas>
        <textarea id="tipText" readonly style="margin-top:8px"></textarea>
        <div class="steps" style="margin-top:8px"><button class="btn primary" type="button" id="tipDl">Download image</button><button class="btn" type="button" id="tipCopy">Copy text</button></div>
      </div>
    </div>
    <div class="card tip-make">
      <h2>Make a prediction</h2>
      ${D ? `
      <h3 class="tip-step"><span>1</span>When</h3>
      <div class="seg" id="tipDays">${days.map(x => btn("day", x.d, dayName(x.d), x.d === ui.day)).join("")}</div>
      <div class="seg" id="tipWins">${D.ws.map(w => btn("w", w.id, w.label, w.id === ui.w)).join("")}</div>
      <p class="sub" style="margin:-4px 0 4px">Predictions for this slot close at ${fmtAbs(closeAt(ui.day, ui.w))}.</p>
      <h3 class="tip-step"><span>2</span>What to predict</h3>
      <div class="tip-kinds" id="tipKind">${["net", "route", "h2h", "top"].map(k => {
        const on = kinds.some(x => x[0] === k);
        return `<button type="button" class="tip-kind" data-kind="${k}" aria-pressed="${ui.kind === k}"${on ? "" : " disabled"}>${ICON[k]}<b>${KIND[k][0]}</b><span>${on ? KIND[k][1] : "Whole day slot only"}</span></button>`;
      }).join("")}</div>
      ${M.field || ""}
      <p class="tip-q">${M.q}</p>
      ${opts.length ? `<div class="tip-opts">${opts.map(o => optBtn(o, o.key === ui.pick, stakeV)).join("")}</div>` : `<p class="empty">Nothing to predict here. Try another slot.</p>`}
      ${M.note ? `<p class="sub" style="margin:6px 0 8px">${esc(M.note)}</p>` : ""}
      <h3 class="tip-step"><span>3</span>How many Wheel Nuts</h3>
      <div class="tip-stake">
        <input id="tipStake" type="number" inputmode="numeric" min="${MIN_STAKE}" max="${st.bal}" step="10" value="${stakeV}" aria-label="Wheel Nuts to play">
        <div class="seg" style="margin:0">${[10, 50, 100].map(v => `<button type="button" data-stake="${v}">${v}</button>`).join("")}<button type="button" data-stake="all">All in</button></div>
      </div>
      ${placed ? `<p class="tip-placed" role="status"><span class="tip-stamp">Locked in</span>${esc(placed)}</p>` : ""}
      <p class="tip-win" id="tipWin">${pick ? `Win ${nf(Math.round(stakeV * pick.odds))} Wheel Nuts if you're right.` : placed ? "Pick another answer to predict again." : "Pick an answer above."}</p>
      <div class="steps">
        <button class="btn primary" type="button" id="tipGo" ${pick && st.bal >= MIN_STAKE && open.length < MAX_OPEN && !busy ? "" : "disabled"}>Place prediction</button>
        <button class="btn" type="button" id="tipAdd" ${pick && ui.slip.length < MULTI_MAX ? "" : "disabled"}>Add to multi${ui.slip.length ? ` (${ui.slip.length})` : ""}</button>
      </div>
      ${st.bal < MIN_STAKE ? `<p class="sub">You're out of Wheel Nuts for now. Come back tomorrow for your free top-up.</p>` : ""}
      ${open.length >= MAX_OPEN ? `<p class="sub">You've got ${MAX_OPEN} predictions open, the most at once. Wait for some to finish.</p>` : ""}
      ` : `<p class="empty">No predictions are open right now. Check back soon.</p>`}
    </div>
    ${slipCard(st, open)}
    ${boardCard()}
    ${playersCard()}
    <div class="card">
      <h2>Your predictions</h2>
      ${open.length ? `<ul class="tip-list">${open.map(t => `<li class="tip-tkt"><span>${esc(label(t, true))}</span><span class="sub">${nf(t.stake)} at ×${t.odds.toFixed(2)} to win ${pay(t.stake, t.odds)} · result after ${fmtAbs(settleAt(t.day, t.w))}</span>${legsTxt(t)}</li>`).join("")}</ul>` : `<p class="empty">No open predictions.</p>`}
      ${done.length ? `<h3 style="margin:12px 0 4px;font-size:14px">Finished</h3><ul class="tip-list">${done.map(t => `<li class="tip-tkt tip-${t.st}"><span class="tip-stamp">${t.st === "won" ? "Won" : t.st === "lost" ? "Lost" : "Back"}</span><span>${esc(label(t, true))}</span><span class="sub">${doneTxt(t)}</span>${legsTxt(t)}</li>`).join("")}</ul>` : ""}
    </div>
    <div class="card">
      <h2>Your nickname</h2>
      <p class="sub">Your nickname is kept on this device with a secret code. If you clear your browser or change phones, you'll need the code to keep your Wheel Nuts.</p>
      <div class="steps"><button class="btn" type="button" id="tipShowCode">Move to another device</button><button class="btn" type="button" id="tipDelete">Delete my nickname</button></div>
      <div id="tipCodeBox" hidden class="note">Your code: <b style="word-break:break-all;user-select:all">${esc(ACCT.token)}</b><br>Keep it private. Anyone with it can play as ${esc(st.nick)}. On the other device, open the Predictions tab and pick "Use your code".</div>
    </div>
    ${FINE}`;
    flash = "";
    const b = $("tipBal");
    if (b && lastBal != null && lastBal !== st.bal && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const from = lastBal, to = st.bal, t0 = performance.now();
      b.classList.add("tip-pop");
      const step = t => { const k = Math.min(1, (t - t0) / 700), e = 1 - Math.pow(1 - k, 3); if (!b.isConnected) return; b.textContent = nf(Math.round(from + (to - from) * e)); if (k < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step);
    }
    lastBal = st.bal;
  }

  // ---- actions
  async function join() {
    const nick = ($("tipNick").value || "").trim();
    if (!/^[A-Za-z0-9_]{3,15}$/.test(nick)) { ERR = "Use 3 to 15 letters, numbers or _ (no spaces)."; render(); const i = $("tipNick"); if (i) i.value = nick; return; }
    if (busy) return; busy = true; $("tipJoin").disabled = true;
    const j = await call("/join", {method: "POST", body: {nick}});
    busy = false;
    if (j.error) { ERR = j.error; render(); const i = $("tipNick"); if (i) { i.value = nick; i.focus(); } return; }
    ACCT = {token: j.token, nick: j.nick}; saveAcct(ACCT); ME = j; ERR = ""; flash = j.flash || "";
    render(); Promise.all([loadBoard(ui.board), loadBoard("week"), loadPlayers()]).then(render);
    try { window.goatcounter && window.goatcounter.count && window.goatcounter.count({path: "tip-joined", title: "Tip game nickname", event: true}); } catch (e) {}
  }
  async function useCode() {
    const code = ($("tipCode").value || "").trim();
    if (!code || busy) return;
    busy = true; ACCT = {token: code, nick: ""};
    const j = await call("/me");
    busy = false;
    if (j.error) { ACCT = null; ERR = j.signedOut ? "That code didn't match a nickname." : j.error; render(); return; }
    ACCT.nick = j.nick; saveAcct(ACCT); ME = j; ERR = ""; flash = `Welcome back, ${j.nick}.`;
    render(); Promise.all([loadBoard(ui.board), loadBoard("week"), loadPlayers()]).then(render);
  }
  async function send(body, winEl, goEl) {
    busy = true; if ($(goEl)) $(goEl).disabled = true;
    const j = await call("/tip", {method: "POST", body});
    busy = false;
    if (j.error) {
      if (j.changed) { oddsP = null; await getOdds(); refreshSlip(); render(); }
      if ($(winEl)) $(winEl).textContent = j.error;
      if ($(goEl) && !j.changed) $(goEl).disabled = false;
      return false;
    }
    ME = j; flash = j.flash || "Prediction placed.";
    try { window.goatcounter && window.goatcounter.count && window.goatcounter.count({path: "tip-placed", title: "Tip placed", event: true}); } catch (e) {}
    return true;
  }
  const legBody = o => ({day: o.day, w: o.w, kind: o.kind, route: o.route, route2: o.route2, line: o.line, side: o.side, odds: o.odds});
  function currentPick() {
    const D = openDays().find(x => x.d === ui.day);
    if (!D || closeAt(ui.day, ui.w) <= nowAbs()) return null;
    return market(D).opts.find(o => o.key === ui.pick) || null;
  }
  async function place() {
    const o = currentPick();
    if (!o || busy) { render(); return; }
    const stake = Math.floor(+$("tipStake").value || 0);
    if (stake < MIN_STAKE || stake > ME.bal) { $("tipWin").textContent = `Stake between ${MIN_STAKE} and ${nf(ME.bal)}.`; return; }
    if (await send({...legBody(o), stake}, "tipWin", "tipGo")) { ui.pick = null; placed = `${legTxt(o)}. ${nf(stake)} Wheel Nuts to win ${pay(stake, o.odds)}. Good luck.`; render(); }
  }
  // Odds can move when the daily odds update lands: re-price the multi's picks, and drop any no longer on offer.
  function refreshSlip() {
    const keep = [];
    for (const l of ui.slip) {
      const D = openDays().find(x => x.d === l.day), ty = D && D.ty;
      let o = null;
      if (ty && l.kind === "net") o = ty.net[l.w] && ty.net[l.w].line === l.line ? ty.net[l.w][l.side] : null;
      else if (ty && l.kind === "route") o = ty.routes[l.route] && ty.routes[l.route][l.w] ? ty.routes[l.route][l.w][l.side] : null;
      else if (ty && l.kind === "ou") { const x = ty.ou && ty.ou[l.route] && ty.ou[l.route][l.w]; o = x && x.line === l.line ? x[l.side] : null; }
      else if (ty && l.kind === "h2h") { const p = (ty.h2h && ty.h2h[l.w] || []).find(x => x[0] === l.route && x[1] === l.route2); o = p ? p[l.side === "a" ? 2 : 3] : null; }
      else if (ty && l.kind === "top") o = ty.top && ty.top[l.route] || null;
      if (o) keep.push({...l, odds: o});
    }
    ui.slip = keep;
  }
  function addToSlip() {
    const o = currentPick();
    if (!o) return;
    const legs = [...ui.slip.filter(l => legKey(l) !== o.key), {...legBody(o)}];
    const bad = legs.length > MULTI_MAX ? `A multi has ${MULTI_MAX} picks at most.` : multiProblem(legs);
    ui.slipMsg = bad || "";
    if (!bad) { ui.slip = legs; ui.pick = null; }
    render();
    const c = $("tipMStake") || $("tipMClear"); if (c) c.scrollIntoView({behavior: "smooth", block: "nearest"});
  }
  async function placeMulti() {
    if (busy || ui.slip.length < 2) return;
    const stake = Math.floor(+$("tipMStake").value || 0);
    if (stake < MIN_STAKE || stake > ME.bal) { $("tipMWin").textContent = `Stake between ${MIN_STAKE} and ${nf(ME.bal)}.`; return; }
    if (await send({kind: "multi", legs: ui.slip.map(legBody), odds: multiOdds(ui.slip), stake}, "tipMWin", "tipMGo")) { placed = `${ui.slip.length}-pick multi. ${nf(stake)} Wheel Nuts to win ${pay(stake, multiOdds(ui.slip))}. Good luck.`; ui.slip = []; ui.slipMsg = ""; render(); }
  }
    async function del() {
    if (!confirm(`Delete ${ME.nick} and all its predictions and Wheel Nuts? This can't be undone.`)) return;
    const j = await call("/me", {method: "DELETE"});
    if (j.error) { ERR = j.error; render(); return; }
    ACCT = null; ME = null; saveAcct(null); ERR = ""; ui.join = "nick"; Object.keys(BOARD).forEach(k => delete BOARD[k]); Object.keys(RANK).forEach(k => delete RANK[k]);
    render();
  }
  async function share() {
    const st = ME, faces = await loadShareAssets(), c = $("tipCanvas"), x = c.getContext("2d");
    const won = st.won, lost = st.lost, open = st.open.length;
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
    txt(`${st.nick}'s Prediction League score`, 540, y0 + 170, "900", 52, NAVY, "center", 860);
    txt("Free points game · no real money", 540, y0 + 228, "600", 30, GREY, "center", 860);
    line(y0 + 265);
    const dayTime = new Date().toLocaleDateString("en-AU", {weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Australia/Sydney"}).replace(",", "")
      + " · " + new Date().toLocaleTimeString("en-AU", {hour: "numeric", minute: "2-digit", timeZone: "Australia/Sydney"}).replace(" ", "").toLowerCase();
    let yd = y0 + 310;
    txt("DAY & TIME", 115, yd, "700", 26, MUTED); txt(dayTime, 965, yd, "800", 34, NAVY, "right", 600); line(yd + 38, .08); yd += 72;
    txt("WHEEL NUTS", 540, yd + 10, "700", 30, MUTED, "center");
    const wk = RANK.week, up = wk ? wk.profit >= 0 : st.won >= st.lost, col = up ? "#2e9e3e" : "#f08a00", face = faces[up ? 0 : 2], fs = 150, num = nf(st.bal);
    let bp = 170; x.font = F("900", bp); let wn = x.measureText(num).width;
    while (wn > 860 - fs - 20 && bp > 100) { bp -= 10; x.font = F("900", bp); wn = x.measureText(num).width; }
    const gx = 540 - (wn + fs + 20) / 2, base = yd + 170;
    x.textBaseline = "alphabetic"; x.textAlign = "left"; x.fillStyle = col; x.fillText(num, gx, base);
    if (face) x.drawImage(face, gx + wn + 20, base - fs + 18, fs, fs);
    txt(wk ? `#${wk.rank} this week · ${wk.profit >= 0 ? "+" : ""}${nf(wk.profit)} won` : "Wheel Nuts to play with", 540, base + 55, "800", 40, NAVY, "center", 860);
    line(base + 105);
    const rows = [["PREDICTIONS WON", won + lost ? `${won} of ${won + lost}` : "None settled yet"]];
    if (st.best) rows.push(["BEST WIN", `+${nf(st.best.gain)}: ${st.best.what}`]);
    rows.push(["OPEN PREDICTIONS", String(open)]);
    let yr = base + 150;
    for (const [lab, val] of rows) { txt(lab, 115, yr, "700", 26, MUTED); txt(val, 115, yr + 46, "800", 40, NAVY, "left", 850); yr += 112; }
    line(y1 - 80); txt("REF", 115, y1 - 40, "700", 28, MUTED); txt(ref, 965, y1 - 40, "900", 32, MUTED, "right", 700);
    // BETA TESTING watermark (12 Dec 2026, while the game is tested)
    x.save(); x.translate(540, 700); x.rotate(-Math.PI / 6); x.globalAlpha = .13; x.fillStyle = NAVY;
    x.font = F("900", 92); x.textAlign = "center"; x.textBaseline = "middle"; x.fillText("BETA TESTING", 0, 0); x.restore();
    x.fillStyle = ACC; rr(150, 1180, 780, 80, 40); x.fill();
    txt("Play free: " + location.host + "/#predictions", 540, 1220, "800", 36, "#fff", "center", 720);
    txt("Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW", 540, 1300, "600", 22, "#2a4a7a", "center", 1000);
    x.textAlign = "left"; x.textBaseline = "alphabetic";
    const link = location.href.split("#")[0].split("?")[0] + "#predictions";
    $("tipText").value = `I'm ${st.nick}, on ${nf(st.bal)} Wheel Nuts in the Northern Beaches Bus Watch Prediction League${won + lost ? ` (${won} of ${won + lost} predictions won)` : ""}. Predict how many local buses get cancelled. Free points, no real money. Have a go: ${link} (Ref ${ref})`;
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
      const a = e.target.closest("#tipJoinSwap");
      if (a) { e.preventDefault(); ui.join = ui.join === "code" ? "nick" : "code"; ERR = ""; render(); return; }
      const u = e.target.closest("[data-unslip]");
      if (u) { e.preventDefault(); ui.slip.splice(+u.dataset.unslip, 1); ui.slipMsg = ""; render(); return; }
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.day || b.dataset.w || b.dataset.kind || b.dataset.pick) placed = "";
      if (b.dataset.day) { ui.day = b.dataset.day; ui.w = null; ui.pick = null; render(); }
      else if (b.dataset.w) { ui.w = b.dataset.w; ui.pick = null; render(); }
      else if (b.dataset.kind) { ui.kind = b.dataset.kind; ui.pick = null; render(); }
      else if (b.dataset.pick) { ui.pick = b.dataset.pick; render(); }
      else if (b.dataset.board) { ui.board = b.dataset.board; render(); loadBoard(ui.board).then(render); }
      else if (b.dataset.mstake) { $("tipMStake").value = Math.min(ME ? ME.bal : 0, +b.dataset.mstake); render(); }
      else if (b.dataset.stake) { const bal = ME ? ME.bal : 0; $("tipStake").value = b.dataset.stake === "all" ? bal : Math.min(bal, +b.dataset.stake); render(); }
      else if (b.id === "tipJoin") join();
      else if (b.id === "tipUseCode") useCode();
      else if (b.id === "tipGo") place();
      else if (b.id === "tipAdd") addToSlip();
      else if (b.id === "tipMGo") placeMulti();
      else if (b.id === "tipMClear") { ui.slip = []; ui.slipMsg = ""; render(); }
      else if (b.id === "tipShare") share();
      else if (b.id === "tipDelete") del();
      else if (b.id === "tipAllPlayers") { allPlayers = !allPlayers; render(); }
      else if (b.id === "tipHow") { const h = $("tipHowBox"); h.hidden = !h.hidden; }
      else if (b.id === "tipShowCode") { const h = $("tipCodeBox"); h.hidden = !h.hidden; }
    });
    el.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.id === "tipNick") join(); else if (e.key === "Enter" && e.target.id === "tipCode") useCode(); });
    el.addEventListener("input", e => {
      if (!ME) return;
      const v = Math.floor(+e.target.value || 0), bad = v < MIN_STAKE || v > ME.bal ? `Stake between ${MIN_STAKE} and ${nf(ME.bal)}.` : "";
      if (e.target.id === "tipMStake") { $("tipMWin").textContent = bad || `Win ${nf(Math.round(v * multiOdds(ui.slip)))} Wheel Nuts if every pick comes in.`; return; }
      if (e.target.id !== "tipStake") return;
      const o = el.querySelector('.tip-opt[aria-pressed="true"]');
      if (!bad) el.querySelectorAll(".tip-opt").forEach(b => { const x = b.querySelector(".tip-pay"); if (x) x.textContent = `${nf(v)} wins ${pay(v, +b.dataset.odds)}`; });
      $("tipWin").textContent = bad || (o ? `Win ${pay(v, +o.dataset.odds)} Wheel Nuts if you're right.` : "Pick an answer above.");
    });
    el.addEventListener("change", e => {
      if (e.target.id === "tipRoute") { ui.route = e.target.value; ui.pick = null; render(); }
      else if (e.target.id === "tipPair") { ui.pair = e.target.value; ui.pick = null; render(); }
      else if (e.target.id === "tipTopOther") {
        ui.topOther = e.target.value || null; ui.pick = null;
        const D = ui.topOther && openDays().find(x => x.d === ui.day), o = D && market(D).opts.find(x => x.route === ui.topOther);
        if (o) ui.pick = o.key;
        render();
      }
    });
  }

  // Redraw without losing what someone is typing.
  function redraw() {
    const keepStake = ($("tipStake") || {}).value, keepM = ($("tipMStake") || {}).value, focus = document.activeElement && document.activeElement.id;
    if (["tipStake", "tipMStake", "tipRoute", "tipPair", "tipTopOther", "tipNick", "tipCode"].includes(focus)) return;
    render();
    if (keepStake && $("tipStake")) $("tipStake").value = keepStake;
    if (keepM && $("tipMStake")) $("tipMStake").value = keepM;
  }

  window.tipInit = async function () {
    wire();
    ACCT = ACCT || loadAcct();
    render();
    await Promise.all([getOdds(), getApi()]);
    if (API && ACCT) await Promise.all([refresh(), loadBoard(ui.board), loadBoard("week"), loadPlayers()]);
    render();
    clearInterval(timer);
    timer = setInterval(async () => {
      if (document.hidden || document.body.dataset.tab !== "tip") { clearInterval(timer); return; }
      if (API && ACCT && !busy) await Promise.all([refresh(), loadBoard(ui.board), ui.board === "week" ? null : loadBoard("week"), loadPlayers()]);
      redraw();   // also closes tips as time passes
    }, 60000);
  };
})();
