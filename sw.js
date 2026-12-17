// Lets the tracker install like an app. Data is always fetched fresh;
// the saved page is only used if there's no connection.
// Also shows cancellation alerts (push messages from the alerts server, 17 Dec 2026).
const CACHE = "nb-buses-v6";
const SHELL = ["./", "./index.html", "./manifest.webmanifest", "./icons/icon-192.png", "./assets/icons.svg", "./assets/bwchart.js", "./fonts/inter-var-latin.woff2"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))); self.clients.claim(); });
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  e.respondWith(fetch(req).then(res => {
    if (res.ok && (req.mode === "navigate" || SHELL.some(p => req.url.endsWith(p.replace("./", "/"))))) {
      const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy));
    }
    return res;
  }).catch(() => caches.match(req).then(r => r || caches.match(req, {ignoreSearch: true})).then(r => r || caches.match("./index.html"))));
});
// Alerts received on this phone are kept (last 7 days, 30 at most) so the Alerts tab can list them.
const ALOG = "nb-alerts-log", ALOG_URL = "./alerts-log.json";
async function logAlert(d) {
  if (!d.kind || d.kind === "hello") return;
  try {
    const c = await caches.open(ALOG), old = await c.match(ALOG_URL);
    let list = old ? await old.json() : [];
    const cut = Date.now() - 7 * 864e5;
    list = [{kind: d.kind, title: d.title || "", body: d.body || "", at: Date.now()}].concat(list.filter(x => x.at > cut)).slice(0, 30);
    await c.put(ALOG_URL, new Response(JSON.stringify(list), {headers: {"Content-Type": "application/json"}}));
    (await self.clients.matchAll({type: "window", includeUncontrolled: true})).forEach(w => w.postMessage({bwAlert: true}));
  } catch (x) {}
}
self.addEventListener("push", e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (x) { d = {body: e.data ? e.data.text() : ""}; }
  e.waitUntil(Promise.all([self.registration.showNotification(d.title || "Northern Beaches Bus Watch", {
    body: d.body || "", tag: d.tag || undefined, renotify: !!d.tag,
    icon: "icons/icon-192.png", badge: "icons/badge-96.png", data: {url: d.url || "./#alerts"},
  }), logAlert(d)]));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const url = new URL((e.notification.data && e.notification.data.url) || "./#next", self.registration.scope).href;
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(list => {
    const open = list.find(c => c.url.startsWith(self.registration.scope));
    if (open) return open.navigate(url).then(c => (c || open).focus()).catch(() => open.focus());
    return self.clients.openWindow(url);
  }));
});
