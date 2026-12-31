// Northern Beaches Bus Watch: Prediction League server (was the Tip game) (Cloudflare Worker + D1), 12 Dec 2026.
// Free points ("Wheel Nuts") only: no real money, nothing to buy, no cash value, no prizes.
// Players pick a nickname; no email or real name is asked for. Tips are only ever on the whole network or routes
// in a time slot (or the whole day), never one bus or one trip.
// Odds come from the site's data/tip_odds.json; results are counted from data/cancellations.csv the same way as
// the site (school trips left out, trips put back on not counted), once data/summary.json has caught up.
// Keep WINDOWS, START, TOPUP etc. in step with assets/tip.js and tools/tip_odds.py.

const START = 1000, TOPUP = 100, MIN_STAKE = 10, MAX_OPEN = 20, LEAD = 900, BOARD_SIZE = 20, JOINS_PER_DAY = 10;
const WINDOWS = {
  day: {label: "Whole day", from: 0, to: 2880, open: 240, settle: 1710},
  am: {label: "6–9am", from: 360, to: 540, open: 360, settle: 600},
  mid: {label: "9am–4pm", from: 540, to: 960, open: 540, settle: 1020},
  pm: {label: "4–7pm", from: 960, to: 1140, open: 960, settle: 1200},
  eve: {label: "After 7pm", from: 1140, to: 2880, open: 1140, settle: 1710},
};

// ---- Sydney time as "absolute minutes" (days since 1970 * 1440 + minutes), like the site
const FMT = new Intl.DateTimeFormat("en-CA", {timeZone: "Australia/Sydney", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23"});
const sydParts = d => { const p = Object.fromEntries(FMT.formatToParts(d).map(x => [x.type, x.value])); return {date: `${p.year}-${p.month}-${p.day}`, min: (+p.hour % 24) * 60 + +p.minute}; };
const eday = d => Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)) / 864e5;
const abs = (d, m) => eday(d) * 1440 + m;
const nowAbs = (t = new Date()) => { const n = sydParts(t); return abs(n.date, n.min); };
const isoAbs = iso => iso ? nowAbs(new Date(iso)) : 0;
const dateOf = e => new Date(e * 864e5).toISOString().slice(0, 10);
const addDays = (d, n) => dateOf(eday(d) + n);
const serviceDay = (t = new Date()) => dateOf(Math.floor((nowAbs(t) - 240) / 1440));
const closeAt = (d, w) => abs(d, WINDOWS[w].open) - LEAD;
const settleAt = (d, w) => abs(d, WINDOWS[w].settle);
const mins = s => { const [h, m] = (s || "0:0").split(":"); return +h * 60 + +m; };
function dayType(d, odds) {
  if ((odds.holidays || []).includes(d)) return "sun";
  const wd = new Date(eday(d) * 864e5).getUTCDay();
  return wd === 6 ? "sat" : wd === 0 ? "sun" : "wk";
}

// ---- nicknames
const RESERVED = ["admin", "moderator", "official", "keolis", "tfnsw", "transportnsw", "busswatch", "nbbuswatch", "buswatch", "anthropic", "claude", "support", "staff"];
const BAD = ["fuck", "fuk", "fck", "shit", "cunt", "dick", "cock", "pussy", "bitch", "slut", "whore", "fag", "nigg", "nigga", "retard", "rape", "rapist",
  "nazi", "hitler", "porn", "wank", "bastard", "twat", "penis", "vagina", "boob", "tits", "jizz", "dildo", "bollock", "bugger", "arse", "asshole",
  "anus", "pedo", "paedo", "molest", "kike", "spic", "chink", "coon", "tranny", "dyke", "abo", "boong", "gook", "wog", "poof", "kkk", "isis", "jihad",
  "rape", "spic", "coon", "anus", "kill", "arse", "nude", "boob", "isis", "kike", "poof", "murder", "suicide", "cum", "sex", "xxx", "horny", "nude", "naked", "milf", "bdsm", "fellat", "blowjob", "handjob", "clit", "scrot", "testicl"];
// Short or common-inside-other-words ones ("grape", "spice", "raccoon", "skill") are checked as whole parts only.
const SHORT_BAD = new Set(["ass", "tit", "fag", "cum", "sex", "xxx", "abo", "wog", "kkk", "rape", "spic", "coon", "anus", "kill", "arse", "nude", "boob", "isis", "kike", "poof"]);
const LEET = {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g", "@": "a", "$": "s", "!": "i"};
function nickProblem(nick) {
  if (typeof nick !== "string") return "Pick a nickname.";
  if (!/^[A-Za-z0-9_]{3,15}$/.test(nick)) return "Use 3 to 15 letters, numbers or _ (no spaces).";
  if (!/[A-Za-z]/.test(nick)) return "Put at least one letter in it.";
  const low = nick.toLowerCase(), flat = low.replace(/[0-9@$!]/g, c => LEET[c] || c).replace(/_/g, "").replace(/(.)\1+/g, "$1");
  const parts = low.split(/[_0-9]+/).filter(Boolean);
  for (const w of BAD) {
    if (SHORT_BAD.has(w)) { if (parts.includes(w) || flat === w) return "Pick a different nickname."; }
    else if (flat.includes(w) || low.replace(/_/g, "").includes(w)) return "Pick a different nickname.";
  }
  if (RESERVED.some(r => flat.includes(r) || low.includes(r))) return "That nickname is reserved. Pick another.";
  return null;
}

// ---- helpers
const enc = new TextEncoder();
async function sha(s) { const b = await crypto.subtle.digest("SHA-256", enc.encode(s)); return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join(""); }
function newToken() { const b = crypto.getRandomValues(new Uint8Array(24)); return btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
function cors(req, env) {
  const o = req.headers.get("Origin") || "", ok = (env.ORIGINS || "").split(",").map(s => s.trim()).filter(Boolean);
  const allow = ok.includes(o) || (env.ALLOW_LOCAL === "1" && /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(o));
  return allow ? {"Access-Control-Allow-Origin": o, "Access-Control-Allow-Headers": "Authorization, Content-Type", "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS", "Access-Control-Max-Age": "86400", "Vary": "Origin"} : {"Vary": "Origin"};
}
const J = (obj, status = 200, h = {}) => new Response(JSON.stringify(obj), {status, headers: {"Content-Type": "application/json", "Cache-Control": "no-store", ...h}});

// Site data, cached in this Worker for a few minutes so a busy evening doesn't re-download it every time.
const memo = {};
async function site(env, path, ttl) {
  const m = memo[path];
  if (m && Date.now() - m.at < ttl) return m.v;
  const r = await fetch(`${env.SITE}/${path}?v=${Math.floor(Date.now() / ttl)}`, {cf: {cacheTtl: Math.floor(ttl / 1000)}});
  if (!r.ok) throw new Error(`site ${path} ${r.status}`);
  const v = path.endsWith(".json") ? await r.json() : await r.text();
  memo[path] = {at: Date.now(), v};
  return v;
}
const getOdds = env => site(env, "data/tip_odds.json", 10 * 60000);

async function playerFrom(req, env) {
  const a = req.headers.get("Authorization") || "", tok = a.startsWith("Bearer ") ? a.slice(7).trim() : "";
  if (!tok || tok.length > 64) return null;
  return env.DB.prepare("SELECT * FROM players WHERE token_hash = ?").bind(await sha(tok)).first();
}
async function topUp(env, p) {   // +100 free on the first visit of each Sydney day
  const today = sydParts(new Date()).date;
  if (p.top === today) return null;
  await env.DB.prepare("UPDATE players SET bal = bal + ?, top = ? WHERE id = ? AND top <> ?").bind(TOPUP, today, p.id, today).run();
  p.bal += TOPUP; p.top = today;
  return `Daily top-up: +${TOPUP} Wheel Nuts.`;
}
const parseLegs = t => { try { return t.legs ? JSON.parse(t.legs) : null; } catch (e) { return null; } };
const pub = t => ({id: t.id, day: t.day, w: t.w, kind: t.kind, route: t.route || undefined, route2: t.route2 || undefined, line: t.line ?? undefined, side: t.side,
  odds: t.odds, stake: t.stake, st: t.st, n: t.n ?? undefined, pay: t.pay ?? undefined, at: t.placed, legs: parseLegs(t) || undefined});
async function me(env, p, flash) {
  const [open, done, tally] = await env.DB.batch([
    env.DB.prepare("SELECT * FROM tips WHERE player = ? AND st = 'open' ORDER BY id").bind(p.id),
    env.DB.prepare("SELECT * FROM tips WHERE player = ? AND st <> 'open' ORDER BY id DESC LIMIT 12").bind(p.id),
    env.DB.prepare("SELECT SUM(st = 'won') AS won, SUM(st = 'lost') AS lost FROM tips WHERE player = ?").bind(p.id),
  ]);
  const t = tally.results[0] || {};
  return {nick: p.nick, bal: p.bal, won: t.won || 0, lost: t.lost || 0, best: p.best_gain != null ? {gain: p.best_gain, what: p.best_what} : null,
    open: open.results.map(pub), done: done.results.map(pub), flash: flash || null, start: START, topup: TOPUP};
}

// ---- tips
// Kinds: net (whole network over/under), route (any cancelled yes/no), ou (route over/under), h2h (which of two routes
// loses more; level = stake back), top (worst route of the whole day; routes level on top split the payout), and
// multi (2 to 3 of the others in one tip: odds multiply, every pick has to come in, a pick with no result counts as 1).
const KINDS = ["net", "route", "ou", "h2h", "top"], MULTI_MAX = 3, MULTI_CAP = 250;
function lineTxt(line, side) { return side === "over" ? `${Math.ceil(line)} or more cancelled` : `${Math.floor(line)} or fewer cancelled`; }
function when(t) {
  const dt = new Date(eday(t.day) * 864e5);
  return `${WINDOWS[t.w].label} ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][dt.getUTCDay()]} ${dt.getUTCDate()} ${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][dt.getUTCMonth()]}`;
}
function legTxt(t) {
  if (t.kind === "net") return `Whole network: ${lineTxt(t.line, t.side)}`;
  if (t.kind === "route") return `Route ${t.route}: ${t.side === "yes" ? "1 or more trips cancelled" : "no trips cancelled"}`;
  if (t.kind === "ou") return `Route ${t.route}: ${lineTxt(t.line, t.side)}`;
  if (t.kind === "h2h") return `Route ${t.side === "a" ? t.route : t.route2} loses more trips than ${t.side === "a" ? t.route2 : t.route}`;
  if (t.kind === "top") return `Route ${t.route} is the worst route of the day`;
  return "Prediction";
}
function label(t) {
  if (t.kind === "multi") { const l = parseLegs(t) || t.legs || []; return `${l.length}-pick multi (${when(t)})`; }
  return `${legTxt(t)} (${when(t)})`;
}
// Check one pick against today's odds. Returns the pick as stored, or {error}.
function priceLeg(b, odds, now, sd) {
  const {day, w, kind, side} = b || {}, route = typeof b?.route === "string" ? b.route : null, route2 = typeof b?.route2 === "string" ? b.route2 : null;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day || "") || !WINDOWS[w] || !KINDS.includes(kind)) return {error: "Bad request."};
  if (eday(day) > eday(sd) + 3) return {error: "Predictions for that day aren't open yet."};
  if (eday(day) < eday(sd) || closeAt(day, w) <= now) return {error: "Predictions for that slot have closed."};
  const ty = odds.types && odds.types[dayType(day, odds)];
  if (!ty) return {error: "No odds for that day yet."};
  const shut = {error: "That prediction isn't open in that slot."};
  let t;
  if (kind === "net") {
    const n = ty.net && ty.net[w];
    if (!n || !["over", "under"].includes(side)) return shut;
    t = {route: null, route2: null, line: n.line, odds: n[side]};
  } else if (kind === "route") {
    const r = ty.routes && route && ty.routes[route] && ty.routes[route][w];
    if (!r || !["yes", "no"].includes(side)) return shut;
    t = {route, route2: null, line: null, odds: r[side]};
  } else if (kind === "ou") {
    const r = ty.ou && route && ty.ou[route] && ty.ou[route][w];
    if (!r || !["over", "under"].includes(side)) return shut;
    t = {route, route2: null, line: r.line, odds: r[side]};
  } else if (kind === "h2h") {
    const pr = (ty.h2h && ty.h2h[w] || []).find(x => x[0] === route && x[1] === route2);
    if (!pr || !["a", "b"].includes(side)) return shut;
    t = {route, route2, line: null, odds: side === "a" ? pr[2] : pr[3]};
  } else {
    const o = w === "day" && ty.top && route && ty.top[route];
    if (!o || side !== "yes") return shut;
    t = {route, route2: null, line: null, odds: o};
  }
  if (b.odds != null && Math.abs(+b.odds - t.odds) > 0.004 || b.line != null && t.line != null && +b.line !== t.line)
    return {error: "The odds just changed. Check them and try again.", changed: true};
  return {day, w, kind, side, ...t};
}
// Picks in one multi can't lean on each other: each route once per day (head to head counts both), and one
// whole-network or worst-route pick per day.
function multiProblem(legs) {
  const seen = new Set();
  for (const l of legs) {
    const keys = l.kind === "net" ? [`${l.day}|net`] : l.kind === "top" ? [`${l.day}|top`, `${l.day}|r|${l.route}`]
      : l.kind === "h2h" ? [`${l.day}|r|${l.route}`, `${l.day}|r|${l.route2}`] : [`${l.day}|r|${l.route}`];
    for (const k of keys) { if (seen.has(k)) return "Each pick in a multi needs a different route (and one whole-network or worst-route pick per day)."; seen.add(k); }
  }
  return null;
}
async function placeTip(req, env, p) {
  let b; try { b = await req.json(); } catch (e) { return J({error: "Bad request."}, 400); }
  const stake = Math.floor(+b?.stake || 0), now = nowAbs(), sd = serviceDay(), odds = await getOdds(env);
  let tip;
  if (b && b.kind === "multi") {
    if (!Array.isArray(b.legs) || b.legs.length < 2 || b.legs.length > MULTI_MAX) return J({error: `A multi needs 2 to ${MULTI_MAX} picks.`}, 400);
    const legs = [];
    for (const x of b.legs) { const l = priceLeg(x, odds, now, sd); if (l.error) return J(l, l.changed || l.error !== "Bad request." ? 409 : 400); legs.push(l); }
    const bad = multiProblem(legs);
    if (bad) return J({error: bad}, 409);
    const last = legs.reduce((m, l) => settleAt(l.day, l.w) > settleAt(m.day, m.w) ? l : m);
    const o = Math.min(MULTI_CAP, Math.round(legs.reduce((m, l) => m * l.odds, 1) * 100) / 100);
    if (b.odds != null && Math.abs(+b.odds - o) > 0.01) return J({error: "The odds just changed. Check them and try again.", changed: true}, 409);
    tip = {day: last.day, w: last.w, kind: "multi", route: null, route2: null, line: null, side: "all", odds: o, legs: JSON.stringify(legs)};
  } else {
    const l = priceLeg(b, odds, now, sd);
    if (l.error) return J(l, l.changed || l.error !== "Bad request." ? 409 : 400);
    tip = {...l, legs: null};
  }
  const flash = await topUp(env, p);
  if (stake < MIN_STAKE || stake > p.bal) return J({error: `Stake between ${MIN_STAKE} and ${p.bal}.`}, 409);
  const open = await env.DB.prepare("SELECT COUNT(*) AS c FROM tips WHERE player = ? AND st = 'open'").bind(p.id).first("c");
  if (open >= MAX_OPEN) return J({error: `You've got ${MAX_OPEN} predictions open, the most at once.`}, 409);
  // Take the stake only if the balance still covers it (two taps at once can't overspend).
  const [upd] = await env.DB.batch([
    env.DB.prepare("UPDATE players SET bal = bal - ? WHERE id = ? AND bal >= ?").bind(stake, p.id, stake),
    env.DB.prepare("INSERT INTO tips (player, placed, day, w, kind, route, route2, line, side, odds, stake, legs) SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ? WHERE changes() = 1")
      .bind(p.id, new Date().toISOString(), tip.day, tip.w, tip.kind, tip.route, tip.route2, tip.line, tip.side, tip.odds, stake, tip.legs),
  ]);
  if (!upd.meta.changes) return J({error: "Not enough Wheel Nuts for that stake."}, 409);
  p.bal -= stake;
  return J(await me(env, p, `Prediction placed: ${label(tip)}.${flash ? " " + flash : ""}`));
}

// ---- settling (every 10 minutes, and runs nothing unless a slot has finished)
// One pick's result: {st: won|lost|void|wait, n, mult} where mult is what the stake is multiplied by if it counts.
function legResult(l, ctx) {
  const {sum, rows, upd, now} = ctx, day = (sum.daily || []).find(x => x.date === l.day), due = settleAt(l.day, l.w);
  if (now < due) return {st: "wait"};
  if (upd < due) return now > due + 3 * 1440 ? {st: "void"} : {st: "wait"};
  if (!day || !day.scheduled) return {st: "void"};
  const W = WINDOWS[l.w], inSlot = rows.filter(r => r.d === l.day && r.m >= W.from && r.m < W.to);
  const of = rt => inSlot.filter(r => r.r === rt).length;
  if (l.kind === "net") { const n = inSlot.length; return {st: (l.side === "over" ? n > l.line : n < l.line) ? "won" : "lost", n, mult: l.odds}; }
  if (l.kind === "route") { const n = of(l.route); return {st: (l.side === "yes" ? n >= 1 : n === 0) ? "won" : "lost", n, mult: l.odds}; }
  if (l.kind === "ou") { const n = of(l.route); return {st: (l.side === "over" ? n > l.line : n < l.line) ? "won" : "lost", n, mult: l.odds}; }
  if (l.kind === "h2h") {
    const a = of(l.route), b = of(l.route2), mine = l.side === "a" ? a : b, theirs = l.side === "a" ? b : a;
    return a === b ? {st: "void", n: mine} : {st: mine > theirs ? "won" : "lost", n: mine, mult: l.odds};
  }
  if (l.kind === "top") {
    const c = {};
    for (const r of inSlot) c[r.r] = (c[r.r] || 0) + 1;
    const hi = Math.max(0, ...Object.values(c)), lead = Object.keys(c).filter(k => c[k] === hi), n = c[l.route] || 0;
    if (!hi) return {st: "void", n};
    return lead.includes(l.route) ? {st: "won", n, mult: l.odds / lead.length, tied: lead.length} : {st: "lost", n};
  }
  return {st: "void"};
}
async function settle(env) {
  const now = nowAbs(), cands = (await env.DB.prepare("SELECT * FROM tips WHERE st = 'open' AND day <= ?").bind(serviceDay()).all()).results;
  const due = cands.filter(t => now >= settleAt(t.day, t.w));
  if (!due.length) return 0;
  const [sum, csv] = await Promise.all([site(env, "data/summary.json", 4 * 60000), site(env, "data/cancellations.csv", 4 * 60000)]);
  const days = new Set();
  for (const t of due) { days.add(t.day); for (const l of parseLegs(t) || []) days.add(l.day); }
  const [h, ...ls] = csv.trim().split(/\r?\n/), k = h.split(",").map(x => x.trim());
  const ix = n => k.indexOf(n), iD = ix("service_date"), iR = ix("route"), iT = ix("start_time"), iS = ix("school"), iX = ix("reinstated");
  const rows = [];
  for (const l of ls) {
    const d = l.slice(0, 10);
    if (!days.has(d)) continue;
    const v = l.trim().split(",");
    if ((v[iS] || "").trim() || (v[iX] || "").trim()) continue;
    rows.push({d: v[iD], r: v[iR], m: mins(v[iT])});
  }
  const ctx = {sum, rows, upd: isoAbs(sum.updated), now}, groups = [], stamp = new Date().toISOString();
  for (const t of due) {
    let st, n = null, pay = 0, legs = null;
    if (t.kind === "multi") {
      legs = (parseLegs(t) || []).map(l => ({...l, ...legResult(l, ctx)}));
      if (legs.some(l => l.st === "lost")) st = "lost";
      else if (legs.some(l => l.st === "wait")) continue;
      else if (legs.every(l => l.st === "void")) { st = "void"; pay = t.stake; }
      else { st = "won"; pay = Math.round(t.stake * legs.reduce((m, l) => m * (l.st === "won" ? l.mult : 1), 1)); }
      n = legs.filter(l => l.st === "won").length;
      legs = legs.map(({mult, ...l}) => l);
    } else {
      const r = legResult(t, ctx);
      if (r.st === "wait") continue;
      st = r.st; n = r.n ?? null;
      pay = st === "won" ? Math.round(t.stake * r.mult) : st === "void" ? t.stake : 0;
    }
    const g = [env.DB.prepare("UPDATE tips SET st = ?, n = ?, pay = ?, settled = ?, legs = COALESCE(?, legs) WHERE id = ? AND st = 'open'")
      .bind(st, n, pay, stamp, legs ? JSON.stringify(legs) : null, t.id)];
    if (pay > 0) {
      // changes() = 1 only if the tip above was still open, so a tip can never pay out twice.
      g.push(env.DB.prepare("UPDATE players SET bal = bal + ? WHERE id = ? AND changes() = 1").bind(pay, t.player));
      if (st === "won") g.push(env.DB.prepare("UPDATE players SET best_gain = ?, best_what = ? WHERE id = ? AND (best_gain IS NULL OR best_gain < ?)").bind(pay - t.stake, label(t), t.player, pay - t.stake));
    }
    groups.push(g);
  }
  for (const g of groups) await env.DB.batch(g);   // each tip in its own transaction
  return groups.length;
}

// ---- leaderboards: Wheel Nuts won (winnings minus stakes) on tips for service days in the period
function period(p, ago) {
  const sd = serviceDay();
  if (p === "day") { const d = addDays(sd, -ago); return {from: d, to: d}; }
  if (p === "week") {
    const wd = (new Date(eday(sd) * 864e5).getUTCDay() + 6) % 7, mon = addDays(sd, -wd - 7 * ago);
    return {from: mon, to: addDays(mon, 6)};
  }
  if (p === "month") {
    const y = +sd.slice(0, 4), m = +sd.slice(5, 7) - 1 - ago, d0 = new Date(Date.UTC(y, m, 1)), d1 = new Date(Date.UTC(y, m + 1, 0));
    return {from: d0.toISOString().slice(0, 10), to: d1.toISOString().slice(0, 10)};
  }
  return {from: "2000-01-01", to: "2999-12-31"};
}
async function board(env, url, p) {
  const per = ["day", "week", "month", "all"].includes(url.searchParams.get("p")) ? url.searchParams.get("p") : "week";
  const ago = per === "all" ? 0 : Math.min(12, Math.max(0, parseInt(url.searchParams.get("ago")) || 0));
  const {from, to} = period(per, ago);
  const q = `SELECT t.player, pl.nick, SUM(t.pay - t.stake) AS profit, SUM(t.st = 'won') AS won, COUNT(*) AS n
    FROM tips t JOIN players pl ON pl.id = t.player WHERE t.st IN ('won', 'lost') AND t.day BETWEEN ? AND ?
    GROUP BY t.player ORDER BY profit DESC, won DESC, MIN(t.placed) ASC`;
  const all = (await env.DB.prepare(q).bind(from, to).all()).results;
  let rank = 0, last = null;
  const ranked = all.map((r, i) => { if (last === null || r.profit !== last) { rank = i + 1; last = r.profit; } return {rank, nick: r.nick, profit: r.profit, won: r.won, n: r.n, player: r.player}; });
  const mine = p ? ranked.find(r => r.player === p.id) : null;
  const strip = r => r && {rank: r.rank, nick: r.nick, profit: r.profit, won: r.won, n: r.n};
  const pending = await env.DB.prepare("SELECT COUNT(*) AS c FROM tips WHERE st = 'open' AND day BETWEEN ? AND ?").bind(from, to).first("c");
  return J({p: per, ago, from, to, players: ranked.length, open: pending, rows: ranked.slice(0, BOARD_SIZE).map(strip), me: strip(mine)}, 200, {"Cache-Control": "private, max-age=30"});
}

// Everyone playing: nicknames only (no balances, codes or dates), newest tipper first. Test nicknames left out.
async function players(env) {
  const q = `SELECT pl.nick FROM players pl LEFT JOIN tips t ON t.player = pl.id WHERE pl.nick_key NOT LIKE 'zzcheck%'
    GROUP BY pl.id ORDER BY COALESCE(MAX(t.placed), pl.created) DESC LIMIT 500`;
  const rows = (await env.DB.prepare(q).all()).results;
  const total = await env.DB.prepare("SELECT COUNT(*) AS c FROM players WHERE nick_key NOT LIKE 'zzcheck%'").first("c");
  return J({players: total, nicks: rows.map(r => r.nick)}, 200, {"Cache-Control": "public, max-age=60"});
}

// ---- requests
async function handle(req, env) {
  const url = new URL(req.url), path = url.pathname.replace(/\/+$/, "") || "/";
  if (path === "/" || path === "/health") return J({ok: true, game: "Bus Watch Prediction League (free points, no real money)"});
  // Paused (16 Dec 2026): while PAUSED is "1" in wrangler.toml the game takes no new players, predictions or daily points.
  // Only deleting your own account still works. See the repo's CLAUDE.md to switch it back on.
  if (env.PAUSED === "1" && !(path === "/me" && req.method === "DELETE")) return J({error: "The Prediction League is paused for now.", paused: true}, 503);
  if (path === "/join" && req.method === "POST") {
    let b; try { b = await req.json(); } catch (e) { return J({error: "Bad request."}, 400); }
    const nick = (b && b.nick || "").trim(), bad = nickProblem(nick);
    if (bad) return J({error: bad}, 400);
    const today = sydParts(new Date()).date, k = await sha(`${req.headers.get("CF-Connecting-IP") || "?"}|${today}|bw-tips`);
    const c = await env.DB.prepare("SELECT COUNT(*) AS c FROM joins WHERE k = ? AND day = ?").bind(k, today).first("c");
    if (c >= JOINS_PER_DAY) return J({error: "Too many new nicknames from here today. Try again tomorrow."}, 429);
    const tok = newToken();
    try {
      await env.DB.batch([
        env.DB.prepare("INSERT INTO players (nick, nick_key, token_hash, bal, top, created) VALUES (?, ?, ?, ?, ?, ?)").bind(nick, nick.toLowerCase(), await sha(tok), START, today, new Date().toISOString()),
        env.DB.prepare("INSERT INTO joins (k, day) VALUES (?, ?)").bind(k, today),
        env.DB.prepare("DELETE FROM joins WHERE day < ?").bind(addDays(today, -2)),
      ]);
    } catch (e) {
      if (/UNIQUE/i.test(String(e && e.message))) return J({error: "That nickname is taken. Pick another."}, 409);
      throw e;
    }
    const p = await env.DB.prepare("SELECT * FROM players WHERE nick_key = ?").bind(nick.toLowerCase()).first();
    return J({token: tok, ...(await me(env, p, `Welcome, ${nick}! You've got ${START} free Wheel Nuts to start.`))});
  }
  const p = await playerFrom(req, env);
  if (path === "/board" && req.method === "GET") return board(env, url, p);
  if (path === "/players" && req.method === "GET") return players(env);
  if (!p) return J({error: "Nickname not found on this device.", signedOut: true}, 401);
  if (path === "/me" && req.method === "GET") { const f = await topUp(env, p); return J(await me(env, p, f)); }
  if (path === "/me" && req.method === "DELETE") {
    await env.DB.batch([env.DB.prepare("DELETE FROM tips WHERE player = ?").bind(p.id), env.DB.prepare("DELETE FROM players WHERE id = ?").bind(p.id)]);
    return J({deleted: true});
  }
  if (path === "/tip" && req.method === "POST") return placeTip(req, env, p);
  return J({error: "Not found."}, 404);
}

export default {
  async fetch(req, env) {
    const h = cors(req, env);
    if (req.method === "OPTIONS") return new Response(null, {status: 204, headers: h});
    let res;
    try { res = await handle(req, env); }
    catch (e) { console.log("error", e && e.stack || e); res = J({error: "Something went wrong. Try again in a minute."}, 500); }
    for (const [a, b] of Object.entries(h)) res.headers.set(a, b);
    return res;
  },
  async scheduled(ev, env, ctx) { if (env.PAUSED === "1") return; ctx.waitUntil(settle(env).then(n => n && console.log("settled", n))); },
};
