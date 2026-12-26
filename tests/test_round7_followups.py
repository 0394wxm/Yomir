"""Round 7 follow-up unit tests: 2d 察すべし/応に…べし, hentai shared budget & retry cap, 世武登 prompt guard."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend import llm
from backend.kundoku_rules import style_saidoku_w


def test_saidoku_2d_fixes_sassu_beshi_and_ou_nasu_beshi():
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
    assert "応に早く之に備するを為すべし。" in out
    assert style_saidoku_w(out, hb) == out


def test_saidoku_ou_nasu_beshi_guard_negative():
    # 白文に「応/應」がない、または「応に」がない場合は変更しない
    assert style_saidoku_w("早く之に備するを為す。", "早為之備。") == "早く之に備するを為す。"
    assert style_saidoku_w("早く之に備するを為す。", "応早為之備。") == "早く之に備するを為す。"
    # 既に「べし」を含む場合は二重付与しない
    already = "応に早く之に備するを為すべし。"
    assert style_saidoku_w(already, "応早為之備。") == already


def test_hentai_mode_context_covers_unlisted_manyogana():
    assert "世武登" in llm._HENTAI_MODE_CONTEXT
    assert "語釈に挙げられていない万葉仮名" in llm._HENTAI_MODE_CONTEXT


def test_glossary_retry_shares_timeout_budget_and_skips_when_low(monkeypatch):
    calls = []

    def bad_json_request(base_url, model, api_key, messages, timeout=60, max_tokens=None):
        calls.append(timeout)
        return "not valid json at all"

    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("KANBUN_LLM_MODEL", "race")
    monkeypatch.delenv("KANBUN_LLM_HENTAI_MODEL", raising=False)
    monkeypatch.setattr(llm, "_chat_request", bad_json_request)
    llm._daily_guardrail_state["count"] = 0

    # timeout_override=3s -> 1st attempt uses ~3s, 2nd attempt skipped because remaining < 5s
    res = llm.glossary("熟田津爾船乗世武登", "", input_mode="hentai", timeout_override=3)
    assert len(calls) == 1
    assert calls[0] <= 3
    assert isinstance(res, list)


def test_main_modern_and_glossary_hentai_shared_budget(monkeypatch):
    from backend import main as main_mod

    seen = {}

    def fake_glossary(hb, kk, input_mode=None, timeout_override=None):
        seen["glossary_timeout"] = timeout_override
        return [{"word": "可奈比沼", "reading": "かなひぬ", "meaning": "満ちる"}]

    def fake_modern(hb, kk, input_mode=None, readings_hint="", timeout_override=None):
        seen["modern_timeout"] = timeout_override
        seen["readings_hint"] = readings_hint
        return "にぎたつで船に乗ろうと…"

    monkeypatch.setenv("KANBUN_LLM_HENTAI_TIMEOUT", "120")
    monkeypatch.setattr(main_mod.llm, "glossary", fake_glossary)
    monkeypatch.setattr(main_mod.llm, "modern_translate", fake_modern)

    modern, gl = main_mod._modern_and_glossary(
        "熟田津爾船乗世武登月待者潮毛可奈比沼今者許藝乞菜", "", input_mode="hentai"
    )
    assert modern
    assert gl
    assert seen["readings_hint"] == "可奈比沼＝かなひぬ"
    assert seen["glossary_timeout"] == 66  # int(120 * 0.55)
    assert 10 <= seen["modern_timeout"] <= 120
