const CACHE='ned-clip-ai-local-v4';
const CORE=[
  './local-editor.html',
  './visual-director.js',
  './manifest.webmanifest',
  './vendor/ffmpeg-worker.js',
  './vendor/ffmpeg-const.js',
  './vendor/ffmpeg-errors.js'
];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(CORE))));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('ned-clip-ai-local-')&&k!==CACHE).map(k=>caches.delete(k))))));
self.addEventListener('fetch',event=>{
  const url=new URL(event.request.url);
  if(url.origin===location.origin&&event.request.method==='GET'){
    event.respondWith(caches.match(event.request).then(hit=>hit||fetch(event.request).then(response=>{
      if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy))}
      return response;
    })));
  }
});
