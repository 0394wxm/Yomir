# -*- coding: utf-8 -*-
"""test_night169_kana_llm.py — N169 假名主导文本给現代語訳＋語釈

背景：教育勅語等訓読体/明治文书被 detect_text_type 判为 kana 后，原无尾段路径
直接返回空 modern/glossary 且不扣配额不落库。N169 改为：kakikudashi 原文直出、
modern/glossary 调用 LLM（kana 模式提示词）、quota reserve/commit、db.save_kundoku。

测试范围：
1. 訓読体样例：kakikudashi == 原文、kaeriten 空、modern/glossary 为 mock 返回值、
   text_type="kana"，且 db 落库成功（request_id 非空）。
2. 配额：kana 请求后用量增加；额度不足时 429，且 reserve 失败不调用 LLM。
3. 回归：纯漢文仍走引擎路径（kakikudashi 非空且不等于原文）。
4. N84 尾段路径不重复测试，直接引用既有覆盖（test_night84_empty_got）。
5. 离线（无 LLM key）生产口径：modern＝占位、glossary 走词库且不真调 LLM，仍扣配额并落库。
"""
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import db, llm  # noqa: E402
from backend import main as main_mod  # noqa: E402
from backend.main import app  # noqa: E402

# 教育勅語冒頭風自造短句（避免整段抄录版权文本），假名占比 >30% 触发 kana 分流
KANA_KUNDOKU = "朕惟フニ我カ皇祖皇宗國ヲ肇ムルコト宏遠ニ"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def subjects(monkeypatch):
    """重定向主体解析到请求头 x-test-subject，便于配额隔离测试。"""
    orig_main = main_mod.get_client_subject
    orig_auth = __import__("backend.auth", fromlist=["auth"]).get_client_subject

    def _fake(request):
        raw = request.headers.get("x-test-subject")
        if raw:
            stype, sid = raw.split(":", 1)
            limit = 70000 if stype == "user" else 5000
            return (stype, sid, limit)
        return orig_main(request)

    monkeypatch.setattr(main_mod, "get_client_subject", _fake)
    import backend.auth as auth_mod
    monkeypatch.setattr(auth_mod, "get_client_subject", _fake)
    return None


@pytest.fixture(autouse=True)
def _reset_llm_guardrail():
    llm.reset_daily_guardrail()
    yield


def test_kana_kundoku_gets_modern_and_glossary(client):
    """訓読体样例：原文直出 + mock LLM 返回值 + 落库成功。"""
    mock_modern = "kana-mode 现代语译文"
    mock_glossary = [{"word": "朕", "reading": "ちん", "meaning": "天皇の自称"}]

    with mock.patch("backend.main.llm.modern_translate", return_value=mock_modern) as mt, \
         mock.patch("backend.main.llm.glossary", return_value=mock_glossary) as gl:
        r = client.post("/api/kundoku", json={"text": KANA_KUNDOKU})

    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "kana"
    assert body["kaeriten_text"] == ""
    assert body["kaeriten_text_raw"] == ""
    assert body["kakikudashi"] == KANA_KUNDOKU
    assert body["modern"] == mock_modern
    assert body["glossary"] == mock_glossary
    assert body["request_id"] is not None
    # LLM 应以 kana 模式调用，且 hakubun/kakikudashi 槽均填原文
    mt.assert_called_once_with(KANA_KUNDOKU, KANA_KUNDOKU, input_mode="kana")
    gl.assert_called_once_with(KANA_KUNDOKU, KANA_KUNDOKU, input_mode="kana")


def test_kana_request_consumes_quota(client, subjects):
    """kana 请求扣配额（reserve + commit）。"""
    sid = "kana_quota_test_guest"
    h = {"x-test-subject": "guest_ip:" + sid}

    before = db.get_quota_status("guest_ip", sid)
    assert before["committed"] == 0

    with mock.patch("backend.main.llm.modern_translate", return_value="mock modern"), \
         mock.patch("backend.main.llm.glossary", return_value=[]):
        r = client.post("/api/kundoku", json={"text": KANA_KUNDOKU}, headers=h)
    assert r.status_code == 200

    after = db.get_quota_status("guest_ip", sid)
    assert after["committed"] == len(KANA_KUNDOKU.replace(" ", "").replace("\n", ""))
    assert after["reserved"] == 0


def test_kana_quota_exceeded_does_not_call_llm(client, subjects):
    """额度不足时返回 429，不调用 LLM，不增加已用量。"""
    sid = "kana_quota_429_guest"
    h = {"x-test-subject": "guest_ip:" + sid}

    # 预占并结算，使剩余额度为 0
    ek, _, _, _ = db.reserve_quota("guest_ip", sid, 5000, reservation_id="fill_quota")
    db.commit_quota(ek)

    with mock.patch("backend.main.llm.modern_translate") as mt, \
         mock.patch("backend.main.llm.glossary") as gl:
        r = client.post("/api/kundoku", json={"text": KANA_KUNDOKU}, headers=h)

    assert r.status_code == 429
    detail = r.json()["detail"]
    assert detail["message"] == "本日の文字数上限に達しました"
    assert detail["limit"] == 5000
    assert detail["used"] == 5000
    assert detail["requested"] == len(KANA_KUNDOKU)
    assert "reset_at" in detail
    mt.assert_not_called()
    gl.assert_not_called()


def test_plain_kanbun_still_uses_engine(client):
    """纯漢文仍走引擎路径，kakikudashi 非空且不等于原文。"""
    kanbun = "楚人有鬻楯與矛者。"
    r = client.post("/api/kundoku", json={"text": kanbun})
    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "kanbun"
    assert body["kakikudashi"] != ""
    assert body["kakikudashi"] != kanbun


def test_llm_kana_prompt_mode(monkeypatch):
    """单元：kana 模式提示词使用 KANA 模板且填原文槽。"""
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    llm.reset_daily_guardrail()
    calls = []

    def fake_chat(msgs, timeout=60):
        calls.append(msgs[0]["content"])
        return '[{"word":"試験","reading":"しけん","meaning":"テスト"}]'

    monkeypatch.setattr(llm, "_chat", fake_chat)

    llm.modern_translate(KANA_KUNDOKU, KANA_KUNDOKU, input_mode="kana")
    assert "原文" in calls[-1]
    assert "訓読体" in calls[-1]
    assert KANA_KUNDOKU in calls[-1]
    assert "書き下し文:\n" not in calls[-1]  # 只填原文槽，没有書き下し文槽

    llm.glossary(KANA_KUNDOKU, KANA_KUNDOKU, input_mode="kana")
    assert "訓読体" in calls[-1]
    assert KANA_KUNDOKU in calls[-1]
    assert "書き下し文:\n" not in calls[-1]

    # kanbun 模式仍保留旧模板
    calls.clear()
    llm.modern_translate("学而時習之", "学びて時にこれを習ふ")
    assert "白文" in calls[-1]
    assert "書き下し文" in calls[-1]


def test_kana_offline_placeholder_and_lexicon_glossary(client, subjects, monkeypatch):
    """离线（无 LLM key）生产口径：modern＝占位、glossary 走词库，仍扣配额并落库。"""
    monkeypatch.delenv("KANBUN_LLM_API_KEY", raising=False)
    sid = "kana_offline_guest"
    h = {"x-test-subject": "guest_ip:" + sid}

    with mock.patch("backend.main.llm._chat") as chat:  # 离线时不得真调 LLM
        r = client.post("/api/kundoku", json={"text": KANA_KUNDOKU}, headers=h)

    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "kana"
    assert body["kakikudashi"] == KANA_KUNDOKU
    assert body["modern"] == llm.MODERN_PLACEHOLDER
    chat.assert_not_called()
    # 語釈走词库：条目来自 lexicon，且词都能在原文里找到
    assert body["glossary"], "词库应至少命中原文中的 1 个语"
    for g in body["glossary"]:
        assert g.get("source") == "lexicon"
        assert g["word"] in KANA_KUNDOKU
    # 离线也照常扣配额、落库
    assert body["request_id"] is not None
    assert db.get_quota_status("guest_ip", sid)["committed"] == len(KANA_KUNDOKU)
