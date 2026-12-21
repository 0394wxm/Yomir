# -*- coding: utf-8 -*-
"""N173: 語釈 JSON 畸形時の再試行＋原文ログ、現代語訳/語釈の並行実行。"""
import logging
import time

import pytest

from backend import llm, main

GOOD_JSON = '[{"word":"夜久毛","reading":"やくも","meaning":"八重の雲"}]'
BAD_JSON = '[{"word":"夜久毛" "reading":"やくも","meaning":"八重の雲"}]'


@pytest.fixture
def fake_chat(monkeypatch):
    calls = []

    def install(responses):
        queue = list(responses)

        def fake_request(base_url, model, api_key, messages, timeout=60, max_tokens=None):
            calls.append(model)
            return queue.pop(0)

        monkeypatch.setattr(llm, "_chat_request", fake_request)
        return calls

    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("KANBUN_LLM_MODEL", "race")
    monkeypatch.delenv("KANBUN_LLM_HENTAI_MODEL", raising=False)
    llm._daily_guardrail_state["count"] = 0
    return install


def test_glossary_retries_once_on_bad_json(fake_chat):
    calls = fake_chat([BAD_JSON, GOOD_JSON])
    out = llm.glossary("夜久毛多都", "", input_mode="hentai")
    assert out[0]["word"] == "夜久毛"
    assert calls == ["kundoku", "kundoku"]


def test_glossary_bad_json_twice_returns_error_and_logs(fake_chat, caplog):
    calls = fake_chat([BAD_JSON, BAD_JSON])
    with caplog.at_level(logging.WARNING, logger="kanbun.llm"):
        out = llm.glossary("夜久毛多都", "", input_mode="hentai")
    # N193: LLM 失敗時は詞庫 hits に退化（夜久毛多都→多 等）
    assert out and all(h.get("source") != "llm-error" for h in out)
    assert calls == ["kundoku", "kundoku"]
    assert "glossary JSON parse failed" in caplog.text
    assert "夜久毛" in caplog.text  # 原文断片がログに残る


def test_glossary_trailing_comma_repaired_without_retry(fake_chat):
    calls = fake_chat(['[{"word":"夜久毛","reading":"やくも","meaning":"八重の雲",},]'])
    out = llm.glossary("學而時習之", "学びて時に之を習う")
    assert out[0]["word"] == "夜久毛"
    assert calls == ["race"]


def test_modern_and_glossary_run_in_parallel(monkeypatch):
    def slow_modern(hakubun, kakikudashi, input_mode=None):
        time.sleep(0.3)
        return "訳:" + str(input_mode)

    def slow_glossary(hakubun, kakikudashi, input_mode=None):
        time.sleep(0.3)
        return [{"word": "x"}]

    monkeypatch.setattr(main.llm, "modern_translate", slow_modern)
    monkeypatch.setattr(main.llm, "glossary", slow_glossary)
    t0 = time.monotonic()
    modern, glossary = main._modern_and_glossary("夜久毛多都", "夜久毛多都", input_mode="kana")  # N189: hentai は読み再利用のため直列、並行は kana で検証
    elapsed = time.monotonic() - t0
    assert modern == "訳:kana"
    assert glossary == [{"word": "x"}]
    assert elapsed < 0.55  # 直列なら 0.6s 以上かかる


def test_kanbun_call_shape_has_no_input_mode_kwarg(monkeypatch):
    seen = {}

    def fake_modern(hakubun, kakikudashi, **kw):
        seen["modern_kw"] = kw
        return "訳"

    def fake_glossary(hakubun, kakikudashi, **kw):
        seen["glossary_kw"] = kw
        return []

    monkeypatch.setattr(main.llm, "modern_translate", fake_modern)
    monkeypatch.setattr(main.llm, "glossary", fake_glossary)
    modern, glossary = main._modern_and_glossary("學而時習之", "学びて時に之を習う")
    assert modern == "訳"
    assert glossary == []
    assert seen == {"modern_kw": {}, "glossary_kw": {}}
