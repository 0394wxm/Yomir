# -*- coding: utf-8 -*-
"""test_night170_hentai.py — N170 変体漢文/万葉仮名识别与降级

背景：古事记等変体漢文与万葉仮名歌过不了假名分流，进引擎后書き下し文崩坏
甚至現代語訳编造。N170 加规则特征打分检测 detect_hentai_kanbun（不调 LLM），
命中时照 N169 kana 路径形状降级：原文直出＋現代語訳＋語釈（hentai 模式
提示词）、配额预占/结算、落库，text_type="hentai"。

测试范围：
1. 校准集：阳性 4（古事记冒頭/伊邪那岐詔/須佐之男歌/万葉集歌）全检出，
   阴性 4（論語/史記/漢詩/日本書紀漢文）全不检出。
2. 误报护栏：golden_4000 与 golden_8165 全量检测命中率均 <0.5%。
3. 命中响应形状：kakikudashi=原文、kaeriten 空、modern/glossary=mock 值、
   text_type="hentai"、LLM 以 input_mode="hentai" 调用、落库 request_id 非空。
4. 配额：命中请求扣配额；额度不足 429 且不调用 LLM。
5. 回归：純漢文仍走引擎（text_type="kanbun"）；kana 路径不变。
6. LLM 提示词：hentai 模板含変体漢文/万葉仮名说明与音读要求、无書き下し文槽；
   kanbun/kana 模板仍为旧口径。
"""
import json
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import db, llm  # noqa: E402
from backend import main as main_mod  # noqa: E402
from backend.main import app, detect_hentai_kanbun, hentai_kanbun_score  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

POSITIVE = {
    "kojiki_opening": "天地初發之時、於高天原成神名、天之御中主神。次高御產巢日神。"
                      "次神產巢日神。此三柱神者、並獨神成坐而、隱身也。",
    "izanagi_edict": "爾伊邪那岐命、詔之、汝身者成成不合處一處在。故以我身成餘處、"
                     "刺塞汝身不成合處而、以爲生成國土。",
    "susanoo_song": "夜久毛多都伊豆毛夜幣賀岐都麻碁微爾夜幣賀岐都久流曾能夜幣賀岐袁",
    "manyoshu_song": "田兒之浦從打出而見者眞白衣不盡能高嶺爾雪波零家留",
}
NEGATIVE = {
    "lunyu": "學而時習之、不亦說乎。有朋自遠方來、不亦樂乎。人不知而不慍、不亦君子乎。",
    "shiji": "沛公旦日從百餘騎來見項王、至鴻門、謝曰、臣與將軍戮力而攻秦。",
    "poem": "國破山河在、城春草木深。感時花濺淚、恨別鳥驚心。",
    "nihon_shoki": "天地未剖、陰陽不分、渾沌如雞子、溟涬而含牙。",
}
KANA_KUNDOKU = "朕惟フニ我カ皇祖皇宗國ヲ肇ムルコト宏遠ニ"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def subjects(monkeypatch):
    """重定向主体解析到请求头 x-test-subject，便于配额隔离测试（照 N169）。"""
    orig_main = main_mod.get_client_subject

    def _fake(request):
        raw = request.headers.get("x-test-subject")
        if raw:
            stype, sid = raw.split(":", 1)
            limit = 70000 if stype == "user" else 5000
            return (stype, sid, limit)
        return orig_main(request)

    monkeypatch.setattr(main_mod, "get_client_subject", _fake)
    import backend.auth as auth_mod
    monkeypatch.setattr(auth_mod, "get_client_subject", _fake)
    return None


@pytest.fixture(autouse=True)
def _reset_llm_guardrail():
    llm.reset_daily_guardrail()
    yield


@pytest.mark.parametrize("name", sorted(POSITIVE))
def test_calibration_positive_detected(name):
    text = POSITIVE[name]
    assert detect_hentai_kanbun(text), (name, hentai_kanbun_score(text))


@pytest.mark.parametrize("name", sorted(NEGATIVE))
def test_calibration_negative_not_detected(name):
    text = NEGATIVE[name]
    assert not detect_hentai_kanbun(text), (name, hentai_kanbun_score(text))


@pytest.mark.parametrize("golden", ["golden_4000.json", "golden_8165.json"])
def test_golden_false_positive_rate_below_half_percent(golden):
    with open(os.path.join(ROOT, "eval", golden), encoding="utf-8") as f:
        rows = json.load(f)
    hits = [r for r in rows if detect_hentai_kanbun(r["hakubun"])]
    assert len(hits) / len(rows) < 0.005, (golden, len(hits), len(rows),
                                           [h["id"] for h in hits])


def test_hentai_response_shape(client):
    """命中：原文直出 + mock LLM 返回值 + text_type=hentai + 落库。"""
    text = POSITIVE["susanoo_song"]
    mock_modern = "hentai-mode 现代语译文"
    mock_glossary = [{"word": "夜久毛", "reading": "やくも", "meaning": "八重の雲"}]

    with mock.patch("backend.main.llm.modern_translate", return_value=mock_modern) as mt, \
         mock.patch("backend.main.llm.glossary", return_value=mock_glossary) as gl:
        r = client.post("/api/kundoku", json={"text": text})

    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "hentai"
    assert body["kaeriten_text"] == ""
    assert body["kaeriten_text_raw"] == ""
    assert body["kakikudashi"] == text
    assert body["modern"] == mock_modern
    assert body["glossary"] == mock_glossary
    assert body["request_id"] is not None
    assert "変体漢文" in body["note"]
    assert "読み解析がタイムアウト" not in body["note"]
    # round7: hentai 直列 2 呼び出しは総予算を共有し timeout_override が付く
    # （glossary=総予算の 55%、modern=残余。実測値は経過時間で揺れるため範囲で固定）
    mt.assert_called_once()
    args, kwargs = mt.call_args
    assert args == (text, text)
    assert kwargs["readings_hint"] == "夜久毛＝やくも"
    assert kwargs["input_mode"] == "hentai"
    assert 10 <= kwargs["timeout_override"] <= 120
    gl.assert_called_once()
    args, kwargs = gl.call_args
    assert args == (text, text)
    assert kwargs["input_mode"] == "hentai"
    assert 10 <= kwargs["timeout_override"] <= 120


def test_hentai_glossary_fallback_note(client):
    """語釈が詞庫 fallback に落ちたら note で直訳の可能性を明示する。"""
    text = POSITIVE["susanoo_song"]
    mock_glossary = [{"word": "月", "reading": "つき", "meaning": "月",
                      "source": "lexicon-fallback"}]
    with mock.patch("backend.main.llm.modern_translate", return_value="mock modern"), \
         mock.patch("backend.main.llm.glossary", return_value=mock_glossary):
        r = client.post("/api/kundoku", json={"text": text})
    assert r.status_code == 200
    assert "万葉仮名の読み解析がタイムアウトしたため、現代語訳が" \
           "字面どおりの直訳になっている可能性があります。" in r.json()["note"]


def test_hentai_request_consumes_quota(client, subjects):
    sid = "hentai_quota_test_guest"
    h = {"x-test-subject": "guest_ip:" + sid}
    text = POSITIVE["kojiki_opening"]

    assert db.get_quota_status("guest_ip", sid)["committed"] == 0
    with mock.patch("backend.main.llm.modern_translate", return_value="mock modern"), \
         mock.patch("backend.main.llm.glossary", return_value=[]):
        r = client.post("/api/kundoku", json={"text": text}, headers=h)
    assert r.status_code == 200
    assert r.json()["text_type"] == "hentai"

    after = db.get_quota_status("guest_ip", sid)
    assert after["committed"] == db.count_effective_chars(text)
    assert after["reserved"] == 0


def test_hentai_quota_exceeded_does_not_call_llm(client, subjects):
    sid = "hentai_quota_429_guest"
    h = {"x-test-subject": "guest_ip:" + sid}
    text = POSITIVE["susanoo_song"]

    ek, _, _, _ = db.reserve_quota("guest_ip", sid, 5000, reservation_id="fill_quota_hentai")
    db.commit_quota(ek)

    with mock.patch("backend.main.llm.modern_translate") as mt, \
         mock.patch("backend.main.llm.glossary") as gl:
        r = client.post("/api/kundoku", json={"text": text}, headers=h)

    assert r.status_code == 429
    detail = r.json()["detail"]
    assert detail["message"] == "本日の文字数上限に達しました"
    assert detail["limit"] == 5000
    assert detail["used"] == 5000
    assert detail["requested"] == db.count_effective_chars(text)
    mt.assert_not_called()
    gl.assert_not_called()


def test_plain_kanbun_still_uses_engine(client):
    """純漢文（校准阴性）仍走引擎路径，不被 hentai 分流截走。"""
    kanbun = "楚人有鬻楯與矛者。"
    assert not detect_hentai_kanbun(kanbun)
    r = client.post("/api/kundoku", json={"text": kanbun})
    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "kanbun"
    assert body["kakikudashi"] != ""
    assert body["kakikudashi"] != kanbun


def test_kana_path_unchanged(client):
    """kana 判定在 hentai 之前，訓読体仍走 kana 路径。"""
    with mock.patch("backend.main.llm.modern_translate", return_value="mock modern") as mt, \
         mock.patch("backend.main.llm.glossary", return_value=[]):
        r = client.post("/api/kundoku", json={"text": KANA_KUNDOKU})
    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "kana"
    assert body["kakikudashi"] == KANA_KUNDOKU
    mt.assert_called_once_with(KANA_KUNDOKU, KANA_KUNDOKU, input_mode="kana")


def test_llm_hentai_prompt_mode(monkeypatch):
    """单元：hentai 模式提示词用 HENTAI 模板（音读要求、无書き下し文槽）；
    kanbun/kana 模式仍为旧模板口径。"""
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    llm.reset_daily_guardrail()
    calls = []

    def fake_chat(msgs, timeout=60, model_override=None):  # N171: hentai 传 kundoku override
        calls.append(msgs[0]["content"])
        return '[{"word":"試験","reading":"しけん","meaning":"テスト"}]'

    monkeypatch.setattr(llm, "_chat", fake_chat)
    text = POSITIVE["susanoo_song"]

    llm.modern_translate(text, text, input_mode="hentai")
    assert "変体漢文" in calls[-1]
    assert "万葉仮名" in calls[-1]
    assert "音で読み解く" in calls[-1]
    assert text in calls[-1]
    assert "書き下し文:\n" not in calls[-1]

    llm.glossary(text, text, input_mode="hentai")
    assert "変体漢文" in calls[-1]
    assert "万葉仮名" in calls[-1]
    assert text in calls[-1]
    assert "書き下し文:\n" not in calls[-1]

    # kanbun / kana 模式仍保留旧模板
    llm.modern_translate("学而時習之", "学びて時にこれを習ふ")
    assert "白文" in calls[-1] and "書き下し文" in calls[-1]
    llm.modern_translate(KANA_KUNDOKU, KANA_KUNDOKU, input_mode="kana")
    assert "訓読体" in calls[-1] and "変体漢文" not in calls[-1]
