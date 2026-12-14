// Service worker: guarda la app para que abra sin conexión.
// Estrategia "red primero": con conexión siempre carga la última versión; sin conexión, la copia guardada.
const CACHE = 'lumylearn-1.3.0';
const SHELL = [
  '/', '/index.html', '/manifest.webmanifest', '/css/app.css',
  '/js/app.js', '/js/api.js', '/js/icons.js', '/js/shell.js', '/js/speech.js', '/js/ui.js', '/js/util.js',
  '/js/views/auth.js', '/js/views/lesson.js', '/js/views/progress.js', '/js/views/review.js', '/js/views/settings.js',
  '/js/views/syllabi.js', '/js/views/today.js',
  '/icons/icon-192.png?v=2', '/icons/apple-touch-icon.png?v=2', '/icons/favicon-32.png?v=2',
];

self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim()));
});

self.addEventListener('fetch', event => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname.startsWith('/api/')) return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try {
      const res = await withTimeout(fetch(req), 4000);
      if (res.ok) cache.put(req.mode === 'navigate' ? '/index.html' : req, res.clone());
      return res;
    } catch {
      const hit = await cache.match(req.mode === 'navigate' ? '/index.html' : req, { ignoreSearch: true });
      return hit || new Response('Sin conexión', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    }
  })());
});

function withTimeout(promise, ms) {
  return new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error('timeout')), ms);
    promise.then(v => { clearTimeout(t); resolve(v); }, e => { clearTimeout(t); reject(e); });
  });
}
