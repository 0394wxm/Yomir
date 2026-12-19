# -*- coding: utf-8 -*-
"""test_night185_glossary_substring.py — N185 語釈离线词库子串误命中收紧（kana 模式）

背景：N169 §3 / §7-③ 待拍板——find_in_lexicon2 按子串匹配，仮名混じり文里
「取（と）」会命中「竹取」、「遠（とお）」会命中「宏遠」。N185 给 find_in_lexicon2
加可选参数 isolate_single_kanji：单汉字词条只匹配左右都不是汉字的独立汉字；
llm.glossary 仅在 input_mode="kana" 时打开，kanbun / hentai 与默认调用行为不变。

测试范围：
1. _is_kanji 判定表（拡張 A・互換含む、仮名・返り点合字・記号は除外）。
2. find_in_lexicon2：竹取／宏遠型不再命中；独立汉字（竹を取る）、假名单字助动词
   （む・ず・つ・ぬ）、多字词条（君子）不受影响；返り点合字与句读算边界；
   首次出现落在连段内、后续出现独立时仍可命中；默认参数为 False 且输出不变。
3. llm.glossary：kana 模式收紧（离线与 LLM 提示词 hint 两处），kanbun / hentai 不变。
4. /api/kundoku 离线口径：kana 响应的 glossary 不再含「取」「遠」。
"""
import inspect
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import llm  # noqa: E402
from backend.glossary_lexicon_extra2 import (  # noqa: E402
    find_in_lexicon2, _is_kanji)
from backend import main as main_mod  # noqa: E402

TAKOTORI = "いまは昔、竹取の翁といふものありけり。"
KUNDOKU = "朕惟フニ我カ皇祖皇宗國ヲ肇ムルコト宏遠ニ"


def _words(text, **kw):
    return [h["word"] for h in find_in_lexicon2(text, max_hits=5, **kw)]


# ---------------------------------------------------------------------------
# 1. _is_kanji
# ---------------------------------------------------------------------------

def test_is_kanji_table():
    assert _is_kanji("取") and _is_kanji("龠")          # 統合
    assert _is_kanji("\u3400") and _is_kanji("\uf900")  # 拡張 A・互換
    for ch in ("か", "カ", "ー", "、", "。", "㆑", "㆒", "一", "1", " "):
        if ch == "一":
            assert _is_kanji(ch)                        # 漢数字の「一」は漢字
        else:
            assert not _is_kanji(ch), ch


# ---------------------------------------------------------------------------
# 2. find_in_lexicon2
# ---------------------------------------------------------------------------

def test_default_flag_false_and_output_unchanged():
    sig = inspect.signature(find_in_lexicon2)
    assert sig.parameters["isolate_single_kanji"].default is False
    for text in (TAKOTORI, KUNDOKU, "楚人有鬻楯與矛者。 楚人に楯と矛とを鬻ぐ者有り。"):
        assert find_in_lexicon2(text) == find_in_lexicon2(text, isolate_single_kanji=False)


def test_takotori_single_kanji_inside_run_not_hit():
    text = TAKOTORI + " " + TAKOTORI          # kana 路径的生产调用形（白文＝書き下し文）
    before = _words(text)
    after = _words(text, isolate_single_kanji=True)
    assert "取" in before                      # N169 §3 的原现象
    assert "取" not in after
    assert "けり" in before and "けり" in after  # 仮名词条不受影响


def test_kouen_inside_run_not_hit_but_isolated_kanji_stays():
    text = KUNDOKU + " " + KUNDOKU
    before = _words(text)
    after = _words(text, isolate_single_kanji=True)
    assert "遠" in before and "遠" not in after   # 「宏遠」の内部
    assert "我" in before and "我" in after       # 「我カ」＝独立


def test_isolated_kanji_and_okurigana_still_hit():
    text = "竹を取りつつ、使いけり"
    before = _words(text)
    after = _words(text, isolate_single_kanji=True)
    for w in ("取", "使"):
        assert w in before and w in after, w


def test_kana_single_char_entries_unaffected():
    # む・ず・つ・ぬ 是词库里仅有的 4 个非汉字单字词条（助動詞）
    text = "学問なくんば朋友と交るべからず"
    after = _words(text, isolate_single_kanji=True)
    assert "ず" in after


def test_multichar_entry_unaffected_and_nested_single_not_hit():
    text = "君子は和して同ぜず。 " + "君子は和して同ぜず。"
    before = _words(text)
    after = _words(text, isolate_single_kanji=True)
    assert "君子" in before and "君子" in after
    # 第二处「君子」不再被拆出「君」「子」
    assert not ({"君", "子"} & set(after))
    assert ({"君", "子"} & set(before)), "收紧前应能在后续出现处拆出单字（回归对照）"


def test_return_mark_and_punctuation_count_as_boundary():
    # 返り点合字（U+3191）与句读都不是汉字，两侧的汉字各自独立
    text = "取㆑之、明かり"
    after = _words(text, isolate_single_kanji=True)
    assert "取" in after and "明" in after


def test_first_occurrence_inside_run_later_isolated_occurrence_hits():
    text = "竹取の翁、竹を取る"
    assert "取" in _words(text, isolate_single_kanji=True)


# ---------------------------------------------------------------------------
# 3. llm.glossary
# ---------------------------------------------------------------------------

def test_llm_glossary_kana_mode_tightens_offline(monkeypatch):
    monkeypatch.delenv("KANBUN_LLM_API_KEY", raising=False)
    for text, fp in ((TAKOTORI, "取"), (KUNDOKU, "遠")):
        kana = [h["word"] for h in llm.glossary(text, text, input_mode="kana")]
        kanbun = [h["word"] for h in llm.glossary(text, text)]
        hentai = [h["word"] for h in llm.glossary(text, text, input_mode="hentai")]
        assert fp not in kana, (text, kana)
        assert fp in kanbun and fp in hentai   # 其余两种模式维持原行为


def test_llm_glossary_kana_mode_tightens_llm_hint(monkeypatch):
    """有 key 时词库命中只作提示词 hint——kana 模式的 hint 同样收紧。"""
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    saved = dict(llm._daily_guardrail_state)
    llm.reset_daily_guardrail()
    try:
        prompts = []

        def fake_chat(msgs, timeout=60, **kw):
            prompts.append(msgs[0]["content"])
            return "[]"

        monkeypatch.setattr(llm, "_chat", fake_chat)
        llm.glossary(TAKOTORI, TAKOTORI, input_mode="kana")
        llm.glossary(TAKOTORI, TAKOTORI)                      # kanbun 模式（旧模板）
        assert "取（と）" not in prompts[0]
        assert "取（と）" in prompts[1]
    finally:
        llm._daily_guardrail_state.clear()
        llm._daily_guardrail_state.update(saved)


# ---------------------------------------------------------------------------
# 4. /api/kundoku 离线口径
# ---------------------------------------------------------------------------

def _client():
    from fastapi.testclient import TestClient
    return TestClient(main_mod.app)


def _redirect_subject(monkeypatch):
    def _fake(request):
        raw = request.headers.get("x-test-subject")
        if raw:
            stype, sid = raw.split(":", 1)
            return (stype, sid, 70000 if stype == "user" else 5000)
        return None
    monkeypatch.setattr(main_mod, "get_client_subject", _fake)
    import backend.auth as auth_mod
    monkeypatch.setattr(auth_mod, "get_client_subject", _fake)


def test_api_kana_offline_glossary_no_substring_false_positive(monkeypatch):
    monkeypatch.delenv("KANBUN_LLM_API_KEY", raising=False)
    _redirect_subject(monkeypatch)
    with _client() as client, mock.patch("backend.main.llm._chat") as chat:
        r = client.post("/api/kundoku", json={"text": TAKOTORI},
                        headers={"x-test-subject": "guest_ip:n185_takotori"})
        r2 = client.post("/api/kundoku", json={"text": KUNDOKU},
                         headers={"x-test-subject": "guest_ip:n185_kundokutai"})
    assert r.status_code == 200 and r.json()["text_type"] == "kana"
    assert r2.status_code == 200 and r2.json()["text_type"] == "kana"
    chat.assert_not_called()
    words = [g["word"] for g in r.json()["glossary"]]
    words2 = [g["word"] for g in r2.json()["glossary"]]
    assert "取" not in words
    assert "遠" not in words2
    assert "我" in words2
