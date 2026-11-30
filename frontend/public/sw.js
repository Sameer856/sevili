// Cache application code only. Care data and raw audio are never cached here.
const CACHE = "sevili-role-shell-v1";
self.addEventListener("install", (event) =>
  event.waitUntil(
    (async () => {
      const cache = await caches.open(CACHE);
      const response = await fetch("/app-assets.json", { cache: "no-store" });
      const assets = await response.json();
      await cache.addAll([
        "/",
        "/index.html",
        "/elderly/",
        "/caregiver/",
        "/family/",
        "/favicon.svg",
        ...assets,
        ...["elderly", "caregiver", "family"].flatMap((role) => [
          `/${role}/manifest.webmanifest`,
          `/icons/${role}-192.png`,
          `/icons/${role}-512.png`,
        ]),
      ]);
      await self.skipWaiting();
    })(),
  ),
);
self.addEventListener("activate", (event) =>
  event.waitUntil(
    (async () => {
      for (const name of await caches.keys())
        if (name !== CACHE && name.startsWith("sevili-"))
          await caches.delete(name);
      await self.clients.claim();
    })(),
  ),
);
self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (
    url.origin !== location.origin ||
    url.pathname.startsWith("/api/") ||
    event.request.method !== "GET"
  )
    return;
  if (event.request.mode === "navigate") {
    event.respondWith(
      fetch(event.request).catch(async () => {
        const role = url.pathname.split("/").filter(Boolean)[0];
        return await caches.match(
          ["elderly", "caregiver", "family"].includes(role)
            ? `/${role}/`
            : "/index.html",
        );
      }),
    );
    return;
  }
  event.respondWith(
    caches
      .match(event.request)
      .then((cached) => cached || fetch(event.request)),
  );
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients
      .matchAll({ type: "window", includeUncontrolled: true })
      .then((clients) => {
        const client = clients.find(
          (c) =>
            new URL(c.url).pathname.startsWith("/caregiver") ||
            new URL(c.url).pathname.startsWith("/family"),
        );
        return client ? client.focus() : self.clients.openWindow("/");
      }),
  );
});
