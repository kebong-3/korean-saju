"""운세 점수·맞춤 추천·개운법 — ksaju 계산 결과에 '규칙'을 적용해 만든다(AI 없음, 같은 입력이면 항상 같은 결과).

점수 규칙(모든 운 공통)
- 운의 천간·지지 오행이 내 용신(+2) 희신(+1) 한신(0) 구신(-1) 기신(-2) 중 무엇인지 → 기본 점수
- 원국과 합(협력) +, 충·형·파·해·원진(마찰) −
- 12운성 상승 구간(장생·관대·건록·제왕) +
점수는 '흐름의 순풍/역풍' 지표이지 길흉 확정이 아니다.
"""
from __future__ import annotations

from datetime import date, timedelta

from ksaju.analysis import find_relations
from ksaju.core import (BRANCH_ELEMENT, BRANCHES, BRANCHES_KO, ELEMENTS, STEM_ELEMENT, STEMS,
                        ZODIAC_LIST, Pillar, branch_main_stem, ten_god, twelve_stage, year_index)
from ksaju.core import day_index, hour_index
from ksaju.luck import day_luck, wolun
from ksaju.texts import ELEMENT_ADVICE

from . import wolryeong

GOOD_REL = {"천간합", "육합", "삼합", "반합", "방합"}
BAD_REL = {"충", "천간충", "형", "파", "해", "원진"}
RISE = {"장생", "관대", "건록", "제왕"}
FALL = {"병", "사", "묘", "절"}
GROUP = {"비견": "비겁", "겁재": "비겁", "식신": "식상", "상관": "식상", "편재": "재성", "정재": "재성",
         "편관": "관성", "정관": "관성", "편인": "인성", "정인": "인성"}

# 해(年)의 천간 십성 → 그 해의 주제
YEAR_THEME = {
    "비견": ("독립과 자기확신의 해", "내 편, 내 사람, 내 기준이 또렷해지는 해다냥. 혼자 해내는 힘이 커지지만 고집으로 보이지 않게 조심!"),
    "겁재": ("도전과 경쟁의 해", "승부욕이 불타오르는 해다냥. 과감하게 움직이되 돈 거래·보증·충동구매는 한 번 더 생각하라냥."),
    "식신": ("재능이 꽃피는 해", "하고 싶은 걸 꾸준히 할수록 복이 붙는 해다냥. 취미가 부업이 되고, 맛있는 것도 많이 먹게 된다냥."),
    "상관": ("표현과 변화의 해", "말발·센스·아이디어가 반짝이는 해다냥. 틀을 깨고 싶어지는데, 윗사람과 부딪히지 않게 말은 둥글게!"),
    "편재": ("기회와 활동의 해", "판이 커지는 해다냥. 새로운 사람·돈·기회가 들어오지만 들어온 만큼 나가기도 쉬우니 관리가 핵심!"),
    "정재": ("차곡차곡 쌓는 해", "성실함이 통장 잔고로 돌아오는 해다냥. 저축·재테크 공부·생활 루틴 만들기에 딱 좋다냥."),
    "편관": ("시험대에 서는 해", "책임과 압박이 커지지만, 버텨낸 만큼 실력과 이름이 남는 해다냥. 무리하지 말고 체력부터 챙겨라냥."),
    "정관": ("인정받는 해", "자리·직함·약속이 생기는 해다냥. 규칙을 잘 지키면 승진·합격·좋은 인연이 따라온다냥."),
    "편인": ("깊이 파고드는 해", "남들과 다른 공부, 직감, 영감이 강해지는 해다냥. 혼자만의 시간이 오히려 보약이다냥."),
    "정인": ("배움과 도움의 해", "공부·자격증·계약서 운이 좋고, 도와주는 어른이 나타나는 해다냥. 받은 도움은 꼭 기억하라냥."),
}
DAY_TIP = {
    "비견": "남의 속도 말고 내 걸음으로 걷는 날이다냥.", "겁재": "결제 버튼 앞에서 한 번 멈추는 날이다냥.",
    "식신": "맛있는 거 먹고 좋아하는 거 하는 날이다냥.", "상관": "말맛이 살아나는 날! 끝말은 둥글게 하라냥.",
    "편재": "눈에 띄는 제안 하나에 답해 보는 날이다냥.", "정재": "가계부·정리정돈하면 운이 붙는 날이다냥.",
    "편관": "제일 무거운 일 하나만 끝내도 충분한 날이다냥.", "정관": "약속·마감 지키면 칭찬받는 날이다냥.",
    "편인": "혼자 생각할 시간이 필요한 날이다냥.", "정인": "배우고 물어보면 귀인이 나타나는 날이다냥.",
}
# 오행 → 음식(오미) 개운
ELEMENT_FOOD = {"목": "신맛·푸른 채소(샐러드, 매실, 키위)", "화": "쓴맛·붉은 음식(토마토, 딸기, 다크초콜릿)",
                "토": "단맛·곡물·뿌리채소(고구마, 단호박, 잡곡밥)", "금": "매운맛·흰 음식(무, 배, 도라지, 생강차)",
                "수": "짠맛·검은 음식(검은콩, 미역, 블루베리)"}
ELEMENT_ITEM = {"목": "초록 식물·나무 소품", "화": "향초·조명·빨간 포인트 소품", "토": "도자기·노란 머그컵",
                "금": "실버 액세서리·시계", "수": "물병·수족관·남색 파우치"}
GROUP_JOB = {
    "비겁": ("내 이름 걸고 하는 일", "프리랜서·1인 창업·전문직·스포츠·코칭"),
    "식상": ("만들고 표현하는 일", "디자인·콘텐츠 크리에이터·요리·교육·기획·마케팅"),
    "재성": ("돈과 사람을 굴리는 일", "영업·유통·MD·재무·투자·사업"),
    "관성": ("조직에서 책임지는 일", "공무원·대기업·법·행정·관리직·의료"),
    "인성": ("배우고 가르치고 돕는 일", "연구·교사·상담·출판·자격 기반 전문직"),
}
GROUP_STYLE = {
    "비겁": "자기 주도형 — 스스로 정한 목표가 있어야 불타오른다냥.",
    "식상": "몰입형 — 좋아하는 걸 할 때 시간 가는 줄 모른다냥. 결과물로 보여주는 게 강점!",
    "재성": "실전형 — 이론보다 해보면서 배우고, 숫자로 성과를 확인할 때 신난다냥.",
    "관성": "체계형 — 마감·규칙·평가가 있을 때 가장 잘 해낸다냥.",
    "인성": "탐구형 — 이해가 돼야 움직인다냥. 공부한 만큼 자신감이 생긴다냥.",
}
LOVE_STYLE = {  # 일지(배우자궁) 십성
    "비견": "친구 같은 연애 — 대등하고 편한 관계가 잘 맞다냥.",
    "겁재": "밀당보다 직진 — 열정적이지만 자존심 싸움은 조심!",
    "식신": "다정한 연애 — 챙겨주고 맛집 다니는 평화로운 커플이 된다냥.",
    "상관": "설렘 중시 — 말이 잘 통하고 재밌는 사람에게 끌린다냥.",
    "편재": "스케일 큰 연애 — 활동적이고 이벤트 좋아하는 사람과 잘 맞다냥.",
    "정재": "안정 추구 — 믿음직하고 성실한 사람이 결국 마음을 얻는다냥.",
    "편관": "강한 끌림 — 카리스마 있는 사람에게 약하다냥. 끌려다니지만 말 것!",
    "정관": "바른 연애 — 예의 바르고 책임감 있는 사람이 이상형이다냥.",
    "편인": "정신적 교감 — 취향·대화가 통하는 사람이 최고다냥.",
    "정인": "보살핌 받는 연애 — 나를 아껴주고 이해해주는 사람과 잘 맞다냥.",
}
SIX_HARMONY = {0: 1, 1: 0, 2: 11, 11: 2, 3: 10, 10: 3, 4: 9, 9: 4, 5: 8, 8: 5, 6: 7, 7: 6}
TRIPLE = [{8, 0, 4}, {11, 3, 7}, {2, 6, 10}, {5, 9, 1}]
WONJIN = {0: 7, 7: 0, 1: 6, 6: 1, 2: 9, 9: 2, 3: 8, 8: 3, 4: 11, 11: 4, 5: 10, 10: 5}


def _tiers(a) -> dict[str, int]:
    t = {e: 0 for e in ELEMENTS}
    t.update({a.yongshin: 2, a.huishin: 1, a.gushin: -1, a.gishin: -2})
    return t


def _clamp(x: float, lo: int = 35, hi: int = 97) -> int:
    return int(round(max(lo, min(hi, x))))


def _pillar_score(chart, a, p: Pillar) -> tuple[float, list, str]:
    t = _tiers(a)
    se, be = ELEMENTS[STEM_ELEMENT[p.stem]], ELEMENTS[BRANCH_ELEMENT[p.branch]]
    raw = 0.55 * t[se] + 0.45 * t[be]
    rels = find_relations(chart.pillars, [p])
    # 같은 두 글자 사이의 마찰(충+형, 해+원진 등)은 한 번만 센다
    good = len({frozenset(r.members) for r in rels if r.kind in GOOD_REL})
    bad = len({frozenset(r.members) for r in rels if r.kind in BAD_REL})
    stage = twelve_stage(chart.day_stem, p.branch)
    score = 60 + raw * 11 + min(good, 3) * 3 - min(bad, 4) * 3.5 + (3 if stage in RISE else -2 if stage in FALL else 0)
    return score, rels, stage


TIER_WORD = {2: "내 보약(용신)", 1: "나를 돕는 기운(희신)", 0: "무난한 기운", -1: "살짝 부담인 기운(구신)", -2: "부담인 기운(기신)"}
STAGE_RISE_WORD = "기운이 차오르는 자리"
JO = {"목": "은", "화": "는", "토": "는", "금": "은", "수": "는"}  # 오행 이름 뒤 조사
STAGE_FALL_WORD = "기운이 쉬어 가는 자리"


def _why(chart, a, p: Pillar, score: int) -> list[dict]:
    """오늘 점수가 어떻게 나왔는지 — _pillar_score와 같은 계산을 사람 말로 나눠 보여 준다."""
    t = _tiers(a)
    se, be = ELEMENTS[STEM_ELEMENT[p.stem]], ELEMENTS[BRANCH_ELEMENT[p.branch]]
    rels = find_relations(chart.pillars, [p])
    good = sorted({r.kind for r in rels if r.kind in GOOD_REL})
    bad = sorted({r.kind for r in rels if r.kind in BAD_REL})
    ng = len({frozenset(r.members) for r in rels if r.kind in GOOD_REL})
    nb = len({frozenset(r.members) for r in rels if r.kind in BAD_REL})
    stage = twelve_stage(chart.day_stem, p.branch)
    out = [{"말": "기본 점수", "점": 60}]
    out.append({"말": f"오늘 천간 {p.hanja[0]}({se}){JO[se]} {TIER_WORD[t[se]]}", "점": round(0.55 * t[se] * 11)})
    out.append({"말": f"오늘 지지 {p.hanja[1]}({be}){JO[be]} {TIER_WORD[t[be]]}", "점": round(0.45 * t[be] * 11)})
    if ng:
        out.append({"말": f"내 사주와 {'·'.join(good)} — 손발이 맞는 날", "점": round(min(ng, 3) * 3)})
    if nb:
        out.append({"말": f"내 사주와 {'·'.join(bad)} — 부딪힘이 있는 날", "점": -round(min(nb, 4) * 3.5)})
    if stage in RISE:
        out.append({"말": f"12운성 {stage} — {STAGE_RISE_WORD}", "점": 3})
    elif stage in FALL:
        out.append({"말": f"12운성 {stage} — {STAGE_FALL_WORD}", "점": -2})
    total = sum(x["점"] for x in out)
    if total != score:
        out.append({"말": "점수는 35~97점 사이로 맞춤" if score in (35, 97) else "반올림", "점": score - total})
    return out


def _grade(s: int) -> str:
    return "대길" if s >= 80 else "길" if s >= 68 else "순탄" if s >= 56 else "보통" if s >= 45 else "정비"


def _signal(s: int) -> str:
    return "☀️ 밀기" if s >= 65 else "⛅ 실행" if s >= 50 else "🌧️ 정비"


MISSION_EL = {
    "목": ["산책 15분 하기", "식물에 물 주기", "새 계획 한 줄 쓰기"],
    "화": ["햇볕 10분 쬐기", "좋아하는 노래로 스트레칭하기", "누군가에게 칭찬 한마디 하기"],
    "토": ["세 끼 제때 챙겨 먹기", "책상 위 5분 정리하기", "5분 명상하기"],
    "금": ["안 쓰는 물건 하나 버리기", "근력운동 10분 하기", "할 일 목록 깔끔하게 정리하기"],
    "수": ["물 6잔 마시기", "평소보다 30분 일찍 자기", "책 10쪽 읽기"],
}
MONTH_TIP = {
    "비견": "혼자 밀고 나가는 일이 속도를 내는 달이다냥.", "겁재": "모임비와 경조사비가 겹치기 쉬운 달이다냥. 예산부터 정해 두라냥.",
    "식신": "꾸준히 만들어 온 것이 모양을 갖추는 달이다냥.", "상관": "기획과 글이 술술 나오는 달이다냥. 보고는 공손하게!",
    "편재": "약속과 제안이 늘어나는 달이다냥. 캘린더부터 비워 둬.", "정재": "고정비를 손보기 좋은 달이다냥. 새는 구독 하나를 끊어 봐.",
    "편관": "할 일이 몰려도 하나씩! 체력부터 챙기는 달이다냥.", "정관": "평가와 발표가 다가오는 달이다냥. 일정표를 반듯하게 세워 둬.",
    "편인": "조용히 깊게 파는 공부가 남는 달이다냥.", "정인": "서류와 배움에 힘이 실리는 달이다냥. 미뤄 둔 신청서를 꺼내 봐.",
}
GROUP_TODO = {
    "인성": ["자격증·강의 시작하기", "계약서·서류 정리하기", "멘토에게 조언 구하기"],
    "관성": ["지원서·면접 준비하기", "새 역할·책임 맡아 보기", "규칙적인 루틴 세우기"],
    "재성": ["예산·가계부 점검하기", "부업·사이드 수익 시도하기", "연봉·단가 협상 준비하기"],
    "식상": ["포트폴리오·작품 공개하기", "발표·SNS로 내 생각 보여주기", "새 취미로 재능 꺼내기"],
    "비겁": ["모임·네트워킹 나가기", "운동 루틴 만들기", "홀로서기 계획 세우기"],
}
EASY_REL = {
    "충": "계획이 흔들리기 쉬우니 일정에 여유를 두기", "천간충": "의견이 부딪히기 쉬우니 결론은 하루 미루기",
    "형": "서류·약속은 두 번 확인하기", "파": "플랜 B를 하나 준비해 두기", "해": "괜한 오해가 생기기 쉬우니 말은 부드럽게",
    "원진": "사소한 말에 서운해지기 쉬우니 답장은 한 템포 늦게", "귀문": "촉이 예민해지니 직감은 메모만 하고 결정은 천천히",
    "육합": "사람과 손잡기 좋은 흐름", "천간합": "생각이 통하는 사람을 만나기 좋은 흐름",
    "삼합": "힘이 한데 모이는 흐름 — 팀 프로젝트에 좋음", "반합": "협력이 잘 되는 흐름", "방합": "같은 편이 모이는 흐름",
}


def _easy(rels) -> list[str]:
    out = []
    for r in rels:
        t = EASY_REL.get(r.kind if hasattr(r, "kind") else str(r).split(":")[0])
        if t and t not in out:
            out.append(t)
    return out


def _caution(rels: list[str]) -> list[str]:
    out = []
    for x in rels:
        k = x.split(":")[0]
        if k == "충" and "일지" in x:
            t = "연애·집 등 생활 환경에 변화 바람 — 큰 결정은 정보부터 모으기"
        elif k == "충" and "월지" in x:
            t = "직장·소속에 변화 바람 — 이직 생각이 나면 정보 수집만"
        else:
            t = EASY_REL.get(k)
            if k in GOOD_REL:
                t = None
        if t and t not in out:
            out.append(t)
    return out


def _todo(groups: list[str], gods: str) -> list[str]:
    g = groups[0]
    items = list(GROUP_TODO[g][:2])
    if groups[1] != g:
        items.append(GROUP_TODO[groups[1]][0])
    else:
        items.append(GROUP_TODO[g][2])
    if "겁재" in gods:
        items[-1] = "지출 상한 정해 두기"
    return items


def _elem_of(p: Pillar) -> tuple[str, str]:
    return ELEMENTS[STEM_ELEMENT[p.stem]], ELEMENTS[BRANCH_ELEMENT[p.branch]]


# ------------------------------------------------------------------ 오늘·특정일
WEEKDAY = "월화수목금토일"
HOUR_RANGE = ["23~01", "01~03", "03~05", "05~07", "07~09", "09~11", "11~13", "13~15", "15~17", "17~19", "19~21", "21~23"]


def day_fortune(r, d: date) -> dict:
    """아무 날짜의 일진 운세(점수·십성·한마디·행운). 오늘 운세도 이 함수로 만든다."""
    c, a = r.chart, r.analysis
    t = day_luck(c, d)
    p = Pillar(t["day_index"], "일진")
    s, rels, stage = _pillar_score(c, a, p)
    score = _clamp(s)
    di = t["day_index"]
    day_el = ELEMENTS[STEM_ELEMENT[p.stem]]
    lucky_el = day_el if day_el in (a.yongshin, a.huishin) else (a.yongshin if di % 2 == 0 else a.huishin)
    adv = ELEMENT_ADVICE[lucky_el]
    pick = lambda xs: xs[di % len(xs)]  # noqa: E731  날짜(일진)마다 돌아가며 고른다
    foods = ELEMENT_FOOD[lucky_el].split("(")[1].rstrip(")").split(", ")
    god = t["stem_god"]
    mission_by_god = {
        "비견": "오늘 내 기준 한 가지 지키기", "겁재": "오늘 쓴 돈 세 줄로 적기", "식신": "좋아하는 거 30분 하기",
        "상관": "떠오른 아이디어 3줄 메모하기", "편재": "안 가 본 가게·길 하나 가 보기", "정재": "지갑·통장 하나 정리하기",
        "편관": "할 일 목록에서 제일 큰 것 하나만 끝내기", "정관": "약속 시간 5분 일찍 도착하기",
        "편인": "혼자만의 시간 20분 갖기", "정인": "궁금한 거 하나 검색해서 배우기",
    }
    return {
        "date": d.isoformat(), "요일": WEEKDAY[d.weekday()], "일진": t["day"], "월건": t["month"],
        "점수": score, "등급": _grade(score), "신호": _signal(score),
        "십성": f"{t['stem_god']}/{t['branch_god']}", "12운성": stage,
        "한마디": DAY_TIP[god],
        "작용": [str(x) for x in rels], "쉬운작용": _easy(rels),
        "행운": {"색": pick(adv["색"].split("·")), "숫자": pick(adv["숫자"].split(", ")), "방위": adv["방위"],
               "음식": pick(foods), "오행": lucky_el},
        "미션": mission_by_god[god] if di % 2 == 0 else pick(MISSION_EL[a.yongshin]),
        "근거": _why(c, a, p, score),
    }


def today_fortune(r, today: date) -> dict:
    return day_fortune(r, today)


def hourly(r, d: date) -> dict:
    """그날 12시진(2시간 단위)별 순풍/역풍 점수."""
    c, a = r.chart, r.analysis
    ds = day_index(d) % 10
    out = []
    for k in range(12):
        p = Pillar(hour_index(ds, k), "시진")
        s, rels, _ = _pillar_score(c, a, p)
        sg = ten_god(c.day_stem, p.stem)
        out.append({"시": BRANCHES_KO[k] + "시", "시간": HOUR_RANGE[k], "간지": p.hanja, "점수": _clamp(s),
                    "십성": sg, "한마디": DAY_TIP[sg]})
    best = sorted(out, key=lambda x: -x["점수"])
    return {"시진": out, "좋은시간": [x["시"] for x in best[:3]], "조심시간": [x["시"] for x in best[-2:]]}


def calendar(r, start: date, n: int = 35) -> list[dict]:
    """start부터 n일간의 일진 점수(운세 달력·좋은 날 고르기)."""
    c, a = r.chart, r.analysis
    out = []
    for k in range(n):
        d = start + timedelta(days=k)
        p = Pillar(day_index(d), "일진")
        s, rels, _ = _pillar_score(c, a, p)
        sg = ten_god(c.day_stem, p.stem)
        out.append({"date": d.isoformat(), "요일": WEEKDAY[d.weekday()], "간지": p.hanja, "한글": p.hangul,
                    "점수": _clamp(s), "십성": sg, "한마디": DAY_TIP[sg],
                    "충": any(x.kind in {"충", "천간충"} for x in rels),
                    "합": any(x.kind in GOOD_REL for x in rels)})
    return out


# ------------------------------------------------------------------ 신년운세
def year_fortune(r, year: int) -> dict:
    c, a = r.chart, r.analysis
    female = c.birth.gender == "여"
    p = Pillar(year_index(year), f"{year}년")
    base, rels, stage = _pillar_score(c, a, p)
    sg, bg = ten_god(c.day_stem, p.stem), ten_god(c.day_stem, branch_main_stem(p.branch))
    gods = {sg, bg}
    groups = {GROUP[g] for g in gods}
    kinds = [x.kind for x in rels]
    day_hit = [x for x in rels if any(m.startswith("일지") for m in x.members)]
    month_hit = [x for x in rels if any(m.startswith("월지") for m in x.members)]
    day_clash = any(x.kind in BAD_REL for x in day_hit)
    day_harmony = any(x.kind in GOOD_REL for x in day_hit)

    # 분야마다 '무엇이 점수를 올리고 내렸는지'를 그대로 들고 있다 — 점수와 풀이 근거가 늘 같은 데이터에서 나오도록
    spouse = "관성" if female else "재성"
    nbad = sum(1 for k in kinds if k in {"충", "형"})
    ngood = sum(1 for k in kinds if k in GOOD_REL)
    yn = f"{p.hanja}년"
    factors = {
        "재물운": [("재성" in groups, 8, "재성(돈의 별)이 들어오는 해"), ("식상" in groups, 3, "식상이 재물을 낳아 주는 해"),
                 ("겁재" in gods, -6, "겁재가 재물을 나눠 가지는 해")],
        "직업운": [("관성" in groups, 7, "관성(자리의 별)이 들어오는 해"), ("인성" in groups, 3, "인성(문서의 별)이 받쳐 주는 해"),
                 ("상관" in gods, -3, "상관이 윗사람과 부딪히는 해"), (any(x.kind in BAD_REL for x in month_hit), -4, f"{yn}이 월지(일터 자리)를 흔드는 해")],
        "연애운": [(spouse in groups, 8, f"{spouse}(인연의 별)이 들어오는 해"), ("식상" in groups, 3, "식상이 표현력을 더하는 해"),
                 (day_harmony, 6, f"{yn}이 일지(배우자 자리)와 합"), (day_clash, -6, f"{yn}이 일지(배우자 자리)와 부딪힘")],
        "건강운": [(stage in FALL, -4, f"12운성 {stage} — 기운이 쉬어 가는 해"), (nbad > 0, -2.5 * nbad, f"{yn}과 원국의 충·형 {nbad}개"),
                 (a.gishin in _elem_of(p), -3, f"부담 오행 {a.gishin}이 들어오는 해")],
        "학업운": [("인성" in groups, 8, "인성(배움의 별)이 들어오는 해"), ("재성" in groups, -3, "재성이 책상에서 일으켜 세우는 해"),
                 ("식상" in groups, 2, "식상이 발표·실기를 돕는 해")],
        "인간관계": [("비겁" in groups, 4, "비겁(동료의 별)이 들어오는 해"), (ngood > 0, 2 * ngood, f"{yn}과 원국의 합 {ngood}개"),
                  ("겁재" in gods, -2, "겁재가 경쟁심을 부추기는 해")],
    }
    why = {k: [{"말": w, "점": v} for on, v, w in fs if on] for k, fs in factors.items()}
    fields = {k: _clamp(base + sum(x["점"] for x in why[k])) for k in factors}
    total = _clamp(base)
    theme = YEAR_THEME[sg]

    months = []
    for m in wolun(c, year):
        ms, mrels, _ = _pillar_score(c, a, m.pillar)
        sc = _clamp((ms + base) / 2 + (ms - 60) * 0.6)
        mo = m.start_kst.month
        rels_s = [str(x) for x in mrels]
        months.append({"그룹": [GROUP[m.stem_god], GROUP[m.branch_god]], "월": mo,
                       "표시": f"{mo}월" + (f"({m.start_kst.year})" if m.start_kst.year != year else ""),
                       "연": m.start_kst.year, "절기": m.label.rstrip("~"), "시작": m.start_kst.strftime("%m/%d"),
                       "간지": m.pillar.hanja, "십성": f"{m.stem_god}/{m.branch_god}", "점수": sc, "신호": _signal(sc),
                       "한마디": MONTH_TIP[m.stem_god], "작용": rels_s,
                       "월령": wolryeong.verse(mo, GROUP[m.stem_god], sc, m.stem_god),
                       "할일": _todo([GROUP[m.stem_god], GROUP[m.branch_god]], f"{m.stem_god}/{m.branch_god}"),
                       "주의": _caution(rels_s)})
    ranked = sorted(months, key=lambda x: -x["점수"])
    good3 = [m for m in months if m in ranked[:3]]
    bad2 = [m for m in months if m in ranked[-2:]]

    se, be = _elem_of(p)
    tips = []
    if a.gishin in (se, be) or a.gushin in (se, be):
        tips.append(f"올해 기운({se}·{be}) 중에 내게 부담되는 오행이 섞여 있다냥. 용신 {a.yongshin} 기운으로 균형을 잡아라냥.")
    else:
        tips.append(f"올해 기운({se}·{be})이 내 편이다냥! 미뤄둔 일을 시작하기 좋다냥.")
    if day_clash:
        tips.append("배우자궁(일지)이 흔들리는 해 — 연애·이사·생활 리듬에 변화가 오기 쉬우니, 변화를 두려워하기보다 정리의 기회로 삼아라냥.")
    if any(x.kind in BAD_REL for x in month_hit):
        tips.append("월지(사회궁)가 자극받는 해 — 이직·부서 이동·환경 변화 이야기가 나오기 쉽다냥.")
    if day_harmony:
        tips.append("일지와 합이 드는 해 — 좋은 인연·협력자가 들어오기 쉽다냥.")

    return {
        "연도": year, "간지": f"{p.hanja}({p.hangul})", "십성": f"{sg}/{bg}", "12운성": stage,
        "테마": theme[0], "총평": theme[1], "총운": total, "등급": _grade(total),
        "분야": fields, "분야근거": why,
        "작용": [str(x) for x in rels], "조언": tips,
        "일지충": day_clash, "일지합": day_harmony, "월지충": any(x.kind in BAD_REL for x in month_hit),
        "월별": months, "좋은달": [m["월"] for m in good3], "조심할달": [m["월"] for m in bad2],
        "좋은달표시": [m["표시"] for m in good3], "조심할달표시": [m["표시"] for m in bad2],
    }


# ------------------------------------------------------------------ 평생 총운(대운 그래프)
def life_fortune(r) -> dict:
    c, a = r.chart, r.analysis
    pts = []
    for d in r.daewoon:
        s, rels, stage = _pillar_score(c, a, d.pillar)
        pts.append({"나이": d.start_age, "시작": d.start_year, "간지": d.pillar.hanja, "한글": d.pillar.hangul,
                    "십성": f"{d.stem_god}/{d.branch_god}", "12운성": stage, "점수": _clamp(s),
                    "현재": bool(d.current), "테마": YEAR_THEME[d.stem_god][0].replace("해", "시기")})
    cur = next((x for x in pts if x["현재"]), None)
    # 전성기는 '지금 이후'(현재 대운 포함)에서, 현실적인 나이(70세 또는 지금+20세까지) 안에서 고른다
    age_now = r.today.year - c.solar_date.year
    upcoming = [x for x in pts if age_now < x["나이"] <= age_now + 20]
    ahead = [x for x in pts if x["나이"] + 10 > age_now]
    best = max(upcoming or ahead or pts, key=lambda x: x["점수"])
    nxt = next((x for x in pts if cur and x["나이"] == cur["나이"] + 10), None)
    return {"대운": pts, "전성기": best, "현재": cur, "다음": nxt}


def years_ahead(r, start: int, n: int = 10) -> list[dict]:
    """start년부터 n년간 세운 점수(앞으로 언제 풀리나)."""
    c, a = r.chart, r.analysis
    out = []
    for y in range(start, start + n):
        p = Pillar(year_index(y), f"{y}년")
        s, rels, _ = _pillar_score(c, a, p)
        sg = ten_god(c.day_stem, p.stem)
        out.append({"연도": y, "간지": p.hanja, "점수": _clamp(s), "십성": sg, "테마": YEAR_THEME[sg][0],
                    "십성그룹": [GROUP[sg], GROUP[ten_god(c.day_stem, branch_main_stem(p.branch))]]})
    return out


# ------------------------------------------------------------------ 나에게 맞는 ~
def matches(r) -> dict:
    c, a = r.chart, r.analysis
    top = max(a.group_weight, key=a.group_weight.get)
    low = min(a.group_weight, key=a.group_weight.get)
    yb = c.year.branch
    good = {SIX_HARMONY[yb]} | (next(t for t in TRIPLE if yb in t) - {yb})
    bad = {(yb + 6) % 12, WONJIN[yb]}
    day_god = a.ten_gods["일"]["지지"]
    y, h = ELEMENT_ADVICE[a.yongshin], ELEMENT_ADVICE[a.huishin]
    return {
        "직업": {"유형": GROUP_JOB[top][0], "추천": GROUP_JOB[top][1], "용신분야": y["직무"],
               "근거": f"가장 강한 십성 {top}({a.group_weight[top]}%) + 용신 {a.yongshin}"},
        "공부일하는법": GROUP_STYLE[top],
        "보완할점": f"{low}({a.group_weight[low]}%)이 가장 약하다냥 — " + {
            "비겁": "남 눈치보다 내 의견 말하기 연습!", "식상": "생각만 말고 일단 만들어서 보여주기!",
            "재성": "가계부·예산 관리 습관 들이기!", "관성": "작은 약속·마감부터 지키는 루틴 만들기!",
            "인성": "책 한 권, 강의 하나 꾸준히 듣기!"}[low],
        "연애스타일": LOVE_STYLE.get(day_god, "") if day_god in LOVE_STYLE else "",
        "잘맞는띠": [ZODIAC_LIST[b] for b in sorted(good)],
        "조심할띠": [ZODIAC_LIST[b] for b in sorted(bad)],
        "띠": ZODIAC_LIST[yb],
        "행운의색": [y["색"], h["색"]], "행운의숫자": y["숫자"], "행운의방위": y["방위"],
        "힐링": y["활동"], "음식": ELEMENT_FOOD[a.yongshin], "아이템": ELEMENT_ITEM[a.yongshin],
    }


# ------------------------------------------------------------------ 개운법
def gaewoon(r, year: int) -> dict:
    a = r.analysis
    y, h = ELEMENT_ADVICE[a.yongshin], ELEMENT_ADVICE[a.huishin]
    p = Pillar(year_index(year), "")
    se, be = _elem_of(p)
    rx = [
        {"제목": "행운 컬러", "내용": f"{y['색']} — 옷·폰케이스·네일 포인트로!", "이유": f"용신 {a.yongshin}의 색"},
        {"제목": "책상·침대 방향", "내용": ("방 한가운데를 깔끔하게 비우고 그 근처에 앉기" if y["방위"] == "중앙" else f"{y['방위']}을 바라보거나 그쪽에 두기"),
         "이유": f"용신 {a.yongshin}의 방위"},
        {"제목": "개운 음식", "내용": ELEMENT_FOOD[a.yongshin], "이유": "오행과 맛(오미)의 짝"},
        {"제목": "개운 아이템", "내용": ELEMENT_ITEM[a.yongshin], "이유": f"{a.yongshin} 기운을 곁에 두기"},
        {"제목": "생활 습관", "내용": y["활동"], "이유": f"{a.yongshin} 기운을 몸으로 채우기"},
        {"제목": "보조 처방", "내용": f"{h['색']} 소품, {h['활동'].split('·')[0]}", "이유": f"희신 {a.huishin}{'이' if a.huishin in ('목', '금') else '가'} 용신을 돕는다냥"},
    ]
    avoid = f"기신 {a.gishin} 기운이 과해지지 않게 — {ELEMENT_ADVICE[a.gishin]['색']} 계열을 온몸에 두르는 건 피하라냥."
    if a.johu and a.johu != a.yongshin:
        extra = f"계절 균형(조후)으로는 {a.johu} 기운도 필요하다냥 — {ELEMENT_ADVICE[a.johu]['활동'].split('·')[0]}도 추천!"
    else:
        extra = ""
    year_tip = (f"{year}년({p.hanja})은 {se}·{be} 기운의 해다냥. "
                + ("내 용신 기운과 겹쳐서 순풍이다냥!" if a.yongshin in (se, be) else
                   "기신 기운이 섞였으니 개운법을 더 꾸준히!" if a.gishin in (se, be) else "무난한 바람이니 꾸준함이 이긴다냥."))
    return {"처방": rx, "피할것": avoid, "조후": extra, "올해": year_tip}


def this_month(r, today: date) -> dict | None:
    """오늘이 속한 절기 달(월운)과 할 일·피할 일."""
    from datetime import datetime
    c, a = r.chart, r.analysis
    now = datetime(today.year, today.month, today.day, 12)
    cand = []
    for y in (today.year - 1, today.year):
        cand += wolun(c, y)
    cand.sort(key=lambda m: m.start_kst)
    cur = None
    for i, m in enumerate(cand):
        nxt = cand[i + 1].start_kst if i + 1 < len(cand) else None
        if m.start_kst <= now and (nxt is None or now < nxt):
            cur, end = m, nxt
    if cur is None:
        return None
    ms, mrels, _ = _pillar_score(c, a, cur.pillar)
    yp = Pillar(year_index(cur.start_kst.year if cur.start_kst.month != 1 else cur.start_kst.year - 1), "")
    base, _, _ = _pillar_score(c, a, yp)
    sc = _clamp((ms + base) / 2 + (ms - 60) * 0.6)
    rels_s = [str(x) for x in mrels]
    groups = [GROUP[cur.stem_god], GROUP[cur.branch_god]]
    avoid = _caution(rels_s)[:2]
    if ELEMENTS[STEM_ELEMENT[cur.pillar.stem]] == a.gishin or ELEMENTS[BRANCH_ELEMENT[cur.pillar.branch]] == a.gishin:
        avoid.append("부담 기운(기신)이 들어오는 달 — 무리한 일정보다 컨디션 관리")
    if not avoid:
        avoid = ["큰 충돌은 없는 달 — 미뤄둔 일 하나를 끝내 보기"]
    return {"절기": cur.label.rstrip("~"), "시작": cur.start_kst.strftime("%m/%d"),
            "끝": end.strftime("%m/%d") if end else "", "간지": cur.pillar.hanja, "십성": f"{cur.stem_god}/{cur.branch_god}",
            "점수": sc, "신호": _signal(sc), "한마디": MONTH_TIP[cur.stem_god],
            "월령": wolryeong.verse(cur.start_kst.month, GROUP[cur.stem_god], sc, cur.stem_god),
            "할일": _todo(groups, f"{cur.stem_god}/{cur.branch_god}"), "피할일": avoid[:2], "작용": rels_s}


QUARTERS = [("1분기", [2, 3, 4]), ("2분기", [5, 6, 7]), ("3분기", [8, 9, 10]), ("4분기", [11, 12, 1])]


def year_plan(yf: dict) -> list[dict]:
    """신년운세 월별 → 분기 액션 플랜."""
    out = []
    for name, mos in QUARTERS:
        ms = [m for m in yf["월별"] if m["월"] in mos]
        avg = round(sum(m["점수"] for m in ms) / len(ms))
        best = max(ms, key=lambda m: m["점수"])
        focus = best["할일"][0]
        out.append({"분기": name, "달": [m["표시"] for m in ms], "점수": avg, "신호": _signal(avg),
                    "핵심": f"{best['표시']}에 '{focus}'",
                    "달별": [{"표시": m["표시"], "신호": m["신호"], "할일": m["할일"][0], "주의": (m["주의"] or [""])[0]} for m in ms]})
    return out


PURPOSE = {  # 목적 → (반기는 십성 그룹, 설명)
    "이직·취업": ({"관성", "인성"}, "직장(관성)·문서(인성) 기운이 들어오는 때"),
    "연애·소개팅": (None, "연인 기운과 표현(식상) 기운이 들어오는 때"),
    "시험·자격증": ({"인성", "관성"}, "공부·문서(인성) 기운이 들어오는 때"),
    "돈·부업": ({"재성", "식상"}, "재물(재성)·생산(식상) 기운이 들어오는 때"),
    "이사·계약": (None, "합(협력) 기운이 들고 형(서류 마찰)이 없는 때"),
}


def pick_months(months: list[dict], groups: set[str] | None, bad: list[int], n: int = 3, need=None) -> list[dict]:
    """추천 달 공통 규칙: 조심할 달 제외, 50점 이상, 원하는 그룹 우선."""
    pool = [m for m in months if m["월"] not in bad and m["점수"] >= 50 and (need is None or need(m))]
    if groups:
        pool = [m for m in pool if set(m["그룹"]) & groups] or pool
    return sorted(sorted(pool, key=lambda m: -m["점수"])[:n], key=months.index)


def timing(r, yf: dict, ahead: list[dict]) -> list[dict]:
    female = r.chart.birth.gender == "여"
    spouse = "관성" if female else "재성"
    out = []
    for purpose, (groups, why) in PURPOSE.items():
        need = None
        g = groups
        if purpose == "연애·소개팅":
            g = {spouse, "식상"}
        if purpose == "이사·계약":
            need = lambda m: any(x.split(":")[0] in GOOD_REL for x in m["작용"]) and not any(x.startswith("형") for x in m["작용"])  # noqa: E731
        if purpose == "돈·부업":
            need = lambda m: "겁재" not in m["십성"]  # noqa: E731
        ms = pick_months(yf["월별"], g, yf["조심할달"], need=need)
        if not ms and need:
            ms = pick_months(yf["월별"], g, yf["조심할달"])
        avoid = [m["표시"] for m in yf["월별"] if m["월"] in yf["조심할달"]]
        yrs = [x["연도"] for x in ahead if g and set(x["십성그룹"]) & g and x["점수"] >= 55][:3]
        out.append({"목적": purpose, "추천": [m["표시"] for m in ms], "피할": avoid, "이유": why, "추천해": yrs})
    return out


def transition(life: dict, today: date) -> dict | None:
    nxt = life.get("다음")
    if not nxt:
        return None
    left = nxt["시작"] - today.year
    g = GROUP[nxt["십성"].split("/")[0]]
    seeds = {
        "인성": ["자격·학위 하나 정해서 준비 시작", "배울 사람(멘토) 찾기", "서류·계약 관리 습관 들이기"],
        "관성": ["경력·포트폴리오를 '직함'으로 정리하기", "조직 안에서 맡을 역할 정하기", "체력·생활 규칙 만들기"],
        "재성": ["돈 관리 시스템(통장 쪼개기) 만들기", "부업·사업 아이디어 작게 실험", "숫자로 성과 기록하기"],
        "식상": ["내 이름 건 결과물 1개 만들기", "전문 분야 1개 정해 깊게 공부", "말·글로 표현하는 연습"],
        "비겁": ["나만의 기준·목표 세우기", "함께 갈 동료 만들기", "운동으로 체력 기르기"],
    }[g]
    return {"다음": nxt, "남은해": left, "씨앗": seeds,
            "문구": f"{nxt['시작']}년({nxt['나이']}세)에 냥이 달력으로 계절이 바뀐다냥 — '{nxt['테마']}'. 지금 심을 씨앗 3개!"}


def bundle(r, today: date) -> dict:
    target = today.year + 1 if today.month >= 10 else today.year
    yf = year_fortune(r, target)
    life = life_fortune(r)
    mt = matches(r)
    ahead = years_ahead(r, today.year)
    later = [x for x in ahead if x["연도"] > today.year]
    harvest = max(later, key=lambda x: x["점수"]) if later else None
    return {"오늘운세": today_fortune(r, today), "내일운세": day_fortune(r, today + timedelta(days=1)),
            "시간대": hourly(r, today), "달력": calendar(r, today, 35),
            "신년운세": yf, "평생운": life, "맞춤": mt,
            "개운법": gaewoon(r, target), "앞으로10년": ahead,
            "이번달": this_month(r, today), "분기플랜": year_plan(yf), "타이밍": timing(r, yf, ahead),
            "대운전환": transition(life, today),
            "로드맵": ({"수확": harvest, "준비": max(today.year, harvest["연도"] - 2)} if harvest else None)}
