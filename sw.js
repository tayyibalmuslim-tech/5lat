// 📲 بيفتح التطبيق من غير نت. لو غيّرت أي ملف من SHELL زوّد رقم VERSION.
// بيمسح النسخ القديمة بتاعته هو بس، لأن فيه تطبيقات تانية على نفس الدومين.
const PRE = '5lat-', VERSION = PRE + 'v1';
const SHELL = ['./', './index.html', './config.js', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png'];
const HOSTS = ['www.gstatic.com', 'fonts.googleapis.com', 'fonts.gstatic.com'];
self.addEventListener('install', e => e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith(PRE) && x !== VERSION).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url); if (r.method !== 'GET') return;
  if (u.origin === location.origin) e.respondWith(/\.png$/.test(u.pathname) ? cacheFirst(r) : netFirst(r)); else if (HOSTS.includes(u.hostname)) e.respondWith(cacheFirst(r));   // Firestore والدخول وQP ما بنلمسهمش
});
async function netFirst(r) { const c = await caches.open(VERSION); try { const a = new AbortController(), t = setTimeout(() => a.abort(), 4000), x = await fetch(r.url, { signal:a.signal, cache:'no-cache' }); clearTimeout(t); if (x.ok) c.put(r, x.clone()); return x; } catch (err) { const h = await c.match(r, { ignoreSearch:true }) || (r.mode === 'navigate' && await c.match('./index.html')); if (h) return h; throw err; } }
async function cacheFirst(r) { const c = await caches.open(VERSION), h = await c.match(r); if (h) return h; const x = await fetch(r); if (x.ok || x.type === 'opaque') c.put(r, x.clone()); return x; }
