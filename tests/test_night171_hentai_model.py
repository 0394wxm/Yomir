# -*- coding: utf-8 -*-
"""N171: hentai 模式走 kundoku 强模型，失败落回主模型；kanbun/kana 不变。"""
import os

import pytest

from backend import llm


@pytest.fixture
def fake_chat(monkeypatch):
    calls = []

    def fake_request(base_url, model, api_key, messages, timeout=60, max_tokens=None):
        calls.append(model)
        if model == "kundoku":
            return "強モデル訳"
        return "主モデル訳"

    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("KANBUN_LLM_MODEL", "race")
    monkeypatch.delenv("KANBUN_LLM_HENTAI_MODEL", raising=False)
    monkeypatch.setattr(llm, "_chat_request", fake_request)
    llm._daily_guardrail_state["count"] = 0
    return calls


def test_hentai_modern_uses_kundoku(fake_chat):
    out = llm.modern_translate("夜久毛多都", "夜久毛多都", input_mode="hentai")
    assert out == "強モデル訳"
    assert fake_chat == ["kundoku"]


def test_hentai_glossary_uses_kundoku(fake_chat, monkeypatch):
    monkeypatch.setattr(
        llm, "_chat_request",
        lambda base_url, model, api_key, messages, timeout=60, max_tokens=None: (
            fake_chat.append(model) or '[{"word":"夜久","reading":"やく","meaning":"x"}]'
        ),
    )
    out = llm.glossary("夜久毛多都", "", input_mode="hentai")
    assert out[0]["word"] == "夜久"
    assert fake_chat == ["kundoku"]


def test_hentai_falls_back_to_primary(fake_chat, monkeypatch):
    def flaky(base_url, model, api_key, messages, timeout=60, max_tokens=None):
        fake_chat.append(model)
        if model == "kundoku":
            raise RuntimeError("boom")
        return "主モデル訳"

    monkeypatch.setattr(llm, "_chat_request", flaky)
    out = llm.modern_translate("天地初發之時", "天地初發之時", input_mode="hentai")
    assert out == "主モデル訳"
    assert fake_chat == ["kundoku", "race"]


def test_kanbun_and_kana_use_primary(fake_chat):
    assert llm.modern_translate("學而時習之", "学びて時に之を習う") == "主モデル訳"
    assert llm.modern_translate("朕惟フニ", "朕惟フニ", input_mode="kana") == "主モデル訳"
    assert fake_chat == ["race", "race"]


def test_hentai_model_env_override(fake_chat, monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_HENTAI_MODEL", "high")
    llm.modern_translate("夜久毛多都", "夜久毛多都", input_mode="hentai")
    assert fake_chat == ["high"]
