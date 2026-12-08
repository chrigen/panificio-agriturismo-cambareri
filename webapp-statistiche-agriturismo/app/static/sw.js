// Service worker {{V}}: rende l'app installabile e riceve le notifiche push.
// Non tiene niente in cache, così dopo ogni aggiornamento il telefono carica subito la versione nuova.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch { d = { title: "L'Antico Carro", body: e.data ? e.data.text() : "" }; }
  const title = d.title || "L'Antico Carro";
  e.waitUntil((async () => {
    await self.registration.showNotification(title, {
      body: d.body || "",
      icon: "/static/icons/icon-192.png?v=2",
      badge: "/static/icons/badge-96.png?v=1",
      tag: d.tag || undefined,
      renotify: !!d.tag,
      data: { url: d.url || "/#notifiche", id: d.id },
    });
    // pallino sull'icona dell'app (dove supportato)
    try {
      const r = await fetch("/api/notifiche?limit=1", { credentials: "include" });
      if (r.ok && self.navigator.setAppBadge) { const j = await r.json(); j.non_letti ? self.navigator.setAppBadge(j.non_letti) : self.navigator.clearAppBadge(); }
    } catch { /* non bloccante */ }
    const cs = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    cs.forEach((c) => c.postMessage({ type: "push" }));
  })());
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = new URL((e.notification.data && e.notification.data.url) || "/#notifiche", self.location.origin).href;
  e.waitUntil((async () => {
    const cs = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const c of cs) {
      if (new URL(c.url).origin === self.location.origin) {
        await c.focus();
        c.postMessage({ type: "open", url });
        return;
      }
    }
    await self.clients.openWindow(url);
  })());
});

// Il servizio push (Google/Apple) può rinnovare l'iscrizione da solo: la nuova va subito al server,
// altrimenti il telefono risulta «attivo» ma non riceve più nulla.
self.addEventListener("pushsubscriptionchange", (event) => {
  event.waitUntil((async () => {
    try {
      let sub = event.newSubscription;
      if (!sub) {
        const { key } = await (await fetch("/api/push/key", { credentials: "same-origin" })).json();
        const pad = "=".repeat((4 - (key.length % 4)) % 4);
        const raw = atob((key + pad).replace(/-/g, "+").replace(/_/g, "/"));
        sub = await self.registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Uint8Array.from(raw, (c) => c.charCodeAt(0)) });
      }
      await fetch("/api/push/subscribe", { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" }, body: JSON.stringify(sub.toJSON()) });
    } catch { /* ci pensa il riallineamento alla prossima apertura dell'app */ }
  })());
});
