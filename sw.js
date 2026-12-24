// The app opens from its saved copy straight away, so a weak signal never holds it up.
// Meanwhile the latest page is fetched for the next opening. Raise CACHE with APP_VERSION in index.html on every release.
// Requests to other sites (sign-in and sync) are never cached.
const CACHE = "gym-tracker-v1.10";
const FILES = ["./", "index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png", "apple-touch-icon.png"];
const HOME = new URL("./", self.location).pathname;

self.addEventListener("install", (e) => {
  // "reload" skips the browser's own cache, which could still hold the previous version
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES.map((f) => new Request(f, { cache: "reload" })))).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  // Other apps share this address, so only this app's old caches are removed.
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("gym-tracker-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
      .then(() => self.clients.matchAll())
      .then((pages) => pages.forEach((p) => p.postMessage({ ready: CACHE }))) // an older page offers to reload
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname === HOME || url.pathname === `${HOME}index.html`) {
    const latest = fetch("index.html", { cache: "no-cache" }).then(async (res) => {
      if (res.ok) await (await caches.open(CACHE)).put("index.html", res.clone());
      return res;
    });
    e.waitUntil(latest.catch(() => {}));
    e.respondWith(caches.open(CACHE).then((c) => c.match("index.html")).then((saved) => saved || latest));
    return;
  }
  e.respondWith(caches.match(req).then((hit) => hit || fetch(req)));
});
