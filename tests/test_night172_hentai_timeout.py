# -*- coding: utf-8 -*-
"""N172: hentai 模式超时放宽到 120s（env 可覆盖）；kanbun/kana 仍 60s。"""
import pytest

from backend import llm


@pytest.fixture
def fake_chat(monkeypatch):
    calls = []

    def fake_request(base_url, model, api_key, messages, timeout=60, max_tokens=None):
        calls.append((model, timeout))
        return "訳"

    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("KANBUN_LLM_MODEL", "race")
    monkeypatch.delenv("KANBUN_LLM_HENTAI_MODEL", raising=False)
    monkeypatch.delenv("KANBUN_LLM_HENTAI_TIMEOUT", raising=False)
    monkeypatch.setattr(llm, "_chat_request", fake_request)
    llm._daily_guardrail_state["count"] = 0
    return calls


def test_hentai_timeout_120(fake_chat):
    llm.modern_translate("夜久毛多都", "夜久毛多都", input_mode="hentai")
    assert fake_chat == [("kundoku", 120)]


def test_hentai_timeout_env_override(fake_chat, monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_HENTAI_TIMEOUT", "90")
    llm.modern_translate("夜久毛多都", "夜久毛多都", input_mode="hentai")
    assert fake_chat == [("kundoku", 90)]


def test_hentai_timeout_invalid_env(fake_chat, monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_HENTAI_TIMEOUT", "abc")
    assert llm._hentai_timeout() == 120


def test_kanbun_kana_timeout_60(fake_chat):
    llm.modern_translate("學而時習之", "学びて時に之を習う")
    llm.modern_translate("朕惟フニ", "朕惟フニ", input_mode="kana")
    assert fake_chat == [("race", 60), ("race", 60)]
