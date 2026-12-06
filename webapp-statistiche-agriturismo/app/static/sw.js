// Service worker {{V}}: serve solo a rendere l'app installabile.
// Non tiene niente in cache, così dopo ogni aggiornamento il telefono carica subito la versione nuova.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
