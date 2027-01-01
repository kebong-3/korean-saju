"use strict";
/* 사주냥이 화면 스크립트 — 🔊 읽어 주기(풀잎TTS, 기기 안에서 합성). 합성 파일은 /tts/ 에 있고 처음 들을 때 한 번만 받는다.
   index.html 이 js/ 파일들을 순서대로(defer) 불러 하나의 전역 공간을 함께 쓴다. */
// 목소리: 풀잎·서리·바람은 PulipTTS의 세 목소리. 클로드는 바람 목소리를 Claude가 차분하게 맞춘 설정이다(Anthropic 공식 음성이 아님).
const VOICES = [
  { id: "pulip", e: "🌿", n: "풀잎", d: "밝고 다정하게 · 기본", o: { voice: 0, speed: 1, pitch: 0, range: 1 }, gap: 0.26 },
  { id: "claude", e: "🧡", n: "클로드", d: "차분하고 또박또박", o: { voice: 2, speed: 0.92, pitch: -1, range: 0.85 }, gap: 0.38 },
  { id: "seori", e: "❄️", n: "서리", d: "맑고 단정하게", o: { voice: 1, speed: 1, pitch: 0, range: 1 }, gap: 0.26 },
  { id: "baram", e: "🍃", n: "바람", d: "시원하고 편안하게", o: { voice: 2, speed: 1, pitch: 0, range: 1 }, gap: 0.26 },
];
const VOICE_MB = 10;
const myVoice = () => VOICES.find((v) => v.id === store.get("voice", "pulip")) || VOICES[0];
const canPulip = () => typeof Worker === "function" && typeof WebAssembly === "object" && typeof DecompressionStream === "function" && !!(window.AudioContext || window.webkitAudioContext) && "caches" in window;
const canDevice = () => "speechSynthesis" in window && typeof SpeechSynthesisUtterance === "function";
const canSay = () => canPulip() || canDevice();
const sayBtn = () => (canSay() ? '<button type="button" class="say-btn" data-sayit aria-label="소리 내어 읽어 주기">🔊 들려줘</button>' : "");
const Say = { w: null, ready: false, id: 0, ctx: null, nodes: [], marks: [], next: 0, req: null, btn: null, tick: 0, on: false };

/** 화면의 글을 읽을 문장으로: 근거 칩·단추·그림 글자는 빼고, 한자는 한글로 바꾼다 */
const SAY_HANJA = { 甲: "갑", 乙: "을", 丙: "병", 丁: "정", 戊: "무", 己: "기", 庚: "경", 辛: "신", 壬: "임", 癸: "계", 子: "자", 丑: "축", 寅: "인", 卯: "묘", 辰: "진", 巳: "사", 午: "오", 未: "미",
  申: "신", 酉: "유", 戌: "술", 亥: "해", 木: "목", 火: "화", 土: "토", 金: "금", 水: "수" };
function sayText(t) {
  return String(t || "").replace(/(\d+월)\((\d{4})\)/g, "$2년 $1").replace(/([가-힣]+)\([\u4e00-\u9fff]+\)/g, "$1").replace(/[\u4e00-\u9fff]/g, (c) => SAY_HANJA[c] || "")
    .replace(/(\d)\s*~\s*(\d)/g, "$1에서 $2").replace(/[\p{Extended_Pictographic}\u200d\ufe0f]/gu, "").replace(/\s*[·/]\s*/g, ", ").replace(/[“”‘’'"『』「」]/g, "").replace(/[()[\]{}#*_]/g, " ").replace(/…+/g, ".").replace(/[—–→]/g, ", ")
    .replace(/\s+/g, " ").replace(/\s+([,.!?])/g, "$1").trim();
}
/** el 안의 문단들 → [{t, el}]. 너무 긴 문장은 쉼표에서 나눈다 */
function sayLines(el) {
  const blocks = [...el.querySelectorAll("h2,h3,p,li,.sayit")].filter((b) => !b.closest("[hidden],button,.sub,.evs") && !b.querySelector("h2,h3,p,li"));
  const out = [];
  for (const b of blocks.length ? blocks : [el]) {
    const c = b.cloneNode(true); c.querySelectorAll(".evs,button,svg,[data-nyang],.nosay").forEach((x) => x.remove());
    const t = sayText(c.textContent);
    for (let s of t.split(/(?<=[.!?])\s+/)) {
      s = s.trim(); if (!/[가-힣0-9a-z]/i.test(s)) continue;
      if (s.length <= 90) { out.push({ t: s, el: b }); continue; }
      let cur = ""; for (const w of s.split(/(?<=,)\s+|(?<=\s)(?=\S)/)) { if ((cur + w).length > 80 && cur) { out.push({ t: cur.trim(), el: b }); cur = ""; } cur += w; } if (cur.trim()) out.push({ t: cur.trim(), el: b });
    }
  }
  return out;
}

function sayBar(html) {
  let b = $("#say-bar");
  if (!html) { b?.remove(); return; }
  if (!b) { document.body.insertAdjacentHTML("beforeend", '<div id="say-bar" class="say-bar" role="status"></div>'); b = $("#say-bar"); }
  b.innerHTML = html;
}
function sayShow(state, pct = 0) {
  const v = myVoice();
  if (state === "load") sayBar(`<span class="sb-e">${v.e}</span><span class="sb-t"><b>목소리를 받는 중 ${Math.round(pct * 100)}%</b><small>처음 한 번만 · 약 ${VOICE_MB}MB</small><i class="sb-p" style="width:${Math.round(pct * 100)}%"></i></span><button type="button" data-saystop>그만</button>`);
  else if (state === "wait") sayBar(`<span class="sb-e">${v.e}</span><span class="sb-t"><b>목을 가다듬는 중…</b></span><button type="button" data-saystop>그만</button>`);
  else if (state === "on") sayBar(`<span class="sb-e sb-on">${v.e}</span><span class="sb-t"><b>${v.n} 목소리로 읽는 중</b><small>기기 안에서 만드는 소리예요</small></span><button type="button" data-voices>목소리</button><button type="button" data-saystop>⏹ 멈추기</button>`);
  else if (state === "dev") sayBar('<span class="sb-e">📱</span><span class="sb-t"><b>폰 기본 목소리로 읽는 중</b></span><button type="button" data-voices>목소리</button><button type="button" data-saystop>⏹ 멈추기</button>');
  else sayBar("");
}
function sayBoot() {
  if (Say.w) return;
  Say.w = new Worker("/tts/worker.js?v=1", { type: "module" });
  const broke = () => { Say.w?.terminate(); Say.w = null; Say.ready = false; if (Say.req) { const r = Say.req; sayStop(); toast("목소리를 불러오지 못해서 폰 기본 목소리로 읽을게냥."); sayDevice(r.src); } };
  Say.w.onerror = broke;
  Say.w.onmessage = ({ data: m }) => {
    if (m.type === "progress") { if (Say.req) sayShow("load", m.value); }
    else if (m.type === "ready") { Say.ready = true; store.set("voiceGot", 1); if (Say.req) { sayShow("wait"); sayFlush(); } }
    else if (m.type === "error") { if (m.id === undefined) broke(); else if (m.id === Say.id) { const src = Say.src; sayStop(); sayDevice(src); } }
    else if (m.type === "chunk" && m.id === Say.id) sayPush(m);
  };
  Say.w.postMessage({ type: "init", id: 0 });
}
function sayFlush() { const r = Say.req; Say.req = null; if (r) Say.w.postMessage({ type: "speak", id: r.id, lines: r.src.map((x) => x.t), ...r.v.o }); }
function sayPush({ i, last, pcm }) {
  const ctx = Say.ctx;
  if (pcm.length) {
    const buf = ctx.createBuffer(1, pcm.length, 24000); buf.copyToChannel(pcm, 0);
    const n = ctx.createBufferSource(); n.buffer = buf; n.connect(ctx.destination);
    const t = Math.max(ctx.currentTime + 0.04, Say.next); n.start(t);
    const other = Say.src[i + 1] && Say.src[i + 1].el !== Say.src[i].el;
    Say.next = t + buf.duration + Say.gap + (other ? 0.25 : 0);
    Say.nodes.push(n); Say.marks.push({ t, el: Say.src[i].el });
    if (!Say.on) { Say.on = true; sayShow("on"); }
  }
  if (last) { if (Say.nodes.length) Say.nodes[Say.nodes.length - 1].onended = () => sayStop(); else sayStop(); }
}
function sayMark() {
  if (!Say.ctx || !Say.marks.length) return;
  const now = Say.ctx.currentTime; let el = null;
  for (const m of Say.marks) { if (m.t > now) break; el = m.el; }
  if (el === Say.cur) return;
  Say.cur?.classList.remove("saying"); Say.cur = el; el?.classList.add("saying");
  if (el && Say.follow) el.scrollIntoView({ behavior: "smooth", block: "center" });
}
function sayStop() {
  Say.id++; Say.req = null; Say.on = false;
  for (const n of Say.nodes) { n.onended = null; try { n.stop(); } catch { /* 이미 끝남 */ } }
  Say.nodes = []; Say.marks = []; clearInterval(Say.tick);
  Say.cur?.classList.remove("saying"); Say.cur = null;
  if (Say.ready) Say.w.postMessage({ type: "cancel", id: Say.id });
  if (canDevice()) speechSynthesis.cancel();
  if (Say.btn) { Say.btn.textContent = Say.btn.dataset.lb || "🔊 들려줘"; Say.btn = null; }
  sayShow("off");
}
function sayDevice(src) {
  if (!canDevice()) { toast("이 기기에서는 읽어 주기를 쓸 수 없다냥."); return; }
  const id = ++Say.id; sayShow("dev");
  src.forEach((x, i) => { const u = new SpeechSynthesisUtterance(x.t); u.lang = "ko-KR"; u.rate = 0.95;
    if (i === src.length - 1) u.onend = () => { if (id === Say.id) sayStop(); }; speechSynthesis.speak(u); });
}
function sayStart(src, btn, device = false) {
  sayStop();
  if (!src.length) { toast("읽을 글이 아직 없다냥."); return; }
  Say.src = src; Say.follow = !!btn?.dataset.follow;
  if (btn) { btn.dataset.lb = btn.dataset.lb || btn.textContent; btn.textContent = "⏹ 멈추기"; Say.btn = btn; }
  if (device || !canPulip()) { sayDevice(src); return; }
  const AC = window.AudioContext || window.webkitAudioContext;
  Say.ctx = Say.ctx || new AC(); if (Say.ctx.state === "suspended") Say.ctx.resume();   // 손가락으로 누른 바로 그 순간에 켜야 아이폰에서 소리가 난다
  const v = myVoice(); Say.next = 0; Say.gap = v.gap; Say.req = { id: Say.id, src, v };
  Say.tick = setInterval(sayMark, 200);
  track("speak", { v: v.id });
  if (Say.ready) { sayShow("wait"); sayFlush(); } else { sayShow("load", 0); sayBoot(); }
}
/** 단추 → 읽을 곳. 처음이면 내려받는 크기를 먼저 알린다 */
function sayFrom(btn) {
  if (Say.btn === btn) { sayStop(); return; }
  const box = btn.id === "rd-speak" ? $("#rd-text") : btn.dataset.sayit ? $(btn.dataset.sayit) : btn.closest("[data-say]");
  if (!box) return;
  const src = sayLines(box);
  if (!canPulip() || Say.ready || store.get("voiceGot", 0)) { sayStart(src, btn); return; }
  openSheet(`<div class="term-head"><span data-nyang="happy" data-size="64"></span><div><h2>🔊 냥이가 읽어 줄까?</h2><div class="term-mean">목소리 파일을 처음 한 번만 받아요 (약 ${VOICE_MB}MB)</div></div></div>
    ${voicePick()}
    <button class="btn primary wide" type="button" id="say-go" style="margin-top:12px">받고 듣기</button>
    ${canDevice() ? '<button class="ghost wide" type="button" id="say-dev" style="margin:8px 0">받지 않고 폰 기본 목소리로 듣기</button>' : ""}
    <p class="fine">글은 기기 밖으로 나가지 않고, 소리도 기기 안에서 만들어요. 데이터가 걱정되면 와이파이에서 받아 줘.</p>`);
  $("#say-go").addEventListener("click", () => { closeSheet(); sayStart(src, btn); });
  $("#say-dev")?.addEventListener("click", () => { closeSheet(); sayStart(src, btn, true); });
}
const voicePick = () => `<div class="voice-pick" role="radiogroup" aria-label="목소리">${VOICES.map((v) => `<button type="button" role="radio" aria-checked="${v === myVoice()}" data-voice="${v.id}" class="${v === myVoice() ? "on" : ""}"><i>${v.e}</i><b>${v.n}</b><small>${v.d}</small></button>`).join("")}</div>`;
function openVoices() {
  openSheet(`<h2 style="margin:0 0 10px">🔊 목소리 고르기</h2>${voicePick()}
    <button class="btn primary wide" type="button" id="voice-try" style="margin:12px 0 8px">지금 목소리로 들어 보기</button>
    <p class="fine">풀잎·서리·바람은 오픈소스 음성 <a href="https://heavyrain39.github.io/PulipTTS/" target="_blank" rel="noopener">PulipTTS</a>의 목소리예요(실존 인물 아님, Apache-2.0).<br>'클로드'는 Claude가 말의 빠르기와 높낮이를 차분하게 맞춘 설정이고, Anthropic의 공식 음성은 아니에요. <a href="/tts/NOTICE.txt" target="_blank">오픈소스 고지</a></p>`);
  $("#voice-try").addEventListener("click", () => sayStart([{ t: "안녕, 나는 사주냥이.", el: $("#voice-try") }, { t: "오늘도 네 편에서 천천히 읽어 줄게.", el: $("#voice-try") }], null));
}
document.addEventListener("click", (e) => {
  const vb = e.target.closest("[data-voice]");
  if (vb) {
    store.set("voice", vb.dataset.voice); track("voice", { v: vb.dataset.voice });
    $$("[data-voice]").forEach((b) => { const on = b === vb; b.classList.toggle("on", on); b.setAttribute("aria-checked", on); });
    if (Say.on && Say.ready) { const btn = Say.btn, src = Say.src, at = Math.max(0, src.findIndex((x) => x.el === Say.cur)); sayStart(src.slice(at), btn); }   // 읽던 문단부터 새 목소리로
    return;
  }
  if (e.target.closest("[data-saystop]")) { sayStop(); return; }
  if (e.target.closest("[data-voices]")) { openVoices(); return; }
  const b = e.target.closest("[data-sayit],#rd-speak");
  if (b) sayFrom(b);
});
{ const b = document.getElementById("rd-speak"); if (b && canSay()) b.hidden = false; }
