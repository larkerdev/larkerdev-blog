/* 管理端外壳缓存：页面走「网络优先」，断网时回落到缓存；接口一律不缓存。 */
const CACHE = 'admin-shell-v2';
const SHELL = ['/admin/', '/admin/core.js', '/admin/admin.css', '/admin/manifest.webmanifest',
  '/admin/source', '/admin/site', '/admin/stories', '/admin/run',
  '/admin/source.js', '/admin/site.js', '/admin/stories.js', '/admin/run.js', '/admin/overview.js',
  '/admin/icon-192.png'];

self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(SHELL); }).then(function () {
    return self.skipWaiting();
  }));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k !== CACHE; })
      .map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener('fetch', function (e) {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET') return;
  if (url.pathname.indexOf('/api/') === 0) return;        // 接口只走网络
  if (url.pathname.indexOf('/admin/') !== 0) return;
  e.respondWith(fetch(e.request).then(function (r) {
    const copy = r.clone();
    caches.open(CACHE).then(function (c) { c.put(e.request, copy); });
    return r;
  }).catch(function () { return caches.match(e.request); }));
});
