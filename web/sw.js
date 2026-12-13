// Service worker: shell en cache + datos "stale-while-revalidate". Los datos NO están en el deploy: viven en Supabase.
const SHELL = "rd-shell-v1", DATA = "rd-data-v1";
const FILES = ["./", "index.html", "app.js", "styles.css", "config.js", "manifest.webmanifest", "logo.png", "icons/icon-192.png", "icons/icon-512.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => ![SHELL, DATA].includes(k)).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  if (u.pathname.includes("/rest/v1/")) {        // datos: red primero, cache si no hay red
    e.respondWith(fetch(e.request).then(r => { const cp = r.clone(); caches.open(DATA).then(c => c.put(e.request, cp)); return r; }).catch(() => caches.match(e.request)));
  } else if (u.origin === location.origin) {      // shell: cache primero, revalida en segundo plano
    e.respondWith(caches.match(e.request).then(m => { const net = fetch(e.request).then(r => { caches.open(SHELL).then(c => c.put(e.request, r.clone())); return r; }).catch(() => m); return m || net; }));
  }
});
