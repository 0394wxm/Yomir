# -*- coding: utf-8 -*-
"""N199: LLM 同時呼び出し上限（並発闸）。"""
import threading
import time

from backend import llm


def test_concurrency_gate_caps_parallel_calls(monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("KANBUN_LLM_CONCURRENCY", "2")
    monkeypatch.setattr(llm, "_LLM_SEMAPHORE", None)
    state = {"cur": 0, "peak": 0}
    lock = threading.Lock()

    def fake(base_url, model, api_key, messages, timeout=60, max_tokens=None):
        with lock:
            state["cur"] += 1
            state["peak"] = max(state["peak"], state["cur"])
        time.sleep(0.3)
        with lock:
            state["cur"] -= 1
        return "訳"

    monkeypatch.setattr(llm, "_chat_request", fake)
    llm._daily_guardrail_state["count"] = 0
    threads = [threading.Thread(
        target=llm._chat, args=([{"role": "user", "content": "x"}],))
        for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert state["peak"] == 2
    monkeypatch.setattr(llm, "_LLM_SEMAPHORE", None)
