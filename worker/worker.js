// 금속제련기술사 학습 앱 — 학습 기록 동기화 Worker
// GET  /progress  → 저장된 기록(JSON) 또는 {}
// PUT  /progress  → 기록 저장(본문 JSON, updated 필드 필수)
// 인증: X-Sync-Pass 헤더 == 비밀값 SYNC_PASS (wrangler secret put SYNC_PASS)
const VERSION = "1.0.0";
const ALLOWED = ["https://0toher0.github.io", "http://localhost:8766"];
const MAX_BYTES = 900_000; // KV 값 한도(25MB)보다 훨씬 작게 — 기록이 비정상적으로 커지는 것 방지

function cors(origin) {
  const o = ALLOWED.includes(origin) ? origin : ALLOWED[0];
  return {
    "Access-Control-Allow-Origin": o,
    "Access-Control-Allow-Methods": "GET, PUT, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-Sync-Pass",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

function json(body, status, origin) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...cors(origin) },
  });
}

// 길이가 달라도 비교 시간이 일정하도록
function safeEqual(a, b) {
  const enc = new TextEncoder();
  const x = enc.encode(a), y = enc.encode(b);
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] || 0) ^ (y[i] || 0);
  return diff === 0;
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const origin = req.headers.get("Origin") || "";
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors(origin) });
    if (url.pathname === "/health") return json({ ok: true, version: VERSION, configured: !!env.SYNC_PASS }, 200, origin);
    if (url.pathname !== "/progress") return json({ error: "not_found" }, 404, origin);
    if (!env.SYNC_PASS) return json({ error: "not_configured" }, 503, origin);
    if (!safeEqual(req.headers.get("X-Sync-Pass") || "", env.SYNC_PASS)) return json({ error: "unauthorized" }, 401, origin);

    if (req.method === "GET") {
      const v = await env.STUDY_KV.get("progress");
      return new Response(v || "{}", { headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...cors(origin) } });
    }
    if (req.method === "PUT") {
      const text = await req.text();
      if (text.length > MAX_BYTES) return json({ error: "too_large" }, 413, origin);
      let body;
      try { body = JSON.parse(text); } catch { return json({ error: "bad_json" }, 400, origin); }
      if (!body || typeof body !== "object" || typeof body.updated !== "number") return json({ error: "bad_body" }, 400, origin);
      // 더 오래된 기록이 최신 기록을 덮어쓰지 않도록
      const cur = await env.STUDY_KV.get("progress", "json");
      if (cur && typeof cur.updated === "number" && cur.updated > body.updated) return json({ error: "stale", updated: cur.updated }, 409, origin);
      await env.STUDY_KV.put("progress", text);
      // 하루 1개 백업(7일 보관) — 실수로 덮어써도 되돌릴 수 있게
      const day = new Date(body.updated + 9 * 3600e3).toISOString().slice(0, 10);
      await env.STUDY_KV.put("backup:" + day, text, { expirationTtl: 7 * 86400 });
      return json({ ok: true, updated: body.updated }, 200, origin);
    }
    return json({ error: "method_not_allowed" }, 405, origin);
  },
};
