"""자유 질문 상담 — AI 없이, 질문을 주제로 나누고 그 사람의 계산값으로 답한다.

- 질문 문장을 그대로 되풀이하지 않는다. 바로 답 → 근거 → 때(날짜) → 해 볼 일 → 되묻기 순서.
- '언제'를 물으면 택일(taegil.pick)로 날짜를 제안한다.
- 모르겠으면 지어내지 않고 되묻는다(구슬도 쓰지 않는다). 건강·법률·투자는 전문가 상담을 늘 함께 권한다.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from ksaju import read_compatibility

from . import fortune as F
from . import logic_text as T
from . import sinsal_story, taegil
from .logic import FIELD, GROUP, SAFE, TIP, Writer, _level, _tier, chip_group, chip_year, josa
from .persona import GLOSSARY

# 주제: (표시, 아이콘, [(무게, 정규식)])
TOPICS: dict[str, tuple[str, str, list[tuple[int, str]]]] = {
    "career": ("직장", "💼", [(3, r"직장|회사|이직|퇴사|퇴직|취업|취직|면접|승진|상사|팀장|사장|업무|사업|창업|개업|알바|일자리|커리어|동료|연봉|프리랜서|출근|사표|부서|진급|발령|구직|백수|일이\s*(힘|많|안|재미|맞)|일\s*그만")]),
    "study": ("공부", "📚", [(3, r"시험|공부|수능|합격|불합격|자격증|학교|대학|공무원|입시|논문|유학|학점|성적|편입|재수|수험|과외|학원")]),
    "money": ("돈", "💰", [(3, r"재물|재테크|투자|주식|코인|비트|대출|빚|저축|부업|월급|지출|적금|로또|복권|금전|목돈|사기|펀드|파산|돈\s*(을|이|은|도|운|복|벌|많|좀|때문|문제|관리|버)|돈(?=\s|\?|$)|부자")]),
    "love": ("연애", "💗", [(3, r"연애|남친|여친|남자\s*친구|여자\s*친구|애인|썸|짝사랑|고백|결혼|이별|헤어|재회|소개팅|남편|아내|와이프|배우자|이혼|인연|좋아하는\s*사람|데이트|프러포즈|솔로|사귀|바람\s*피|권태|그\s*(사람|남자|여자|애|오빠|친구분)|다시\s*만|연락이?\s*(올|안|없)|마음이?\s*있|전남친|전여친|궁합|부부")]),
    "family": ("가족", "🏠", [(3, r"부모|엄마|아빠|어머니|아버지|형제|자매|언니|오빠|누나|남동생|여동생|동생|가족|자녀|아이(?!디)|아들|딸|시댁|시어머니|시누|친정|육아|장모|장인|처가|집안")]),
    "health": ("건강", "🌿", [(3, r"건강|아프|아파|병원|수면|불면|잠이|잠을|피곤|다이어트|운동|체력|임신|난임|수술|두통|질병|병이|병에|통증|검진|살\s*(빼|찌)|몸이|몸은")]),
    "people": ("인간관계", "👥", [(3, r"친구|인간\s*관계|대인|모임|선배|후배|이웃|서운|따돌|왕따|손절|절교|사람들?(이|과|이랑|하고|한테|때문)|뒷담|룸메")]),
    "move": ("이사·이동", "🧳", [(3, r"이사|이민|해외|전세|월세|독립|자취|집을?\s*(사|팔|옮|구)|부동산|아파트|청약|여행|출장|이동수")]),
    "mind": ("마음", "🌙", [(2, r"불안|우울|지쳐|지친|지쳤|힘들|힘드|외로|외롭|스트레스|무기력|답답|자존감|눈물|화가\s*나|짜증|걱정|슬프|슬퍼|번아웃|위로|두려|무서|공허|괴로|속상")]),
    "self": ("내 사주", "🪞", [(2, r"성격|나는?\s*(어떤|무슨)\s*사람|내\s*사주|장점|단점|기질|적성|재능|진로|맞는\s*(일|직업)|타고난|팔자|신살|용신|일간|일주|십성|오행|대운|사주에서")]),
    "lucky": ("행운", "🍀", [(2, r"행운|개운|부적|럭키|운\s*(좋아|트|올리)|액운|보약|무슨\s*색|어떤\s*색")]),
    "day": ("오늘", "☀️", [(1, r"오늘|내일|모레|이번\s*주|주말")]),
    "year": ("올해 운세", "🧧", [(1, r"올해|내년|신년|새해|운세|총운|하반기|상반기|이번\s*해|20[2-4]\d\s*년|몇\s*년|이번\s*달|다음\s*달|운이|내\s*운|인생|미래|앞으로|언제\s*(쯤\s*)?풀")]),
}
CHIPS = ["career", "money", "love", "health", "people", "year"]   # 되물을 때 보여 주는 주제
NOT_HERE = re.compile(r"타로|꿈\s*(해몽|풀이|해석)|해몽|(무슨|어떤|이상한|나쁜|좋은|돼지|뱀|조상|이빨)\s*꿈을?\s*(꿨|꾸|꾼)|이름\s*풀이|작명|개명|관상|손금|별자리|MBTI|엠비티아이", re.I)
SMALL = re.compile(r"^(안녕|하이|헬로|ㅎㅇ|반가|고마워|고맙|감사|땡큐|잘\s*있어|잘\s*자|바이|응|네|넹|ㅇㅇ|ㅋ+|ㅎ+|오케이|ok|ㅇㅋ|냐옹|야옹|냥이야)[\s!~.?ㅋㅎ냥아요]*$", re.I)
LEGAL = re.compile(r"소송|고소|고발|재판|변호사|법적|법원|합의금|사기\s*(당|치|를)|상속|위자료|양육권|압류|파산|내용\s*증명|이혼")
STOCK = re.compile(r"주식|코인|비트|펀드|투자|매수|매도")
INVEST = re.compile(r"투자|주식|코인|비트|펀드|청약|부동산|집을?\s*사|아파트|로또|복권|대출")
NUMBERS = re.compile(r"로또|복권|(무슨|어떤|추천)\s*(종목|주식|코인)|종목\s*추천|번호\s*(추천|알려|찍)")
MEDICAL = re.compile(r"수술|시술|항암|약을?\s*(끊|먹|바꾸)|치료|진단|임신|난임|병명|무슨\s*병")
DOOM = re.compile(r"언제\s*죽|몇\s*살까지\s*살|수명|죽는\s*날|단명")
INTENT = [("when", re.compile(r"언제|몇\s*월|무슨\s*달|며칠|날짜|시기|타이밍|어느\s*(날|달|때)|날\s*(잡|골라|추천)|택일|좋은\s*날")),
          ("should", re.compile(r"해도\s*(될|되|괜찮)|(할|갈|볼|낼|살|팔|둘|그만둘|옮길|옮겨야|바꿀|헤어질|고백할|말할)까|말까|괜찮을까|어떨까|좋을까|나을까|맞을까|하는\s*게\s*(좋|나|맞)|해야\s*(할|하|돼|될)")),
          ("will", re.compile(r"(될|붙을|합격할|생길|만날|풀릴|벌|성공할|이뤄질|돌아올|나을)\s*까|될\s*수\s*있|가능(할|해)|있을까|올까|되겠")),
          ("why", re.compile(r"왜|이유|무슨\s*뜻|어떤\s*의미|의미")),
          ("how", re.compile(r"어떻게|방법|어떡|어쩌|어찌|하려면|잘\s*하는\s*법"))]
PURPOSE = [("relocate", r"사무실|매장\s*이전|가게\s*이전"), ("move", r"이사|입주|집을?\s*옮|독립|자취"), ("wedding", r"결혼|상견례|예식"), ("proposal", r"프러포즈|프로포즈|청혼"),
           ("opening", r"개업|오픈|가게"), ("interview", r"면접|발표|이직|취업|취직"), ("contract", r"계약|서명|도장|집을?\s*사|부동산|투자|대출"), ("exam", r"시험|자격증|합격|원서"),
           ("date", r"고백|데이트|소개팅|썸|연애|인연|만나"), ("travel", r"여행|출장|해외"), ("car", r"차를?\s*(사|바꾸|뽑)|자동차|출고"), ("launch", r"출시|공개|런칭|업로드"),
           ("start", r"출근|입사|시작|창업|사업"), ("begin", r"운동|공부|다이어트|헬스")]
TOPIC_PURPOSE = {"career": "interview", "money": "contract", "love": "date", "study": "exam", "move": "move", "health": "begin", "people": "date", "family": "date"}
TIMING_OF = {"career": "이직·취업", "love": "연애·소개팅", "study": "시험·자격증", "money": "돈·부업", "move": "이사·계약"}

# 바로 답하는 첫 문장 — 의도 × 점수 구간. 분야 점수와 그 근거가 칩으로 붙는다
DIRECT = {
    "should": {"hi": ["흐름만 보면 밀어 볼 만한 쪽이다냥.", "바람은 등 뒤에 있으니, 남은 건 준비와 조건 확인이다냥.", "움직이는 쪽에 힘이 실려 있다냥. 단, 서두를 필요는 없어."],
               "mid": ["반반이라, 조건이 맞으면 가고 아니면 기다려도 손해가 없다냥.", "흐름이 막지는 않는다냥. 결정은 숫자와 조건표가 하게 해 줘.", "지금은 작게 시험해 보고 크게 정하는 순서가 어울린다냥."],
               "lo": ["지금 바로 크게 움직이기보다 준비 기간으로 쓰는 쪽이 낫다냥.", "맞바람이 있는 구간이라, 결론을 한 박자 늦추는 걸 권한다냥.", "하지 말라는 뜻이 아니라, 안전장치를 먼저 만들고 가자는 흐름이다냥."]},
    "will": {"hi": ["장담은 누구도 못 하지만, 들어오는 기운은 네 편에 가깝다냥.", "될 힘이 모이는 흐름이라 준비한 만큼 티가 나는 때다냥.", "문이 열리는 쪽에 가까운 점수다냥. 두드리는 횟수를 늘려 봐."],
             "mid": ["흐름은 중간이라, 결과를 정하는 건 운보다 준비 쪽이다냥.", "기울지 않은 저울이다냥. 네가 올리는 추 하나가 크게 보인다냥.", "운이 막지도 밀지도 않으니 꾸준한 쪽이 이긴다냥."],
             "lo": ["바람이 조금 약한 구간이라, 시간을 넉넉히 잡는 게 마음 편하다냥.", "빨리 되기보다 돌아가는 길로 되기 쉬운 흐름이다냥.", "지금은 씨를 심는 때에 가깝다냥. 늦는 것과 안 되는 것은 다르다냥."]},
    "when": {"hi": ["올해 안에서 찾아도 충분한 흐름이다냥.", "멀리 미루지 않아도 되는 점수다냥.", "가까운 달력부터 펴도 좋다냥."],
             "mid": ["아무 때나보다 때를 골라 움직이면 차이가 나는 흐름이다냥.", "달을 잘 고르면 점수가 달라지는 구간이다냥.", "맑은 날만 골라 밟으면 되는 달력이다냥."],
             "lo": ["전체 바람이 약하니, 그중 순한 날을 고르는 게 더 중요하다냥.", "올해는 좋은 달이 몇 칸 안 되니 콕 집어 쓰자냥.", "서두르지 않고 순한 칸만 골라 쓰면 되는 해다냥."]},
    "why": {"hi": ["운이 막혀서는 아니다냥. 기운은 충분한데 쓰는 방향이 엇갈린 쪽에 가깝다냥.", "흐름이 나쁘지 않은데도 그렇다면, 타고난 습관 쪽을 먼저 봐야 한다냥.", "바람보다 돛의 모양 문제에 가깝다냥."],
            "mid": ["딱 하나의 이유보다, 작은 것들이 겹친 모양이다냥.", "운의 탓과 습관의 탓이 반씩 섞인 흐름이다냥.", "흐름은 중간이라, 타고난 결에서 실마리가 보인다냥."],
            "lo": ["네가 모자라서가 아니라, 맞바람이 부는 구간을 지나는 중이다냥.", "애쓴 만큼 안 나오는 때가 있다냥. 지금 점수가 그렇게 말해 준다냥.", "계절 탓이 꽤 섞여 있으니 너무 너를 혼내지 마라냥."]},
    "how": {"hi": ["힘이 실리는 때이니, 미루던 첫걸음을 먼저 떼면 된다냥.", "큰 방향은 맞으니 속도만 정하면 된다냥.", "이미 바람이 있으니 돛부터 올리면 된다냥."],
            "mid": ["한꺼번에 말고, 제일 작은 것 하나부터 바꾸면 된다냥.", "순서를 정하는 게 반이다냥. 급한 것보다 쉬운 것부터 하자.", "네 결에 맞는 방법을 쓰면 힘이 덜 든다냥."],
            "lo": ["지금은 더하는 것보다 덜어 내는 방법이 통한다냥.", "속도를 줄이고 기본부터 챙기는 방법이 맞는 구간이다냥.", "새로 벌이지 말고, 새는 곳을 막는 것부터 하자냥."]},
}
MENTION_MOOD = ["그 마음으로 여기까지 온 것만으로도 애썼다냥.", "혼자 들고 있기엔 무거웠겠다냥. 잠깐 내려놓고 같이 보자.", "말로 꺼낸 순간 이미 조금 가벼워진 거다냥."]


def classify(q: str) -> tuple[str | None, str]:
    """(주제, 의도). 어느 주제에도 안 걸리면 주제는 None — 억지로 맞추지 않는다."""
    best, top = None, 0
    for tid, (_, _, rules) in TOPICS.items():
        n = sum(w * min(2, len(re.findall(rx, q))) for w, rx in rules)
        if n > top:
            best, top = tid, n
    return best, next((k for k, rx in INTENT if rx.search(q)), "")


def topic_chips() -> list[dict]:
    return [{"id": k, "이모지": TOPICS[k][1], "이름": TOPICS[k][0]} for k in CHIPS]


def _dates(q: str, today: date) -> date | None:
    for w, n in (("모레", 2), ("내일", 1), ("오늘", 0)):
        if w in q:
            return today + timedelta(days=n)
    m = re.search(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", q)
    if m:
        for y in (today.year, today.year + 1):
            try:
                d = date(y, int(m[1]), int(m[2]))
            except ValueError:
                return None
            if d >= today:
                return d if (d - today).days <= 400 else None
    return None


def _md(iso: str, wd: str) -> str:
    return f"{int(iso[5:7])}월 {int(iso[8:])}일({wd})"


def _when(w: Writer, topic: str, q: str):
    """날짜 제안 — 택일 로직 그대로."""
    pid = next((p for p, rx in PURPOSE if re.search(rx, q)), TOPIC_PURPOSE.get(topic, "start"))
    res = taegil.pick(w.r, pid, w.today, 60)
    days = sorted(res["추천"], key=lambda x: -x["점수"])[:3]
    if days:
        ds = sorted(days, key=lambda x: x["date"])
        why = [re.sub(r" 기운이?.*", " 기운", x) for x in days[0]["이유"]]
        w.d.p(f"앞으로 두 달 안에서는 {josa(', '.join(_md(x['date'], x['요일']) for x in ds), '이가')} {res['이름']} 쪽으로 순한 날이다냥.",
              f"택일 · {res['이름']}", *[f"{x['일진']}일 {x['십성']}" for x in ds], *(["손 없는 날"] if any(x["손없는날"] for x in ds) else []), *why[:1])
    bad = res["피할날"][:2]
    if bad:
        w.d.p(f"{', '.join(_md(x['date'], x['요일']) for x in bad)}은 큰 약속을 비켜 두라냥.", *[f"{x['일진']}일 · {x['주의'][0]}" for x in bad])
    t = w.e["타이밍"].get(TIMING_OF.get(topic, ""))
    if t and t["추천"]:
        w.d.p(f"달로 넓혀 보면 {josa('·'.join(t['추천']), '이가')} 눈에 띈다냥.", f"{w.e['해']}년 월운")


def _day_answer(w: Writer, d0: date):
    t = F.day_fortune(w.r, d0)
    lab = "오늘" if d0 == w.today else "내일" if d0 == w.today + timedelta(days=1) else f"{d0.month}월 {d0.day}일"
    gz, god = t["일진"][:2], t["십성"].split("/")[0]
    w.d.p(f"{lab}은 {t['점수']}점, " + w.pen.pick("g", T.GRADE_DAY[_tier(t["점수"])]), f"{gz}일 · {t['십성']}", *[f"{x['말'].replace('오늘 ', '').split(' — ')[0]} {x['점']:+d}" for x in t["근거"][1:] if x["점"]][:3])
    w.d.p(w.pen.pick("d1", T.DAY_DO[god]["일"]), f"{josa(god, '이가')} 드는 날")
    w.d.p(w.pen.pick("d2", T.DAY_DO[god]["마음"]), f"{josa(god, '이가')} 드는 날")


def reply(q: str, r, fx: dict, today: date, *, prof: dict | None = None, who: str = "", seen: str = "", last_topic: str | None = None,
          topic: str | None = None, r2=None, who2: str = "", role: str = "love", digest: dict | None = None) -> dict:
    """{"text": 칩 포함 본문, "topic": 주제|None, "bead": 구슬을 쓸 만한 답인가, "chips": 되물을 주제들, "can_polish": AI로 다듬어도 되는가}"""
    def out(text, topic=None, bead=False, chips=None, polish=False, unknown=False):
        return {"text": text, "topic": topic, "bead": bead, "chips": chips or [], "can_polish": polish, "unknown": unknown}

    q = q.strip()
    if NOT_HERE.search(q):
        return out("그건 냥이 상담소에 없는 재주다냥. 대신 네 사주로 볼 수 있는 이야기는 얼마든지 해 줄게. 어느 쪽이 궁금해?", chips=topic_chips())
    if DOOM.search(q):
        return out("수명이나 죽음은 냥이가 보지 않는다냥. 사주로 알 수 있는 일도 아니고, 안다고 말하는 사람은 믿지 마라냥. 몸이 걱정돼서 묻는 거라면 검진부터 받아 보자. 생활 습관 이야기라면 냥이가 도와줄게.", chips=topic_chips())
    if SMALL.match(q):
        return out("냐옹, 여기 있다냥. 마음에 걸리는 일이 있으면 편하게 한 줄 적어 줘.", chips=topic_chips())
    w = Writer(f"term:{q[:40]}", r, fx, today, prof, False, who)
    if not topic and _term(w, q):
        return out(w.d.text(), "self")   # 용어 설명은 구슬 없이
    t, intent = classify(q)
    t = topic if topic in TOPICS else t
    asked = [x for x in ("career", "love", "money", "health", "study", "people") if re.search(TOPICS[x][2][0][1], q) or (x == "career" and re.search(r"(^|[\s·,/])일(?=[\s·,/])", q))]
    if not topic and len(asked) > 1 and re.search(r"올해|내년|운세|20[2-4]\d\s*년", q):   # 여러 분야를 한꺼번에 물은 질문
        t = "year"
    if (t is None or (t in ("day", "year") and intent == "when")) and last_topic in TOPICS:   # "그럼 언제가 좋아?" 처럼 이어 묻는 말
        t = last_topic if t is None and (intent or _dates(q, today)) or intent == "when" else t
    if t is None and LEGAL.search(q):
        return out(T.NOTICE["legal"] + " 마음이 복잡해서 온 거라면, 그 마음 이야기는 냥이가 들어 줄게.", chips=topic_chips())
    if t is None:
        return out("음, 냥이가 이 질문을 어느 서랍에서 꺼내야 할지 모르겠다냥. 아는 척하고 지어내고 싶지는 않아. 아래에서 가까운 주제를 골라 주거나, 어떤 상황인지 한 줄만 더 적어 줄래?", chips=topic_chips(), unknown=True)

    w = Writer(f"ask:{re.sub(r'[^가-힣a-zA-Z0-9]', '', q)[:60]}", r, fx, today, prof, False, who)
    w.pen.seen = seen
    e, d = w.e, w.d
    intent = intent or "how"
    barred = bool(NUMBERS.search(q) or MEDICAL.search(q) or STOCK.search(q))   # 사주로 답하면 안 되는 부분이 있는 질문
    dom = {"self": "career", "lucky": "mind", "year": "career", "day": "mind"}.get(t, t)
    when = _dates(q, today)

    if re.search(MOODY, q):
        d.p(w.pen.pick("mood", MENTION_MOOD), "네가 들려준 마음")
    if NUMBERS.search(q):
        d.p("번호나 종목은 냥이도 모른다냥. 사주에 그런 건 적혀 있지 않아서, 맞힌다고 하면 지어내는 거야.", SAFE)
    elif STOCK.search(q):
        d.p("언제 사고팔지는 사주로 정하는 일이 아니라서 날짜나 시점은 말하지 않는다냥. 대신 네가 돈을 다루는 버릇은 함께 볼 수 있어.", SAFE)
    elif MEDICAL.search(q):
        d.p("병과 치료, 수술 날짜는 의료진이 정하는 일이라 냥이가 사주로 답하지 않는다냥. 대신 몸을 돌보는 습관은 함께 볼 수 있어.", SAFE)

    if t == "day" or (when and t in ("year", "mind", "lucky")):
        if re.search(r"이번\s*주|주말", q):
            days = F.calendar(r, today, 7)
            b, c = max(days, key=lambda x: x["점수"]), min(days, key=lambda x: x["점수"])
            d.p(f"이레 안에서는 {josa(_md(b['date'], b['요일']), '이가')} 제일 가볍고, {josa(_md(c['date'], c['요일']), '은는')} 쉬엄쉬엄 갈 날이다냥.", f"{b['간지']}일 {b['점수']}점", f"{c['간지']}일 {c['점수']}점")
            d.p(w.pen.pick("d1", T.DAY_DO[b["십성"]]["일"]), f"{b['간지']}일 · {b['십성']}")
        else:
            _day_answer(w, when or today)
    elif t == "year":
        if re.search(r"언제|풀|인생|앞으로|미래", q):
            ahead = e["앞으로"][1:]
            b = sorted(sorted(ahead, key=lambda x: -x["점수"])[:3], key=lambda x: x["연도"])
            d.p(f"앞으로 10년에서 바람이 제일 순한 해는 {josa('·'.join(str(x['연도']) for x in b), '이다')}년이다냥.".replace("이다년", "년").replace("다년", "년"), *[f"{x['연도']} {x['간지']}년 {x['점수']}점" for x in b])
            if e["대운"]:
                g = GROUP[e["대운"]["십성"].split("/")[0]]
                d.p("지금은 " + w.pen.pick("dec", T.DECADE[g]), f"{e['대운']['간지']} 대운 · {e['대운']['십성']}")
        else:
            d.p(f"{e['해']}년 총운은 {e['총운']}점이다냥. " + w.pen.pick("yt", T.YEAR_TIER[_tier(e["총운"])]), chip_year(e), f"총운 {e['총운']}점")
            d.p(w.pen.pick("yb", T.YEAR_BODY[e["세운그룹"]]), chip_year(e))
            hi, lo = max(e["분야"], key=e["분야"].get), min(e["분야"], key=e["분야"].get)
            for x in asked if len(asked) > 1 else []:
                f = FIELD[x]
                w.d.p(f"{josa(f, '은는')} {e['분야'][f]}점. " + w.pen.pick(f"f:{x}", T.YEARIN[x][e["세운그룹"]]), f"{e['해']} {f} {e['분야'][f]}점", *[f"{y['말']} {y['점']:+g}" for y in e["분야근거"][f]][:2])
            d.p(f"여섯 갈래 중에서는 {josa(hi, '이가')} 제일 높고 {josa(lo, '이가')} 제일 낮다냥. 높은 쪽에 힘을 주고 낮은 쪽은 지키면 된다냥.", f"{hi} {e['분야'][hi]}점", f"{lo} {e['분야'][lo]}점")
        d.p(f"힘을 줄 달은 {'·'.join(e['좋은달'])}, 쉬어 갈 달은 {josa('·'.join(e['조심할달']), '이다')}냥.", "월운 점수")
    elif t == "self":
        d.p(w.pen.pick("stem", T.STEM_SELF[e["일간"]]), f"일간 {e['일간']}")
        d.p(w.pen.pick("inner", T.INNER[GROUP[e["일지십성"]]]), f"일지 {e['일지']} · {e['일지십성']}")
        if re.search(r"적성|재능|진로|직업|맞는\s*일", q):
            d.p(w.pen.pick("tal", T.TALENT[e["강한십성"]]).format(job=fx["맞춤"]["직업"]["추천"]), f"{e['강한십성']}이 강한 사주")
            d.p(f"보약 기운이 흐르는 분야는 {fx['맞춤']['직업']['용신분야']} 쪽이다냥.", f"용신 {e['용신']}")
        elif "대운" in q and e["대운"]:
            g = GROUP[e["대운"]["십성"].split("/")[0]]
            d.p(w.pen.pick("dec", T.DECADE[g]), f"{e['대운']['간지']} 대운 · {e['대운']['십성']}")
        else:
            d.p(w.pen.pick("over", T.ELEM_OVER[e["센오행"]]), f"{e['센오행']} {e['오행'][e['센오행']]}% · 가장 많음")
            d.p(w.pen.pick("weak", T.WEAK[e["약한십성"]]), chip_group(e, e["약한십성"]))
    elif t == "lucky":
        L = fx["오늘운세"]["행운"]
        d.p(f"오늘 곁에 둘 색은 {L['색']}, 숫자는 {L['숫자']}, 입에 넣을 건 {josa(L['음식'], '이다')}냥.", f"{'용신' if L['오행'] == e['용신'] else '희신'} {L['오행']}", f"오늘 {e['오늘']['일진']}")
        d.p(w.pen.pick("under", T.ELEM_UNDER[e["옅은오행"]]), f"{e['옅은오행']} {e['오행'][e['옅은오행']]}% · 가장 적음")
    else:
        f = FIELD.get(t)
        s = e["분야"][f] if f else e["총운"]
        why = [f"{x['말']} {x['점']:+g}" for x in e["분야근거"][f]][:2] if f else []
        if when and not barred:
            _day_answer(w, when)
        elif not barred:
            d.p(w.pen.pick("direct", DIRECT[intent][_tier(s)]), f"{e['해']} {f or '총운'} {s}점", *why)
        if t in ("career", "love", "money", "study", "people") and intent in ("will", "should", "when"):
            w.star(t if t != "people" else "people")
        w.natal(t)
        w.year_in(t)
        if r2 is not None and t in ("love", "people", "family"):
            _pair(w, r2, who2, role, digest)
        m = re.search(r"(?<!\d)(\d{1,2})\s*월(?!\s*\d{1,2}\s*일)", q)
        mm = next((x for x in e["월별"] if m and x["월"] == int(m[1])), None)
        if mm:
            d.p(f"{josa(mm['표시'], '은는')} {mm['점수']}점. " + w.pen.pick("mm", T.MONTH_BODY[mm["그룹"][0]]).replace("이 달엔", "그 달엔"), f"{mm['간지']}월 · {mm['십성']}")
        if when or barred:
            pass
        elif intent == "when":
            _when(w, t, q)
        elif intent == "should" and t in TIMING_OF and e["타이밍"][TIMING_OF[t]]["추천"]:
            tm = e["타이밍"][TIMING_OF[t]]
            d.p(f"움직인다면 {josa('·'.join(tm['추천']), '이가')} 낫고, {'·'.join(tm['피할'])}에는 결정을 미루는 게 좋다냥.", f"{e['해']}년 월운")
    d.p(w.pen.pick("todo", T.TODO[dom]) + ".", TIP)
    d.p(w.pen.pick("ask", T.ASKBACK[dom]), "냥이의 질문")
    if LEGAL.search(q):
        d.p(T.NOTICE["legal"], SAFE)
    if t == "money" or INVEST.search(q):
        d.p(T.NOTICE["money"], SAFE)
    if t == "health" or MEDICAL.search(q):
        d.p(T.NOTICE["health"], SAFE)
    if t == "mind":
        d.p(T.NOTICE["mind"], SAFE)
    return out(d.text(), t, not (NUMBERS.search(q) or MEDICAL.search(q)), polish=True)


ASKS_TERM = re.compile(r"의미|무슨\s*뜻|뜻이|뜻은|작용|뭐야|뭔데|뭐지|무엇|설명|알려")
SINSAL_ALIAS = {"백호대살": "백호살", "귀문": "귀문관살", "원진": "원진살", "도화": "도화살", "역마": "역마살", "화개": "화개살", "홍염": "홍염살", "천을": "천을귀인"}


def _term(w: Writer, q: str) -> bool:
    """명리 용어·운 글자를 콕 집어 물은 질문 — 뜻과 '내 사주에서는 어떤가'를 계산값으로 답한다."""
    if not ASKS_TERM.search(q):
        return False
    e, d, r = w.e, w.d, w.r
    m = re.search(r"([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])", q)
    if m and "대운" in q:
        dw = next((x for x in e["대운들"] if x["간지"] == m[1]), None)
        if dw:
            g = GROUP[dw["십성"].split("/")[0]]
            now = "지금 지나는 중인" if dw == e["대운"] else "이미 지나온" if e["대운"] and dw["나이"] < e["대운"]["나이"] else "앞으로 만날"
            d.p(f"{now} 10년이다냥. {w.pen.pick('dec', T.DECADE[g])}", f"{dw['나이']}세 {dw['간지']} 대운 · {dw['십성']}")
            d.p(w.pen.pick("dtone", T.DEC_TONE[_tier(dw["점수"])]), f"{dw['간지']} 대운 {dw['점수']}점")
            return True
    if m and re.search(r"세운|월운", q):
        rows = e["앞으로"] if "세운" in q else e["월별"]
        x = next((x for x in rows if x["간지"][:2] == m[1]), None)
        if x:
            g = GROUP[x["십성"].split("/")[0]]
            lab = f"{x['연도']}년" if "세운" in q else x["표시"]
            d.p(f"{josa(lab, '은는')} 네 점수로 {x['점수']}점이다냥. " + w.pen.pick("mb", T.MONTH_BODY[g]).replace("이 달엔", "그때는"), f"{x['간지'][:2]} · {x['십성']}")
            return True
    ss = next((n for n in sorted(sinsal_story.INFO, key=len, reverse=True) if n in q), None) or next((v for k, v in SINSAL_ALIAS.items() if k in q), None)
    if ss:
        i = sinsal_story.detail(ss)
        from ksaju import sinsal as _ss
        mine = next((x for x in _ss.natal(r.chart)["목록"] if x["이름"] == ss), None)
        d.p(i["한줄"], f"{ss} · 기준 {i['기준']}")
        if mine:
            d.p(f"네 사주에는 {'·'.join(mine['자리'])}에 앉아 있다냥. 그래서 강점은 이쪽이야. {i['강점']}.", f"내 {'·'.join(mine['자리'])}에 있음")
            d.p(f"조심할 점은 이것. {i['조심']}.", f"{ss}")
            d.p(i["쓰는법"], f"{ss} 쓰는 법")
        else:
            d.p(f"네 타고난 여덟 글자에는 없고, 운에서 들어올 때 만난다냥. {i['운']}", "내 사주에 없음")
        return True
    t = next((k for k in sorted(GLOSSARY, key=len, reverse=True) if len(k) >= 2 and k in q and k not in ("사주팔자",)), None)
    if not t:
        return False
    mean, say = GLOSSARY[t][:2]
    d.p(f"{josa(t, '이가')} 무엇이냐면, {mean.rstrip('.')}. {say}", f"용어 · {t}")
    gods = [v[part] for v in r.analysis.ten_gods.values() for part in v if part in ("천간", "지지")]
    if t in e["십성"]:
        d.p(w.pen.pick("lev", T.LEVEL[{"재성": "money", "관성": "career", "인성": "study", "비겁": "people"}.get(t, "talent")][_level(e["십성"][t])]) if t != "식상" else
            f"네 사주에서는 {({'hi': '많은 편이', 'mid': '알맞게 들어 있', 'lo': '적은 편이'})[_level(e['십성'][t])]}다냥.", chip_group(e, t))
    elif t in GROUP:
        n = gods.count(t)
        d.p(f"네 여덟 글자에는 {t} 자리가 {n}곳 있다냥." if n else f"네 여덟 글자 겉에는 {josa(t, '이가')} 없다냥. 그래서 운에서 들어오는 해에 더 또렷하게 느껴져.", f"{t} {n}곳", chip_group(e, GROUP[t]))
    elif t in ("용신", "희신", "기신"):
        d.p(f"너의 {josa(t, '은는')} {e[t]} 기운이다냥.", f"{t} {e[t]}")
        if t == "용신":
            d.p(w.pen.pick("under", T.ELEM_UNDER[e["용신"]]), f"용신 {e['용신']}")
    elif t in ("신강", "신약", "중화", "득령", "득지", "득세"):
        d.p(f"네 사주는 {e['강약']}으로 본다냥. " + w.pen.pick("st", T.STRENGTH[e["강약꼴"]]), f"강약 {e['강약']}")
    elif t in ("격국", "성격", "패격", "상신"):
        d.p(f"너의 격국은 {josa(e['격국'], '이다')}냥.", f"격국 {e['격국']}")
    elif t in ("대운", "대운수") and e["대운"]:
        g = GROUP[e["대운"]["십성"].split("/")[0]]
        d.p("지금은 " + w.pen.pick("dec", T.DECADE[g]), f"{e['대운']['간지']} 대운 · {e['대운']['십성']}")
    elif t == "일간":
        d.p(w.pen.pick("stem", T.STEM_SELF[e["일간"]]), f"일간 {e['일간']}")
    elif t in ("일지", "월지", "일주"):
        d.p(f"너의 {josa(t, '은는')} {josa(e[t].split('(')[0], '이다')}냥.", f"{t} {e[t]}")
    elif t == "세운":
        d.p(w.pen.pick("yb", T.YEAR_BODY[e["세운그룹"]]), chip_year(e))
    elif t == "일진":
        d.p(f"오늘은 {e['오늘']['일진']}일이고, 너에게는 {e['오늘']['점수']}점인 날이다냥.", f"{e['오늘']['일진']}일 · {e['오늘']['십성']}")
    return True


MOODY = r"힘들|힘드|지쳐|지친|지쳤|우울|불안|외로|외롭|속상|슬프|슬퍼|괴로|눈물|답답|헤어졌|헤어져"


def _pair(w: Writer, r2, who2: str, role: str, digest: dict | None):
    """함께 보고 있는 상대(연인·아이)가 있으면 둘 사이의 근거를 한두 줄 보탠다."""
    if role == "child" and digest:
        for c in (digest.get("장") or [])[4:6]:
            if c.get("핵심"):
                w.d.p(c["핵심"], f"자녀 궁합 · {c.get('title')}")
        return
    its = [x for x in read_compatibility(w.r, r2)["items"] if "오행" not in x["항목"]]
    b, c = max(its, key=lambda x: x["점수"]), min(its, key=lambda x: x["점수"])
    nm = who2 or "상대"
    if b["점수"] > 0:
        w.d.p(f"{nm}와의 사이에서는 ".replace(f"{nm}와", josa(nm, "과와")) + w.pen.pick("pb", T.COMPAT[b["항목"]]["pos"]), f"{b['항목']} {b['점수']:+d}")
    if c["점수"] < 0:
        w.d.p(w.pen.pick("pc", T.COMPAT[c["항목"]]["neg"]), f"{c['항목']} {c['점수']:+d}")
