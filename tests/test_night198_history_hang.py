# -*- coding: utf-8 -*-
"""N198: 履歴完全復元（modern/glossary 永続化）＋ LLM 全体予算。"""
import time

from backend import db, llm


def test_history_roundtrip_modern_glossary(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "t.db"))
    db.init_db()
    rid = db.save_kundoku(
        "學而時習之", "學而時習之", "学びて時に之を習う",
        guest_subject_id="g1", modern="学んで時に復習する。",
        glossary=[{"word": "學", "reading": "がく", "meaning": "学ぶ"}])
    items = db.get_history(5, subject_type="guest_ip", subject_id="g1")
    assert items[0]["id"] == rid
    assert items[0]["modern"] == "学んで時に復習する。"
    assert items[0]["glossary"][0]["word"] == "學"
    by_ids = db.get_requests_by_ids([rid], subject_type="guest_ip", subject_id="g1")
    assert by_ids[0]["modern"] == items[0]["modern"]


def test_history_old_row_without_modern(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "t.db"))
    db.init_db()
    db.save_kundoku("子曰", "子曰", "子曰く", guest_subject_id="g1")
    items = db.get_history(5, subject_type="guest_ip", subject_id="g1")
    assert items[0]["modern"] == "" and items[0]["glossary"] == []


def test_chat_timeout_is_total_budget(monkeypatch):
    calls = []
    def slow_fail(base_url, model, api_key, messages, timeout=60, max_tokens=None):
        calls.append((model, timeout))
        time.sleep(0.6)
        raise RuntimeError("boom")
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("KANBUN_LLM_MODEL", "race")
    monkeypatch.setattr(llm, "_chat_request", slow_fail)
    llm._daily_guardrail_state["count"] = 0
    try:
        llm._chat([{"role": "user", "content": "x"}], timeout=2,
                  model_override="kundoku")
    except RuntimeError:
        pass
    # 2 回目以降の timeout は残り予算（満額 2 に戻らない）
    assert calls[0][1] == 2
    assert all(t < 2 for _, t in calls[1:])
