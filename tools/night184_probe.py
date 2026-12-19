# -*- coding: utf-8 -*-
"""night184_probe.py — N184 Guardrail 拒绝时的配额去向实测（修复前后对照用）。

只依赖 N184 之前就存在的接口（TestClient / db.get_quota_status / quota_events），
新函数一律不碰，所以同一份脚本在修复前（HEAD 5076243）与修复后都能跑。

场景（每个场景独立主体，互不串账）：
  A  kana・长度护栏：4200 字假名文本＋假 key。护栏在任何网络请求之前抛出，
     _chat_request 被桩成报错，全程零网络。
  B  kana・日累计护栏：计数置到 DAILY_CUMULATIVE_MAX_CALLS。
  C  hentai・日累计护栏：N170 校准阳性文本（須佐之男歌）。
  D  引擎分支・日累计护栏（对照）：書き下し文已成立，LLM 被拒。
  E  跨主体 prev_request_id → 400（对照：B 主体的账目）。
  F  同主体 prev_request_id → 200（对照：预检不误伤）。

各场景打印：HTTP 状态 / text_type / modern 头 60 字 / committed / reserved /
quota_events 的 (request_chars, status) 列表。_kundoku_result_for 一律桩掉
（本探针只看配额，不看转换质量，也省掉引擎时间）。

用法：python tools/night184_probe.py <tag>
输出：eval/night184_probe_<tag>.txt（UTF-8）＋stdout 同文。
"""
import datetime
import os
import sys
import time
from unittest import mock

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402

from backend import db, llm  # noqa: E402
from backend import auth as auth_mod  # noqa: E402
from backend import main as main_mod  # noqa: E402

KANA = "けふはよきひなりけり"
HENTAI = "夜久毛多都伊豆毛夜幣賀岐都麻碁微爾夜幣賀岐都久流曾能夜幣賀岐袁"
KANJI_KANBUN = "學而時習之、不亦說乎。"


def _no_network(*args, **kwargs):
    raise AssertionError("guardrail must reject before any LLM request")


def _events(stype, sid):
    with db._LOCK:
        conn = db.get_conn()
        try:
            return conn.execute(
                "SELECT request_chars, status FROM quota_events"
                " WHERE subject_type = ? AND subject_id = ? ORDER BY id",
                (stype, sid)).fetchall()
        finally:
            conn.close()


def _set_daily_calls(n):
    llm._daily_guardrail_state["date"] = datetime.date.today().isoformat()
    llm._daily_guardrail_state["calls"] = n


def _redirect_subject():
    def _fake(request):
        raw = request.headers.get("x-test-subject")
        if raw:
            stype, sid = raw.split(":", 1)
            return (stype, sid, 70000 if stype == "user" else 5000)
        return None
    main_mod.get_client_subject = _fake
    auth_mod.get_client_subject = _fake


def _show(out, name, stype, sid, r):
    body = r.json()
    st = db.get_quota_status(stype, sid)
    out.append("[%s] HTTP %d text_type=%s" % (name, r.status_code, body.get("text_type")))
    if r.status_code == 200:
        out.append("      modern[:60]=%r" % (body.get("modern", "")[:60],))
        gl = body.get("glossary") or []
        out.append("      glossary[0]=%r" % ({k: gl[0].get(k) for k in ("word", "source")} if gl else None))
    else:
        out.append("      detail=%r" % (body.get("detail"),))
    out.append("      committed=%d reserved=%d remaining=%d" % (st["committed"], st["reserved"], st["remaining"]))
    out.append("      quota_events=%r" % ([tuple(e) for e in _events(stype, sid)],))


def main():
    tag = sys.argv[1] if len(sys.argv) > 1 else "run"
    out = ["# N184 probe tag=%s HEAD=%s" % (tag, os.popen('git rev-parse --short HEAD').read().strip() or "?")]
    saved_state = dict(llm._daily_guardrail_state)
    # user 主体的 subject_id 须为数字；每次运行取不同 id，避免与上次运行的账目串在一起
    _user_sid = str(184000000 + int(time.time()) % 100000000)
    os.environ["KANBUN_LLM_API_KEY"] = "offline-probe-key"
    _redirect_subject()

    with TestClient(main_mod.app) as client, \
            mock.patch("backend.main._kundoku_result_for",
                       return_value=("書き下し", "raw", "書き下し文")):
        # ---- A: kana・长度护栏（user 主体的 subject_id 须为数字：落库时 int(user_id)） ----
        llm.reset_daily_guardrail()
        sid = _user_sid
        text = KANA * 420
        with mock.patch("backend.llm._chat_request", _no_network):
            r = client.post("/api/kundoku", json={"text": text}, headers={"x-test-subject": "user:" + sid})
        _show(out, "A kana length-guardrail (4200 chars)", "user", sid, r)

        # ---- B: kana・日累计护栏 ----
        _set_daily_calls(llm.DAILY_CUMULATIVE_MAX_CALLS)
        sid = tag + "_B"
        with mock.patch("backend.llm._chat_request", _no_network):
            r = client.post("/api/kundoku", json={"text": KANA * 3}, headers={"x-test-subject": "guest_ip:" + sid})
        _show(out, "B kana daily-cap-guardrail", "guest_ip", sid, r)

        # ---- C: hentai・日累计护栏 ----
        _set_daily_calls(llm.DAILY_CUMULATIVE_MAX_CALLS)
        sid = tag + "_C"
        with mock.patch("backend.llm._chat_request", _no_network):
            r = client.post("/api/kundoku", json={"text": HENTAI}, headers={"x-test-subject": "guest_ip:" + sid})
        _show(out, "C hentai daily-cap-guardrail", "guest_ip", sid, r)

        # ---- D: 引擎分支・日累计护栏（对照） ----
        _set_daily_calls(llm.DAILY_CUMULATIVE_MAX_CALLS)
        sid = tag + "_D"
        with mock.patch("backend.llm._chat_request", _no_network):
            r = client.post("/api/kundoku", json={"text": KANJI_KANBUN}, headers={"x-test-subject": "guest_ip:" + sid})
        _show(out, "D engine daily-cap-guardrail (control: kundoku delivered)", "guest_ip", sid, r)

        # ---- E: 跨主体 prev_request_id（对照） ----
        llm.reset_daily_guardrail()
        with mock.patch("backend.llm._chat_request", lambda *a, **k: "[]"):
            sid_a = tag + "_E_A"
            ra = client.post("/api/kundoku", json={"text": KANJI_KANBUN}, headers={"x-test-subject": "guest_ip:" + sid_a})
            rid_a = ra.json()["request_id"]
            a_committed = db.get_quota_status("guest_ip", sid_a)["committed"]
            a_events = [tuple(e) for e in _events("guest_ip", sid_a)]

            sid_b = tag + "_E_B"
            rb = client.post("/api/kundoku", json={"text": "楚人有鬻楯與矛者。", "prev_request_id": rid_a},
                             headers={"x-test-subject": "guest_ip:" + sid_b})
        _show(out, "E cross-subject prev_request_id", "guest_ip", sid_b, rb)
        out.append("      (A side unchanged) committed=%d quota_events=%r"
                   % (db.get_quota_status("guest_ip", sid_a)["committed"], [tuple(e) for e in _events("guest_ip", sid_a)]))
        out.append("      (A side before)  committed=%d quota_events=%r" % (a_committed, a_events))

        # ---- F: 同主体 prev_request_id（对照） ----
        sid = tag + "_F"
        with mock.patch("backend.llm._chat_request", lambda *a, **k: "[]"):
            r1 = client.post("/api/kundoku", json={"text": KANJI_KANBUN}, headers={"x-test-subject": "guest_ip:" + sid})
            r2 = client.post("/api/kundoku", json={"text": KANJI_KANBUN, "prev_request_id": r1.json()["request_id"]},
                             headers={"x-test-subject": "guest_ip:" + sid})
        _show(out, "F own prev_request_id (control)", "guest_ip", sid, r2)

    llm._daily_guardrail_state.clear()
    llm._daily_guardrail_state.update(saved_state)
    text = "\n".join(out) + "\n"
    path = os.path.join(ROOT, "eval", "night184_probe_%s.txt" % tag)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
