const CACHE_VERSION = "nieve-shell-v1";
const SHELL = [
  "/",
  "/static/style.css",
  "/static/app.js",
  "/static/pwa.js",
  "/static/manifest.webmanifest",
  "/static/icon.svg",
  "/static/vendor/maplibre/maplibre-gl.js",
  "/static/vendor/maplibre/maplibre-gl.css",
  "/static/vendor/pmtiles/pmtiles.js"
];
const DATA_CACHE = "nieve-last-snapshot-v1";
const SNAPSHOT_PATHS = ["/api/v1/map/config", "/api/v1/map/pistes", "/api/v1/map/sectors", "/api/metadata", "/api/alerts"];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE_VERSION).then(cache => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => ![CACHE_VERSION, DATA_CACHE].includes(key)).map(key => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET" || new URL(request.url).origin !== self.location.origin) return;
  const url = new URL(request.url);
  const isSnapshot = SNAPSHOT_PATHS.includes(url.pathname) || url.pathname === "/api/predictions" || url.pathname.startsWith("/api/predictions/");
  if (isSnapshot) {
    event.respondWith((async () => {
      const cache = await caches.open(DATA_CACHE);
      try {
        const response = await fetch(request);
        if (response.ok) {
          const headers = new Headers(response.headers);
          headers.set("X-Nieve-Cached-At", new Date().toISOString());
          const body = await response.clone().arrayBuffer();
          await cache.put(request, new Response(body, { status: response.status, statusText: response.statusText, headers }));
        }
        return response;
      } catch {
        const cached = await cache.match(request);
        if (!cached) return new Response(JSON.stringify({ status: "offline", meta: { reason: "no_cached_snapshot" } }), { status: 503, headers: { "Content-Type": "application/json", "X-Nieve-Offline": "1" } });
        const stored = Date.parse(cached.headers.get("X-Nieve-Cached-At") || "");
        const age = Number.isFinite(stored) ? Math.max(0, Math.floor((Date.now() - stored) / 1000)) : null;
        const headers = new Headers(cached.headers);
        headers.set("X-Nieve-Offline", "1");
        if (age !== null) {
          headers.set("X-Nieve-Offline-Age-Seconds", String(age));
          const clients = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
          clients.forEach(client => client.postMessage({ type: "offline_snapshot_age", age_seconds: age }));
        }
        return new Response(await cached.arrayBuffer(), { status: cached.status, statusText: cached.statusText, headers });
      }
    })());
    return;
  }
  if (url.pathname.startsWith("/static/tiles/") && url.pathname.endsWith(".pmtiles")) {
    event.respondWith((async () => {
      const cache = await caches.open(DATA_CACHE);
      const fullRequest = new Request(url.href, { method: "GET" });
      let full = await cache.match(fullRequest);
      if (!full) {
        try {
          const network = await fetch(fullRequest);
          if (network.ok) {
            await cache.put(fullRequest, network.clone());
            full = network;
          }
        } catch { /* use cached archive below */ }
      }
      if (!full) return new Response("PMTiles archive unavailable offline", { status: 503 });
      const range = request.headers.get("Range");
      if (!range) return full;
      const match = /^bytes=(\\d+)-(\\d*)$/.exec(range);
      if (!match) return new Response("Invalid byte range", { status: 416 });
      const bytes = await full.arrayBuffer();
      const start = Number(match[1]);
      const end = match[2] ? Math.min(Number(match[2]), bytes.byteLength - 1) : bytes.byteLength - 1;
      if (!Number.isSafeInteger(start) || start < 0 || start > end || start >= bytes.byteLength) {
        return new Response("Requested byte range is not satisfiable", { status: 416, headers: { "Content-Range": "bytes */" + bytes.byteLength } });
      }
      const chunk = bytes.slice(start, end + 1);
      const headers = new Headers(full.headers);
      headers.set("Accept-Ranges", "bytes");
      headers.set("Content-Range", "bytes " + start + "-" + end + "/" + bytes.byteLength);
      headers.set("Content-Length", String(chunk.byteLength));
      return new Response(chunk, { status: 206, headers });
    })());
    return;
  }
  if (url.pathname.startsWith("/static/tiles/")) {
    event.respondWith(caches.open(DATA_CACHE).then(async cache => {
      try {
        const response = await fetch(request);
        if (response.ok && response.status !== 206) await cache.put(request, response.clone());
        return response;
      } catch {
        return (await cache.match(request)) || new Response("Tile not cached", { status: 503 });
      }
    }));
    return;
  }
  if (SHELL.includes(url.pathname) || url.pathname === "/") {
    event.respondWith(fetch(request).then(response => {
      if (response.ok) caches.open(CACHE_VERSION).then(cache => cache.put(request, response.clone()));
      return response;
    }).catch(async () => (await caches.match(request)) || (await caches.match("/"))));
  }
});
