var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// src/index.js
var START = 1e3;
var TOPUP = 100;
var MIN_STAKE = 10;
var MAX_OPEN = 20;
var LEAD = 900;
var BOARD_SIZE = 20;
var JOINS_PER_DAY = 10;
var WINDOWS = {
  day: { label: "Whole day", from: 0, to: 2880, open: 240, settle: 1710 },
  am: { label: "6\u20139am", from: 360, to: 540, open: 360, settle: 600 },
  mid: { label: "9am\u20134pm", from: 540, to: 960, open: 540, settle: 1020 },
  pm: { label: "4\u20137pm", from: 960, to: 1140, open: 960, settle: 1200 },
  eve: { label: "After 7pm", from: 1140, to: 2880, open: 1140, settle: 1710 }
};
var FMT = new Intl.DateTimeFormat("en-CA", { timeZone: "Australia/Sydney", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
var sydParts = /* @__PURE__ */ __name((d) => {
  const p = Object.fromEntries(FMT.formatToParts(d).map((x) => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, min: +p.hour % 24 * 60 + +p.minute };
}, "sydParts");
var eday = /* @__PURE__ */ __name((d) => Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)) / 864e5, "eday");
var abs = /* @__PURE__ */ __name((d, m) => eday(d) * 1440 + m, "abs");
var nowAbs = /* @__PURE__ */ __name((t = /* @__PURE__ */ new Date()) => {
  const n = sydParts(t);
  return abs(n.date, n.min);
}, "nowAbs");
var isoAbs = /* @__PURE__ */ __name((iso) => iso ? nowAbs(new Date(iso)) : 0, "isoAbs");
var dateOf = /* @__PURE__ */ __name((e) => new Date(e * 864e5).toISOString().slice(0, 10), "dateOf");
var addDays = /* @__PURE__ */ __name((d, n) => dateOf(eday(d) + n), "addDays");
var serviceDay = /* @__PURE__ */ __name((t = /* @__PURE__ */ new Date()) => dateOf(Math.floor((nowAbs(t) - 240) / 1440)), "serviceDay");
var closeAt = /* @__PURE__ */ __name((d, w) => abs(d, WINDOWS[w].open) - LEAD, "closeAt");
var settleAt = /* @__PURE__ */ __name((d, w) => abs(d, WINDOWS[w].settle), "settleAt");
var mins = /* @__PURE__ */ __name((s) => {
  const [h, m] = (s || "0:0").split(":");
  return +h * 60 + +m;
}, "mins");
function dayType(d, odds) {
  if ((odds.holidays || []).includes(d)) return "sun";
  const wd = new Date(eday(d) * 864e5).getUTCDay();
  return wd === 6 ? "sat" : wd === 0 ? "sun" : "wk";
}
__name(dayType, "dayType");
var RESERVED = ["admin", "moderator", "official", "keolis", "tfnsw", "transportnsw", "busswatch", "nbbuswatch", "buswatch", "anthropic", "claude", "support", "staff"];
var BAD = [
  "fuck",
  "fuk",
  "fck",
  "shit",
  "cunt",
  "dick",
  "cock",
  "pussy",
  "bitch",
  "slut",
  "whore",
  "fag",
  "nigg",
  "nigga",
  "retard",
  "rape",
  "rapist",
  "nazi",
  "hitler",
  "porn",
  "wank",
  "bastard",
  "twat",
  "penis",
  "vagina",
  "boob",
  "tits",
  "jizz",
  "dildo",
  "bollock",
  "bugger",
  "arse",
  "asshole",
  "anus",
  "pedo",
  "paedo",
  "molest",
  "kike",
  "spic",
  "chink",
  "coon",
  "tranny",
  "dyke",
  "abo",
  "boong",
  "gook",
  "wog",
  "poof",
  "kkk",
  "isis",
  "jihad",
  "rape",
  "spic",
  "coon",
  "anus",
  "kill",
  "arse",
  "nude",
  "boob",
  "isis",
  "kike",
  "poof",
  "murder",
  "suicide",
  "cum",
  "sex",
  "xxx",
  "horny",
  "nude",
  "naked",
  "milf",
  "bdsm",
  "fellat",
  "blowjob",
  "handjob",
  "clit",
  "scrot",
  "testicl"
];
var SHORT_BAD = /* @__PURE__ */ new Set(["ass", "tit", "fag", "cum", "sex", "xxx", "abo", "wog", "kkk", "rape", "spic", "coon", "anus", "kill", "arse", "nude", "boob", "isis", "kike", "poof"]);
var LEET = { "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g", "@": "a", "$": "s", "!": "i" };
function nickProblem(nick) {
  if (typeof nick !== "string") return "Pick a nickname.";
  if (!/^[A-Za-z0-9_]{3,15}$/.test(nick)) return "Use 3 to 15 letters, numbers or _ (no spaces).";
  if (!/[A-Za-z]/.test(nick)) return "Put at least one letter in it.";
  const low = nick.toLowerCase(), flat = low.replace(/[0-9@$!]/g, (c) => LEET[c] || c).replace(/_/g, "").replace(/(.)\1+/g, "$1");
  const parts = low.split(/[_0-9]+/).filter(Boolean);
  for (const w of BAD) {
    if (SHORT_BAD.has(w)) {
      if (parts.includes(w) || flat === w) return "Pick a different nickname.";
    } else if (flat.includes(w) || low.replace(/_/g, "").includes(w)) return "Pick a different nickname.";
  }
  if (RESERVED.some((r) => flat.includes(r) || low.includes(r))) return "That nickname is reserved. Pick another.";
  return null;
}
__name(nickProblem, "nickProblem");
var enc = new TextEncoder();
async function sha(s) {
  const b = await crypto.subtle.digest("SHA-256", enc.encode(s));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
}
__name(sha, "sha");
function newToken() {
  const b = crypto.getRandomValues(new Uint8Array(24));
  return btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
__name(newToken, "newToken");
function cors(req, env) {
  const o = req.headers.get("Origin") || "", ok = (env.ORIGINS || "").split(",").map((s) => s.trim()).filter(Boolean);
  const allow = ok.includes(o) || env.ALLOW_LOCAL === "1" && /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(o);
  return allow ? { "Access-Control-Allow-Origin": o, "Access-Control-Allow-Headers": "Authorization, Content-Type", "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS", "Access-Control-Max-Age": "86400", "Vary": "Origin" } : { "Vary": "Origin" };
}
__name(cors, "cors");
var J = /* @__PURE__ */ __name((obj, status = 200, h = {}) => new Response(JSON.stringify(obj), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...h } }), "J");
var memo = {};
async function site(env, path, ttl) {
  const m = memo[path];
  if (m && Date.now() - m.at < ttl) return m.v;
  const r = await fetch(`${env.SITE}/${path}?v=${Math.floor(Date.now() / ttl)}`, { cf: { cacheTtl: Math.floor(ttl / 1e3) } });
  if (!r.ok) throw new Error(`site ${path} ${r.status}`);
  const v = path.endsWith(".json") ? await r.json() : await r.text();
  memo[path] = { at: Date.now(), v };
  return v;
}
__name(site, "site");
var getOdds = /* @__PURE__ */ __name((env) => site(env, "data/tip_odds.json", 10 * 6e4), "getOdds");
async function playerFrom(req, env) {
  const a = req.headers.get("Authorization") || "", tok = a.startsWith("Bearer ") ? a.slice(7).trim() : "";
  if (!tok || tok.length > 64) return null;
  return env.DB.prepare("SELECT * FROM players WHERE token_hash = ?").bind(await sha(tok)).first();
}
__name(playerFrom, "playerFrom");
async function topUp(env, p) {
  const today = sydParts(/* @__PURE__ */ new Date()).date;
  if (p.top === today) return null;
  await env.DB.prepare("UPDATE players SET bal = bal + ?, top = ? WHERE id = ? AND top <> ?").bind(TOPUP, today, p.id, today).run();
  p.bal += TOPUP;
  p.top = today;
  return `Daily top-up: +${TOPUP} Wheel Nuts.`;
}
__name(topUp, "topUp");
var pub = /* @__PURE__ */ __name((t) => ({ id: t.id, day: t.day, w: t.w, kind: t.kind, route: t.route || void 0, line: t.line ?? void 0, side: t.side, odds: t.odds, stake: t.stake, st: t.st, n: t.n ?? void 0, pay: t.pay ?? void 0, at: t.placed }), "pub");
async function me(env, p, flash) {
  const [open, done, tally] = await env.DB.batch([
    env.DB.prepare("SELECT * FROM tips WHERE player = ? AND st = 'open' ORDER BY id").bind(p.id),
    env.DB.prepare("SELECT * FROM tips WHERE player = ? AND st <> 'open' ORDER BY id DESC LIMIT 12").bind(p.id),
    env.DB.prepare("SELECT SUM(st = 'won') AS won, SUM(st = 'lost') AS lost FROM tips WHERE player = ?").bind(p.id)
  ]);
  const t = tally.results[0] || {};
  return {
    nick: p.nick,
    bal: p.bal,
    won: t.won || 0,
    lost: t.lost || 0,
    best: p.best_gain != null ? { gain: p.best_gain, what: p.best_what } : null,
    open: open.results.map(pub),
    done: done.results.map(pub),
    flash: flash || null,
    start: START,
    topup: TOPUP
  };
}
__name(me, "me");
function lineTxt(line, side) {
  return side === "over" ? `${Math.ceil(line)} or more cancelled` : `${Math.floor(line)} or fewer cancelled`;
}
__name(lineTxt, "lineTxt");
function label(t) {
  const dt = new Date(eday(t.day) * 864e5), when = `${WINDOWS[t.w].label} ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][dt.getUTCDay()]} ${dt.getUTCDate()} ${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][dt.getUTCMonth()]}`;
  return t.kind === "net" ? `Whole network: ${lineTxt(t.line, t.side)} (${when})` : `Route ${t.route}: ${t.side === "yes" ? "1 or more trips cancelled" : "no trips cancelled"} (${when})`;
}
__name(label, "label");
async function placeTip(req, env, p) {
  let b;
  try {
    b = await req.json();
  } catch (e) {
    return J({ error: "Bad request." }, 400);
  }
  const { day, w, kind, route, side } = b || {}, stake = Math.floor(+b?.stake || 0);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day || "") || !WINDOWS[w] || !["net", "route"].includes(kind)) return J({ error: "Bad request." }, 400);
  const now = nowAbs(), sd = serviceDay();
  if (eday(day) > eday(sd) + 3) return J({ error: "Tips for that day aren't open yet." }, 409);
  if (eday(day) < eday(sd) || closeAt(day, w) <= now) return J({ error: "Tips for that slot have closed." }, 409);
  const odds = await getOdds(env), ty = odds.types && odds.types[dayType(day, odds)];
  if (!ty) return J({ error: "No odds for that day yet." }, 409);
  let tip;
  if (kind === "net") {
    const n = ty.net && ty.net[w];
    if (!n || !["over", "under"].includes(side)) return J({ error: "Bad request." }, 400);
    tip = { kind, route: null, line: n.line, side, odds: n[side] };
  } else {
    const r = ty.routes && typeof route === "string" && ty.routes[route] && ty.routes[route][w];
    if (!r || !["yes", "no"].includes(side)) return J({ error: "That route isn't open for tips in that slot." }, 409);
    tip = { kind, route, line: null, side, odds: r[side] };
  }
  if (b.odds != null && Math.abs(+b.odds - tip.odds) > 4e-3 || b.line != null && tip.line != null && +b.line !== tip.line)
    return J({ error: "The odds just changed. Check them and try again.", changed: true }, 409);
  const flash = await topUp(env, p);
  if (stake < MIN_STAKE || stake > p.bal) return J({ error: `Stake between ${MIN_STAKE} and ${p.bal}.` }, 409);
  const open = await env.DB.prepare("SELECT COUNT(*) AS c FROM tips WHERE player = ? AND st = 'open'").bind(p.id).first("c");
  if (open >= MAX_OPEN) return J({ error: `You've got ${MAX_OPEN} tips open, the most at once.` }, 409);
  const [upd] = await env.DB.batch([
    env.DB.prepare("UPDATE players SET bal = bal - ? WHERE id = ? AND bal >= ?").bind(stake, p.id, stake),
    env.DB.prepare("INSERT INTO tips (player, placed, day, w, kind, route, line, side, odds, stake) SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ? WHERE changes() = 1").bind(p.id, (/* @__PURE__ */ new Date()).toISOString(), day, w, tip.kind, tip.route, tip.line, tip.side, tip.odds, stake)
  ]);
  if (!upd.meta.changes) return J({ error: "Not enough Wheel Nuts for that stake." }, 409);
  p.bal -= stake;
  return J(await me(env, p, `Tip placed: ${label({ ...tip, day, w })}.${flash ? " " + flash : ""}`));
}
__name(placeTip, "placeTip");
async function settle(env) {
  const now = nowAbs(), cands = (await env.DB.prepare("SELECT * FROM tips WHERE st = 'open' AND day <= ?").bind(serviceDay()).all()).results;
  const due = cands.filter((t) => now >= settleAt(t.day, t.w));
  if (!due.length) return 0;
  const [sum, csv] = await Promise.all([site(env, "data/summary.json", 4 * 6e4), site(env, "data/cancellations.csv", 4 * 6e4)]);
  const upd = isoAbs(sum.updated), days = new Set(due.map((t) => t.day));
  const [h, ...ls] = csv.trim().split(/\r?\n/), k = h.split(",").map((x) => x.trim());
  const ix = /* @__PURE__ */ __name((n) => k.indexOf(n), "ix"), iD = ix("service_date"), iR = ix("route"), iT = ix("start_time"), iS = ix("school"), iX = ix("reinstated");
  const rows = [];
  for (const l of ls) {
    const d = l.slice(0, 10);
    if (!days.has(d)) continue;
    const v = l.trim().split(",");
    if ((v[iS] || "").trim() || (v[iX] || "").trim()) continue;
    rows.push({ d: v[iD], r: v[iR], m: mins(v[iT]) });
  }
  const groups = [], stamp = (/* @__PURE__ */ new Date()).toISOString();
  for (const t of due) {
    const day = (sum.daily || []).find((x) => x.date === t.day), caught = upd >= settleAt(t.day, t.w), W = WINDOWS[t.w];
    if (caught && day && day.scheduled > 0) {
      const n = rows.filter((r) => r.d === t.day && r.m >= W.from && r.m < W.to && (t.kind !== "route" || r.r === t.route)).length;
      const win = t.kind === "net" ? t.side === "over" ? n > t.line : n < t.line : t.side === "yes" ? n >= 1 : n === 0;
      const pay = win ? Math.round(t.stake * t.odds) : 0, g = [];
      g.push(env.DB.prepare("UPDATE tips SET st = ?, n = ?, pay = ?, settled = ? WHERE id = ? AND st = 'open'").bind(win ? "won" : "lost", n, pay, stamp, t.id));
      if (win) {
        g.push(env.DB.prepare("UPDATE players SET bal = bal + ? WHERE id = ? AND changes() = 1").bind(pay, t.player));
        g.push(env.DB.prepare("UPDATE players SET best_gain = ?, best_what = ? WHERE id = ? AND (best_gain IS NULL OR best_gain < ?)").bind(pay - t.stake, label(t), t.player, pay - t.stake));
      }
      groups.push(g);
    } else if (caught && (!day || !day.scheduled) || now > settleAt(t.day, t.w) + 3 * 1440) {
      groups.push([
        // no data for that day: stake handed back
        env.DB.prepare("UPDATE tips SET st = 'void', pay = stake, settled = ? WHERE id = ? AND st = 'open'").bind(stamp, t.id),
        env.DB.prepare("UPDATE players SET bal = bal + ? WHERE id = ? AND changes() = 1").bind(t.stake, t.player)
      ]);
    }
  }
  for (const g of groups) await env.DB.batch(g);
  return groups.length;
}
__name(settle, "settle");
function period(p, ago) {
  const sd = serviceDay();
  if (p === "day") {
    const d = addDays(sd, -ago);
    return { from: d, to: d };
  }
  if (p === "week") {
    const wd = (new Date(eday(sd) * 864e5).getUTCDay() + 6) % 7, mon = addDays(sd, -wd - 7 * ago);
    return { from: mon, to: addDays(mon, 6) };
  }
  if (p === "month") {
    const y = +sd.slice(0, 4), m = +sd.slice(5, 7) - 1 - ago, d0 = new Date(Date.UTC(y, m, 1)), d1 = new Date(Date.UTC(y, m + 1, 0));
    return { from: d0.toISOString().slice(0, 10), to: d1.toISOString().slice(0, 10) };
  }
  return { from: "2000-01-01", to: "2999-12-31" };
}
__name(period, "period");
async function board(env, url, p) {
  const per = ["day", "week", "month", "all"].includes(url.searchParams.get("p")) ? url.searchParams.get("p") : "week";
  const ago = per === "all" ? 0 : Math.min(12, Math.max(0, parseInt(url.searchParams.get("ago")) || 0));
  const { from, to } = period(per, ago);
  const q = `SELECT t.player, pl.nick, SUM(t.pay - t.stake) AS profit, SUM(t.st = 'won') AS won, COUNT(*) AS n
    FROM tips t JOIN players pl ON pl.id = t.player WHERE t.st IN ('won', 'lost') AND t.day BETWEEN ? AND ?
    GROUP BY t.player ORDER BY profit DESC, won DESC, MIN(t.placed) ASC`;
  const all = (await env.DB.prepare(q).bind(from, to).all()).results;
  let rank = 0, last = null;
  const ranked = all.map((r, i) => {
    if (last === null || r.profit !== last) {
      rank = i + 1;
      last = r.profit;
    }
    return { rank, nick: r.nick, profit: r.profit, won: r.won, n: r.n, player: r.player };
  });
  const mine = p ? ranked.find((r) => r.player === p.id) : null;
  const strip = /* @__PURE__ */ __name((r) => r && { rank: r.rank, nick: r.nick, profit: r.profit, won: r.won, n: r.n }, "strip");
  const pending = await env.DB.prepare("SELECT COUNT(*) AS c FROM tips WHERE st = 'open' AND day BETWEEN ? AND ?").bind(from, to).first("c");
  return J({ p: per, ago, from, to, players: ranked.length, open: pending, rows: ranked.slice(0, BOARD_SIZE).map(strip), me: strip(mine) }, 200, { "Cache-Control": "private, max-age=30" });
}
__name(board, "board");
async function handle(req, env) {
  const url = new URL(req.url), path = url.pathname.replace(/\/+$/, "") || "/";
  if (path === "/" || path === "/health") return J({ ok: true, game: "Bus Watch tipping (free points, no real money)" });
  if (path === "/join" && req.method === "POST") {
    let b;
    try {
      b = await req.json();
    } catch (e) {
      return J({ error: "Bad request." }, 400);
    }
    const nick = (b && b.nick || "").trim(), bad = nickProblem(nick);
    if (bad) return J({ error: bad }, 400);
    const today = sydParts(/* @__PURE__ */ new Date()).date, k = await sha(`${req.headers.get("CF-Connecting-IP") || "?"}|${today}|bw-tips`);
    const c = await env.DB.prepare("SELECT COUNT(*) AS c FROM joins WHERE k = ? AND day = ?").bind(k, today).first("c");
    if (c >= JOINS_PER_DAY) return J({ error: "Too many new nicknames from here today. Try again tomorrow." }, 429);
    const tok = newToken();
    try {
      await env.DB.batch([
        env.DB.prepare("INSERT INTO players (nick, nick_key, token_hash, bal, top, created) VALUES (?, ?, ?, ?, ?, ?)").bind(nick, nick.toLowerCase(), await sha(tok), START, today, (/* @__PURE__ */ new Date()).toISOString()),
        env.DB.prepare("INSERT INTO joins (k, day) VALUES (?, ?)").bind(k, today),
        env.DB.prepare("DELETE FROM joins WHERE day < ?").bind(addDays(today, -2))
      ]);
    } catch (e) {
      if (/UNIQUE/i.test(String(e && e.message))) return J({ error: "That nickname is taken. Pick another." }, 409);
      throw e;
    }
    const p2 = await env.DB.prepare("SELECT * FROM players WHERE nick_key = ?").bind(nick.toLowerCase()).first();
    return J({ token: tok, ...await me(env, p2, `Welcome, ${nick}! You've got ${START} free Wheel Nuts to start.`) });
  }
  const p = await playerFrom(req, env);
  if (path === "/board" && req.method === "GET") return board(env, url, p);
  if (!p) return J({ error: "Nickname not found on this device.", signedOut: true }, 401);
  if (path === "/me" && req.method === "GET") {
    const f = await topUp(env, p);
    return J(await me(env, p, f));
  }
  if (path === "/me" && req.method === "DELETE") {
    await env.DB.batch([env.DB.prepare("DELETE FROM tips WHERE player = ?").bind(p.id), env.DB.prepare("DELETE FROM players WHERE id = ?").bind(p.id)]);
    return J({ deleted: true });
  }
  if (path === "/tip" && req.method === "POST") return placeTip(req, env, p);
  return J({ error: "Not found." }, 404);
}
__name(handle, "handle");
var src_default = {
  async fetch(req, env) {
    const h = cors(req, env);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: h });
    let res;
    try {
      res = await handle(req, env);
    } catch (e) {
      console.log("error", e && e.stack || e);
      res = J({ error: "Something went wrong. Try again in a minute." }, 500);
    }
    for (const [a, b] of Object.entries(h)) res.headers.set(a, b);
    return res;
  },
  async scheduled(ev, env, ctx) {
    ctx.waitUntil(settle(env).then((n) => n && console.log("settled", n)));
  }
};

// ../../../../tmp/wr/node_modules/wrangler/templates/middleware/middleware-ensure-req-body-drained.ts
var drainBody = /* @__PURE__ */ __name(async (request, env, _ctx, middlewareCtx) => {
  try {
    return await middlewareCtx.next(request, env);
  } finally {
    try {
      if (request.body !== null && !request.bodyUsed) {
        const reader = request.body.getReader();
        while (!(await reader.read()).done) {
        }
      }
    } catch (e) {
      console.error("Failed to drain the unused request body.", e);
    }
  }
}, "drainBody");
var middleware_ensure_req_body_drained_default = drainBody;

// ../../../../tmp/wr/node_modules/wrangler/templates/middleware/middleware-scheduled.ts
var scheduled = /* @__PURE__ */ __name(async (request, env, _ctx, middlewareCtx) => {
  const url = new URL(request.url);
  if (url.pathname === "/__scheduled") {
    const cron = url.searchParams.get("cron") ?? "";
    await middlewareCtx.dispatch("scheduled", { cron });
    return new Response("Ran scheduled event");
  }
  const resp = await middlewareCtx.next(request, env);
  if (request.headers.get("referer")?.endsWith("/__scheduled") && url.pathname === "/favicon.ico" && resp.status === 500) {
    return new Response(null, { status: 404 });
  }
  return resp;
}, "scheduled");
var middleware_scheduled_default = scheduled;

// ../../../../tmp/wr/node_modules/wrangler/templates/middleware/middleware-miniflare3-json-error.ts
function reduceError(e) {
  return {
    name: e?.name,
    message: e?.message ?? String(e),
    stack: e?.stack,
    cause: e?.cause === void 0 ? void 0 : reduceError(e.cause)
  };
}
__name(reduceError, "reduceError");
var jsonError = /* @__PURE__ */ __name(async (request, env, _ctx, middlewareCtx) => {
  try {
    return await middlewareCtx.next(request, env);
  } catch (e) {
    const error = reduceError(e);
    const body = JSON.stringify(error);
    const headers = {
      "Content-Type": "application/json",
      "MF-Experimental-Error-Stack": "true"
    };
    const encoded = encodeURIComponent(body);
    if (encoded.length <= 8192) {
      headers["MF-Experimental-Error-Stack-Payload"] = encoded;
    }
    return new Response(body, { status: 500, headers });
  }
}, "jsonError");
var middleware_miniflare3_json_error_default = jsonError;

// .wrangler/tmp/bundle-hCZLRt/middleware-insertion-facade.js
var __INTERNAL_WRANGLER_MIDDLEWARE__ = [
  middleware_ensure_req_body_drained_default,
  middleware_scheduled_default,
  middleware_miniflare3_json_error_default
];
var middleware_insertion_facade_default = src_default;

// ../../../../tmp/wr/node_modules/wrangler/templates/middleware/common.ts
var __facade_middleware__ = [];
function __facade_register__(...args) {
  __facade_middleware__.push(...args.flat());
}
__name(__facade_register__, "__facade_register__");
function __facade_invokeChain__(request, env, ctx, dispatch, middlewareChain) {
  const [head, ...tail] = middlewareChain;
  const middlewareCtx = {
    dispatch,
    next(newRequest, newEnv) {
      return __facade_invokeChain__(newRequest, newEnv, ctx, dispatch, tail);
    }
  };
  return head(request, env, ctx, middlewareCtx);
}
__name(__facade_invokeChain__, "__facade_invokeChain__");
function __facade_invoke__(request, env, ctx, dispatch, finalMiddleware) {
  return __facade_invokeChain__(request, env, ctx, dispatch, [
    ...__facade_middleware__,
    finalMiddleware
  ]);
}
__name(__facade_invoke__, "__facade_invoke__");

// .wrangler/tmp/bundle-hCZLRt/middleware-loader.entry.ts
var __Facade_ScheduledController__ = class ___Facade_ScheduledController__ {
  constructor(scheduledTime, cron, noRetry) {
    this.scheduledTime = scheduledTime;
    this.cron = cron;
    this.#noRetry = noRetry;
  }
  scheduledTime;
  cron;
  static {
    __name(this, "__Facade_ScheduledController__");
  }
  #noRetry;
  noRetry() {
    if (!(this instanceof ___Facade_ScheduledController__)) {
      throw new TypeError("Illegal invocation");
    }
    this.#noRetry();
  }
};
function wrapExportedHandler(worker) {
  if (__INTERNAL_WRANGLER_MIDDLEWARE__ === void 0 || __INTERNAL_WRANGLER_MIDDLEWARE__.length === 0) {
    return worker;
  }
  for (const middleware of __INTERNAL_WRANGLER_MIDDLEWARE__) {
    __facade_register__(middleware);
  }
  const fetchDispatcher = /* @__PURE__ */ __name(function(request, env, ctx) {
    if (worker.fetch === void 0) {
      throw new Error("Handler does not export a fetch() function.");
    }
    return worker.fetch(request, env, ctx);
  }, "fetchDispatcher");
  return {
    ...worker,
    fetch(request, env, ctx) {
      const dispatcher = /* @__PURE__ */ __name(function(type, init) {
        if (type === "scheduled" && worker.scheduled !== void 0) {
          const controller = new __Facade_ScheduledController__(
            Date.now(),
            init.cron ?? "",
            () => {
            }
          );
          return worker.scheduled(controller, env, ctx);
        }
      }, "dispatcher");
      return __facade_invoke__(request, env, ctx, dispatcher, fetchDispatcher);
    }
  };
}
__name(wrapExportedHandler, "wrapExportedHandler");
function wrapWorkerEntrypoint(klass) {
  if (__INTERNAL_WRANGLER_MIDDLEWARE__ === void 0 || __INTERNAL_WRANGLER_MIDDLEWARE__.length === 0) {
    return klass;
  }
  for (const middleware of __INTERNAL_WRANGLER_MIDDLEWARE__) {
    __facade_register__(middleware);
  }
  return class extends klass {
    #fetchDispatcher = /* @__PURE__ */ __name((request, env, ctx) => {
      this.env = env;
      this.ctx = ctx;
      if (super.fetch === void 0) {
        throw new Error("Entrypoint class does not define a fetch() function.");
      }
      return super.fetch(request);
    }, "#fetchDispatcher");
    #dispatcher = /* @__PURE__ */ __name((type, init) => {
      if (type === "scheduled" && super.scheduled !== void 0) {
        const controller = new __Facade_ScheduledController__(
          Date.now(),
          init.cron ?? "",
          () => {
          }
        );
        return super.scheduled(controller);
      }
    }, "#dispatcher");
    fetch(request) {
      return __facade_invoke__(
        request,
        this.env,
        this.ctx,
        this.#dispatcher,
        this.#fetchDispatcher
      );
    }
  };
}
__name(wrapWorkerEntrypoint, "wrapWorkerEntrypoint");
var WRAPPED_ENTRY;
if (typeof middleware_insertion_facade_default === "object") {
  WRAPPED_ENTRY = wrapExportedHandler(middleware_insertion_facade_default);
} else if (typeof middleware_insertion_facade_default === "function") {
  WRAPPED_ENTRY = wrapWorkerEntrypoint(middleware_insertion_facade_default);
}
var middleware_loader_entry_default = WRAPPED_ENTRY;
export {
  __INTERNAL_WRANGLER_MIDDLEWARE__,
  middleware_loader_entry_default as default
};
//# sourceMappingURL=index.js.map
