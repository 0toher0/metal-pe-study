"use strict";
/* ---------- 🎧 음성 강의 ----------
   대본·팩트체크는 q/<id>.json, 음성은 audio/F|M/<id>.webm (scripts/record_lectures.py가 만든다).
   index.html의 D, Q, S, esc, save, toast, render 등을 그대로 쓴다. */
const WEB = !window.claude && location.protocol !== "file:";   // 음성은 공개 웹 주소에만 있다
const AUD = WEB && D.audio || {};
const QX = {};                                  // id → {segs, items, checked} 받아 둔 것
const TEACH = {F:"여자 선생님", M:"남자 선생님", D:"두 분이 번갈아"};
const SPEEDS = [0.8, 1, 1.2, 1.4, 1.6, 2];
const PLK = "mpe.play";                         // 이 기기의 재생 설정·이어 듣기 위치
const PL = {v:"D", rate:1, list:[], i:-1, seg:0, on:false, busy:false, sleep:0, open:false, pos:{}};
try { const o = JSON.parse(localStorage.getItem(PLK) || "{}"); for (const k of ["v","rate","list","i","pos"]) if (o[k] !== undefined) PL[k] = o[k]; } catch(e){}
PL.list = (PL.list || []).filter(i => AUD[i]); if (!(PL.i < PL.list.length)) PL.i = -1; if (!TEACH[PL.v]) PL.v = "D";
const plSave = () => { try { localStorage.setItem(PLK, JSON.stringify({v:PL.v, rate:PL.rate, list:PL.list, i:PL.i, pos:PL.pos})); } catch(e){} };
const mmss = s => `${Math.floor(s/60)}:${pad(Math.floor(s%60))}`;
const lecLen = id => AUD[id] ? AUD[id][PL.v === "M" ? "M" : "F"].d : 0;
const mins = ids => Math.round(ids.reduce((a,i) => a + lecLen(i), 0) / 60 / PL.rate);
const heard = id => S.heard && S.heard[id];
const curId = () => PL.list[PL.i];
const voiceOf = seg => PL.v === "D" ? (seg % 2 ? "M" : "F") : PL.v;

async function getQ(id){
  if (QX[id]) return QX[id];
  const r = await fetch(`q/${id}.json?v=${(D.qv && D.qv[id]) || ""}`);
  if (!r.ok) throw new Error("강의 자료를 받지 못했습니다");
  return QX[id] = await r.json();
}

/* 음성은 한 편에 0.5MB 안팎이라 통째로 받아 재생한다 — 이동·구간 넘김이 즉시 되고, 받아 둔 강의는 인터넷 없이도 나온다 */
const BLOBS = new Map();
function getBlob(id, v){
  const k = id + v;
  if (!BLOBS.has(k)) {
    BLOBS.set(k, fetch(`audio/${v}/${id}.webm?v=${AUD[id][v].h}`).then(r => { if (!r.ok) throw new Error("음성을 받지 못했습니다"); return r.blob(); })
      .then(b => URL.createObjectURL(new Blob([b], {type:"audio/webm"}))).catch(e => { BLOBS.delete(k); throw e; }));
    if (BLOBS.size > 8) { const [old, p] = BLOBS.entries().next().value; BLOBS.delete(old); p.then(u => { if (A.F.src !== u && A.M.src !== u) URL.revokeObjectURL(u); }, () => {}); }
  }
  return BLOBS.get(k);
}
const A = {F:new Audio(), M:new Audio()};
const SILENT = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=";
let unlocked = false, TOK = 0;
function unlock(){ if (unlocked) return; unlocked = true; for (const v of ["F","M"]) { A[v].src = SILENT; const p = A[v].play(); if (p) p.catch(() => {}); } }

async function playAt(id, seg, off){
  const tok = ++TOK, v = voiceOf(seg);
  PL.seg = seg; PL.busy = true; PL.on = true; drawBar();
  try {
    const need = PL.v === "D" ? ["F","M"] : [PL.v];
    const urls = Object.fromEntries(await Promise.all(need.map(async x => [x, await getBlob(id, x)])));
    if (tok !== TOK) return;
    for (const x of need) if (A[x].src !== urls[x]) A[x].src = urls[x];
    A[v === "F" ? "M" : "F"].pause();
    A[v].currentTime = AUD[id][v].m[seg] + (off || 0);
    A[v].playbackRate = A[v].defaultPlaybackRate = PL.rate; A[v].preservesPitch = true;
    await A[v].play();
    if (tok !== TOK) return;
    PL.busy = false; mediaInfo(id); drawBar();
    getQ(id).then(() => drawSheet(), () => {});
    const nx = PL.list[PL.i + 1]; if (nx) need.forEach(x => getBlob(nx, x).catch(() => {}));   // 다음 강의 미리 받기
  } catch(e) { if (tok !== TOK || e.name === "AbortError") return; PL.busy = false; PL.on = false; drawBar(); toast(e.name === "NotAllowedError" ? "재생 버튼을 한 번 더 눌러 주세요" : navigator.onLine === false ? "인터넷이 끊겨 이 강의를 받지 못했습니다" : (e.message || "재생하지 못했습니다")); }
}
function playList(ids, i = 0){
  ids = ids.filter(x => AUD[x]); if (!ids.length) { toast("재생할 강의가 없습니다"); return; }
  unlock(); PL.list = ids; PL.i = i; const p = PL.pos[ids[i]] || 0; plSave(); playAt(ids[i], Math.min(p, AUD[ids[i]].F.m.length - 1));
}
function pausePl(){ TOK++; PL.on = false; PL.busy = false; A.F.pause(); A.M.pause(); plSave(); drawBar(); }
function toggle(){
  const id = curId(); if (!id) return;
  if (PL.on) return pausePl();
  unlock(); const v = voiceOf(PL.seg), a = A[v], m = AUD[id][v].m, off = a.src.startsWith("blob:") && a.dataset.id === id ? a.currentTime - m[PL.seg] : 0;
  playAt(id, PL.seg, off > 0 && off < (m[PL.seg+1] || AUD[id][v].d) - m[PL.seg] ? off : 0);
}
function seek(d){  // 단락 단위 이동. 첫 단락 앞·끝 단락 뒤는 이전·다음 강의
  const id = curId(); if (!id) return; const n = PL.seg + d;
  if (n < 0) return jump(-1); if (n >= AUD[id].F.m.length) return finish(true);
  unlock(); playAt(id, n);
}
function jump(d){ const n = PL.i + d; if (n < 0 || n >= PL.list.length) { toast(d < 0 ? "첫 강의입니다" : "마지막 강의입니다"); return; } unlock(); PL.i = n; plSave(); playAt(curId(), 0); }
function finish(skipped){
  const id = curId();
  delete PL.pos[id];   // 다 들었으면 다음엔 처음부터
  if (!skipped || PL.seg >= AUD[id].F.m.length - 1) { S.heard = S.heard || {}; S.heard[id] = TODAY; save(); }
  if (PL.sleep === "end") { PL.sleep = 0; pausePl(); PL.seg = 0; toast("강의가 끝나 멈췄습니다"); return; }
  if (PL.i + 1 < PL.list.length) { PL.i++; plSave(); playAt(curId(), 0); if (VIEW === "lec") render(); }
  else { pausePl(); PL.seg = 0; drawBar(); toast("목록의 강의를 모두 들었습니다"); if (VIEW === "lec" || VIEW === "study") render(); }
}
for (const v of ["F","M"]) {
  A[v].preload = "auto";
  A[v].addEventListener("timeupdate", () => tick(v));
  A[v].addEventListener("ended", () => { if (PL.on && !PL.busy && voiceOf(PL.seg) === v && curId()) finish(); });
  A[v].addEventListener("pause", () => { if (PL.on && !PL.busy && voiceOf(PL.seg) === v && !A[v].ended && !A[v].seeking) { PL.on = false; drawBar(); } });  // 전화·이어폰 분리 등으로 멈춘 경우
}
function tick(v){
  const id = curId(); if (!PL.on || PL.busy || !id || voiceOf(PL.seg) !== v || !A[v].src.startsWith("blob:")) return;
  A[v].dataset.id = id;
  const m = AUD[id][v].m, t = A[v].currentTime;
  if (typeof PL.sleep === "number" && PL.sleep && Date.now() > PL.sleep) { PL.sleep = 0; pausePl(); toast("예약한 시간이 되어 멈췄습니다"); return; }
  let s = PL.seg;
  if (PL.v === "D") { if (m[s+1] !== undefined && t >= m[s+1] - 0.35) { PL.pos[id] = s + 1; plSave(); playAt(id, s + 1); return; } }  // 단락 사이 0.6초 쉼 안에서 목소리를 바꾼다
  else while (m[s+1] !== undefined && t >= m[s+1] - 0.05) s++;
  if (s !== PL.seg) { PL.seg = s; PL.pos[id] = s; plSave(); drawSheet(); mediaInfo(id); }
  drawProg();
}
function setVoice(v){ const was = PL.on; if (was) pausePl(); PL.v = v; plSave(); if (was) { unlock(); playAt(curId(), PL.seg); } drawBar(); if (VIEW === "lec" || VIEW === "study") render(); }
function setRate(r){ PL.rate = r; for (const v of ["F","M"]) A[v].playbackRate = A[v].defaultPlaybackRate = r; plSave(); drawBar(); }
function mediaInfo(id){
  if (!("mediaSession" in navigator)) return;
  const q = Q[id], ms = navigator.mediaSession;
  try {
    ms.metadata = new MediaMetadata({title:q.text, artist:`${q.round}회 ${q.period}교시 ${q.no}번 · ${TEACH[voiceOf(PL.seg)]}`, album:"금속제련기술사 음성 강의", artwork:[{src:"icons/icon-512.png", sizes:"512x512", type:"image/png"}]});
    const h = {play:toggle, pause:pausePl, previoustrack:() => jump(-1), nexttrack:() => jump(1), seekbackward:() => seek(-1), seekforward:() => seek(1)};
    for (const k in h) try { ms.setActionHandler(k, h[k]); } catch(e){}
  } catch(e){}
}

/* ---------- 재생 막대·대본 창 ---------- */
document.body.insertAdjacentHTML("beforeend", `<div id="plbar" class="plbar" hidden></div>`);
function drawBar(){
  const el = document.getElementById("plbar"), id = curId();
  el.hidden = !id; document.body.classList.toggle("has-pl", !!id); if (!id) return;
  const q = Q[id];
  el.innerHTML = `<div class="pp"><i id="plp"></i></div><div class="in">
    <button class="pb" data-pl="toggle" aria-label="${PL.on ? "멈춤" : "재생"}">${PL.busy ? "…" : PL.on ? "❚❚" : "▶"}</button>
    <button class="ti" data-pl="sheet" aria-label="대본 열기"><b>${esc(q.text)}</b><small>${PL.i+1}/${PL.list.length} · <span id="plt"></span> · ${TEACH[voiceOf(PL.seg)]}</small></button>
    <button class="sb" data-pl="prev" aria-label="앞 단락">↶</button><button class="sb" data-pl="next" aria-label="다음 단락">↷</button>
    <button class="sb rt" data-pl="rate" aria-label="배속">${PL.rate}×</button><button class="sb" data-pl="close" aria-label="강의 닫기">✕</button></div>`;
  drawProg(); drawSheet();
  document.querySelectorAll("[data-lec]").forEach(b => { if (b.dataset.lbl) b.textContent = b.dataset.lec === id && PL.on ? "❚❚ 멈춤" : b.dataset.lbl; });
}
function drawProg(){
  const id = curId(); if (!id) return;
  const v = voiceOf(PL.seg), L = AUD[id][v], a = A[v], t = a.dataset.id === id && a.src.startsWith("blob:") && a.currentTime >= L.m[PL.seg] - 1 ? a.currentTime : L.m[PL.seg];
  const p = document.getElementById("plp"), s = document.getElementById("plt");
  if (p) p.style.width = Math.min(100, t / L.d * 100) + "%"; if (s) s.textContent = `${mmss(t)} / ${mmss(L.d)}`;
}
function openSheet(){ PL.open = true; let el = document.getElementById("plsheet"); if (!el) { el = document.createElement("div"); el.id = "plsheet"; el.className = "modal"; document.body.appendChild(el); el.addEventListener("click", e => { if (e.target === el) closeSheet(); }); } PL.drawn = null; getQ(curId()).then(drawSheet, e => toast(e.message)); drawSheet(); }
function closeSheet(){ PL.open = false; const el = document.getElementById("plsheet"); if (el) el.remove(); }
function drawSheet(){
  const el = document.getElementById("plsheet"), id = curId(); if (!el || !id) return;
  const q = Q[id], x = QX[id], sig = [id, !!x, PL.v, PL.rate, PL.sleep, PL.i, PL.list.length].join("|");
  if (PL.drawn !== sig) {
    PL.drawn = sig;
    el.innerHTML = `<div class="win"><div class="row" style="justify-content:space-between"><span class="muted">${q.round}회 ${q.period}교시 ${q.no}번 · ${q.points}점 · ${PL.i+1}/${PL.list.length}</span><button class="btn" data-pl="sheetx">닫기 ✕</button></div>
      <h2 style="margin:8px 0">${esc(q.text)}</h2>
      ${vPick()}
      <div class="row" style="margin-top:8px"><span class="muted">배속</span>${SPEEDS.map(r => `<button class="btn ${r===PL.rate?"pri":""}" data-plrate="${r}">${r}×</button>`).join("")}</div>
      <div class="row" style="margin-top:8px"><span class="muted">취침 예약</span>${[["0","끔"],["15","15분"],["30","30분"],["60","60분"],["end","이 강의까지"]].map(([k,l]) => `<button class="btn ${(k==="end"&&PL.sleep==="end")||(k==="0"&&!PL.sleep)?"pri":""}" data-plsleep="${k}">${l}</button>`).join("")}${typeof PL.sleep==="number"&&PL.sleep?`<span class="muted">${new Date(PL.sleep).toTimeString().slice(0,5)}에 멈춤</span>`:""}</div>
      <div class="row" style="margin:10px 0"><button class="btn" data-pl="pj">⏮ 이전 강의</button><button class="btn" data-pl="nj">다음 강의 ⏭</button><button class="btn" data-pl="go">답안 화면 보기</button></div>
      <div class="segs">${x ? x.segs.map((s,i) => `<button data-plseg="${i}"><b>${esc(s.h)}</b>${esc(s.t)}</button>`).join("") : `<p class="muted">대본을 받는 중입니다…</p>`}</div></div>`;
  }
  el.querySelectorAll("[data-plseg]").forEach(b => { const on = +b.dataset.plseg === PL.seg; if (on && !b.classList.contains("on")) b.scrollIntoView({block:"nearest"}); b.classList.toggle("on", on); });
}
const vPick = () => `<div class="vp" role="group" aria-label="선생님 목소리">${Object.entries(TEACH).map(([k,l]) => `<button data-plv="${k}" class="${PL.v===k?"on":""}">${l}</button>`).join("")}</div>`;

/* ---------- 문항 화면 카드 ---------- */
function lecCard(id){
  if (!AUD[id]) return "";
  const playing = curId() === id && PL.on, lbl = `▶ 강의 듣기 (${Math.max(1, mins([id]))}분)`;
  return `<div class="card lec" style="margin-top:14px"><div class="row" style="justify-content:space-between"><b>🎧 음성 강의</b><span class="muted">${heard(id) ? `들은 날 ${fmt(heard(id))} ✓` : "아직 안 들음"}</span></div>
    <p class="muted" style="margin:4px 0 8px">답안을 읽지 않아도 되게 원리부터 답안 쓰는 순서, 외울 숫자, 확인 질문까지 말로 풀어 설명합니다.</p>
    ${vPick()}<div class="row" style="margin-top:10px"><button class="btn pri big" data-lec="${id}" data-lbl="${lbl}">${playing ? "❚❚ 멈춤" : lbl}</button><button class="btn" data-script="${id}">대본 보기</button></div>
    <div id="script"></div></div>`;
}
const V = {ok:["확인","var(--ok)"], fix:["고침","var(--warn)"], open:["교재 대조 필요","var(--miss)"]};
function fcCard(id){
  const c = D.fc && D.fc[id]; if (!c) return "";
  return `<div class="card fc" style="margin-top:14px"><b>✅ 팩트체크 ${fmt(c[3])}</b>
    <p style="margin:6px 0">${["ok","fix","open"].map((k,i) => c[i] ? `<span class="kw" style="border-color:${V[k][1]}">${V[k][0]} ${c[i]}</span>` : "").join("")}</p>
    <p class="muted" style="margin:4px 0 8px">AI가 공개 자료 본문과 대조하고 계산을 다시 한 결과입니다. "교재 대조 필요"는 공개 자료에서 근거를 찾지 못한 내용이니 교재로 확인하세요.</p>
    ${WEB ? `<button class="btn" data-fc="${id}">항목별 근거 보기</button>` : ""}<div id="fclist"></div></div>`;
}

/* ---------- 강의 탭 ---------- */
function lists(){
  const day = DAYMAP[studyDate()] || DAYS[0], dayIds = day.qids.length ? day.qids : (day.review || []);
  const nextIds = DAYS.filter(d => d.date >= studyDate() && d.kind === "study").slice(0, 7).flatMap(d => d.qids);
  const has = l => [...new Set(l)].filter(i => AUD[i]);
  return {today:["오늘의 강의", has(dayIds)], due:["복습할 때가 된 문항", has(dueList())], weak:["약점 문항", has(weakList())], week:["앞으로 7일 학습분", has(nextIds)],
    miss:["지난 날짜 중 안 들은 강의", has(DAYS.filter(d => d.date < TODAY).flatMap(d => d.qids)).filter(i => !heard(i))]};
}
function pickList(k){ if (k.startsWith("c:")) { const ids = D.questions.filter(q => q.category === k.slice(2) && AUD[q.id]).sort((a,b) => (a.day||"9").localeCompare(b.day||"9")).map(q => q.id); const un = ids.filter(i => !heard(i)); return un.length ? un : ids; } if (k.startsWith("t:")) return TOPIC[k.slice(2)].qids; return lists()[k][1]; }
function vLec(){
  if (!WEB) return `<h1>음성 강의</h1><div class="card">음성 강의는 웹 주소에서 들을 수 있습니다: <a href="https://0toher0.github.io/metal-pe-study/" target="_blank" rel="noopener">0toher0.github.io/metal-pe-study</a></div>`;
  const all = Object.keys(AUD), done = all.filter(heard).length, L = lists(), id = curId();
  let h = `<h1>음성 강의</h1><p class="muted">읽을 짬이 없을 때 틀어 두세요. 화면을 꺼도 이어지고, 한 편이 끝나면 다음 강의로 넘어갑니다. 목소리는 AI 합성 음성입니다.</p>
    <div class="card"><div class="row" style="justify-content:space-between"><b>들은 강의 ${done} / ${all.length}편</b><span class="muted">전체 약 ${Math.round(mins(all)/60)}시간 (${PL.rate}배속)</span></div><div class="progress" style="margin:8px 0 12px"><i style="width:${all.length ? done/all.length*100 : 0}%"></i></div>${vPick()}
    ${id ? `<div class="row" style="margin-top:12px"><button class="btn pri big" data-pl="toggle">${PL.on ? "❚❚ 멈춤" : "▶ 이어 듣기"}</button><span class="muted" style="flex:1;min-width:0">${esc(Q[id].text)}</span></div>` : ""}</div>`;
  h += `<h2>바로 듣기</h2><div class="grid g3">` + Object.entries(L).filter(([k,[,ids]]) => ids.length || k === "today").map(([k,[n,ids]]) => `<div class="card dday"><span class="muted">${n}</span><span class="n" style="font-size:24px">${ids.length}편 <small class="muted">약 ${mins(ids)}분</small></span><button class="btn ${k==="today"?"pri":""}" data-list="${k}" ${ids.length?"":"disabled"}>▶ 이어서 모두 듣기</button></div>`).join("") + `</div>`;
  h += `<h2>단원별 듣기</h2><div class="card">` + Object.keys(CAT_COLOR).map(c => { const ids = D.questions.filter(q => q.category === c && AUD[q.id]).map(q => q.id), n = ids.filter(heard).length;
    return `<div class="phase"><div><b style="border-left:5px solid ${CAT_COLOR[c]};padding-left:7px">${esc(c.replace(/^\d\. /,""))}</b><div class="muted">${n}/${ids.length}편</div></div><div class="progress"><i style="width:${ids.length ? n/ids.length*100 : 0}%"></i></div><button class="btn" data-list="c:${esc(c)}" ${ids.length?"":"disabled"}>▶ 듣기</button></div>`; }).join("") + `</div>`;
  h += `<h2>빈출 주제별 듣기</h2><div class="card"><table class="list">${D.topics.map(t => { const ids = t.qids.filter(i => AUD[i]); return `<tr><td><b>${esc(t.name)}</b><div class="muted">${ids.filter(heard).length}/${ids.length}편 · 약 ${mins(ids)}분</div></td><td style="text-align:right"><button class="btn" data-list="t:${esc(t.name)}" ${ids.length?"":"disabled"}>▶ 듣기</button></td></tr>`; }).join("")}</table></div>`;
  return h;
}

document.addEventListener("click", e => {
  const t = e.target.closest("[data-pl],[data-lec],[data-list],[data-plv],[data-plrate],[data-plsleep],[data-plseg],[data-script],[data-fc]"); if (!t) return;
  const d = t.dataset;
  if (d.lec) { curId() === d.lec ? toggle() : playList([d.lec]); }
  else if (d.list) { playList(pickList(d.list)); if (VIEW === "lec") render(); }
  else if (d.plv) setVoice(d.plv);
  else if (d.plrate) setRate(+d.plrate);
  else if (d.plsleep) { PL.sleep = d.plsleep === "end" ? "end" : +d.plsleep ? Date.now() + d.plsleep*60000 : 0; drawSheet(); }
  else if (d.plseg) { unlock(); playAt(curId(), +d.plseg); }
  else if (d.script) { const el = document.getElementById("script"); if (el.innerHTML) { el.innerHTML = ""; return; } el.innerHTML = `<p class="muted">받는 중…</p>`; getQ(d.script).then(x => { el.innerHTML = `<div class="segs">${x.segs.map(s => `<div><b>${esc(s.h)}</b>${esc(s.t)}</div>`).join("")}</div>`; }, err => { el.innerHTML = `<p class="muted">${esc(err.message)}</p>`; }); }
  else if (d.fc) { const el = document.getElementById("fclist"); if (el.innerHTML) { el.innerHTML = ""; return; } el.innerHTML = `<p class="muted">받는 중…</p>`; getQ(d.fc).then(x => { el.innerHTML = x.items.map(i => `<div class="theory"><span class="kw" style="border-color:${V[i.v][1]}">${V[i.v][0]}</span> <b>${esc(i.claim)}</b>${i.was ? `<div class="muted">고치기 전: ${esc(i.was)}</div>` : ""}<div class="muted">${esc(i.why)}${i.calc ? ` — ${esc(i.calc)}` : ""}</div>${i.url ? `<a href="${esc(i.url)}" target="_blank" rel="noopener">↗ ${esc(i.src || i.url)}</a>` : ""}</div>`).join(""); }, err => { el.innerHTML = `<p class="muted">${esc(err.message)}</p>`; }); }
  else ({toggle, sheet:openSheet, sheetx:closeSheet, prev:() => seek(-1), next:() => seek(1), pj:() => jump(-1), nj:() => jump(1), rate:() => setRate(SPEEDS[(SPEEDS.indexOf(PL.rate)+1) % SPEEDS.length]),
    close:() => { pausePl(); closeSheet(); PL.i = -1; PL.list = []; plSave(); drawBar(); if (VIEW === "lec") render(); }, go:() => { const id = curId(); closeSheet(); HIST.push([VIEW, ARG]); go("study", id); }})[d.pl]();
  if (VIEW === "lec" && d.pl === "toggle") render();
});
PL.seg = curId() ? Math.min(PL.pos[curId()] || 0, AUD[curId()].F.m.length - 1) : 0;
drawBar();
