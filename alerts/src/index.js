// Northern Beaches Bus Watch: cancellation alerts server (Cloudflare Worker + D1), 17 Dec 2026.
//
// Riders turn on alerts on the site. Their browser gives us a push address and two keys; we keep those plus
// the buses they saved ("My buses"). Every 3 minutes we read the site's data/live.json and, if one of their
// buses has been cancelled, send a phone notification. Nothing else about the rider is stored.
//
// Web push is done here by hand with WebCrypto (no libraries): RFC 8291 message encryption (aes128gcm)
// and RFC 8292 VAPID sign-in. The VAPID key pair is made on first use and kept in the D1 config table.

const MAX_BUSES = 8, MATCH_MIN = 10, MAX_SENDS = 30, KEEP_SEEN_DAYS = 120;
const PUSH_HOSTS = [/^fcm\.googleapis\.com$/, /^(updates\.)?push\.services\.mozilla\.com$/, /^web\.push\.apple\.com$/,
  /^[a-z0-9-]+\.push\.apple\.com$/, /^[a-z0-9-]+\.notify\.windows\.com$/, /^android\.googleapis\.com$/];
const enc = new TextEncoder();

// ---------------------------------------------------------------- small helpers
const b64u = buf => { let s = ""; for (const b of new Uint8Array(buf)) s += String.fromCharCode(b); return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
const unb64u = str => { const s = atob(str.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - str.length % 4) % 4)); const out = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i); return out; };
const cat = (...parts) => { const n = parts.reduce((a, p) => a + p.length, 0), out = new Uint8Array(n); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out; };
const FMT = new Intl.DateTimeFormat("en-CA", {timeZone: "Australia/Sydney", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23"});
const sydNow = (d = new Date()) => { const p = Object.fromEntries(FMT.formatToParts(d).map(x => [x.type, x.value])); return {date: `${p.year}-${p.month}-${p.day}`, h: +p.hour % 24, m: +p.minute}; };
const addDays = (d, n) => new Date(Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)) + n * 864e5).toISOString().slice(0, 10);
const serviceDay = () => { const n = sydNow(); return n.h < 4 ? addDays(n.date, -1) : n.date; };   // before 4am counts as the day before, like the site
const dowOf = d => (new Date(Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10))).getUTCDay() + 6) % 7;   // Mon=0 … Sun=6
const hm = t => { const m = /^(\d{1,2}):(\d{2})/.exec(t || ""); return m ? +m[1] * 60 + +m[2] : null; };
const tmin = t => { let m = hm(t); if (m != null && m < 240) m += 1440; return m; };   // service-day minutes (a 12:30am bus belongs to the night before)
const fmtT = m => { const h = Math.floor(m / 60) % 24; return `${(h % 12) || 12}:${String(m % 60).padStart(2, "0")}${h < 12 ? "am" : "pm"}`; };
const iso = () => new Date().toISOString();

// ---------------------------------------------------------------- web push
async function vapidKeys(env) {
  let row = await env.DB.prepare("SELECT v FROM config WHERE k = 'vapid'").first();
  if (!row) {
    const kp = await crypto.subtle.generateKey({name: "ECDSA", namedCurve: "P-256"}, true, ["sign", "verify"]);
    const jwk = await crypto.subtle.exportKey("jwk", kp.privateKey);
    const pub = b64u(await crypto.subtle.exportKey("raw", kp.publicKey));
    await env.DB.prepare("INSERT OR IGNORE INTO config (k, v) VALUES ('vapid', ?)").bind(JSON.stringify({jwk, pub})).run();
    row = await env.DB.prepare("SELECT v FROM config WHERE k = 'vapid'").first();   // another request may have won the race
  }
  const {jwk, pub} = JSON.parse(row.v);
  const key = await crypto.subtle.importKey("jwk", jwk, {name: "ECDSA", namedCurve: "P-256"}, false, ["sign"]);
  return {key, pub, jwts: {}};
}

async function vapidHeader(vk, endpoint, site) {
  const aud = new URL(endpoint).origin;
  if (!vk.jwts[aud]) {
    const head = b64u(enc.encode(JSON.stringify({typ: "JWT", alg: "ES256"})));
    const body = b64u(enc.encode(JSON.stringify({aud, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: site + "/"})));
    const sig = await crypto.subtle.sign({name: "ECDSA", hash: "SHA-256"}, vk.key, enc.encode(`${head}.${body}`));
    vk.jwts[aud] = `vapid t=${head}.${body}.${b64u(sig)}, k=${vk.pub}`;
  }
  return vk.jwts[aud];
}

const hkdf = async (salt, ikm, info, len) => new Uint8Array(await crypto.subtle.deriveBits(
  {name: "HKDF", hash: "SHA-256", salt, info}, await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]), len * 8));

// RFC 8291: encrypt one message for one browser. Returns the request body.
export async function encryptPush(p256dh, authSecret, payload, salt = crypto.getRandomValues(new Uint8Array(16)), asKeys = null) {
  const uaPublic = unb64u(p256dh), auth = unb64u(authSecret);
  const as = asKeys || await crypto.subtle.generateKey({name: "ECDH", namedCurve: "P-256"}, true, ["deriveBits"]);
  const asPublic = new Uint8Array(await crypto.subtle.exportKey("raw", as.publicKey));
  const uaKey = await crypto.subtle.importKey("raw", uaPublic, {name: "ECDH", namedCurve: "P-256"}, false, []);
  const shared = new Uint8Array(await crypto.subtle.deriveBits({name: "ECDH", public: uaKey}, as.privateKey, 256));
  const ikm = await hkdf(auth, shared, cat(enc.encode("WebPush: info\0"), uaPublic, asPublic), 32);
  const cek = await hkdf(salt, ikm, enc.encode("Content-Encoding: aes128gcm\0"), 16);
  const nonce = await hkdf(salt, ikm, enc.encode("Content-Encoding: nonce\0"), 12);
  const aes = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  const ct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv: nonce}, aes, cat(enc.encode(payload), new Uint8Array([2]))));
  const rs = new Uint8Array([0, 0, 16, 0]);   // record size 4096
  return cat(salt, rs, new Uint8Array([asPublic.length]), asPublic, ct);
}

async function sendPush(env, vk, sub, msg) {
  const body = await encryptPush(sub.p256dh, sub.auth, JSON.stringify(msg));
  try {
    const r = await fetch(sub.endpoint, {method: "POST", body, headers: {
      "Authorization": await vapidHeader(vk, sub.endpoint, env.SITE), "Content-Encoding": "aes128gcm",
      "Content-Type": "application/octet-stream", "TTL": String(msg.ttl || 6 * 3600), "Urgency": "high"}});
    if (r.status === 404 || r.status === 410) {   // the phone turned alerts off or the browser dropped them
      await env.DB.prepare("DELETE FROM subs WHERE id = ?").bind(sub.id).run();
      return "gone";
    }
    if (!r.ok) console.log("push failed", r.status, (await r.text()).slice(0, 200));
    return r.ok ? "ok" : "fail";
  } catch (e) { console.log("push error", String(e)); return "fail"; }
}

// ---------------------------------------------------------------- sign-ups from the site
function cleanBuses(list) {
  if (!Array.isArray(list)) return null;
  const out = [];
  for (const b of list.slice(0, MAX_BUSES)) {
    if (!b || typeof b.route !== "string" || !/^[A-Za-z0-9]{1,6}$/.test(b.route)) continue;
    const dir = typeof b.dir === "string" ? b.dir.slice(0, 80) : "";
    const time = typeof b.time === "string" && /^\d{1,2}:\d{2}$/.test(b.time) ? b.time : "";
    const days = Array.isArray(b.days) ? [...new Set(b.days.filter(d => Number.isInteger(d) && d >= 0 && d <= 6))].sort() : [];
    const o = {route: b.route, dir, time, days: days.length ? days : [0, 1, 2, 3, 4, 5, 6]};
    // Optional "Your stop" (18 Dec 2026): time stays the trip's start time (what we match on); off = minutes from the
    // first stop to their stop, so messages can give the time the bus reaches them. from = the trip's first stop.
    if (time && typeof b.stop === "string" && b.stop.trim() && Number.isInteger(b.off) && b.off >= 0 && b.off <= 240) { o.stop = b.stop.trim().slice(0, 80); o.off = b.off; }
    if (time && typeof b.from === "string" && b.from.trim()) o.from = b.from.trim().slice(0, 80);
    out.push(o);
  }
  return out;
}
function cleanSub(s, env) {
  if (!s || typeof s.endpoint !== "string" || s.endpoint.length > 1000 || !s.keys) return null;
  let u; try { u = new URL(s.endpoint); } catch (e) { return null; }
  if (env.DEV !== "1" && (u.protocol !== "https:" || !PUSH_HOSTS.some(re => re.test(u.hostname)))) return null;
  const {p256dh, auth} = s.keys;
  if (typeof p256dh !== "string" || typeof auth !== "string" || !/^[A-Za-z0-9_-]{80,100}=*$/.test(p256dh) || !/^[A-Za-z0-9_-]{16,32}=*$/.test(auth)) return null;
  return {endpoint: s.endpoint, p256dh: p256dh.replace(/=+$/, ""), auth: auth.replace(/=+$/, "")};
}
// Where a tapped alert opens: that bus on the site's My bus view (22 Dec 2026)
const openUrl = (env, route, dir, m) => `${env.SITE}/#alert=${encodeURIComponent(route)}|${encodeURIComponent(dir || "")}|${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const busLine = b => `${b.time ? fmtT(tmin(b.time) + (b.stop ? b.off || 0 : 0)) + " " : ""}${b.route}${b.dir ? " to " + b.dir : ""}${b.stop ? " at " + b.stop : ""}`;

async function handle(req, env) {
  const url = new URL(req.url), path = url.pathname.replace(/\/+$/, "") || "/";
  const origins = (env.ORIGINS || "").split(",").map(s => s.trim());
  const origin = req.headers.get("Origin") || "";
  const cors = {"Access-Control-Allow-Origin": origins.includes(origin) ? origin : origins[0], "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "86400", "Vary": "Origin"};
  const json = (o, status = 200) => new Response(JSON.stringify(o), {status, headers: {...cors, "Content-Type": "application/json", "Cache-Control": "no-store"}});
  if (req.method === "OPTIONS") return new Response(null, {status: 204, headers: cors});
  if (req.method === "POST" && origin && !origins.includes(origin) && env.DEV !== "1") return json({error: "Not allowed from this site"}, 403);

  if (path === "/health") {
    const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM subs").first();
    const last = await env.DB.prepare("SELECT v FROM config WHERE k = 'last_check'").first();
    return json({ok: true, paused: env.PAUSED === "1", signups: n ? n.n : 0, last_check: last ? JSON.parse(last.v) : null});
  }
  if (path === "/key" && req.method === "GET") return json({key: (await vapidKeys(env)).pub});

  if (req.method !== "POST") return json({error: "Not found"}, 404);
  let b; try { b = await req.json(); } catch (e) { return json({error: "Bad request"}, 400); }
  const sub = cleanSub(b && b.sub, env);
  if (!sub) return json({error: "That browser's alert details didn't look right"}, 400);

  if (path === "/unsub") {
    await env.DB.prepare("DELETE FROM subs WHERE endpoint = ?").bind(sub.endpoint).run();
    return json({ok: true});
  }
  if (path === "/sub") {
    const buses = cleanBuses(b.buses);
    if (!buses) return json({error: "Bad bus list"}, 400);
    const now = iso();
    await env.DB.prepare(`INSERT INTO subs (endpoint, p256dh, auth, buses, created, seen) VALUES (?, ?, ?, ?, ?, ?)
      ON CONFLICT(endpoint) DO UPDATE SET p256dh = excluded.p256dh, auth = excluded.auth, buses = excluded.buses, seen = excluded.seen`)
      .bind(sub.endpoint, sub.p256dh, sub.auth, JSON.stringify(buses), now, now).run();
    const timed = buses.filter(x => x.time).length;
    let sent = null;
    if (b.hello) {
      const row = await env.DB.prepare("SELECT id, endpoint, p256dh, auth FROM subs WHERE endpoint = ?").bind(sub.endpoint).first();
      sent = await sendPush(env, await vapidKeys(env), row, {title: "Bus Watch alerts are on", kind: "hello",
        body: timed ? `We'll let you know if ${timed === 1 ? "your bus is" : `any of your ${timed} buses are`} cancelled.` : "Add a bus with a set time and we'll let you know if it's cancelled.",
        url: env.SITE + "/#next", tag: "hello", ttl: 600});
    }
    return json({ok: true, buses: buses.length, timed, sent});
  }
  if (path === "/test") {
    const row = await env.DB.prepare("SELECT id, endpoint, p256dh, auth, buses, last_test FROM subs WHERE endpoint = ?").bind(sub.endpoint).first();
    if (!row) return json({error: "Alerts aren't on for this phone yet"}, 404);
    if (row.last_test && Date.now() - Date.parse(row.last_test) < 60e3) return json({error: "Give it a minute before the next test"}, 429);
    await env.DB.prepare("UPDATE subs SET last_test = ? WHERE id = ?").bind(iso(), row.id).run();
    const first = (JSON.parse(row.buses) || []).find(x => x.time);
    const sent = await sendPush(env, await vapidKeys(env), row, {title: "Test alert from Bus Watch", kind: "test",
      body: first ? `This is what you'll see if your ${busLine(first)} is cancelled. Nothing's been cancelled.` : "Alerts are working on this phone.",
      url: env.SITE + "/#next", tag: "test", ttl: 600});
    return json({ok: sent === "ok", sent});
  }
  return json({error: "Not found"}, 404);
}

// ---------------------------------------------------------------- the 3-minute check
async function check(env) {
  if (env.PAUSED === "1") return {skipped: "paused"};
  const r = await fetch(`${env.SITE}/data/live.json?t=${Date.now()}`, {cf: {cacheTtl: 0}, headers: {"Cache-Control": "no-cache"}});
  if (!r.ok) return {skipped: "live.json " + r.status};
  const live = await r.json();
  const day = serviceDay();
  const stamp = {at: iso(), data: live.updated || null};
  if (live.date !== day) {   // data from yesterday: wait for today's
    await env.DB.prepare("INSERT OR REPLACE INTO config (k, v) VALUES ('last_check', ?)").bind(JSON.stringify({...stamp, note: "old data"})).run();
    return {skipped: "old data"};
  }
  const n = sydNow(), nowM = n.h * 60 + n.m + (n.h < 4 ? 1440 : 0), dow = dowOf(day);
  // Trips taken off for a planned event / road closure (live.planned_trips, 22 Dec 2026) aren't in the figures but
  // still aren't running, so riders are warned about them too, and they never trigger a false "back on".
  const notRunning = [...(live.trips || []), ...(live.planned_trips || [])];
  const cancelled = notRunning.filter(t => t.trip_id && t.route && t.start_time && !/^\d+n$/i.test(t.route) && t.school !== "yes").map(t => ({...t, m: tmin(t.start_time)}))
    .filter(t => t.m != null && t.m >= nowM - 150);   // buses still to reach someone's stop (checked per rider below)
  const routes = new Set(cancelled.map(t => t.route));
  const allCx = new Set(notRunning.map(t => t.trip_id));   // everything cancelled today, due or not
  let sends = 0, backs = 0, gone = 0, fails = 0;
  const rows = ((await env.DB.prepare("SELECT sub, trip, info, gone_seen, back_at FROM sent WHERE day = ?").bind(day).all()).results || []);
  const sentRow = new Map(rows.map(x => [`${x.sub}|${x.trip}`, x]));
  // Is anything to do? A new cancellation on a saved route, or a bus we warned about that's dropped off the list.
  const maybeBack = rows.filter(x => !x.back_at && x.info && !allCx.has(x.trip));
  if (routes.size || maybeBack.length || rows.some(x => x.gone_seen && allCx.has(x.trip))) {
    const subs = (await env.DB.prepare("SELECT id, endpoint, p256dh, auth, buses FROM subs").all()).results || [];
    const subById = new Map(subs.map(x => [x.id, x]));
    let vk = null;
    const push = async (s, msg) => { vk = vk || await vapidKeys(env); return sendPush(env, vk, s, msg); };

    // 1. New cancellations (or a bus cancelled again after being put back on)
    outer: for (const s of routes.size ? subs : []) {
      let buses; try { buses = JSON.parse(s.buses); } catch (e) { continue; }
      for (const b of buses) {
        if (!b.time || !routes.has(b.route) || !(b.days || []).includes(dow)) continue;
        const want = tmin(b.time), off = b.stop ? b.off || 0 : 0;
        // the cancelled trip nearest their saved time, within 10 minutes (same match as the site's "My buses"),
        // preferring one that starts from the same first stop, and only if it hasn't reached their stop yet
        const sameFrom = t => b.from && (t.from || "").split(",")[0].trim() === b.from ? 0 : 1;
        const t = cancelled.filter(t => t.route === b.route && (!b.dir || t.headsign === b.dir) && Math.abs(t.m - want) <= MATCH_MIN && t.m + off >= nowM - 2)
          .sort((x, y) => sameFrom(x) - sameFrom(y) || Math.abs(x.m - want) - Math.abs(y.m - want))[0];
        if (!t) continue;
        const k = `${s.id}|${t.trip_id}`, prev = sentRow.get(k);
        if (prev && !prev.back_at) continue;   // already told them
        if (sends + backs >= MAX_SENDS) break outer;   // the rest go on the next run
        const from = b.stop ? "" : (t.from || "").split(",")[0].trim(), sm = t.m + off;
        const where = b.stop ? ` at ${b.stop}` : from ? ` from ${from}` : "";
        const info = JSON.stringify({route: t.route, headsign: t.headsign, m: t.m, from, sm, stop: b.stop || ""});
        await env.DB.prepare(`INSERT INTO sent (sub, day, trip, at, info) VALUES (?, ?, ?, ?, ?)
          ON CONFLICT(sub, day, trip) DO UPDATE SET at = excluded.at, info = excluded.info, gone_seen = NULL, back_at = NULL`).bind(s.id, day, t.trip_id, iso(), info).run();
        sentRow.set(k, {sub: s.id, trip: t.trip_id, info, gone_seen: null, back_at: null});
        const res = await push(s, {
          title: `🔴 ${prev ? "CANCELLED AGAIN" : "CANCELLED"}: ${fmtT(sm)} ${t.route} to ${t.headsign}`, kind: prev ? "again" : "cx",
          body: prev ? `Your ${fmtT(sm)} ${t.route}${where} has been cancelled again. Tap to see the next bus.`
            : `Your ${fmtT(sm)} ${t.route}${where} won't run today${t.reason ? ` (planned: ${t.reason.toLowerCase()})` : ""}. Tap to see the next bus.`,
          url: openUrl(env, t.route, t.headsign, t.m), tag: `cx-${day}-${t.trip_id}`, ttl: Math.max(600, (sm - nowM + 30) * 60)});
        sends++;
        if (res === "gone") { gone++; subById.delete(s.id); continue outer; }
        if (res === "fail") { fails++; sentRow.delete(k); await env.DB.prepare("DELETE FROM sent WHERE sub = ? AND day = ? AND trip = ?").bind(s.id, day, t.trip_id).run(); }   // try again next run
      }
    }

    // 2. Back on: a bus we warned about has dropped off the cancelled list. Wait for one more data update
    //    to be sure it wasn't a blip, then tell them it's running after all.
    for (const x of sentRow.values()) {
      if (x.back_at || !x.info) continue;
      if (allCx.has(x.trip)) {
        if (x.gone_seen) await env.DB.prepare("UPDATE sent SET gone_seen = NULL WHERE sub = ? AND day = ? AND trip = ?").bind(x.sub, day, x.trip).run();
        continue;
      }
      if (live.status !== "ok" || !live.updated) continue;
      let t; try { t = JSON.parse(x.info); } catch (e) { continue; }
      const sm = t.sm ?? t.m, where = t.stop ? ` at ${t.stop}` : t.from ? ` from ${t.from}` : "";
      if (sm < nowM - 2) continue;   // already due or gone: nothing useful to say
      if (!x.gone_seen) { await env.DB.prepare("UPDATE sent SET gone_seen = ? WHERE sub = ? AND day = ? AND trip = ?").bind(live.updated, x.sub, day, x.trip).run(); continue; }
      if (x.gone_seen === live.updated) continue;
      const s = subById.get(x.sub);
      if (!s) continue;
      if (sends + backs >= MAX_SENDS) break;
      await env.DB.prepare("UPDATE sent SET back_at = ? WHERE sub = ? AND day = ? AND trip = ?").bind(iso(), x.sub, day, x.trip).run();
      const res = await push(s, {
        title: `🟢 BACK ON: ${fmtT(sm)} ${t.route} to ${t.headsign}`, kind: "back",
        body: `Good news. Your ${fmtT(sm)} ${t.route}${where} has been put back on and should run as timetabled.`,
        url: openUrl(env, t.route, t.headsign, t.m), tag: `cx-${day}-${x.trip}`, ttl: Math.max(600, (sm - nowM + 30) * 60)});
      backs++;
      if (res === "gone") { gone++; subById.delete(x.sub); }
      if (res === "fail") { fails++; await env.DB.prepare("UPDATE sent SET back_at = NULL WHERE sub = ? AND day = ? AND trip = ?").bind(x.sub, day, x.trip).run(); }
    }
  }
  // Tidy up about once a day: old send records and sign-ups the site hasn't checked in for 120 days.
  if (n.h === 4 && n.m < 3) {
    await env.DB.prepare("DELETE FROM sent WHERE day < ?").bind(addDays(day, -3)).run();
    await env.DB.prepare("DELETE FROM subs WHERE seen < ?").bind(new Date(Date.now() - KEEP_SEEN_DAYS * 864e5).toISOString()).run();
  }
  const out = {...stamp, cancelled_ahead: cancelled.length, sends, backs, gone, fails};
  await env.DB.prepare("INSERT OR REPLACE INTO config (k, v) VALUES ('last_check', ?)").bind(JSON.stringify(out)).run();
  return out;
}

export default {
  async fetch(req, env) {
    try { return await handle(req, env); }
    catch (e) { console.log("error", String(e && e.stack || e)); return new Response(JSON.stringify({error: "Something went wrong"}), {status: 500, headers: {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"}}); }
  },
  async scheduled(evt, env, ctx) { ctx.waitUntil(check(env).then(r => console.log("check", JSON.stringify(r)))); },
};
