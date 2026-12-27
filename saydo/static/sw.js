// Keeps the app shell so it opens instantly; scans always go to the server (never cached).
const SHELL = ["/", "/style.css", "/app.js", "/icon.svg", "/font.woff2", "/manifest.webmanifest"];
self.addEventListener("install", (e) => e.waitUntil(caches.open("qrmatch-v2").then((c) => c.addAll(SHELL))));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.pathname.startsWith("/api/")) return;
  e.respondWith(fetch(e.request).catch(() => caches.match(u.pathname === "/" ? "/" : e.request)));
});
