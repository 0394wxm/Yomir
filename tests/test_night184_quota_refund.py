# -*- coding: utf-8 -*-
"""test_night184_quota_refund.py — N184 Guardrail 拒绝时退还配额

背景：N140 的 Cost Guardrail（单发 prompt >4000 字／日累计 500 次）拒绝时并不
向端点抛异常——modern_translate 返回 "LLM 呼び出し失敗: …"、glossary 返回
source="llm-error" 项，/api/kundoku 照常 commit_quota。于是 kana / hentai 分支
（唯一成果物就是 LLM 输出）被护栏拒绝的请求也扣全额；引擎分支的跨主体
prev_request_id 要到落库（commit 之后）才 400，同样照扣。

测试范围：
1. llm.guardrail_rejected 判定表（两项皆被护栏拒绝才算）。
2. kana 分支：长度护栏（真 guardrail、零网络）与日累计护栏 → 配额 released、
   committed 不变。
3. hentai 分支：mock 两项皆拒 → released。
4. 片面产出（只拒一项，含 499→500 并发边界）→ 照旧 commit。
5. 非 guardrail 的 LLM 失败 → 维持 commit（N184 范围边界）。
6. 引擎分支：書き下し文已成立，LLM 被护栏拒绝仍 commit（对价是转换成果）。
7. 跨主体 prev_request_id 在预占之前 400：不预占、不调引擎、不扣配额。
8. db.check_prev_request_owner 与 save_kundoku 规则一致（含旧无主体记录）。
"""
import datetime
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import db, llm  # noqa: E402
from backend import main as main_mod  # noqa: E402
from backend.main import app  # noqa: E402

KANA = "けふはよきひなりけり"
# N170 校准阳性（須佐之男歌）——保证走 hentai 分支
HENTAI = "夜久毛多都伊豆毛夜幣賀岐都麻碁微爾夜幣賀岐都久流曾能夜幣賀岐袁"
# 純漢文（N170 校准阴性同款句）——保证走引擎分支
KANJI_KANBUN = "學而時習之、不亦說乎。"

_LEN_REJECT = ("LLM Guardrail Error: Single call input length (4200 chars) "
               "exceeds limit (4000 chars).")
LEN_REJECT_MODERN = "LLM 呼び出し失敗: ValueError('%s')" % _LEN_REJECT
LEN_REJECT_GLOSSARY = [{"word": "(LLM 調用失敗)", "reading": "", "source": "llm-error",
                        "meaning": "ValueError('%s')" % _LEN_REJECT}]
_BOTH_FAIL = "Primary LLM (a) and Fallback LLM (b) both failed."
OTHER_FAIL_MODERN = "LLM 呼び出し失敗: RuntimeError('%s')" % _BOTH_FAIL
OTHER_FAIL_GLOSSARY = [{"word": "(LLM 調用失敗)", "reading": "", "source": "llm-error",
                        "meaning": "RuntimeError('%s')" % _BOTH_FAIL}]
OK_GLOSSARY = [{"word": "けり", "reading": "けり", "meaning": "過去", "source": "llm"}]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def subjects(monkeypatch):
    """重定向主体解析到请求头 x-test-subject，便于配额隔离测试（照 N169/N170）。"""
    orig_main = main_mod.get_client_subject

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
def _isolated_llm(monkeypatch):
    """每个测试从无 key、guardrail 计数清零的状态出发；结束后复原进程级计数。"""
    monkeypatch.delenv("KANBUN_LLM_API_KEY", raising=False)
    saved = dict(llm._daily_guardrail_state)
    llm.reset_daily_guardrail()
    yield
    llm._daily_guardrail_state.clear()
    llm._daily_guardrail_state.update(saved)


def _no_network(*args, **kwargs):
    raise AssertionError("guardrail must reject before any LLM request")


def _set_daily_calls(n):
    llm._daily_guardrail_state["date"] = datetime.date.today().isoformat()
    llm._daily_guardrail_state["calls"] = n


def _events(stype, sid):
    """该主体的配额事件：(request_chars, status) 列表，按 id 升序。"""
    with db._LOCK:
        conn = db.get_conn()
        try:
            return conn.execute(
                "SELECT request_chars, status FROM quota_events"
                " WHERE subject_type = ? AND subject_id = ? ORDER BY id",
                (stype, sid)).fetchall()
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# 1. llm.guardrail_rejected 判定表
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("modern,glossary,expected", [
    (LEN_REJECT_MODERN, LEN_REJECT_GLOSSARY, True),      # 两项皆被护栏拒绝
    ("今日は良い日だ。", LEN_REJECT_GLOSSARY, False),     # 現代語訳成形
    (LEN_REJECT_MODERN, OK_GLOSSARY, False),             # 語釈成形
    (LEN_REJECT_MODERN, [], False),                      # 語釈空 list（非错误项）
    (OTHER_FAIL_MODERN, OTHER_FAIL_GLOSSARY, False),     # 非 guardrail 的失败
    ("LLM 未接続（準備中）", [], False),                   # 无 key 离线占位
    (LEN_REJECT_MODERN, LEN_REJECT_GLOSSARY + OK_GLOSSARY, False),  # 混入成形项
    (None, None, False),
])
def test_guardrail_rejected_table(modern, glossary, expected):
    assert llm.guardrail_rejected(modern, glossary) is expected


def test_guardrail_prefix_matches_real_messages():
    """前缀常量与真实 guardrail 抛出的消息一致（判定不靠猜）。"""
    with pytest.raises(ValueError) as ve:
        llm._check_and_update_guardrail(llm.SINGLE_CALL_MAX_CHARS + 1)
    assert str(ve.value).startswith(llm.GUARDRAIL_ERR_PREFIX)

    _set_daily_calls(llm.DAILY_CUMULATIVE_MAX_CALLS)
    with pytest.raises(RuntimeError) as re:
        llm._check_and_update_guardrail(1)
    assert str(re.value).startswith(llm.GUARDRAIL_ERR_PREFIX)


# ---------------------------------------------------------------------------
# 2. kana 分支：真 guardrail 拒绝 → 退还配额
# ---------------------------------------------------------------------------

def test_kana_length_guardrail_refunds_quota(client, subjects, monkeypatch):
    """4200 字假名文本：prompt 必然超过 SINGLE_CALL_MAX_CHARS。真 guardrail、零网络。"""
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "offline-test-key")
    monkeypatch.setattr(llm, "_chat_request", _no_network)

    # user 主体的 subject_id 须为数字（落库时 int(user_id)）
    sid = "184001"
    h = {"x-test-subject": "user:" + sid}
    text = KANA * 420
    n = db.count_effective_chars(text)
    assert n == 4200 > llm.SINGLE_CALL_MAX_CHARS
    assert main_mod.detect_text_type(text) == "kana"

    r = client.post("/api/kundoku", json={"text": text}, headers=h)

    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "kana"
    assert body["kakikudashi"] == text
    assert body["modern"].startswith(llm.MODERN_LLM_FAILED_PREFIX)
    assert llm.GUARDRAIL_ERR_PREFIX in body["modern"]
    assert body["glossary"][0]["source"] == "llm-error"

    st = db.get_quota_status("user", sid)
    assert st["committed"] == 0
    assert st["reserved"] == 0
    assert st["remaining"] == 70000
    assert _events("user", sid) == [(n, "released")]


def test_kana_daily_cap_guardrail_refunds_quota(client, subjects, monkeypatch):
    """日累计 500 次已满：两项都抛 RuntimeError(Guardrail)。"""
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "offline-test-key")
    monkeypatch.setattr(llm, "_chat_request", _no_network)
    _set_daily_calls(llm.DAILY_CUMULATIVE_MAX_CALLS)

    sid = "n184_kana_daily"
    h = {"x-test-subject": "guest_ip:" + sid}
    text = KANA * 3
    n = db.count_effective_chars(text)

    r = client.post("/api/kundoku", json={"text": text}, headers=h)

    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "kana"
    # N193: 内部例外不透传，modern 只剩失败前缀+guardrail 标记
    assert body["modern"].startswith(llm.MODERN_LLM_FAILED_PREFIX)
    assert "Daily cumulative calls" not in body["modern"]
    assert body["glossary"][0]["source"] == "llm-error"

    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == 0
    assert st["reserved"] == 0
    assert st["remaining"] == 5000
    assert _events("guest_ip", sid) == [(n, "released")]
    # 被拒的调用不计入日累计
    assert llm._daily_guardrail_state["calls"] == llm.DAILY_CUMULATIVE_MAX_CALLS


def test_kana_llm_success_still_commits_quota(client, subjects, monkeypatch):
    """对照：LLM 正常返回时照常扣费（退还不是无条件）。"""
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "offline-test-key")
    monkeypatch.setattr(llm, "_chat_request", lambda *a, **k: "今日は良い日だ。")

    sid = "n184_kana_ok"
    h = {"x-test-subject": "guest_ip:" + sid}
    text = KANA * 3
    n = db.count_effective_chars(text)

    r = client.post("/api/kundoku", json={"text": text}, headers=h)

    assert r.status_code == 200
    assert r.json()["text_type"] == "kana"
    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == n
    assert st["reserved"] == 0
    assert _events("guest_ip", sid) == [(n, "committed")]


# ---------------------------------------------------------------------------
# 3. hentai 分支
# ---------------------------------------------------------------------------

def test_hentai_guardrail_rejected_refunds_quota(client, subjects):
    sid = "n184_hentai_guardrail"
    h = {"x-test-subject": "guest_ip:" + sid}
    assert main_mod.detect_hentai_kanbun(HENTAI)
    n = db.count_effective_chars(HENTAI)

    with mock.patch("backend.main.llm.modern_translate", return_value=LEN_REJECT_MODERN), \
         mock.patch("backend.main.llm.glossary", return_value=list(LEN_REJECT_GLOSSARY)):
        r = client.post("/api/kundoku", json={"text": HENTAI}, headers=h)

    assert r.status_code == 200
    assert r.json()["text_type"] == "hentai"
    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == 0
    assert st["reserved"] == 0
    assert _events("guest_ip", sid) == [(n, "released")]


# ---------------------------------------------------------------------------
# 4. 片面产出 → 照旧 commit
# ---------------------------------------------------------------------------

def test_kana_partial_delivery_still_commits(client, subjects):
    """只拒一项（現代語訳被拒、語釈成形）→ 有产出，照常扣费。"""
    sid = "n184_kana_partial"
    h = {"x-test-subject": "guest_ip:" + sid}
    text = KANA * 3
    n = db.count_effective_chars(text)

    with mock.patch("backend.main.llm.modern_translate", return_value=LEN_REJECT_MODERN), \
         mock.patch("backend.main.llm.glossary", return_value=OK_GLOSSARY):
        r = client.post("/api/kundoku", json={"text": text}, headers=h)

    assert r.status_code == 200
    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == n
    assert st["reserved"] == 0
    assert _events("guest_ip", sid) == [(n, "committed")]


def test_kana_daily_cap_boundary_one_passes_still_commits(client, subjects, monkeypatch):
    """日累计 499→500：两次并发调用恰好一次通过、一次被拒——有产出，照常扣费。"""
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "offline-test-key")
    monkeypatch.setattr(llm, "_chat_request", lambda *a, **k: "[]")
    _set_daily_calls(llm.DAILY_CUMULATIVE_MAX_CALLS - 1)

    sid = "n184_kana_boundary"
    h = {"x-test-subject": "guest_ip:" + sid}
    text = KANA * 3
    n = db.count_effective_chars(text)

    r = client.post("/api/kundoku", json={"text": text}, headers=h)

    assert r.status_code == 200
    body = r.json()
    # 通过的那次拿到 mock 的 "[]"（語釈侧即空 list），被拒的那次是错误项
    modern_failed = body["modern"].startswith(llm.MODERN_LLM_FAILED_PREFIX)
    glossary_failed = bool(body["glossary"]) and body["glossary"][0].get("source") == "llm-error"
    assert modern_failed != glossary_failed, body
    assert llm._daily_guardrail_state["calls"] == llm.DAILY_CUMULATIVE_MAX_CALLS

    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == n
    assert st["reserved"] == 0
    assert _events("guest_ip", sid) == [(n, "committed")]


# ---------------------------------------------------------------------------
# 5. 非 guardrail 的 LLM 失败 → 维持 commit（N184 范围边界）
# ---------------------------------------------------------------------------

def test_kana_non_guardrail_llm_failure_still_commits(client, subjects):
    """两路 LLM 都失败（非护栏）不在 N184 范围：维持原行为照常扣费。"""
    sid = "n184_kana_otherfail"
    h = {"x-test-subject": "guest_ip:" + sid}
    text = KANA * 3
    n = db.count_effective_chars(text)

    with mock.patch("backend.main.llm.modern_translate", return_value=OTHER_FAIL_MODERN), \
         mock.patch("backend.main.llm.glossary", return_value=list(OTHER_FAIL_GLOSSARY)):
        r = client.post("/api/kundoku", json={"text": text}, headers=h)

    assert r.status_code == 200
    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == n
    assert st["reserved"] == 0


# ---------------------------------------------------------------------------
# 6. 引擎分支：書き下し文已成立 → 仍 commit
# ---------------------------------------------------------------------------

def test_engine_branch_guardrail_rejected_still_commits(client, subjects, monkeypatch):
    """引擎分支的成果物是書き下し文；LLM 被日累计护栏拒绝也照常扣费。"""
    monkeypatch.setenv("KANBUN_LLM_API_KEY", "offline-test-key")
    monkeypatch.setattr(llm, "_chat_request", _no_network)
    _set_daily_calls(llm.DAILY_CUMULATIVE_MAX_CALLS)

    sid = "n184_engine_guardrail"
    h = {"x-test-subject": "guest_ip:" + sid}
    assert main_mod.detect_text_type(KANJI_KANBUN) == "kanbun"
    assert not main_mod.detect_hentai_kanbun(KANJI_KANBUN)
    n = db.count_effective_chars(KANJI_KANBUN)

    with mock.patch("backend.main._kundoku_result_for",
                    return_value=("學而時習之、不亦說乎。", "raw", "學びて時に之を習う")):
        r = client.post("/api/kundoku", json={"text": KANJI_KANBUN}, headers=h)

    assert r.status_code == 200
    body = r.json()
    assert body["text_type"] == "kanbun"
    # ortho 默认开：學→学 的显示转换照常叠加
    assert body["kakikudashi"] == "学びて時に之を習う"
    assert llm.GUARDRAIL_ERR_PREFIX in body["modern"]
    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == n
    assert st["reserved"] == 0
    assert _events("guest_ip", sid) == [(n, "committed")]


# ---------------------------------------------------------------------------
# 7. 跨主体 prev_request_id：预占之前 400
# ---------------------------------------------------------------------------

def test_cross_subject_prev_request_id_rejected_before_reserve(client, subjects):
    h_a = {"x-test-subject": "guest_ip:n184_prevA"}
    h_b = {"x-test-subject": "guest_ip:n184_prevB"}

    res_a = client.post("/api/kundoku", json={"text": KANJI_KANBUN}, headers=h_a)
    rid_a = res_a.json()["request_id"]
    assert rid_a is not None
    a_before = db.get_quota_status("guest_ip", "n184_prevA")
    a_events = len(_events("guest_ip", "n184_prevA"))

    with mock.patch("backend.main._kundoku_result_for",
                    side_effect=AssertionError("engine must not run")) as kf:
        res_b = client.post("/api/kundoku", json={
            "text": "楚人有鬻楯與矛者。",
            "prev_request_id": rid_a,
        }, headers=h_b)

    assert res_b.status_code == 400
    assert "prev_request_id 跨主体引用被拒绝" in res_b.json()["detail"]
    kf.assert_not_called()

    st_b = db.get_quota_status("guest_ip", "n184_prevB")
    assert st_b["committed"] == 0
    assert st_b["reserved"] == 0
    assert _events("guest_ip", "n184_prevB") == []          # 连预占都没发生
    assert len(_events("guest_ip", "n184_prevA")) == a_events  # A 的账目不动
    assert db.get_quota_status("guest_ip", "n184_prevA")["committed"] == a_before["committed"]


def test_own_prev_request_id_still_accepted(client, subjects):
    """同一主体引用自己的上一条：照常 200 并扣费（预检不误伤）。"""
    sid = "n184_prev_own"
    h = {"x-test-subject": "guest_ip:" + sid}
    text = "楚人有鬻楯與矛者。"
    n = db.count_effective_chars(text)

    r1 = client.post("/api/kundoku", json={"text": text}, headers=h)
    assert r1.status_code == 200
    rid = r1.json()["request_id"]
    r2 = client.post("/api/kundoku", json={"text": text, "prev_request_id": rid}, headers=h)
    assert r2.status_code == 200

    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == 2 * n
    assert st["reserved"] == 0
    assert _events("guest_ip", sid) == [(n, "committed"), (n, "committed")]


# ---------------------------------------------------------------------------
# 8. db.check_prev_request_owner 与 save_kundoku 规则一致
# ---------------------------------------------------------------------------

def test_check_prev_request_owner_matches_save_rules():
    rid = db.save_kundoku("白文", "", "書き下し", guest_subject_id="n184_owner_G")

    # 自己引用：两处都放行
    db.check_prev_request_owner(rid, guest_subject_id="n184_owner_G")
    db.save_kundoku("白文", "", "書き下し", prev_request_id=rid, guest_subject_id="n184_owner_G")

    # 跨主体：两处都拒绝，消息一致
    with pytest.raises(ValueError) as pre:
        db.check_prev_request_owner(rid, guest_subject_id="n184_owner_X")
    with pytest.raises(ValueError) as save_err:
        db.save_kundoku("白文", "", "書き下し", prev_request_id=rid, guest_subject_id="n184_owner_X")
    assert str(pre.value) == str(save_err.value) == "prev_request_id 跨主体引用被拒绝"

    # 不存在的 id：两处都放行（与 N162 原行为一致）
    db.check_prev_request_owner(999999999, guest_subject_id="n184_owner_X")

    # 旧无主体记录（user_id / guest_subject_id 皆 NULL）：两处都拒绝
    legacy_rid = db.save_kundoku("白文", "", "書き下し")
    with pytest.raises(ValueError) as pre2:
        db.check_prev_request_owner(legacy_rid, guest_subject_id="n184_owner_G")
    with pytest.raises(ValueError) as save_err2:
        db.save_kundoku("白文", "", "書き下し", prev_request_id=legacy_rid,
                        guest_subject_id="n184_owner_G")
    assert "旧无主体记录" in str(pre2.value)
    assert str(pre2.value) == str(save_err2.value)
