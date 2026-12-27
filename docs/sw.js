/* 금속제련기술사 학습 서비스워커 — 홈 화면·바탕화면 앱 설치용.
   같은 주소의 화면·데이터·아이콘을 '네트워크 먼저'로 받아 두었다가, 인터넷이 끊기면 마지막 받은 것을 보여 준다.
   동기화 Worker 등 다른 주소 요청은 건드리지 않는다(기록은 항상 서버 최신). */
const CACHE = 'mpe-shell-v3';
// 강의 음성은 주소에 내용 해시(?v=)가 붙어 바뀌지 않으므로 '저장본 먼저' — 한 번 들은 강의는 인터넷 없이도 나온다
const AUDIO = 'mpe-audio-v1', AUDIO_MAX = 120;
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== AUDIO).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request, u = new URL(req.url);
  if (req.method !== 'GET' || u.origin !== self.location.origin) return;
  if (u.pathname.includes('/audio/')) {
    e.respondWith(caches.open(AUDIO).then(async ca => {
      const hit = await ca.match(req); if (hit) return hit;
      const res = await fetch(req);
      if (res.status === 200) { const c = res.clone(); e.waitUntil(ca.put(req, c).then(() => ca.keys()).then(ks => Promise.all(ks.slice(0, Math.max(0, ks.length - AUDIO_MAX)).map(k => ca.delete(k)))).catch(() => {})); }
      return res;
    }));
    return;
  }
  const nav = req.mode === 'navigate';
  e.respondWith((nav ? fetch(u.href, { cache: 'no-store' }) : fetch(req, { cache: 'no-cache' })).then(res => {
    if (res.ok) { const c = res.clone(); caches.open(CACHE).then(ca => ca.put(nav ? './' : req, c)); }
    return res;
  }).catch(() => caches.match(nav ? './' : req).then(r => r || caches.match('./'))));
});
