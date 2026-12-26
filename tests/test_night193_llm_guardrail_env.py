# -*- coding: utf-8 -*-
"""N193: LLM 日上限 env 化 + glossary/modern 失败降级不透传。

共通テスト冲刺期（2027-01-16 国語）生产设 KANBUN_LLM_DAILY_MAX_CALLS=3000；
非法值回落 500。glossary LLM 失败退回词库 hits，guardrail 拒否保留
llm-error 项（N184 配额返却判定），内部例外只进日志。
"""
import pytest

from backend import llm


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    llm.reset_daily_guardrail()
    yield
    llm.reset_daily_guardrail()


def test_daily_max_calls_env_override(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_DAILY_MAX_CALLS", "3000")
    assert llm._daily_max_calls() == 3000


def test_daily_max_calls_invalid_falls_back(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_DAILY_MAX_CALLS", "abc")
    assert llm._daily_max_calls() == 500
    monkeypatch.setenv("KANBUN_LLM_DAILY_MAX_CALLS", "0")
    assert llm._daily_max_calls() == 1


def test_guardrail_uses_env_limit(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_DAILY_MAX_CALLS", "2")
    monkeypatch.setattr(llm, "_chat_request", lambda *a, **k: "ok")
    llm._chat([{"role": "user", "content": "x"}])
    llm._chat([{"role": "user", "content": "x"}])
    with pytest.raises(RuntimeError, match="reached limit \\(2\\)"):
        llm._chat([{"role": "user", "content": "x"}])


def test_glossary_llm_failure_falls_back_to_lexicon(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("primary and fallback both failed: secret-detail")
    monkeypatch.setattr(llm, "_chat", boom)
    out = llm.glossary("學而時習之、不亦説乎", "学びて時に之を習う")
    assert out, "词库 hits 应兜底返回"
    assert all(h.get("source") == "lexicon-fallback" for h in out)
    assert "secret-detail" not in str(out)


def test_glossary_guardrail_keeps_error_item_without_repr(monkeypatch):
    def guard(*a, **k):
        raise RuntimeError(llm.GUARDRAIL_ERR_PREFIX + ": Daily cumulative calls (3000) reached limit (3000).")
    monkeypatch.setattr(llm, "_chat", guard)
    out = llm.glossary("學而時習之", "学びて時に之を習う")
    assert out[0]["source"] == "llm-error"
    assert llm.GUARDRAIL_ERR_PREFIX in out[0]["meaning"]
    assert "3000" not in out[0]["meaning"]


def test_modern_failure_generic_no_repr(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("upstream exploded secret-detail")
    monkeypatch.setattr(llm, "_chat", boom)
    out = llm.modern_translate("學而時習之", "学びて時に之を習う")
    assert out.startswith(llm.MODERN_LLM_FAILED_PREFIX)
    assert "secret-detail" not in out
