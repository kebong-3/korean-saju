"""v36: 논리 엔진 대풀이(근거 칩) · 자유 질문 · AI 보조(기본 꺼짐) · 점수 하나로 · 읽어 주기 · 첫 화면 · 공유 카드."""
import json
import os
import re
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from fastapi.testclient import TestClient  # noqa: E402

import app as appmod  # noqa: E402
from sajunyang import ask, assist, readings  # noqa: E402
from sajunyang.logic import ASK, SAFE, TIP, strip_chips  # noqa: E402

ME = {"year": 1990, "month": 1, "day": 1, "hour": 10, "gender": "남", "name": "가나"}
YOU = {"year": 1993, "month": 5, "day": 5, "gender": "여", "name": "하은"}
FIXED = date(2027, 1, 2)
JS = {p.stem: p.read_text(encoding="utf-8") for p in (ROOT / "public/js").glob("*.js")}
HTML = (ROOT / "public/index.html").read_text(encoding="utf-8")
KEYS = [*assist.GEMINI_KEYS, "GROQ_API_KEY", "OPENROUTER_API_KEY", "AI_ASSIST"]
MENU16 = ["year", "life", "money", "love", "career", "health", "study", "move", "daewoon", "self", "talent", "turning", "people", "lucky", "family", "mind"]


def sse(res):
    evs = [json.loads(x[6:]) for x in res.text.split("\n\n") if x.startswith("data: ")]
    return "".join(e.get("t", "") for e in evs), evs[-1]


class Base(unittest.TestCase):
    def setUp(self):
        env = {k: v for k, v in os.environ.items() if k not in KEYS}
        for p in (mock.patch.dict(os.environ, env, clear=True), mock.patch.object(appmod, "today_kst", lambda: FIXED)):
            p.start()
            self.addCleanup(p.stop)
        assist._CACHE.clear()
        self.c = TestClient(appmod.app)

    def read(self, kind, birth=ME, **kw):
        r = self.c.post("/api/reading", json={"birth": birth, "kind": kind, **kw})
        self.assertEqual(r.status_code, 200, r.text[:200])
        return sse(r)[0]

    def ask(self, q, birth=ME, **kw):
        r = self.c.post("/api/ai", json={"birth": birth, "messages": [{"role": "user", "content": q}], **kw})
        self.assertEqual(r.status_code, 200, r.text[:200])
        return sse(r)


class ReadingTest(Base):
    def test_every_kind_without_keys(self):
        self.assertNotIn("dream", readings.KINDS)
        for k in readings.KINDS:
            kw = {"partner": YOU} if k in ("compat", "child") else {"text": "2018: 첫 직장\n2022: 이사"} if k == "journey" else {}
            for long in (False, True):
                t = self.read(k, long=long, **kw)
                self.assertGreater(len(t), 150, k)
                for para in t.split("\n\n"):
                    if not para.startswith("#"):
                        self.assertRegex(para, r"⟦[^⟧]+⟧$", f"{k}: 근거 칩 없는 문단 — {para[:60]}")
                self.assertNotRegex(strip_chips(t), r"오류|None|nan|\{|\}|%s", k)

    def test_first_lines_differ_and_words_do_not_repeat(self):
        for birth in (ME, {**ME, "year": 1999, "month": 8, "day": 21, "gender": "여", "hour": None}):
            first = {k: self.read(k, birth).split(" ⟦")[0] for k in [*MENU16, "day", "month", "week"]}
            self.assertEqual(len(set(first.values())), len(first), "첫 문장은 항목마다 달라야 한다")
        for k in ("day", "month", "week"):
            self.assertNotRegex(self.read(k, long=True), r"도전|새로운 기회|새 기회", f"{k}: 신년과 겹치는 말")

    def test_year_month_day_share_no_sentence(self):
        for birth in (ME, YOU, {**ME, "year": 2001, "month": 7, "day": 14, "gender": "여"}):
            for plus in (0, 1, 9, 40):
                with mock.patch.object(appmod, "today_kst", lambda: FIXED + timedelta(days=plus)):
                    sent = {k: {s.strip() for s in re.split(r"(?<=[.!?])\s+", strip_chips(self.read(k, birth, long=True))) if len(s.strip()) > 12} for k in ("year", "month", "week", "day")}
                for a, b in ((a, b) for a in sent for b in sent if a < b):
                    self.assertFalse({x for x in sent[a] & sent[b] if "전문가" not in x and "지도" not in x}, (birth["year"], plus, a, b))

    def test_same_day_same_text_other_day_other_words(self):
        a = self.read("life")
        self.assertEqual(a, self.read("life"))
        with mock.patch.object(appmod, "today_kst", lambda: FIXED + timedelta(days=1)):
            self.assertNotEqual(strip_chips(a), strip_chips(self.read("life")))

    def test_many_people_no_error(self):
        for i in range(24):
            b = {"year": 1955 + i * 2, "month": i % 12 + 1, "day": i % 28 + 1, "hour": None if i % 3 == 0 else i, "gender": "여남"[i % 2],
                 "marital": ["", "미혼", "연애중", "기혼"][i % 4], "kids": i % 3}
            for k in MENU16:
                self.read(k, b)


class AskTest(Base):
    def test_topics(self):
        for q, t in {"올해 이직해도 될까?": "career", "돈이 왜 안 모일까": "money", "그 사람이랑 다시 만날 수 있을까": "love", "요즘 잠을 못 자고 머리가 아파": "health",
                     "친구한테 서운해": "people", "올해 운세 어때": "year", "시험 붙을까": "study", "언제 이사하는 게 좋아?": "move", "나 요즘 너무 지쳐": "mind"}.items():
            text, end = self.ask(q)
            self.assertEqual((end["topic"], end["bead"]), (t, True), q)
            self.assertNotIn(q.rstrip("?"), text, "질문을 그대로 되풀이하지 않는다")
            for para in text.split("\n\n"):
                self.assertRegex(para, r"⟦[^⟧]+⟧$", q)

    def test_when_gives_real_dates(self):
        text, _ = self.ask("언제 이사하는 게 좋아?")
        self.assertRegex(text, r"\d+월 \d+일\([월화수목금토일]\)")
        self.assertIn("⟦택일", text)

    def test_unknown_asks_back_without_bead(self):
        for q in ("아무거나 말해봐", "김치찌개 맛있게 끓이는 법", "ㅁㄴㅇㄹ"):
            text, end = self.ask(q)
            self.assertFalse(end["bead"])
            self.assertEqual(len(end["chips"]), 6)
            self.assertNotIn("⟦", text)

    def test_professional_notice(self):
        for q, w in (("주식 투자 언제 들어갈까", "금융 전문가"), ("수술 날짜 언제가 좋아", "의료진"), ("소송 걸었는데 이길 수 있을까", "132"), ("이혼 소송 중인데 어떡해", "132")):
            self.assertIn(w, self.ask(q)[0], q)
        for q in ("주식 언제 사", "수술 날짜 언제가 좋아", "코인 언제 팔까"):
            self.assertNotIn("⟦택일", self.ask(q)[0], "투자·수술 날짜는 고르지 않는다")

    def test_no_dream_tarot_name(self):
        for q in ("타로 봐줘", "꿈해몽 해줘", "이름풀이 해줘"):
            text, end = self.ask(q)
            self.assertIn("없는 재주", text)
            self.assertFalse(end["bead"])
        everything = HTML + "".join(JS.values()) + "".join((ROOT / f"public/{f}").read_text(encoding="utf-8") for f in ("privacy.html", "terms.html"))
        self.assertNotRegex(everything, r"꿈해몽|꿈 풀이|(?<!인스)타로|이름풀이|이름 풀이")

    def test_follow_up_and_term(self):
        r = self.c.post("/api/ai", json={"birth": ME, "messages": [{"role": "user", "content": "이직하고 싶어"}, {"role": "assistant", "content": "…"}, {"role": "user", "content": "그럼 언제가 좋아?"}]})
        self.assertEqual(sse(r)[1]["topic"], "career")
        text, end = self.ask("용신이 뭐야?")
        self.assertIn("⟦용신 목⟧", text)
        self.assertFalse(end["bead"], "용어 설명은 구슬 없이")

    def test_partner_and_child(self):
        self.assertIn("하은", self.ask("우리 궁합 어때?", partner=YOU)[0])
        self.assertTrue(self.ask("아이랑 자꾸 부딪혀", partner={**YOU, "year": 2018}, partner_role="child")[1]["bead"])


class AssistTest(Base):
    def on(self, **kw):
        os.environ.update({"AI_ASSIST": "on", "GEMINI_API_KEY": "k1", "GROQ_API_KEY": "k2", "OPENROUTER_API_KEY": "k3", **kw})

    def test_off_by_default_even_with_key(self):
        os.environ["GEMINI_API_KEY"] = "k"
        with mock.patch.object(assist, "_post", side_effect=AssertionError("부르면 안 된다")):
            self.assertFalse(assist.enabled())
            self.assertTrue(self.ask("올해 이직해도 될까?")[1]["bead"])
        self.assertFalse(self.c.get("/api/status").json()["ai"])

    def test_all_fail_is_silent(self):
        import urllib.error
        base = self.ask("올해 이직해도 될까?")[0]
        self.on()
        urls = []

        def boom(url, *a, **k):
            urls.append(url)
            raise urllib.error.HTTPError(url, 402, "Payment Required", {}, None)
        with mock.patch.object(assist, "_post", boom):
            text, end = self.ask("올해 이직해도 될까?")
        self.assertEqual(text, base, "실패하면 논리 엔진 글 그대로")
        self.assertTrue(end["bead"])
        self.assertNotRegex(text, r"402|오류|error")
        order = [next(n for n in ("googleapis", "groq", "openrouter") if n in u) for u in urls]
        self.assertEqual(sorted(set(order), key=order.index), ["googleapis", "groq", "openrouter"])

    def test_private_data_never_sent_and_facts_kept(self):
        self.on()
        sent = []

        def fake(url, headers, body, timeout):
            sent.append(json.dumps(body, ensure_ascii=False))
            items = json.loads(body["contents"][0]["parts"][0]["text"])["항목"]
            out = {k: v["문장"].replace("다냥", "단다") for k, v in items.items()}
            first = next(iter(out))
            out[first] = "편재와 甲子가 도와서 반드시 99점이 된다냥."   # 지어낸 근거 → 버려져야 한다
            return {"candidates": [{"content": {"parts": [{"text": json.dumps(out, ensure_ascii=False)}]}}]}
        with mock.patch.object(assist, "_post", fake):
            text, _ = self.ask("나 가나인데 1990년 1월 1일생이야. 010-1234-5678 올해 이직해도 될까?")
            self.read("year", long=True)
        self.assertTrue(sent)
        for s in sent:
            self.assertNotRegex(s, r"가나|1990|1234-5678|19900101")
        self.assertNotIn("甲子", strip_chips(text))
        self.assertNotIn("99점", text)

    def test_cache(self):
        self.on()
        calls = []

        def fake(url, headers, body, timeout):
            calls.append(1)
            items = json.loads(body["contents"][0]["parts"][0]["text"])["항목"]
            return {"candidates": [{"content": {"parts": [{"text": json.dumps({k: v["문장"] for k, v in items.items()}, ensure_ascii=False)}]}}]}
        with mock.patch.object(assist, "_post", fake):
            self.read("money"); self.read("money")
        self.assertEqual(len(calls), 1, "같은 사주·날짜·종류는 한 번만 부른다")


class OneScoreTest(Base):
    def test_today_score_is_one(self):
        d = self.c.post("/api/saju", json=ME).json()["운세"]
        s = d["오늘운세"]["점수"]
        self.assertEqual(s, next(x["점수"] for x in d["달력"] if x["date"] == d["오늘운세"]["date"]))
        day = self.c.post("/api/day", json={"birth": ME, "day": FIXED.isoformat()}).json()
        found = re.findall(r'"점수": (\d+)', json.dumps({k: v for k, v in day.items() if k in ("운세", "점수", "날")}, ensure_ascii=False))
        self.assertTrue(all(int(x) == s for x in found), (s, found))
        self.assertIn(f"{s}점", self.read("day"))
        self.assertIn(f"오늘은 {s}점", self.ask("오늘 어때?")[0])

    def test_settings_uses_real_score(self):
        self.assertIn('S.d["운세"]["오늘운세"]["점수"]}점` : "예시: 오늘 81점"', JS["look"])

    def test_day_changes_at_kst_midnight_everywhere(self):
        self.assertIn("timedelta(hours=9)", (ROOT / "app.py").read_text(encoding="utf-8"))
        self.assertIn('S.d["운세"]["오늘운세"].date !== kstDate(0)', JS["shell"])


class ClientTest(unittest.TestCase):
    def test_first_screen(self):
        for w in ("무료", "회원가입 없음", "신년운세 카드 완성", 'id="pv"'):
            self.assertIn(w, HTML)
        self.assertIn("<em>예시</em>", JS["look"])

    def test_share(self):
        for k in ("home", "compat"):
            self.assertIn("shareRow(", JS[k])
        self.assertIn('kind === "compat"', JS["look"])
        self.assertIn("korean-saju-six.vercel.app", JS["look"])
        self.assertIn("korean-saju-six.vercel.app", JS["shell"])

    def test_input(self):
        self.assertIn('name="ymd"', HTML)
        self.assertIn("fieldErr(form", JS["core"])
        self.assertIn("시주", HTML)

    def test_no_raw_error_codes(self):
        for n in ("talk", "reading"):
            self.assertNotRegex(JS[n], r"esc\((e|err)\.message\)|오류 \$\{")
        self.assertNotIn("S.ai ? `<button", "".join(JS.values()))

    def test_voice(self):
        d = ROOT / "public/tts"
        for f in ("worker.js", "korean-g2p.js", "model.bin", "ort.bin", "ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "NOTICE.txt", "LICENSE-PulipTTS.txt"):
            self.assertTrue((d / f).stat().st_size > 1000, f)
        for v in ("풀잎", "클로드", "서리", "바람"):
            self.assertIn(f'n: "{v}"', JS["voice"])
        self.assertIn('store.get("voice", "pulip")', JS["voice"])
        self.assertIn("공식 음성은 아니에요", JS["voice"])
        self.assertIn('!k.startsWith("nyang-tts-")', (ROOT / "public/sw.js").read_text(encoding="utf-8"))
        import gzip
        import hashlib
        self.assertEqual(hashlib.sha256(gzip.decompress((d / "model.bin").read_bytes())).hexdigest(), "b3c7a7da0675a85e1a6c1ebdcfd43598cdd7cd336beacd3c941806b3db2389ad")


if __name__ == "__main__":
    unittest.main()
