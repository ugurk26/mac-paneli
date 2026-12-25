// Once internet, olmazsa son kaydedilen sayfa. Yalniz kendi dosyalarimiz ve sifreli veri saklanir.
const C='mac-paneli-1';
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(clients.claim()));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin)return;
  e.respondWith(fetch(e.request).then(r=>{if(r.ok){const k=r.clone();e.waitUntil(caches.open(C).then(c=>c.put(u.pathname,k)))}return r}).catch(async()=>await(await caches.open(C)).match(u.pathname)||Response.error()))});