"""논리 풀이 엔진 — AI 없이, 계산값(근거)만으로 냥이 도사의 풀이를 쓴다.

순서: ① evidence() 사주에서 근거를 구조화해 뽑고 → ② 근거에 맞는 문장 블록(logic_text)을 고르고 → ③ 문장마다 근거 칩을 붙인다.
- 같은 사람은 같은 날 같은 글을 보고, 날이 바뀌면 표현이 바뀐다(Pen). 난수를 쓰지 않는다.
- 사주에서 나온 말이 아니면(생활 팁·질문·안전 안내) 칩에 그렇게 적는다. 근거 없는 말을 근거 있는 척하지 않는다.
- 본문 속 칩 표기: ⟦칩⟧ — 화면(core.js md)은 작은 알약으로 그리고, 복사·공유·읽어 주기에서는 뺀다.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, timedelta

from ksaju import read_compatibility
from ksaju.core import BRANCH_ELEMENT, BRANCHES, BRANCHES_KO, ELEMENTS, STEM_ELEMENT, STEMS, STEMS_KO, Pillar, year_index
from ksaju.texts import ELEMENT_ADVICE

from . import fortune as F
from . import logic_text as T
from .counsel import NATURE_SHORT, ORGAN

GROUP = F.GROUP
TIP, ASK, SAFE = "생활 제안", "냥이의 질문", "안전 안내"   # 사주에서 나온 말이 아니라는 표시
CHIP = re.compile(r"\s*⟦[^⟧]*⟧")
FEED = {"비겁": "식상", "식상": "재성", "재성": "관성", "관성": "인성", "인성": "비겁"}


def strip_chips(text: str) -> str:
    return CHIP.sub("", text)


def josa(w: str, pair: str) -> str:
    """josa('병인(丙寅)', '과와') → '병인(丙寅)과'. pair는 (받침 있을 때, 없을 때)."""
    core = re.sub(r"\([^)]*\)$", "", w)
    last = core[-1:] if core else ""
    has = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    a, b = {"과와": ("과", "와"), "이가": ("이", "가"), "을를": ("을", "를"), "은는": ("은", "는"), "이다": ("이다", "다")}[pair]
    return "네가" if core == "너" and pair == "이가" else w + (a if has else b)


class Pen:
    """문장 고르기 — 사람(사주)마다 시작점이 다르고, 날짜가 하루 지나면 다음 변형으로 넘어간다."""

    def __init__(self, r, day: date, kind: str, seen: str = ""):
        c = r.chart
        self.seen = seen   # 상담에서 앞서 한 말 — 같은 문장을 되풀이하지 않는다
        who = "".join(p.hanja for p in c.pillars) + c.birth.gender + ("" if c.hour else "?")
        self.base, self.turn, self.used = f"{who}|{kind}", day.toordinal(), set()

    def pick(self, key: str, options: list[str], avoid: str = "") -> str:
        xs = [x for x in options if not (avoid and re.search(avoid, x))] or options
        k = int(hashlib.md5(f"{self.base}|{key}".encode()).hexdigest(), 16) + self.turn
        for i in range(len(xs)):           # 한 글 안에서 같은 문장을 두 번 쓰지 않는다
            x = xs[(k + i) % len(xs)]
            if x not in self.used and not (self.seen and x in self.seen):
                break
        self.used.add(x)
        return x


class Doc:
    def __init__(self):
        self.rows: list[tuple] = []

    def h(self, title: str):
        self.rows.append(("h", title))

    def p(self, text: str, *chips: str):
        """한 문단 = 같은 근거에서 나온 말. 근거(칩) 없이는 쓸 수 없다."""
        chips = [c for c in chips if c]
        if not chips:
            raise ValueError(f"근거 칩이 없는 문장: {text[:40]}")
        if text:
            self.rows.append(("p", text.strip(), list(dict.fromkeys(chips))))

    def text(self) -> str:
        out = []
        for i, row in enumerate(self.rows):
            if row[0] == "h":
                if i + 1 < len(self.rows) and self.rows[i + 1][0] == "p":  # 빈 장은 만들지 않는다
                    out.append(f"### {row[1]}")
            else:
                out.append(row[1] + " " + "".join(f"⟦{c}⟧" for c in row[2]))
        return "\n\n".join(out)


# ═══════════════════════════════════════ ① 근거 추출
def _level(p: float) -> str:
    return "hi" if p >= 28 else "lo" if p < 12 else "mid"


def _tier(s: int) -> str:
    return "hi" if s >= 62 else "mid" if s >= 48 else "lo"


LEVEL_WORD = {"hi": "많은 편", "mid": "알맞음", "lo": "적은 편"}


def evidence(r, fx: dict, today: date) -> dict:
    """풀이·상담·AI가 함께 쓰는 단 하나의 근거 묶음. 여기 없는 값은 어디에서도 말하지 않는다."""
    c, a = r.chart, r.analysis
    y, life = fx["신년운세"], fx["평생운"]
    ds, db = c.day.stem, c.day.branch
    gw, ew = a.group_weight, a.element_weight
    top, low = max(gw, key=gw.get), min(gw, key=gw.get)
    mx, mn = max(ew, key=ew.get), min(ew, key=ew.get)
    sg, _ = y["십성"].split("/")
    cur = life["현재"]
    spouse = "관성" if c.birth.gender == "여" else "재성"
    strong = "강" if "신강" in a.strength else "약" if "신약" in a.strength else "중"
    return {
        "일간": STEMS[ds], "일간한글": STEMS_KO[ds] + ELEMENTS[STEM_ELEMENT[ds]], "비유": NATURE_SHORT[STEMS[ds]],
        "일주": f"{c.day.hangul}({c.day.hanja})", "일지": f"{BRANCHES_KO[db]}({BRANCHES[db]})",
        "월지": f"{BRANCHES_KO[c.month.branch]}({BRANCHES[c.month.branch]})",
        "일지십성": a.ten_gods["일"]["지지"], "월지십성": a.ten_gods["월"]["지지"],
        "강약": a.strength, "강약꼴": strong, "격국": a.gyeokguk,
        "십성": gw, "강한십성": top, "약한십성": low, "오행": ew, "센오행": mx, "옅은오행": mn,
        "용신": a.yongshin, "희신": a.huishin, "기신": a.gishin,
        "배우자별": spouse, "신살": [s.name for s in a.sinsal], "원국작용": [str(x) for x in a.relations],
        "해": y["연도"], "세운": y["간지"][:2], "세운십성": sg, "세운그룹": GROUP[sg], "테마": y["테마"],
        "총운": y["총운"], "분야": y["분야"], "분야근거": y["분야근거"], "일지충": y["일지충"], "일지합": y["일지합"], "월지충": y["월지충"],
        "대운": cur, "다음대운": life["다음"], "전성기": life["전성기"], "대운들": life["대운"],
        "오늘": {k: fx["오늘운세"][k] for k in ("date", "일진", "점수", "등급", "십성")},
        "이번달": fx["이번달"], "앞으로": fx["앞으로10년"], "타이밍": {t["목적"]: t for t in fx["타이밍"]}, "월별": y["월별"],
        "좋은달": y["좋은달표시"], "조심할달": y["조심할달표시"],
    }


def _vars(e: dict) -> dict:
    g, cm = e["십성"], e["이번달"] or {}
    return {
        "stem_ko": e["일간한글"], "nature": e["비유"], "branch": e["일지"], "mbranch": e["월지"], "gyeok": e["격국"],
        "mb_gwa": josa(e["월지"], "과와"), "b_ga": josa(e["일지"], "이가"),
        "jae": g["재성"], "ins": g["인성"], "bi": g["비겁"], "top": e["강한십성"], "topp": g[e["강한십성"]],
        "max_el": e["센오행"], "yong": e["용신"], "year": e["해"], "theme": e["테마"], "start_age": e["대운들"][0]["나이"],
        "mganji": cm.get("간지", ""), "mgod": (cm.get("십성") or "").split("/")[0], "mgod_ida": josa((cm.get("십성") or "").split("/")[0], "이다"),
        "mstart": cm.get("시작", ""),
    }


def _pm(n: int) -> str:
    return f"{n:+d}" if n else "0"


def chip_year(e: dict) -> str:
    return f"{e['해']} {e['세운']}년 · {e['세운십성']}"


def chip_group(e: dict, g: str) -> str:
    return f"{g} {e['십성'][g]}% · {LEVEL_WORD[_level(e['십성'][g])]}"


OPEN_CHIP = {
    "life": lambda e: f"일간 {e['일간']}", "year": chip_year, "money": lambda e: chip_group(e, "재성"), "love": lambda e: f"일지 {e['일지']} · {e['일지십성']}",
    "career": lambda e: f"격국 {e['격국']}", "health": lambda e: f"{e['센오행']} {e['오행'][e['센오행']]}% · 가장 많음", "study": lambda e: chip_group(e, "인성"),
    "move": lambda e: f"월지 {e['월지']} · 일지 {e['일지']}", "daewoon": lambda e: f"대운수 {e['대운들'][0]['나이']}", "self": lambda e: f"일간 {e['일간']}",
    "talent": lambda e: f"{e['강한십성']}이 강한 사주", "turning": lambda e: "앞으로 10년 세운 점수", "people": lambda e: chip_group(e, "비겁"),
    "lucky": lambda e: f"용신 {e['용신']}", "family": lambda e: f"월지 {e['월지']} · 일지 {e['일지']}", "mind": lambda e: f"일간 {e['일간']}",
}

# ═══════════════════════════════════════ ② 장(章) 조립 도구
FIELD = {"money": "재물운", "love": "연애운", "career": "직업운", "health": "건강운", "study": "학업운", "people": "인간관계"}
STAR = {"money": "재성", "career": "관성", "study": "인성", "people": "비겁"}
TIMING = {"money": "돈·부업", "love": "연애·소개팅", "career": "이직·취업", "study": "시험·자격증", "move": "이사·계약"}
TIMING_CHIP = {"money": "재성·식상이 드는 달", "love": "인연의 별·식상이 드는 달", "career": "관성·인성이 드는 달", "study": "인성·관성이 드는 달", "move": "합이 들고 형이 없는 달"}
SINGLE = r"인연|혼자여도|말을 걸|가볍게 지나가던|만남이|소개"   # 기혼에게는 쓰지 않는 말


class Writer:
    def __init__(self, kind: str, r, fx: dict, today: date, prof: dict | None = None, long: bool = False, who: str = ""):
        self.kind, self.r, self.fx, self.today, self.long = kind, r, fx, today, long
        self.nm = who if who and who != "사용자" else "너"
        self.e, self.pen, self.d = evidence(r, fx, today), Pen(r, today, kind), Doc()
        self.married, self.kids = (prof or {}).get("결혼") == "기혼", int((prof or {}).get("자녀") or 0)
        self.v = _vars(self.e)

    def open(self, chip: str = "", **extra):
        self.d.p(self.pen.pick("open", T.OPEN[self.kind]).format(**{**self.v, **extra}), chip or OPEN_CHIP[self.kind](self.e))

    def say(self, key: str, options: list[str], *chips: str, **v):
        self.d.p(self.pen.pick(key, options, SINGLE if self.married else "").format(**v) if v else self.pen.pick(key, options, SINGLE if self.married else ""), *chips)

    # 여러 풀이가 함께 쓰는 문단
    def natal(self, dom: str):
        g = self.e["강한십성"]
        self.say("natal:" + dom, T.NATAL[dom][g], f"{g}이 강한 사주 · {self.e['십성'][g]}%")

    def star(self, dom: str):
        g = STAR.get(dom) or self.e["배우자별"]
        opts = T.LOVE_MARRIED_LEVEL if dom == "love" and self.married else T.LEVEL[dom]
        self.say("level:" + dom, opts[_level(self.e["십성"][g])], chip_group(self.e, g))

    def year_in(self, dom: str):
        opts = T.LOVE_MARRIED_YEAR if dom == "love" and self.married else T.YEARIN[dom]
        self.say("year:" + dom, opts[self.e["세운그룹"]], chip_year(self.e))

    def score(self, dom: str):
        f = FIELD[dom]
        s, why = self.e["분야"][f], self.e["분야근거"][f]
        name = {"연애운": "부부·사랑운"}.get(f, f) if self.married else f
        self.d.p(f"{self.e['해']}년 {josa(name, '은는')} {s}점. " + self.pen.pick("tier:" + dom, T.TIER[f][_tier(s)], SINGLE if self.married else ""),
                 *([f"{w['말']} {w['점']:+g}" for w in why] or [f"총운 {self.e['총운']}점 그대로"]))

    def when(self, dom: str):
        t = self.e["타이밍"][TIMING[dom]]
        if t["추천"]:
            self.d.p(f"{self.e['해']}년 안에서는 {josa('·'.join(t['추천']), '이가')} 이 일과 잘 맞는 달이다냥. 중요한 일정은 이쪽으로 모아 봐.", f"월운 · {TIMING_CHIP[dom]}")
        if t["피할"]:
            self.d.p(f"{'·'.join(t['피할'])}에는 큰 결정을 미루고 준비만 해 두라냥.", "월운 점수가 낮은 달")
        if t["추천해"] and self.long:
            self.d.p(f"멀리 보면 {'·'.join(str(x) for x in t['추천해'])}년에 같은 기운이 다시 들어온다냥.", "세운 십성과 점수")

    def element(self, over: bool = True, under: bool = True):
        e = self.e
        if over:
            self.say("over", T.ELEM_OVER[e["센오행"]], f"{e['센오행']} {e['오행'][e['센오행']]}% · 가장 많음")
        if under:
            self.say("under", T.ELEM_UNDER[e["옅은오행"]], f"{e['옅은오행']} {e['오행'][e['옅은오행']]}% · 가장 적음")

    def combo(self):
        dw = self.e["대운"]
        if not dw:
            return
        a, b = GROUP[dw["십성"].split("/")[0]], self.e["세운그룹"]
        k = "same" if a == b else "feed" if FEED[a] == b else "back" if FEED[b] == a else "clash"
        self.say("combo", T.COMBO[k], f"{dw['간지']} 대운({a}) × {self.e['세운']}년({b})")

    def end(self, dom: str, notice: str = ""):
        adv = ELEMENT_ADVICE[self.e["용신"]]
        acts = [x for x in adv["활동"].split("·") if dom in ("career", "study", "money") or x not in ("교육", "새 프로젝트 기획", "발표", "네트워킹")]
        self.d.p(self.pen.pick("actline", T.ACT_BY.get(self.kind, T.ACT)).format(act=self.pen.pick("act", acts), color=adv["색"].split("·")[0]), f"용신 {self.e['용신']}")
        self.d.p(self.pen.pick("todo", T.TODO[dom]) + ".", TIP)
        self.d.p(self.pen.pick("ask", T.ASKBACK[dom]), ASK)
        if notice:
            self.d.p(T.NOTICE[notice], SAFE)

    def head(self, i: int):
        self.d.h(T.HEAD[self.kind][i].format(year=self.e["해"]))


# ═══════════════════════════════════════ ③ 종류별 풀이
def _domain(w: Writer, dom: str, notice: str = ""):
    """재물·연애·직업·건강·학업·인간관계 — 뼈대는 같고 글감과 별이 다르다."""
    w.open(); w.head(0); w.natal(dom)
    if dom == "love":
        w.say("inner", T.INNER[GROUP[w.e["일지십성"]]], f"일지 {w.e['일지']} · {w.e['일지십성']}")
    if dom == "career":
        g = w.e["십성"]
        own, org = g["비겁"] + g["식상"] + g["재성"], g["관성"] + g["인성"]
        k = "own" if own * 2 >= org * 3 else "org"   # 별 종류가 3:2라 개수 차이를 맞춰서 견준다
        w.say("biz", T.BIZ[k], f"비겁·식상·재성 {own:.0f}% : 관성·인성 {org:.0f}%")
    w.head(1)
    if dom == "health":
        w.element()
        el = w.e["옅은오행"]
        w.d.p(f"전통 명리에서는 {el} 기운을 {josa(ORGAN[el], '과와')} 짝지어 본다냥. 그쪽 생활 습관을 한 번 더 챙기면 좋다냥.", f"{el} {w.e['오행'][el]}% · 가장 적음")
    else:
        w.star(dom)
        if w.long:
            w.element(under=False)
    w.head(2); w.year_in(dom)
    if w.long:
        w.combo()
    w.head(3); w.score(dom); w.head(4)
    if dom in TIMING:
        w.when(dom)
    elif dom == "health":
        w.d.p(f"{'·'.join(w.e['조심할달'])}에는 일정을 비워 두고 잠을 먼저 챙기라냥.", "월운 점수가 낮은 달")
        w.d.p(f"몸을 새로 만들기 좋은 때는 {josa('·'.join(w.e['좋은달']), '이다')}냥.", "월운 점수가 높은 달")
    else:
        ms = F.pick_months(w.e["월별"], {"비겁", "인성"}, w.fx["신년운세"]["조심할달"])
        if ms:
            w.d.p(f"{'·'.join(m['표시'] for m in ms)}에 사람 일이 부드럽게 풀리기 쉽다냥.", "비겁·인성이 드는 달")
        w.d.p(f"{'·'.join(w.e['조심할달'])}에는 말보다 확인을 먼저 하라냥.", "월운 점수가 낮은 달")
    w.head(5); w.end(dom, notice)


def _life(w: Writer):
    e, d = w.e, w.d
    w.open(); d.h("🌱 타고난 바탕")
    w.say("stem", T.STEM_SELF[e["일간"]], f"일간 {e['일간']}")
    w.say("str", T.STRENGTH[e["강약꼴"]], f"{e['강약']} 사주")
    w.element(under=True, over=w.long)
    d.h("🧰 일과 돈"); w.natal("career"); w.natal("money")
    d.h("💞 사람과 사랑"); w.natal("love")
    if w.long:
        w.natal("people")
    d.h("🗺 인생의 계절"); _dw_line(w, e["대운"], "지금"); _dw_line(w, e["전성기"], "앞으로 가장 높은 계절")
    d.h("🐾 평생 가져갈 처방"); w.end("mind")


def _dw_line(w: Writer, dw: dict | None, label: str):
    if not dw:
        return
    g = GROUP[dw["십성"].split("/")[0]]
    w.d.p(f"{dw['나이']}세({dw['시작']}년)부터의 {dw['한글']} 대운은 " + w.pen.pick(f"dec:{g}", T.DECADE[g])
          + " " + w.pen.pick(f"dtone:{_tier(dw['점수'])}", T.DEC_TONE[_tier(dw["점수"])]), f"{label} · {dw['간지']} 대운 · {dw['십성']}", f"{dw['점수']}점")


def _daewoon(w: Writer):
    e, d = w.e, w.d
    past = [x for x in e["대운들"] if e["대운"] and x["나이"] < e["대운"]["나이"]]
    w.open(); d.h("🧭 지금 입고 있는 외투"); _dw_line(w, e["대운"], "현재")
    w.combo()
    if past:
        d.h("👣 지나온 계절")
        for x in past[-(3 if w.long else 1):]:
            _dw_line(w, x, "지나온")
    d.h("🚪 다음 계절"); _dw_line(w, e["다음대운"], "다음")
    tr = w.fx["대운전환"]
    if tr:
        d.p(f"지금 심어 두면 좋은 씨앗은 '{w.pen.pick('seed', tr['씨앗'])}'. {tr['남은해']}년 뒤에 꺼내 쓰게 된다냥.", f"다음 대운 {tr['다음']['간지']} · {tr['다음']['십성']}")
    d.h("⛰ 그래프의 꼭대기")
    b = e["전성기"]
    if b not in (e["대운"], e["다음대운"]):
        _dw_line(w, b, "앞으로 가장 높은 계절")
    else:
        d.p(f"{b['나이']}세부터의 {b['한글']} 대운이 앞으로 만날 계절 중 제일 높은 자리다냥. 앞에서 읽은 그 계절이야.", f"{b['간지']} 대운 {b['점수']}점")
    d.h("🐾 계절을 건너는 처방"); w.end("career")


def _self(w: Writer):
    e, d = w.e, w.d
    w.open(); d.h("🪞 겉으로 보이는 너")
    w.say("stem", T.STEM_SELF[e["일간"]], f"일간 {e['일간']}")
    w.say("str", T.STRENGTH[e["강약꼴"]], f"{e['강약']} 사주")
    d.h("🫙 속에 담아 둔 너")
    w.say("inner", T.INNER[GROUP[e["일지십성"]]], f"일지 {e['일지']} · {e['일지십성']}")
    w.natal("mind")
    d.h("🎚 넘치는 것과 모자란 것"); w.element()
    if w.long:
        d.h("👥 사람들 사이의 너"); w.natal("people")
    d.h("🐾 나 사용 설명서")
    w.say("weak", T.WEAK[e["약한십성"]], chip_group(e, e["약한십성"]))
    w.end("people")


def _talent(w: Writer):
    e, d, mt = w.e, w.d, w.fx["맞춤"]
    w.open(); d.h("🎒 타고난 도구"); w.natal("career")
    d.h("🔍 찾아볼 일")
    w.say("talent", T.TALENT[e["강한십성"]], f"{e['강한십성']}이 강한 사주", job=mt["직업"]["추천"])
    d.p(f"보약 기운이 흐르는 분야도 함께 적어 둬. {mt['직업']['용신분야']} 쪽이다냥.", f"용신 {e['용신']}의 분야")
    d.p(f"사회에서 쓰이는 그릇은 {josa(e['격국'], '이다')}냥. 두 목록에 겹치는 이름이 있다면 제일 먼저 체험해 봐.", f"격국 {e['격국']}")
    d.h("🧩 채우면 커지는 조각"); w.say("weak", T.WEAK[e["약한십성"]], chip_group(e, e["약한십성"]))
    w.natal("study")
    d.h("🌬️ 올해 시험해 볼 것"); w.year_in("career")
    d.h("🐾 재능 처방"); w.end("study")


def _turning(w: Writer):
    e, d, r = w.e, w.d, w.r
    w.open()
    ys = e["앞으로"]
    rows = []   # (연도, 종류, 문장 값, 칩)
    best = max(ys[1:] or ys, key=lambda x: x["점수"])
    for i, x in enumerate(ys):
        p = Pillar(year_index(x["연도"]), f"{x['연도']}년")
        _, rels, _ = F._pillar_score(r.chart, r.analysis, p)
        chip = f"{x['연도']} {x['간지']}년 · {x['십성']}"
        dw = next((q for q in e["대운들"] if q["시작"] == x["연도"]), None)
        if dw:
            rows.append((x["연도"], "dw", {}, [f"{dw['간지']} 대운 시작"], 4))
        if x is best:
            rows.append((x["연도"], "peak", {}, [chip, f"{x['점수']}점"], 5))
        where = next((n for n, lab in (("일지", "일지(생활 자리)"), ("월지", "월지(일터 자리)"))
                      if any(q.kind == "충" and any(m.startswith(n) for m in q.members) for q in rels)), None)
        if where:
            rows.append((x["연도"], "clash", {"where": {"일지": "일지(생활 자리)", "월지": "월지(일터 자리)"}[where]}, [chip, f"{where}와 충"], 3))
        if i and x is not best:
            df = x["점수"] - ys[i - 1]["점수"]
            if abs(df) >= 12:
                rows.append((x["연도"], "up" if df > 0 else "down", {"diff": abs(df)}, [chip, f"{ys[i - 1]['점수']}→{x['점수']}점"], 2 + abs(df) / 40))
    keep = sorted(sorted(rows, key=lambda q: -q[4])[:7 if w.long else 4], key=lambda q: q[0])
    d.h("🚏 모퉁이마다 세운 표지판")
    for y, k, v, chips, _ in keep:
        d.p(f"{y}년 — " + w.pen.pick("turn:" + k, T.TURN[k]).format(**v), *chips)
    d.h("🧭 지금 서 있는 자리"); _dw_line(w, e["대운"], "현재"); w.combo()
    d.h("🐾 모퉁이를 도는 처방"); w.end("move")


def _move(w: Writer):
    e, d = w.e, w.d
    w.open(); w.head(0); w.natal("move")
    w.head(1)
    if "역마살" in e["신살"]:
        w.say("yeokma", T.MOVE_SIGN["yeokma"], "역마살")
    hit = False
    for flag, key, lab in ((e["일지충"], "day", f"{e['세운']}년이 일지와 부딪힘"), (e["월지충"], "month", f"{e['세운']}년이 월지와 부딪힘")):
        if flag:
            hit = True
            w.say("sign:" + key, T.MOVE_SIGN[key], lab)
    if not hit:
        w.say("sign:none", T.MOVE_SIGN["none"], f"{e['세운']}년과 일지·월지의 마찰 없음")
    w.head(2); w.year_in("move"); w.head(4); w.when("move")
    w.head(3)
    nx = e["다음대운"]
    if nx:
        _dw_line(w, nx, "큰 계절이 바뀌는 때")
    w.head(5); w.end("move")
    d.p("부동산 계약은 등기부와 특약을 꼭 전문가와 함께 확인하라냥.", SAFE)


def _family(w: Writer):
    e, d, a = w.e, w.d, w.r.analysis
    w.open(); w.head(0); w.natal("family")
    w.head(1)
    ties = [("월지", "일지", "부모·형제 자리와 내 자리")]
    if w.r.chart.hour is not None and w.kids:
        ties.append(("시지", "일지", "아이 자리와 내 자리"))
    elif w.r.chart.hour is not None and w.long:
        ties.append(("시지", "일지", "아랫사람 자리와 내 자리"))
    for p, q, label in ties:
        rel = [x for x in a.relations if len(x.members) >= 2 and any(m.startswith(p) for m in x.members) and any(m.startswith(q) for m in x.members)]
        good, bad = [x.kind for x in rel if x.kind in F.GOOD_REL], [x.kind for x in rel if x.kind in F.BAD_REL]
        k = "good" if good and not bad else "bad" if bad else "none"
        d.p(f"{josa(label, '은는')} 이런 사이다냥. " + w.pen.pick("tie:" + k, T.FAMTIE[k]), f"{p}와 {q} · " + ("·".join(dict.fromkeys(good if k == "good" else bad)) or "작용 없음"))
    w.say("inner", T.INNER[GROUP[e["일지십성"]]], f"일지 {e['일지']} · {e['일지십성']}")
    w.head(2); w.year_in("family")
    d.p(f"가족이 모이기 좋은 달은 {'·'.join(e['좋은달'])}, 큰일을 피할 달은 {josa('·'.join(e['조심할달']), '이다')}냥.", "월운 점수")
    w.head(5); w.end("family")


def _mind(w: Writer):
    w.open(); w.head(0); w.natal("mind")
    w.say("inner", T.INNER[GROUP[w.e["일지십성"]]], f"일지 {w.e['일지']} · {w.e['일지십성']}")
    w.head(1); w.element(); w.head(2); w.year_in("mind"); w.combo()
    w.head(5); w.end("mind", "mind")


def _lucky(w: Writer):
    gw, d, e = w.fx["개운법"], w.d, w.e
    w.open(); d.h("🎨 곁에 두는 것")
    lead = {"행운 컬러": "색", "책상·침대 방향": "자리", "개운 음식": "밥상", "개운 아이템": "물건", "생활 습관": "몸", "보조 처방": "덤"}
    for i, x in enumerate(gw["처방"]):
        if i == 4:
            d.h("🏃 몸으로 채우는 것")
        d.p(f"{josa(lead[x['제목']], '은는')} 이렇게. {x['내용'].rstrip('!')}.", x["이유"].replace("는다냥", "음"))
    d.h("🚧 덜어 낼 것"); w.say("over", T.ELEM_OVER[e["센오행"]], f"{e['센오행']} {e['오행'][e['센오행']]}% · 가장 많음")
    d.p(gw["피할것"], f"기신 {e['기신']}")
    if gw["조후"]:
        d.p(gw["조후"], f"조후 {w.r.analysis.johu}")
    d.h("🐾 오늘 하나만")
    d.p(f"오늘의 미션은 '{w.fx['오늘운세']['미션']}'이다냥.", f"오늘 {e['오늘']['일진']} · 용신 {e['용신']}")
    d.p(w.pen.pick("todo", T.TODO["mind"]) + ".", TIP)


def _year(w: Writer):
    e, d, y = w.e, w.d, w.fx["신년운세"]
    w.open(); d.h(f"🧧 {e['해']}년의 큰 그림")
    w.say("body", T.YEAR_BODY[e["세운그룹"]], chip_year(e))
    d.p(f"총운은 {e['총운']}점. " + w.pen.pick("ytier", T.YEAR_TIER[_tier(e["총운"])]), f"총운 {e['총운']}점", *[x.split(":")[0] + " 작용" for x in y["작용"][:2]])
    w.combo()
    d.h("📊 여섯 갈래의 속사정")
    for dom in FIELD:
        w.score(dom)
    d.h("📅 달마다 한 줄")
    for m in y["월별"]:
        d.p(f"{m['표시']} {m['점수']}점. " + w.pen.pick("ym:" + m["십성"].split("/")[0], T.YEAR_MONTH[m["십성"].split("/")[0]]), f"{m['간지']}월 · {m['십성']}")
    d.h("🐾 한 해를 여는 처방")
    d.p(f"힘을 줄 달은 {'·'.join(e['좋은달'])}, 쉬어 갈 달은 {josa('·'.join(e['조심할달']), '이다')}냥.", "월운 점수")
    w.end("career")


def _day(w: Writer, d0: date):
    t, h = F.day_fortune(w.r, d0), F.hourly(w.r, d0)
    god, d = t["십성"].split("/")[0], w.d
    lab = "오늘" if d0 == w.today else "내일" if d0 == w.today + timedelta(days=1) else f"{d0.month}월 {d0.day}일"
    gz = t["일진"][:2]
    me = f"{josa(god, '이가')} 드는 날"
    w.open(f"{gz}일 · {t['십성']}", dlabel=lab, dganji=t["일진"], dgod=god)
    d.h("🌤 하루의 공기")
    d.p(f"{lab} 점수는 {t['점수']}점. " + w.pen.pick("gday", T.GRADE_DAY[_tier(t["점수"])]), *[f"{x['말'].replace('오늘 ', '').split(' — ')[0]} {x['점']:+d}" for x in t["근거"][1:] if x["점"]])
    d.h("💼 일할 때"); w.say("do", T.DAY_DO[god]["일"], me)
    d.h("👥 사람 사이")
    kinds = [x.split(":")[0] for x in t["작용"]]
    good, bad = [k for k in kinds if k in F.GOOD_REL], [k for k in kinds if k in F.BAD_REL]
    if good:
        w.say("hg", T.HARMONY["good"], f"{gz}일과 원국의 {good[0]}")
    if bad:
        w.say("hb", T.HARMONY["bad"], f"{gz}일과 원국의 {bad[0]}")
    if not good and not bad:
        w.say("hn", T.HARMONY["none"], f"{gz}일과 원국의 작용 없음")
    d.h("⏰ 시간표")
    wake = [x for x in h["시진"] if x["시"] not in ("자시", "축시", "인시")]   # 깨어 있는 시간에서 고른다
    b, c = max(wake, key=lambda x: x["점수"]), min(wake, key=lambda x: x["점수"])
    d.p(f"{b['시간']}시에 중요한 연락과 결정을 모아 두면 좋다냥.", f"{b['간지']}시 {b['점수']}점")
    d.p(f"{c['시간']}시에는 정리하거나 쉬는 일로 채워 봐.", f"{c['간지']}시 {c['점수']}점")
    d.h("🐾 주머니에 넣어 갈 것"); w.say("mind", T.DAY_DO[god]["마음"], me)
    L = t["행운"]
    d.p(f"행운 색은 {L['색']}, 숫자는 {L['숫자']}, 음식은 {L['음식']}. 미션은 '{t['미션']}'!", f"{'용신' if L['오행'] == w.e['용신'] else '희신'} {L['오행']}")


def _week(w: Writer):
    days, d = F.calendar(w.r, w.today, 7), w.d
    best, worst = max(days, key=lambda x: x["점수"]), min(days, key=lambda x: x["점수"])
    f = lambda x: f"{x['요일']}요일({int(x['date'][5:7])}/{int(x['date'][8:])})"  # noqa: E731
    w.open("앞으로 7일 일진"); d.h("🧭 딛기 좋은 돌, 미끄러운 돌")
    d.p(f"{josa(f(best), '이가')} 제일 단단한 돌이다냥. 부탁과 약속은 이날로 옮겨 봐.", f"{best['간지']}일 {best['점수']}점")
    d.p(f"{f(worst)}에는 일정을 하나 덜어 내라냥.", f"{worst['간지']}일 {worst['점수']}점")
    d.h("📅 하루에 한 줄")
    for x in days:
        k = w.pen.pick(f"wk:{x['date']}", T.DAY_DO[x["십성"]]["일"])
        d.p(f"{f(x)} {x['점수']}점. {k}", f"{x['간지']}일 · {x['십성']}", "충" if x["충"] else "", "합" if x["합"] and not x["충"] else "")
    d.h("🐾 일요일 밤의 처방"); w.end("mind")


def _month(w: Writer):
    m, d = w.e["이번달"], w.d
    days = F.calendar(w.r, w.today, 30)
    w.open(f"{m['간지']}월 · {m['십성']}"); d.h("🌙 이 달의 분위기")
    g = GROUP[m["십성"].split("/")[0]]
    w.say("mbody", T.MONTH_BODY[g], f"{m['간지']}월 · {m['십성']}")
    d.p(f"이 달 점수는 {m['점수']}점. {m['한마디']}", f"월운 {m['점수']}점", m["절기"] + f" {m['시작']}~{m['끝']}")
    d.h("✅ 해 볼 일과 미룰 일")
    d.p(f"해 볼 일은 {', '.join(m['할일'][:2])}.", f"{m['십성']} 기운")
    d.p(f"조심할 것도 적어 둘게냥. {m['피할일'][0]}.", *([f"{x.split(':')[0]} 작용" for x in m["작용"][:2]] or ["월운 오행"]))
    d.h("📌 달력에 표시할 날")
    f = lambda x: f"{int(x['date'][5:7])}/{int(x['date'][8:])}({x['요일']})"  # noqa: E731
    rank = sorted(days, key=lambda x: -x["점수"])
    d.p("동그라미를 칠 날은 " + ", ".join(f(x) for x in sorted(rank[:3], key=lambda x: x["date"])) + ".", "앞으로 30일 일진 점수", "·".join(x["간지"] for x in sorted(rank[:3], key=lambda x: x["date"])))
    d.p("세모를 칠 날은 " + ", ".join(f(x) for x in sorted(rank[-2:], key=lambda x: x["date"])) + ". 약속을 넉넉하게 잡아 둬.", "앞으로 30일 일진 점수", "·".join(x["간지"] for x in sorted(rank[-2:], key=lambda x: x["date"])))
    d.h("🐾 이 달의 처방"); w.end("health")


def _compat(w: Writer, r2, who2: str):
    c, d, e = read_compatibility(w.r, r2), w.d, w.e
    p2 = r2.chart.day
    il1, il2 = e["일주"], f"{p2.hangul}({p2.hanja})"
    a, b = w.nm, who2
    w.open(f"{il1} · {il2} 일주", il1=il1, il2=il2, il1_gwa=josa(il1, "과와"))
    d.p(f"둘의 점수는 {c['score']}점, '{c['grade']}'이다냥.", "여섯 항목 합계")
    d.h("💞 항목마다 한 줄")
    for it in c["items"]:
        key, s = it["항목"], it["점수"]
        sg = "pos" if s > 0 else "neg" if s < 0 else "zero"
        if "오행" in key:
            x, y = (a, b) if key.startswith("1번") else (b, a)
            d.p(w.pen.pick(key, T.COMPAT["오행·용신"][sg]).format(a=x, b=y, a_ga=josa(x, "이가")), f"오행·용신 {_pm(s)}", it["해석"].split(" — ")[0][:24])
        else:
            d.p(w.pen.pick(key, T.COMPAT[key][sg]), f"{key} {_pm(s)}", it["해석"].split(" — ")[0][:24])
    d.h("🧂 싸웠을 때")
    g1, g2 = e["강한십성"], max(r2.analysis.group_weight, key=r2.analysis.group_weight.get)
    d.p(f"{a}의 속자리에는 이런 마음이 있다냥. " + w.pen.pick("in1", T.INNER[GROUP[e["일지십성"]]]), f"{a} 일지 {e['일지십성']}")
    g = r2.analysis.ten_gods["일"]["지지"]
    d.p(f"{b}의 속자리는 이렇다냥. " + w.pen.pick("in2", T.INNER[GROUP[g]]), f"{b} 일지 {g}")
    d.p("둘 다 비슷한 힘으로 움직이니, 먼저 쉬자고 말하는 사람이 이긴다냥." if g1 == g2 else f"한 사람은 {g1}, 한 사람은 {g2}의 힘으로 움직이니 다투는 방식도 다르다냥. 풀고 싶은 방법을 서로 물어봐.", f"강한 십성 {g1} · {g2}")
    d.h("🐾 오래 가는 처방"); d.p(w.pen.pick("cend", T.COMPAT_END), TIP)
    d.p(w.pen.pick("todo", T.TODO["people"]) + ".", TIP)


def _child(w: Writer, r2, who2: str, digest: dict):
    d, e = w.d, w.e
    p2, a2 = r2.chart.day, r2.analysis
    il1, il2 = e["일주"], f"{p2.hangul}({p2.hanja})"
    top2 = max(a2.group_weight, key=a2.group_weight.get)
    s1, s2 = e["일간"], STEMS[p2.stem]
    w.open(f"{il1} · {il2} 일주", il1=il1, il2=il2, il2_gwa=josa(il2, "과와"), il1_ida=josa(il1, "이다"), il1_eul=josa(il1, "을를"))
    if digest.get("핵심"):
        d.p(digest["핵심"], f"관계 유형 · {digest.get('관계유형', '')}")
    y = Pillar(year_index(w.today.year), "")
    chips = [f"아이 일간 {s2} · {top2} {a2.group_weight[top2]}%", f"일간 {s1} · {s2}", f"일지 {BRANCHES[w.r.chart.day.branch]} · {BRANCHES[p2.branch]}",
             f"용신 {e['용신']} · {a2.yongshin}", f"강한 십성 {e['강한십성']} · {top2}", f"일지 {BRANCHES[w.r.chart.day.branch]} · {BRANCHES[p2.branch]}",
             f"{w.today.year} {y.hanja}년"]
    for i, c in enumerate(digest.get("장", [])):
        if c.get("핵심"):
            d.h(str(c.get("title"))); d.p(c["핵심"], chips[i] if i < len(chips) else f"{il1} · {il2}")
    d.h("🐾 식탁에서 해 볼 일"); d.p(w.pen.pick("todo", T.TODO["family"]) + ".", TIP)
    d.p("아이의 마음이나 행동이 오래 걱정된다면 사주보다 전문가 상담이 먼저다냥.", SAFE)


def _journey(w: Writer, text: str):
    from .journey import future, past
    d = w.d
    ys = {y["연도"]: y for y in past(w.r, w.fx, w.today)}
    w.open("내가 적은 기록"); d.h("🪞 기록을 놓아 본 자리")
    hits = [ys[y] for y in sorted({int(x) for x in re.findall(r"(?:19|20)\d\d", text)}) if y in ys]
    groups: dict[str, list] = {}
    for y in hits:
        groups.setdefault(y["그룹"], []).append(y)
    for y in hits[-8:]:
        d.p(f"{y['연도']}년은 {josa(y['십성'], '이가')} 들어온 해였고, 흐름 점수는 {y['점수']}점이었다냥.", f"{y['연도']} {y['간지']}년 · {y['십성']}", f"{y['대운']} 대운" if y["대운"] else "")
    d.h("🔁 되풀이된 것")
    rep = {g: v for g, v in groups.items() if len(v) >= 2}
    for g, v in rep.items():
        d.p(f"기록이 {g}의 해에 {len(v)}번 모였다냥. " + w.pen.pick("dec:" + g, T.DECADE[g]).replace("10년이다냥", "때였다냥").replace("계절이다냥", "때였다냥").replace("시기다냥", "때였다냥"), "·".join(f"{x['연도']} {x['간지']}" for x in v))
    if not rep:
        d.p("아직은 같은 별의 해에 모인 기록이 없다냥. 몇 개 안 되면 우연일 수도 있으니, 떠오르는 해를 두어 개 더 적어 봐.", f"기록한 해 {len(hits)}개")
    d.h("🧭 다음에 같은 바람이 부는 해")
    for y in future(w.r, w.fx, w.today):
        again = " 네 기록이 모였던 별과 같은 별이다냥." if y["그룹"] in rep else ""
        d.p(f"{y['연도']}년의 낱말은 '{y['키워드']}'.{again}", f"{y['연도']} {y['간지']}년 · {y['십성']}")
    d.h("🐾 기록하는 사람의 처방"); w.end("mind")


SIMPLE = {"life": _life, "year": _year, "daewoon": _daewoon, "self": _self, "talent": _talent, "turning": _turning,
          "move": _move, "family": _family, "mind": _mind, "lucky": _lucky, "week": _week, "month": _month}
DOMAIN = {"money": "money", "love": "", "career": "", "health": "health", "study": "", "people": ""}


def compose(kind: str, r, fx: dict, today: date, *, prof: dict | None = None, long: bool = False, day: date | None = None,
            text: str = "", who: str = "", r2=None, who2: str = "", digest: dict | None = None) -> str:
    """풀이 본문(칩 포함)."""
    w = Writer(kind, r, fx, today, prof, long, who)
    if kind in DOMAIN:
        _domain(w, kind, DOMAIN[kind])
    elif kind == "day":
        _day(w, day or today)
    elif kind == "compat":
        _compat(w, r2, who2)
    elif kind == "child":
        _child(w, r2, who2, digest or {})
    elif kind == "journey":
        _journey(w, text)
    else:
        SIMPLE[kind](w)
    w.d.p(w.pen.pick("close", T.CLOSE.get(w.kind, T.CLOSE["default"])).format(nm=w.nm), "사주는 참고용 지도")
    return w.d.text()

