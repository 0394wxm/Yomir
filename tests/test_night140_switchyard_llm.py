# -*- coding: utf-8 -*-
"""
test_night140_switchyard_llm.py — Night 140 LLM Switchyard 路由、Fallback 与 Cost Guardrail 单元测试
"""
import os
import pytest

from backend import llm


def test_llm_defaults():
    assert llm.DEFAULT_BASE_URL == "https://railways.astana.qzz.io/v1"
    assert llm.DEFAULT_MODEL == "yomir-llm"
    assert llm.FALLBACK_BASE_URL == "https://kaggle.astana.qzz.io/v1"
    assert llm.FALLBACK_MODEL == "google/gemini-3.6-flash"


def test_offline_mode_without_key(monkeypatch):
    monkeypatch.delenv("KANBUN_LLM_API_KEY", raising=False)
    assert llm._has_key() is False
    assert llm.modern_translate("学而時習之", "学びて時にこれを習ふ") == llm.MODERN_PLACEHOLDER
    g = llm.glossary("学而時習之")
    assert isinstance(g, list)


def test_switchyard_primary_success(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-secret-key")
    llm.reset_daily_guardrail()

    calls = []

    def fake_chat_request(base_url, model, api_key, messages, timeout=60):
        calls.append((base_url, model, api_key, messages))
        return "学んだことを時に復習する。"

    monkeypatch.setattr(llm, "_chat_request", fake_chat_request)

    res = llm.modern_translate("学而時習之", "学びて時にこれを習ふ")
    assert res == "学んだことを時に復習する。"
    assert len(calls) == 1
    base_url, model, api_key, msgs = calls[0]
    assert base_url == "https://railways.astana.qzz.io/v1"
    assert model == "yomir-llm"
    assert api_key == "test-secret-key"


def test_switchyard_fallback_to_kaggle(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-secret-key")
    llm.reset_daily_guardrail()

    calls = []

    def fake_chat_request(base_url, model, api_key, messages, timeout=60):
        calls.append((base_url, model, api_key))
        if base_url == llm.DEFAULT_BASE_URL:
            raise RuntimeError("Switchyard gateway timeout 504")
        return "Fallback reply from Kaggle gemini-3"

    monkeypatch.setattr(llm, "_chat_request", fake_chat_request)

    res = llm.modern_translate("己所不欲勿施於人", "己の欲せざる所は人に施すこと勿れ")
    assert res == "Fallback reply from Kaggle gemini-3"
    assert len(calls) == 2
    assert calls[0][0] == llm.DEFAULT_BASE_URL
    assert calls[0][1] == llm.DEFAULT_MODEL
    assert calls[1][0] == llm.FALLBACK_BASE_URL
    assert calls[1][1] == llm.FALLBACK_MODEL


def test_guardrail_single_call_limit(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-secret-key")
    llm.reset_daily_guardrail()

    long_prompt = "あ" * 4001
    with pytest.raises(ValueError) as exc_info:
        llm._chat([{"role": "user", "content": long_prompt}])
    assert "Single call input length" in str(exc_info.value)


def test_guardrail_daily_cumulative_limit(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-secret-key")
    llm.reset_daily_guardrail()

    def fake_chat_request(base_url, model, api_key, messages, timeout=60):
        return "ok"

    monkeypatch.setattr(llm, "_chat_request", fake_chat_request)

    # 模拟跑满 500 次调用
    for _ in range(llm.DAILY_CUMULATIVE_MAX_CALLS):
        llm._chat([{"role": "user", "content": "test"}])

    # 第 501 次应该超限拦截
    with pytest.raises(RuntimeError) as exc_info:
        llm._chat([{"role": "user", "content": "test"}])
    assert "Daily cumulative calls" in str(exc_info.value)
