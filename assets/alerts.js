// Cancellation alerts (17 Dec 2026): a phone notification when one of "My buses" is cancelled.
// The browser makes a push address for this phone; we send it, with the saved buses, to the alerts server
// (alerts/ in this repo, a free Cloudflare Worker). Nothing else about the rider is sent or kept.
// Server address comes from assets/alerts_api.json, written when the server is deployed.
(function () {
  const ON_KEY = "nbbus.alerts", SYNC_KEY = "nbbus.alerts.sync";
  let API = null, KEY = null, busy = false, msg = "";
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const isIOS = () => /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const standalone = () => window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  const canPush = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
  const buses = () => (typeof myBuses === "function" ? myBuses() : []);
  const unb64u = s => { const b = atob(s.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - s.length % 4) % 4)); return Uint8Array.from(b, c => c.charCodeAt(0)); };
  const fmt = t => (typeof fmtT === "function" ? fmtT(t) : t);
  const ico = n => (typeof ic === "function" ? ic(n) : "");

  async function api() {
    if (API !== null) return API;
    try { const r = await fetch("assets/alerts_api.json?t=" + Date.now(), {cache: "no-store"}); API = r.ok ? ((await r.json()).url || "") : ""; }
    catch (e) { API = ""; }
    return API;
  }
  async function key() {
    if (KEY) return KEY;
    KEY = localStorage.getItem("nbbus.alerts.key") || null;
    try { const r = await fetch((await api()) + "/key"); if (r.ok) { KEY = (await r.json()).key; localStorage.setItem("nbbus.alerts.key", KEY); } } catch (e) {}
    return KEY;
  }
  async function post(path, body) {
    const r = await fetch((await api()) + path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    let j = {}; try { j = await r.json(); } catch (e) {}
    if (!r.ok) throw new Error(j.error || "The alerts server didn't answer. Try again soon.");
    return j;
  }
  async function currentSub() {
    if (!canPush()) return null;
    const reg = await navigator.serviceWorker.getRegistration();
    return reg ? reg.pushManager.getSubscription() : null;
  }
  const busList = () => buses().map(b => ({route: b.route, dir: b.dir || "", time: b.time || "", days: Array.isArray(b.days) ? b.days : [0, 1, 2, 3, 4, 5, 6]}));

  // Keep the server's copy of "My buses" up to date (on each visit, at most twice a day, or when the list changes)
  async function sync(force) {
    if (localStorage.getItem(ON_KEY) !== "1" || !(await api())) return;
    const sub = await currentSub();
    if (!sub || Notification.permission !== "granted") return;
    const list = busList(), h = JSON.stringify(list), last = JSON.parse(localStorage.getItem(SYNC_KEY) || "{}");
    if (!force && last.h === h && Date.now() - (last.t || 0) < 12 * 3600e3) return;
    try { await post("/sub", {sub: sub.toJSON(), buses: list}); localStorage.setItem(SYNC_KEY, JSON.stringify({h, t: Date.now()})); } catch (e) {}
  }

  async function turnOn() {
    busy = true; msg = ""; render();
    try {
      const perm = await Notification.requestPermission();   // asked first, straight from the tap (iPhone needs that)
      if (perm !== "granted") throw new Error(perm === "denied" ? "Notifications are blocked for this site. Allow them in your browser's settings for this site, then try again." : "You'll need to tap Allow when your phone asks.");
      const k = await key();
      if (!k) throw new Error("The alerts server didn't answer. Try again soon.");
      const reg = await navigator.serviceWorker.ready;
      let sub = await reg.pushManager.getSubscription();
      if (sub && sub.options && sub.options.applicationServerKey) {   // made for an old server key: start again
        const a = new Uint8Array(sub.options.applicationServerKey), b = unb64u(k);
        if (a.length !== b.length || a.some((x, i) => x !== b[i])) { await sub.unsubscribe(); sub = null; }
      }
      sub = sub || await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: unb64u(k)});
      const list = busList();
      await post("/sub", {sub: sub.toJSON(), buses: list, hello: true});
      localStorage.setItem(ON_KEY, "1");
      localStorage.setItem(SYNC_KEY, JSON.stringify({h: JSON.stringify(list), t: Date.now()}));
      msg = "Done. You should get a notification saying alerts are on.";
    } catch (e) { msg = e.message || "That didn't work. Try again."; }
    busy = false; render();
  }
  async function turnOff() {
    busy = true; msg = ""; render();
    try {
      const sub = await currentSub();
      if (sub) { try { await post("/unsub", {sub: sub.toJSON()}); } catch (e) {} await sub.unsubscribe(); }
      localStorage.removeItem(ON_KEY); localStorage.removeItem(SYNC_KEY);
      msg = "Alerts are off for this phone.";
    } catch (e) { msg = "That didn't work. Try again."; }
    busy = false; render();
  }
  async function test() {
    busy = true; msg = ""; render();
    try { const sub = await currentSub(); if (!sub) throw new Error("Alerts aren't on for this phone."); await sync(true); await post("/test", {sub: sub.toJSON()}); msg = "Test sent. It should pop up in a few seconds."; }
    catch (e) { msg = e.message; }
    busy = false; render();
  }

  async function render() {
    const box = $("pushCard");
    if (!box) return;
    const link = $("pushLink");
    if (!(await api())) { box.hidden = true; if (link) link.hidden = true; return; }
    box.hidden = false;
    if (link) link.hidden = false;
    renderLog();
    const list = buses(), timed = list.filter(b => b.time), anyTime = list.length - timed.length;
    let on = false;
    if (canPush() && localStorage.getItem(ON_KEY) === "1" && Notification.permission === "granted") on = !!(await currentSub());
    let body;
    if (!canPush()) {
      body = isIOS() && !standalone()
        ? `<p class="sub">On iPhone, alerts only work once Bus Watch is on your Home Screen. In Safari, tap the Share button, then <b>Add to Home Screen</b>. Open Bus Watch from your Home Screen and turn alerts on here. Needs iOS 16.4 or newer.</p>`
        : `<p class="sub">This browser can't show alerts. On Android, open the site in Chrome. On iPhone, add it to your Home Screen from Safari first.</p>`;
    } else if (on) {
      body = `<p class="sub"><b>${ico("bell")} Alerts are on</b> for ${timed.length ? `${timed.length} of your buses` : "this phone, but none of your buses have a set time yet"}.</p>` +
        (timed.length ? `<p class="sub" style="margin-top:4px">${timed.map(b => `${esc(fmt(b.time))} ${esc(b.route)}${b.dir ? " to " + esc(b.dir) : ""}`).join(" · ")}</p>` : "") +
        (anyTime ? `<p class="sub" style="margin-top:4px">${anyTime === 1 ? "One bus is" : `${anyTime} buses are`} saved as "Any", so ${anyTime === 1 ? "it doesn't" : "they don't"} get alerts. Add ${anyTime === 1 ? "it" : "them"} again with a set time to get alerts.</p>` : "") +
        `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px"><button class="btn" type="button" id="pushTest" ${busy ? "disabled" : ""}>Send a test</button><button class="btn" type="button" id="pushOff" ${busy ? "disabled" : ""}>Turn off</button></div>`;
    } else if (Notification.permission === "denied") {
      body = `<p class="sub">Notifications are blocked for this site on this phone. To use alerts, allow notifications for nbbuswatch.github.io in your browser's site settings, then come back here.</p>`;
    } else {
      body = `<p class="sub">Get a notification on this phone when one of your buses is cancelled, often well before it's due. No app, no sign-up.</p>` +
        (!timed.length ? `<p class="sub" style="margin-top:4px">Alerts work for buses saved with a set time. Save your regular bus on <a href="#next">Next bus</a> first.</p>` : "") +
        `<button class="btn primary" type="button" id="pushOn" style="margin-top:10px" ${busy ? "disabled" : ""}>${ico("bell")} ${busy ? "Turning on…" : "Turn on alerts"}</button>` +
        (isIOS() ? `<p class="sub" style="margin-top:8px">iPhone: works from the Home Screen app only (iOS 16.4 or newer).</p>` : "");
    }
    box.innerHTML = `<h2>Cancellation alerts</h2>${body}${msg ? `<p class="sub" role="status" style="margin-top:8px"><b>${esc(msg)}</b></p>` : ""}
      <p class="sub" style="margin-top:8px;font-size:12px">We only keep this phone's alert address and the buses you saved. Turn alerts off any time and both are deleted.</p>`;
    if ($("pushOn")) $("pushOn").onclick = turnOn;
    if ($("pushOff")) $("pushOff").onclick = turnOff;
    if ($("pushTest")) $("pushTest").onclick = test;
  }

  // Alerts this phone got in the last 7 days (kept by the service worker). Cancelled in bold red, back on in bold green.
  async function renderLog() {
    const box = $("alertLog");
    if (!box) return;
    let list = [];
    try { const r = await (await caches.open("nb-alerts-log")).match("./alerts-log.json"); if (r) list = await r.json(); } catch (e) {}
    list = list.filter(x => x.kind === "cx" || x.kind === "again" || x.kind === "back");
    const word = {cx: "Cancelled", again: "Cancelled again", back: "Back on"};
    const when = t => { const d = new Date(t); return d.toLocaleDateString("en-AU", {weekday: "short", day: "numeric", month: "short"}) + ", " + d.toLocaleTimeString("en-AU", {hour: "numeric", minute: "2-digit"}).replace(" ", "").toLowerCase(); };
    box.hidden = false;
    box.innerHTML = `<h2>Your recent alerts</h2>` + (list.length
      ? `<ul class="alog">${list.map(x => {
          const what = String(x.title || "").replace(/^\S*\s*(CANCELLED AGAIN|CANCELLED|BACK ON):\s*/, "");
          return `<li><span class="${x.kind === "back" ? "al-back" : "al-cx"}">${word[x.kind]}</span> ${esc(what)}<div class="sub" style="font-size:12px">${esc(when(x.at))}</div></li>`; }).join("")}</ul>`
      : `<p class="sub">No alerts on this phone in the last 7 days. Cancellations show here in <span class="al-cx">red</span> and buses put back on in <span class="al-back">green</span>.</p>`);
  }
  if (navigator.serviceWorker && navigator.serviceWorker.addEventListener) navigator.serviceWorker.addEventListener("message", e => { if (e.data && e.data.bwAlert) renderLog(); });

  window.BWAlerts = {render, sync};
  window.addEventListener("load", () => { render(); sync(); });
})();
