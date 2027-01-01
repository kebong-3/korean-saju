"use strict";
/* 사주냥이 화면 스크립트 — 운세 달력·냥이 도사 대풀이.
   index.html 이 js/ 파일들을 순서대로(defer) 불러 하나의 전역 공간을 함께 쓴다. 모든 계산은 서버(/api/*)가 한다. */
// ───────────────────────── 시간대·운세 달력
function hoursStrip(h) {
  const now = new Date(Date.now() + 9 * 3600e3).getUTCHours(), cur = Math.floor(((now + 1) % 24) / 2);
  return `<div class="hours" aria-label="시간대별 운">${h["시진"].map((x, i) => {
    const cls = h["좋은시간"].includes(x["시"]) ? "good" : h["조심시간"].includes(x["시"]) ? "bad" : "";
    return `<div class="${cls} ${i === cur ? "now" : ""}" title="${esc(x["시간"])}시 ${esc(x["간지"])} ${esc(x["십성"])} ${x["점수"]}점"><span style="height:${Math.max(8, (x["점수"] - 30) * 1.1)}%"></span>${esc(x["시"][0])}</div>`;
  }).join("")}</div>`;
}
const calCls = (s) => (s >= 75 ? "gg" : s >= 63 ? "g" : s <= 47 ? "b" : "");
function renderCal(days) {
  const first = new Date(days[0].date + "T00:00:00"), pad = (first.getDay() + 6) % 7;
  const cells = days.map((x, i) => {
    const d = +x.date.slice(8), m = +x.date.slice(5, 7);
    return `<button type="button" data-cal="${x.date}" class="${calCls(x["점수"])} ${i === 0 ? "today" : ""} ${x["충"] ? "clash" : ""}">
      ${d === 1 || i === 0 ? `<small>${m}월</small>` : `<small>&nbsp;</small>`}${d}<em>${x["점수"]}</em></button>`;
  }).join("");
  const top = [...days].sort((a, b) => b["점수"] - a["점수"]).slice(0, 5);
  return `<div class="card"><div class="card-head"><h2>📅 앞으로 5주 운세 달력</h2><span class="badge">일진 기준</span></div>
    <div class="cal">${"월화수목금토일".split("").map((w) => `<div class="wd">${w}</div>`).join("")}${'<span class="blank" aria-hidden="true"></span>'.repeat(pad)}${cells}</div>
    <div class="legend"><span><i style="background:#bfeedd"></i>대길</span><span><i style="background:var(--mint-l)"></i>좋음</span><span><i style="background:var(--pink-l)"></i>살살</span><span><i style="background:var(--pink-d);border-radius:50%"></i>원국과 충</span></div>
    <p class="sub" style="margin:10px 0 0">날짜를 누르면 그날의 운세를 보고, 냥이 도사에게 자세히 들을 수 있다냥.</p></div>
    <div class="card tint-mint"><h2>🍀 냥이 추천 좋은 날 TOP 5</h2><div class="top-days">${top.map((x) => `<button type="button" data-cal="${x.date}">
      <b>${+x.date.slice(5, 7)}/${+x.date.slice(8)} (${x["요일"]})</b><span>${esc(x["간지"])}일 · ${T(x["십성"], true)}</span><b>${x["점수"]}점</b></button>`).join("")}</div>
      <p class="sub" style="margin:10px 0 0">이사·계약·고백·면접처럼 중요한 일은 순풍 부는 날에 잡으면 마음이 편하다냥.</p></div>`;
}
function openDay(dt) {
  const x = S.d["운세"]["달력"].find((v) => v.date === dt);
  if (!x) return;
  const mood = x["점수"] >= 63 ? "happy" : x["점수"] >= 48 ? "normal" : "think";
  openSheet(`<div class="term-head"><span data-nyang="${mood}" data-size="64"></span><div><h2>${+dt.slice(5, 7)}월 ${+dt.slice(8)}일 (${x["요일"]})</h2>
      <div class="term-mean">${esc(x["간지"])}(${esc(x["한글"])})일 · ${esc(x["십성"])} · ${x["점수"]}점</div></div></div>
    <div class="bubble lav" style="margin-bottom:14px">${T(x["한마디"])}${x["충"] ? "<br>원국과 부딪히는 글자가 들어오니 말과 일정은 여유 있게!" : ""}${x["합"] ? "<br>합이 들어 사람 운이 붙는 날이다냥." : ""}</div>
    <div id="day-story"><div class="loading" style="padding:14px 0"><span data-nyang="think" data-size="48"></span>냥이 도사가 그날을 들여다보는 중…</div></div>
    <button class="btn primary wide" type="button" data-read="day" data-day="${dt}" style="margin-bottom:8px">☀️ 냥이 도사에게 더 길게 듣기</button>`);
  api("/api/day", { birth: S.birth, day: dt }).then((j) => {
    const st = j["이야기"], el = $("#day-story");
    if (!el) return;
    el.innerHTML = st ? todayStory(st, "그날의 한마디").replace('class="card story-card"', 'class="story-card sheet-story"') : "";
    paintNyang(el);
  }).catch(() => { const el = $("#day-story"); if (el) el.innerHTML = ""; });
}

// ───────────────────────── 냥이 도사 대풀이 (논리 엔진이 쓰는 서술형 풀이 — 문단마다 근거 칩)
const READ_MENU = [["때를 보는 풀이", ["year", "day", "tomorrow", "week", "month", "daewoon", "turning"]],
  ["분야별 풀이", ["money", "love", "career", "health", "study", "move", "people"]],
  ["나를 아는 풀이", ["life", "self", "talent", "lucky", "mind", "family", "compat", "child"]]];
const married = () => S.birth?.marital === "기혼";
function kindInfo(id) {
  if (id === "tomorrow") return { id, title: "내일의 운세", icon: "🌙", desc: "내일 하루를 미리 귀띔" };
  if (id === "love" && married()) return { id, title: "부부운", icon: "💑", desc: "우리 부부 사용 설명서" };
  return S.kinds.find((k) => k.id === id) || { id, title: id, icon: "🐾", desc: "" };
}
function readMenu() {
  if (!S.kinds.length) return "";
  const btn = (id) => { const k = kindInfo(id); return `<button type="button" data-read="${id}"><i class="i3w">${ic3d(id === "love" ? (married() ? "marriage" : "love") : READ_IC[id] || "paw", 50)}</i>${esc(k.title)}<small>${esc(k.desc)}</small></button>`; };
  return `<div class="card tint-lav"><div class="card-head"><h2>🐾 냥이 도사 대풀이</h2><span class="badge">모두 무료</span></div>
    <p class="sub" style="margin:-4px 0 12px">모든 문장 아래에 <b>근거 칩</b>이 붙어요. 내 사주의 어느 글자를 보고 한 말인지 바로 확인할 수 있다냥.</p>
    ${READ_MENU.map(([t, ids]) => `<h3 class="menu-h">${t}</h3><div class="rd-menu">${ids.filter((id) => id !== "child" || (S.birth?.kids || 0) > 0).map(btn).join("")}</div>`).join("")}</div>`;
}
const kstDate = (offset = 0) => new Date(Date.now() + 9 * 3600e3 + offset * 864e5).toISOString().slice(0, 10);
function hashStr(t) { let h = 0; for (const c of t) h = (h * 31 + c.charCodeAt(0)) | 0; return (h >>> 0).toString(36); }
function readFrom(id, day) {
  if (id === "tomorrow") return openReading("day", { day: kstDate(1), title: "내일의 운세" });
  if (id === "day") return openReading("day", { day: day || kstDate(0), title: !day || day === kstDate(0) ? "오늘의 운세" : `${+day.slice(5, 7)}월 ${+day.slice(8)}일 운세` });
  if (id === "compat") {
    const p = JSON.parse(localStorage.getItem("nyang:partner") || "null");
    if (p) return openReading("compat", { partner: p });
    showTab("compat"); return;
  }
  if (id === "child") {
    const kids = JSON.parse(localStorage.getItem("nyang:kids") || "[]");
    if (kids.length === 1) return openReading("child", { partner: kids[0], title: `${kids[0].name || "아이"}와 나, 자녀 궁합` });
    compatMode = "family"; renderCompat(); showTab("compat"); return;
  }
  return openReading(id);
}
/** 같은 사람·같은 날이면 글이 같다(서버가 그날 씨앗으로 문장을 고른다). 날짜가 바뀌면 표현이 달라지므로 지난 글은 지운다 */
function rdCacheKey(kind, o) {
  return `nyang:rd3:${kstDate(0)}:${hashStr(JSON.stringify(S.birth))}:${kind}${o.day ? ":" + o.day : ""}${o.long ? ":long" : ""}${o.partner ? ":" + hashStr(JSON.stringify(o.partner)) : ""}${o.text ? ":" + hashStr(o.text) : ""}`;
}
function rdPrune() {
  try { Object.keys(localStorage).filter((k) => k.startsWith("nyang:rd2:") || (k.startsWith("nyang:rd3:") && !k.startsWith(`nyang:rd3:${kstDate(0)}:`))).forEach((k) => localStorage.removeItem(k)); } catch { /* 저장소 없음 */ }
}
let rdCtl = null;
function closeReader() { sayStop(); rdCtl?.abort(); rdCtl = null; $("#reader").hidden = true; document.body.style.overflow = ""; }
async function openReading(kind, o = {}) {
  track("reading", { k: kind });
  const k = kindInfo(kind), title = (o.title || k.title) + (o.long ? " · 길게" : "");
  const R = $("#reader"), body = $("#rd-body");
  sayStop();
  if (R.hidden) history.pushState({ reader: 1 }, "");
  R.hidden = false; document.body.style.overflow = "hidden";
  $("#rd-title").textContent = `${k.icon} ${title}`;
  const nm = nim();
  body.innerHTML = `<div class="rd-hero"><span class="float" data-nyang="think" data-size="104"></span>
      <div class="bubble big" id="rd-intro">흠흠… ${esc(nm)}의 <b>${esc(title)}</b>이라.<br>냥이 도사가 ${o.long ? "2천 년 묵은 두루마리를 통째로 펼치는" : "핵심만 쏙쏙 골라내는"} 중이다냥…</div></div>
    <article class="scroll-paper" id="rd-text"><p><span class="typing"></span></p></article>
    ${o.long ? "" : `<button class="btn lav wide" type="button" id="rd-long" hidden style="margin-top:14px">📜 길게 듣기 — 설화·자세한 풀이까지</button>`}
    <div class="rd-actions" id="rd-actions" hidden><button class="ghost" type="button" id="rd-copy">📋 복사</button><button class="ghost" type="button" id="rd-share">📤 공유</button>${kind === "day" && (!o.day || o.day === kstDate(0)) ? '<button class="ghost" type="button" data-story="today">🖼️ 카드로 공유</button>' : ""}</div>
    <p class="rd-note" id="rd-note">사주는 정답지가 아니라 지도다냥. 건강·법률·투자 판단은 전문가와 상의해 줘!</p>`;
  paintNyang(body);
  $(".rd-scroll", R).scrollTop = 0;
  const box = $("#rd-text"), key = rdCacheKey(kind, o);
  const render = (txt) => { box.innerHTML = md(txt, new Set()); };
  const finish = (txt, note) => {
    if (key) saveViewed({ key, kind, o: { ...o }, title, icon: k.icon, sub: o.day ? o.day : "" });
    $("#rd-actions").hidden = false;
    const lb = $("#rd-long");
    if (lb) { lb.hidden = false; lb.onclick = () => openReading(kind, { ...o, long: true }); }
    $("#rd-intro").innerHTML = `${esc(nm)}의 <b>${esc(title)}</b>, 냥이 도사가 다 풀었다냥! 🐾`;
    if (note) $("#rd-note").textContent = note;
    const plain = plainText(txt);
    $("#rd-copy").onclick = async () => { try { await navigator.clipboard.writeText(`[사주냥이] ${title}\n\n${plain}\n\n${location.origin}/`); $("#rd-copy").textContent = "✅ 복사됨"; } catch { /* 무시 */ } };
    $("#rd-share").onclick = async () => {
      const data = { title: `사주냥이 · ${title}`, text: plain.slice(0, 600) + "…", url: location.origin };
      if (navigator.share) { try { await navigator.share(data); } catch { /* 취소 */ } } else $("#rd-copy").click();
    };
  };
  const cached = key && localStorage.getItem(key);
  const SAME = "같은 날에는 같은 글이 나오고, 내일 다시 오면 표현이 달라진다냥. 사주는 정답지가 아니라 지도! 건강·법률·투자 판단은 전문가와 상의해 줘.";
  if (cached) { render(cached); finish(cached, SAME); return; }

  rdCtl?.abort(); rdCtl = new AbortController();
  const ctl = rdCtl;
  let text = "", err = "", ended = false;
  try {
    const r = await fetch("/api/reading", { method: "POST", headers: { "Content-Type": "application/json" }, signal: ctl.signal,
      body: JSON.stringify({ birth: S.birth, kind, partner: o.partner || null, day: o.day || null, text: o.text || "", long: !!o.long }) });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "냥이 도사가 잠깐 자리를 비웠다냥");
    const reader = r.body.getReader(), dec = new TextDecoder();
    let buf = "", last = 0;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 2);
        if (!line.startsWith("data: ")) continue;
        const ev = JSON.parse(line.slice(6));
        if (ev.t) text += ev.t;
        if (ev.done) ended = true;
      }
      if (Date.now() - last > 120) { render(text + " ▍"); last = Date.now(); }
    }
  } catch (e) { if (e.name === "AbortError") return; err = kindErr(e); }
  if (!ended && !err) err = "글이 중간에 끊겼다냥. 다시 불러 줘!";
  if (ctl !== rdCtl) return;
  render(text);
  if (err) box.insertAdjacentHTML("beforeend", `<p class="error">${esc(err)}</p><button class="btn lav wide" type="button" id="rd-retry">다시 불러 보기</button>`);
  $("#rd-retry")?.addEventListener("click", () => openReading(kind, o));
  if (text && !err && key) { try { rdPrune(); localStorage.setItem(key, text); } catch { /* 저장 공간 부족 */ } }
  if (text && !err) finish(text, SAME);
}
