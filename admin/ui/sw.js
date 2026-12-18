/* 管理端外壳缓存：页面走「网络优先」，断网时回落到缓存；接口一律不缓存。 */
const CACHE = 'admin-shell-v3';
const SHELL = ['/admin/icon-192.png', '/admin/icon-512.png', '/admin/manifest.webmanifest'];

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
  // 页面导航、脚本、样式一律直连服务：避免服务重启后还看到缓存里的旧界面
  if (e.request.mode === 'navigate') return;
  if (/\.(js|css|webmanifest)$/.test(url.pathname)) return;
  e.respondWith(fetch(e.request).then(function (r) {
    const copy = r.clone();
    caches.open(CACHE).then(function (c) { c.put(e.request, copy); });
    return r;
  }).catch(function () { return caches.match(e.request); }));
});
