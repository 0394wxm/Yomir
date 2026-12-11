# -*- coding: utf-8 -*-
"""
test_night165_ocr_limits.py — N165 OCR IP 限流与 async 上传边界补测。

N162/N163 诚实标注过两项「未实测」：完整 OCR IP 频率限制、async OCR 上传边界。
本文件只补这两项的测试，覆盖范围与现状如下（行号以 N164 的 master 286616af 为准）：

IP 频率限制——只有 /api/ocr 实现了（backend/main.py:1530-1537，每 IP 10 次/60 秒，
超限 429）；/api/ocr/batch 与 /api/ocr/batch/async 两条批量路由没有 IP 限流，
按任务书「没实现就停下、不现场发明」处理，这里不为它们写测试（见 REPORT_NIGHT165）。
  1. 同 IP 前 10 次放行、第 11 次 429（状态码＋错误体逐字）。
  2. 被拒的请求不记账：窗口中段再打不会把封锁期往后拖。
  3. 窗口恢复：+59 秒仍被拒，恰好 +60 秒恢复，且恢复后是一个全新的窗口。
  4. 不同 IP 互不影响（A 被限不耽误 B；B 打满也不会解封 A；B 按自己的计数被限）。
  5. 经可信代理来的请求按转发头里的真实客户端计数（反代部署下的第 4 项）。
  6. peer 不是可信代理时，X-Forwarded-For 不能用来换身份（限流不可被转发头绕过）。

async 上传边界（/api/ocr/batch/async，backend/main.py:1136-1187）：
  7. 恰好 20MB 通过，且整包原样到达引擎。
  8. 20MB 多 1 字节 → 413，不建作业，引擎不被调用。
  9. 超限文件排在合格文件后面也一样：整请求 413，前面的合格文件不会被处理。
  10. 恰好 20 张通过，顺序与上传一致，20 个文件逐个到达引擎。
  11. 21 张 → 400，不建作业。
  12. job owner 隔离走真实提交路径：非 owner 查询/取消一律 404，取消不生效。
非图片文件：上传期没有任何拒绝（没有 MIME／魔数校验），同样不写测试，见报告。

约定：
  - 时间用假时钟（只接管 backend.auth 里限速器调用的 time.time()），不等真窗口、不用 sleep。
  - 不同 IP 用 TestClient(client=(ip, port)) 给出不同的 TCP peer，走真实的
    auth.get_client_ip，不替换它。
  - 引擎一律用桩，不加载真模型；边界文件在内存里构造，不往仓库放大文件。
"""
import os
import sys
import threading
import time
from contextlib import ExitStack
from unittest import mock

# 临时 DB 由根 conftest.py 统一分配（NIGHT54，先于任何测试模块导入生效）。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import auth  # noqa: E402
import backend.main as m  # noqa: E402

# 阈值写死：backend/main.py:1535 的 max_attempts=10, window_seconds=60。
# 谁改了这两个数，这里的边界断言必须跟着有意识地改。
LIMIT = 10
WINDOW = 60
MB20 = 20 * 1024 * 1024

IP_A = "203.0.113.10"      # RFC 5737 文档地址，只在测试里用
IP_B = "203.0.113.11"
PROXY = "10.0.0.1"         # 落在下面配置的可信网段 10.0.0.0/8 内
RATE_LIMITED = {"detail": "OCR 请求过于频繁，请稍后再试"}


# ---------------------------------------------------------------------------
# 替身
# ---------------------------------------------------------------------------

class _Clock:
    """假时钟。backend.auth 全文只有限速器两处调用 time.time()，这里只接管它；
    其余 time.* 仍然走真实模块。"""

    def __init__(self, now):
        self._real = time
        self.now = now

    def time(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds

    def __getattr__(self, name):
        return getattr(self._real, name)


class _StubEngine:
    """桩引擎：记下每个文件收到的字节数，立刻返回一行白文。"""

    def __init__(self):
        self.sizes = []

    def recognize_bytes(self, data, order=None, progress_cb=None):
        self.sizes.append(len(data))
        return {"text": "白文", "lines": ["白文"], "line_count": 1,
                "junk_filtered": 0, "order": "cluster", "elapsed_sec": 0.0}


@pytest.fixture
def clock(monkeypatch):
    """每条测试一个空限速器＋一个停在 t0 的假时钟；默认按「没有反向代理」测。"""
    c = _Clock(now=1000000.0)
    monkeypatch.setattr(auth, "time", c)
    monkeypatch.setattr(auth, "RATE_LIMITER", auth.RateLimiter())
    monkeypatch.delenv("KANBUN_TRUSTED_PROXIES", raising=False)
    return c


@pytest.fixture
def stub_engine(monkeypatch):
    engine = _StubEngine()
    monkeypatch.setattr(m, "get_engine", lambda: engine)
    monkeypatch.setattr(m, "is_available", lambda: True)
    return engine


@pytest.fixture
def clients():
    """按 peer 地址造 TestClient：不同 IP＝不同 TCP peer（直连，没有反向代理）。"""
    with ExitStack() as stack:
        def _make(ip):
            return stack.enter_context(TestClient(m.app, client=(ip, 50000)))
        yield _make


def _fake_png(n):
    """构造 n 字节的假 PNG（魔数＋填充），只为凑体积，不是真图。"""
    assert n >= 8
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * (n - 8)


def _post_ocr(client, headers=None):
    return client.post("/api/ocr", files={"file": ("p.png", _fake_png(64), "image/png")},
                       headers=headers or {})


def _submit_async(client, files):
    return client.post("/api/ocr/batch/async",
                       files=[("files", (name, _fake_png(size), "image/png"))
                              for name, size in files])


def _job_url(job_id):
    return "/api/ocr/batch/%s" % job_id


def _join_job(job_id):
    """等后台作业线程结束：按线程名 join，不 sleep、不轮询。"""
    for t in threading.enumerate():
        if t.name == "ocr-batch-%s" % job_id:
            t.join(60)
            assert not t.is_alive(), "作业线程 60 秒内没有结束"


# ---------------------------------------------------------------------------
# 1-3. 同 IP：阈值、不续窗、窗口恢复
# ---------------------------------------------------------------------------

def test_ocr_same_ip_10_pass_then_429(clients, clock, stub_engine):
    c = clients(IP_A)
    for i in range(LIMIT):
        r = _post_ocr(c)
        assert r.status_code == 200, (i, r.text)
        assert r.json()["status"] == "ok"
    assert stub_engine.sizes == [64] * LIMIT, "前 10 次应逐次走到引擎"

    r = _post_ocr(c)
    assert r.status_code == 429
    assert r.json() == RATE_LIMITED
    assert stub_engine.sizes == [64] * LIMIT, "被拒的那次不应到达引擎"


def test_ocr_rejected_requests_do_not_extend_window(clients, clock, stub_engine):
    c = clients(IP_A)
    for _ in range(LIMIT):
        assert _post_ocr(c).status_code == 200

    clock.advance(30)                                  # 窗口中段
    assert [_post_ocr(c).status_code for _ in range(5)] == [429] * 5

    # 如果被拒的请求也被记账，封锁会拖到 30+60=90 秒；
    # 实际应仍按第一批的 60 秒窗口解除。
    clock.advance(30)                                  # 恰好 t0+60
    r = _post_ocr(c)
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ocr_ip_limit_recovers_after_60s_window(clients, clock, stub_engine):
    c = clients(IP_A)
    for _ in range(LIMIT):
        assert _post_ocr(c).status_code == 200

    clock.advance(WINDOW - 1)                          # 差 1 秒满窗：仍在窗内
    assert _post_ocr(c).status_code == 429

    clock.advance(1)                                   # 恰好满 60 秒
    r = _post_ocr(c)
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    # 恢复后是一个全新的窗口：又能连续 10 次，第 11 次再次被拒
    for _ in range(LIMIT - 1):
        assert _post_ocr(c).status_code == 200
    r = _post_ocr(c)
    assert r.status_code == 429
    assert r.json() == RATE_LIMITED


# ---------------------------------------------------------------------------
# 4-6. IP 身份：互不影响 / 可信代理 / 不可被转发头绕过
# ---------------------------------------------------------------------------

def test_ocr_ip_limit_is_per_ip(clients, clock, stub_engine):
    a, b = clients(IP_A), clients(IP_B)
    for _ in range(LIMIT):
        assert _post_ocr(a).status_code == 200
    assert _post_ocr(a).status_code == 429             # A 已到上限

    for i in range(LIMIT):                             # B 不受 A 影响
        r = _post_ocr(b)
        assert r.status_code == 200, (i, r.text)
        assert r.json()["status"] == "ok"

    assert _post_ocr(a).status_code == 429             # B 打满也不会解封 A
    r = _post_ocr(b)                                   # B 按自己的计数被限
    assert r.status_code == 429
    assert r.json() == RATE_LIMITED
    assert len(stub_engine.sizes) == 2 * LIMIT


def test_ocr_ip_limit_behind_trusted_proxy_keys_by_forwarded_client(clients, clock, stub_engine,
                                                                   monkeypatch):
    """反代部署：peer 是可信代理，限流按 X-Forwarded-For 里的真实客户端分别计数。"""
    monkeypatch.setenv("KANBUN_TRUSTED_PROXIES", "10.0.0.0/8")
    c = clients(PROXY)
    client_a = {"x-forwarded-for": "198.51.100.7, 10.0.0.2"}   # 真实客户端, 内部代理
    client_b = {"x-forwarded-for": "198.51.100.8"}

    for _ in range(LIMIT):
        assert _post_ocr(c, client_a).status_code == 200
    assert _post_ocr(c, client_a).status_code == 429

    r = _post_ocr(c, client_b)                         # 另一个真实客户端不受影响
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert _post_ocr(c, client_a).status_code == 429

    clock.advance(WINDOW)
    assert _post_ocr(c, client_a).status_code == 200   # 窗口过后照样恢复


def test_ocr_ip_limit_cannot_be_bypassed_by_forwarded_header(clients, clock, stub_engine,
                                                             monkeypatch):
    """回归：配置了可信代理网段，但直连后端的 peer 不是代理。
    此前只要配置非空就读 X-Forwarded-For——同一个 peer 每次换一个伪造的
    转发地址，就能永远不被限流（N165 探针实测连发 40 次全部 200）。"""
    monkeypatch.setenv("KANBUN_TRUSTED_PROXIES", "10.0.0.0/8")
    c = clients(IP_A)                                  # 203.0.113.10 不在 10.0.0.0/8 内

    codes = [_post_ocr(c, {"x-forwarded-for": "198.51.100.%d" % (i + 1)}).status_code
             for i in range(LIMIT)]
    assert codes == [200] * LIMIT

    r = _post_ocr(c, {"x-forwarded-for": "198.51.100.99"})
    assert r.status_code == 429, "非代理 peer 靠伪造 X-Forwarded-For 换了身份，绕过了限流"
    assert r.json() == RATE_LIMITED
    assert len(stub_engine.sizes) == LIMIT


def test_get_client_ip_ignores_forwarded_header_from_untrusted_peer(monkeypatch):
    """回归：auth.get_client_ip 只有在 peer 落进 KANBUN_TRUSTED_PROXIES 时才读转发头
    （docstring、docs/auth_quota_design.md §配额、N162 报告都是这么写的，代码此前漏判）。"""
    monkeypatch.setenv("KANBUN_TRUSTED_PROXIES", "10.0.0.0/8")
    req = mock.Mock()
    req.headers = {"x-forwarded-for": "198.51.100.7"}

    req.client.host = "203.0.113.9"                    # IP 字面量，但不在可信网段
    assert auth.get_client_ip(req) == "203.0.113.9"

    req.client.host = "testclient"                     # 根本不是 IP：同样不可信
    assert auth.get_client_ip(req) == "testclient"

    req.client.host = PROXY                            # 可信代理：照常取转发头
    assert auth.get_client_ip(req) == "198.51.100.7"


# ---------------------------------------------------------------------------
# 7-11. async 上传边界
# ---------------------------------------------------------------------------

def test_async_batch_exactly_20mb_is_accepted(clients, stub_engine):
    c = clients(IP_A)
    r = c.post("/api/ocr/batch/async",
               files=[("files", ("exact.png", _fake_png(MB20), "image/png"))])
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"job_id", "total", "status"}
    assert body["status"] == "queued" and body["total"] == 1

    _join_job(body["job_id"])
    final = c.get(_job_url(body["job_id"])).json()
    assert final["status"] == "done"
    assert [x["status"] for x in final["results"]] == ["ok"]
    assert stub_engine.sizes == [MB20], "20MB 应原样到达引擎，一字节不少"


def test_async_batch_20mb_plus_one_byte_is_rejected(clients, stub_engine):
    c = clients(IP_A)
    n_jobs = len(m._JOBS)
    r = c.post("/api/ocr/batch/async",
               files=[("files", ("over.png", _fake_png(MB20 + 1), "image/png"))])
    assert r.status_code == 413
    assert r.json() == {"detail": "文件 over.png 超过 20MB 限制"}
    assert len(m._JOBS) == n_jobs, "超限不应建作业"
    assert stub_engine.sizes == [], "超限文件不应到达引擎"


def test_async_batch_oversize_file_after_valid_one_rejects_whole_request(clients, stub_engine):
    """每个文件都查，不是只查第一个；只要有一个超限，整请求拒绝，前面的合格文件也不处理。"""
    c = clients(IP_A)
    n_jobs = len(m._JOBS)
    r = _submit_async(c, [("ok0.png", 16), ("big1.png", MB20 + 1)])
    assert r.status_code == 413
    assert r.json() == {"detail": "文件 big1.png 超过 20MB 限制"}
    assert len(m._JOBS) == n_jobs
    assert stub_engine.sizes == []


def test_async_batch_exactly_20_files_is_accepted(clients, stub_engine):
    c = clients(IP_A)
    names = ["p%02d.png" % i for i in range(20)]
    sizes = [16 + i for i in range(20)]
    r = _submit_async(c, list(zip(names, sizes)))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "queued" and body["total"] == 20

    _join_job(body["job_id"])
    final = c.get(_job_url(body["job_id"])).json()
    assert final["status"] == "done"
    assert final["done"] == 20 and final["total"] == 20
    assert [x["file"] for x in final["results"]] == names, "结果顺序应与上传一致"
    assert [x["status"] for x in final["results"]] == ["ok"] * 20
    assert stub_engine.sizes == sizes, "20 个文件应逐个到达引擎"


def test_async_batch_21_files_is_rejected(clients, stub_engine):
    c = clients(IP_A)
    n_jobs = len(m._JOBS)
    r = _submit_async(c, [("p%02d.png" % i, 16) for i in range(21)])
    assert r.status_code == 400
    assert r.json() == {"detail": "批量 OCR 最多 20 张图片"}
    assert len(m._JOBS) == n_jobs, "超张数不应建作业"
    assert stub_engine.sizes == []


# ---------------------------------------------------------------------------
# 12. async job owner 隔离（真实提交路径）
# ---------------------------------------------------------------------------

def test_async_job_owner_isolation_end_to_end(clients, monkeypatch):
    """走真实提交路径：owner 在建作业时记下；非 owner 查询/取消一律 404「job 不存在」，
    取消也不生效（与 N162 的 _check_job_owner 行为一致）。

    桩引擎卡在一个 Event 上：测试放行之前作业一直是 running，这样能验证
    「非 owner 的取消没有把别人的作业取消掉」。用 Event 同步，不靠 sleep。
    """
    entered, gate = threading.Event(), threading.Event()

    class _GatedEngine:
        def recognize_bytes(self, data, order=None, progress_cb=None):
            entered.set()
            gate.wait(30)
            return {"text": "白文", "lines": ["白文"], "line_count": 1,
                    "junk_filtered": 0, "order": "cluster", "elapsed_sec": 0.0}

    monkeypatch.setattr(m, "get_engine", _GatedEngine)
    monkeypatch.setattr(m, "is_available", lambda: True)

    owner, other = clients(IP_A), clients(IP_B)
    r = _submit_async(owner, [("mine.png", 16)])
    assert r.status_code == 200, r.text
    url = _job_url(r.json()["job_id"])
    try:
        assert entered.wait(30), "作业没有进入识别阶段"
        assert owner.get(url).json()["status"] == "running"

        seen = other.get(url)
        assert seen.status_code == 404
        assert seen.json() == {"detail": "job 不存在"}

        cancel = other.post(url + "/cancel")
        assert cancel.status_code == 404
        assert cancel.json() == {"detail": "job 不存在"}

        assert owner.get(url).json()["status"] == "running", "非 owner 的取消不应生效"
    finally:
        gate.set()
    _join_job(r.json()["job_id"])

    final = owner.get(url)
    assert final.status_code == 200
    assert final.json()["status"] == "done"
    assert [x["status"] for x in final.json()["results"]] == ["ok"]
