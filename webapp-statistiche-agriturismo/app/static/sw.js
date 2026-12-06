// Service worker minimo: rende l'app installabile e tiene in cache solo la grafica.
// I dati arrivano sempre dalla rete (niente numeri vecchi mostrati come attuali).
const CACHE = "ac-shell-v1";
const SHELL = ["/static/style.css?v=1", "/static/app.js?v=1", "/static/vendor/chart.umd.min.js?v=4.6.3",
  "/static/fonts/figtree-latin-400-normal.woff2", "/static/fonts/figtree-latin-600-normal.woff2", "/static/fonts/figtree-latin-700-normal.woff2"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || !u.pathname.startsWith("/static/")) return;
  e.respondWith(caches.match(e.request).then((r) => r || fetch(e.request)));
});
