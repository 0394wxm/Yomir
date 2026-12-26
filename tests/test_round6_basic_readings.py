"""Round 6 targeted unit tests: hentai readings_hint prompt, saidoku-W, classical idioms, proper_nouns POS."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend import llm, proper_nouns
from backend.kundoku_rules import (
    style_classical_idioms_round6,
    style_fix_with_hakubun,
    style_saidoku_w,
)


def test_hentai_readings_hint_strengthened_prompt(monkeypatch):
    captured = {}

    def fake_request(base_url, model, api_key, messages, timeout=60, max_tokens=None):
        captured["prompt"] = messages[0]["content"]
        captured["model"] = model
        captured["timeout"] = timeout
        return "にぎたつで船に乗ろうと月を待っていると、潮もかなった。"

    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("KANBUN_LLM_MODEL", "race")
    monkeypatch.delenv("KANBUN_LLM_HENTAI_MODEL", raising=False)
    monkeypatch.setattr(llm, "_chat_request", fake_request)
    llm._daily_guardrail_state["count"] = 0

    out = llm.modern_translate(
        "熟田津爾船乗世武登月待者潮毛可奈比沼今者許藝乞菜",
        "熟田津に船乗りせむと月待てば潮もかなひぬ今は漕ぎ出でな",
        input_mode="hentai",
        readings_hint="可奈比沼：かなひぬ\n許藝乞菜：こぎいでな",
    )
    assert out
    prompt = captured["prompt"]
    assert "必須ルール" in prompt
    assert "可奈比沼：かなひぬ" in prompt
    assert "許藝乞菜：こぎいでな" in prompt
    assert "表音文字" in prompt
    assert "未解読の漢字表記で残したり" in prompt
    assert captured["model"] == llm._hentai_model()
    assert captured["timeout"] == llm._hentai_timeout()


def test_saidoku_w_mid_sentence_sho():
    hb = "天将降大任於是人也。"
    raw = "天は大任に是の人に降さんとするなり。"
    out = style_saidoku_w(raw, hb)
    assert "将に" in out
    assert style_saidoku_w(out, hb) == out


def test_saidoku_w_to_su_variant():
    hb = "当奨率三軍、北定中原。"
    raw = "奨率の三軍を当す、\n北に中原を定む。"
    out = style_saidoku_w(raw, hb)
    assert "当にすべし" in out
    assert style_saidoku_w(out, hb) == out


def test_saidoku_w_2d_combined_su_and_o():
    hb = "蓋天下之勢、常変於微。宜須速察其変、応早為之備。"
    raw = (
        "蓋し天下の勢、\n"
        "常に微きに変す。\n"
        "速りて其が変すと察して須つべし、\n"
        "応えて早く之に備するを為す。"
    )
    out = style_saidoku_w(raw, hb)
    assert "須く速りて其が変すと察すべし、" in out
    assert "察してべし" not in out
    assert "須つべし" not in out
    assert "応に早く之に備するを為すべし。" in out
    assert "応えて" not in out
    assert style_saidoku_w(out, hb) == out


def test_saidoku_w_mid_sentence_o_beshi():
    hb = "此則應知此事。"
    raw = "此の事を知るべし。"
    out = style_saidoku_w(raw, hb)
    assert out.startswith("応に")
    assert style_saidoku_w(out, hb) == out


def test_saidoku_w_imada_reorder_2a_and_8d():
    hb2a = "子曰、吾未見好徳如好色者也。"
    raw2a = "子曰く、\n吾は徳を好むは色を好むが如き者を未だ見ざるなり。"
    out2a = style_saidoku_w(raw2a, hb2a)
    assert "吾は未だ徳を好むは色を好むが如き者を見ざるなり。" in out2a
    assert style_saidoku_w(out2a, hb2a) == out2a

    hb8d = "且夫天下非小弱也。猶未之信也。"
    raw8d = "且つ夫れ天下は小なりて弱きに非ざるなり。\n猶お之を未だ信じざるなり。"
    out8d = style_saidoku_w(raw8d, hb8d)
    assert "猶お未だ之を信じざるなり。" in out8d
    assert style_saidoku_w(out8d, hb8d) == out8d


def test_saidoku_w_no_hakubun_guard():
    raw = "猶お之を未だ信じざるなり。"
    assert style_saidoku_w(raw, "") == raw
    assert style_classical_idioms_round6(raw, "") == raw


def test_classical_idioms_round6_all():
    out_pass = style_classical_idioms_round6("人が笑う所にたり。", "為人所笑。")
    assert out_pass == "人の笑う所と為る。"
    assert style_classical_idioms_round6(out_pass, "為人所笑。") == out_pass

    out_kiji = style_classical_idioms_round6("既に而して大なりて敗る。", "既而大敗。")
    assert out_kiji == "既にして大なりて敗る。"
    assert style_classical_idioms_round6(out_kiji, "既而大敗。") == out_kiji

    out_koko = style_classical_idioms_round6("是に一人は奮して起す。", "於是一人奮起。")
    assert out_koko == "是に於いて一人は奮して起す。"
    assert style_classical_idioms_round6(out_koko, "於是一人奮起。") == out_koko

    out_shi = style_classical_idioms_round6("民をして時を以せしむ。", "使民以時。")
    assert out_shi == "民を使うに時を以てす。"
    assert style_classical_idioms_round6(out_shi, "使民以時。") == out_shi


def test_style_fix_with_hakubun_pipeline():
    out = style_fix_with_hakubun("既に而して是に笑う。", "既而於是")
    assert "既にして" in out
    assert "是に於いて" in out


def test_proper_nouns_shoritsu_is_verb():
    assert proper_nouns.PROPER_NOUNS["奨率"] == "動詞"
    assert proper_nouns._KINDS["動詞"][1] == "VERB"
    assert set(proper_nouns.PROPER_NOUNS.values()) <= set(proper_nouns._KINDS)
    assert len(proper_nouns.PROPER_NOUNS) == 11


def test_saidoku_w_sho_noun_compound_no_insert():
    # 将帥（名詞）の将は再読字ではない：んとすがあっても将にを挿入しない
    hb = "武王曰、敵之地勢、我士卒心傷、将帥恐懼、戦則不勝。"
    raw = "武王曰く、敵の地の勢、我の士は卒して心を傷む、懼するを帥恐せんとす、戦して則ち勝たず。"
    assert style_saidoku_w(raw, hb) == raw
    # 将軍も同様
    hb2 = "将軍欲行。"
    raw2 = "将軍は行かんとす。"
    assert style_saidoku_w(raw2, hb2) == raw2
