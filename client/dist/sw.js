const SW_VERSION = 'v1.0.0';
const CACHE_NAME = `git-roast-${SW_VERSION}`;

const ASTRO_ASSETS = ["/_astro/client.BuOr9PT5.js","/_astro/hoisted.Di2DL0FN.js","/_astro/index.4X5L1-Q1.css","/_astro/index.C8pce-KX.js","/_astro/index.CVf8TyFT.js","/_astro/index.D4u6DULo.css","/_astro/RoastForm.CsFsP3Vd.js"];

const CORE_ASSETS = [
  '/',
  '/offline.html',
  '/manifest.webmanifest',
  '/favicon.svg',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-maskable-512.png',
  '/icons/apple-touch-icon.png',
  '/fonts/Valorant%20Font.ttf',
  '/audio/aggressive-tech-cyber-logo-452884.mp3',
  '/audio/background%20sound.mp3',
  '/audio/button%20click%201.mp3',
  '/audio/button%20click%202.mp3',
  '/audio/cyber-10071.mp3',
  '/audio/on%20entry.mpeg',
];

const PRECACHE_URLS = Array.from(new Set([...CORE_ASSETS, ...ASTRO_ASSETS]));

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(
        PRECACHE_URLS.map((url) =>
          cache.add(new Request(url, { cache: 'reload' })).catch(() => null)
        )
      )
    )
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Never cache /api/* requests. Roast results and health checks must hit the server.
  if (url.pathname.startsWith('/api/')) return;

  // Network-first for HTML navigation requests
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response && response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(async () => {
          const cachedExact = await caches.match(request);
          if (cachedExact) return cachedExact;
          const cachedRoot = await caches.match('/');
          if (cachedRoot) return cachedRoot;
          return caches.match('/offline.html');
        })
    );
    return;
  }

  // Stale-while-revalidate for static assets
  event.respondWith(
    caches.open(CACHE_NAME).then(async (cache) => {
      const cached = await cache.match(request);
      const networkPromise = fetch(request)
        .then((networkResponse) => {
          if (networkResponse && networkResponse.ok) {
            cache.put(request, networkResponse.clone());
          }
          return networkResponse;
        })
        .catch(() => null);

      return cached || networkPromise;
    })
  );
});
