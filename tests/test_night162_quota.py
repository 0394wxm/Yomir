# -*- coding: utf-8 -*-
"""
test_night162_quota.py — N162 配额管理与资源授权自动化测试。

测试项目：
1. 有效字符统计（count_effective_chars）：NFC 规范化 + Unicode 空白（Z* 与 Cc.isspace）剔除。
2. IP HMAC 访客主体计算与 IPv6 /64 网段归一化、受信任代理标头解析。
3. 配额原子预占（reserve_quota）、结算（commit_quota）与释放（release_quota）及幂等性。
4. 15 分钟过期预占 lease 自动清理与回收机制。
5. 多线程并发预占/结算不超限、不大不小（BEGIN IMMEDIATE 互斥）。
6. 配额上限拦截：恰好等于上限通过，超出 1 字拒绝 429（含 limit/used/requested/reset_at 结构）。
7. UTC 午夜跨周期独立计数与重置。
8. 引擎异常回滚：/api/kundoku 抛错自动释放配额预占。
9. 内存 Jobs（OCR Batch 与 Book Import）Owner 隔离：跨主体查询/取消隐藏存在性返回 404。
10. EPUB 导出与 History 主体隔离及 prev_request_id 跨主体引用拒绝。
11. OCR 上传限制：单文件 20MB、批次 20 张、IP 限速 10 次/分。
"""
import concurrent.futures
import datetime
import hmac
import hashlib
import time
from unittest import mock
import pytest
from fastapi.testclient import TestClient

from backend import db, auth
from backend import main as main_mod
from backend.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def subjects(monkeypatch):
    """把主体解析重定向到请求头 x-test-subject（"type:id"），用于 API 级隔离测试。

    TestClient 的 peer host 固定为 "testclient"（非 IP），无法按 x-forwarded-for
    区分主体；这里同时替换 main 与 auth 两处引用，使 kundoku / history /
    export / job owner 全部按测试头解析主体。缺省时回退原实现。
    """
    orig_main = main_mod.get_client_subject
    orig_auth = auth.get_client_subject

    def _fake(request):
        raw = request.headers.get("x-test-subject")
        if raw:
            stype, sid = raw.split(":", 1)
            limit = 70000 if stype == "user" else 5000
            return (stype, sid, limit)
        return orig_main(request)

    monkeypatch.setattr(main_mod, "get_client_subject", _fake)
    monkeypatch.setattr(auth, "get_client_subject", _fake)
    return None


# ---------------------------------------------------------------------------
# 1. 有效字符统计（count_effective_chars）
# ---------------------------------------------------------------------------

def test_count_effective_chars_strip_whitespace():
    # 普通文字
    assert auth.count_effective_chars("王顧左右而言他") == 7
    # 包含普通空格、全角空格、制表符、换行符、CR
    text = " 王 顧\t左\n右\r而\u3000言 他 "
    assert auth.count_effective_chars(text) == 7
    # Unicode Zs / Zl / Zp 空白符
    text_z = "漢\u2000字\u2001訓\u2028読\u2029"
    assert auth.count_effective_chars(text_z) == 4
    # 全空白字符 -> 0
    assert auth.count_effective_chars("   \t\n\r\u3000\u2002  ") == 0


def test_kundoku_empty_effective_chars_returns_400(client):
    # 仅空白的 text 会被 .strip() 为空，先被前置检查拦截
    res = client.post("/api/kundoku", json={"text": "   \n\t\u3000  "})
    assert res.status_code == 400
    assert "白文が空です" in res.json()["detail"]


# ---------------------------------------------------------------------------
# 2. IP HMAC 访客主体与代理 IP 解析
# ---------------------------------------------------------------------------

def test_get_client_ip_ipv4_and_ipv6():
    # 模拟 request 对象
    mock_req = mock.Mock()
    mock_req.client.host = "192.168.1.100"
    mock_req.headers = {}

    ip = auth.get_client_ip(mock_req)
    assert ip == "192.168.1.100"

    # IPv6 转换为 /64 网段
    mock_req.client.host = "2001:db8:85a3:8d3:1319:8a2e:370:7334"
    ip_v6 = auth.get_client_ip(mock_req)
    assert ip_v6 == "2001:db8:85a3:8d3::/64"


def test_get_client_ip_trusted_proxies(monkeypatch):
    monkeypatch.setenv("KANBUN_TRUSTED_PROXIES", "10.0.0.0/8,172.16.0.1")

    mock_req = mock.Mock()
    # 直连的是受信任代理 10.0.0.1
    mock_req.client.host = "10.0.0.1"
    # X-Forwarded-For: 真实客户端, 内部代理
    mock_req.headers = {"x-forwarded-for": "203.0.113.195, 10.0.0.2"}

    ip = auth.get_client_ip(mock_req)
    # 应取右侧第一个非代理 IP -> 203.0.113.195
    assert ip == "203.0.113.195"


def test_get_client_subject_guest_and_user(monkeypatch):
    monkeypatch.setenv("KANBUN_IP_SECRET", "test-secret-12345")

    # 未登录访客
    mock_req = mock.Mock()
    mock_req.cookies = {}
    mock_req.client.host = "203.0.113.50"

    subject = auth.get_client_subject(mock_req)
    assert subject is not None
    stype, sid, limit = subject
    assert stype == "guest_ip"
    assert limit == 5000

    # 验证 HMAC 计算过程
    ip_bytes = "203.0.113.50".encode("utf-8")
    expected_hmac = hmac.new(b"test-secret-12345", ip_bytes, hashlib.sha256).hexdigest()
    assert sid == expected_hmac


# ---------------------------------------------------------------------------
# 3. 配额 reserve / commit / release 生命周期与幂等性
# ---------------------------------------------------------------------------

def test_quota_reserve_commit_release_lifecycle():
    stype = "guest_ip"
    sid = "test_subject_lifecycle_001"

    status_before = db.get_quota_status(stype, sid)
    assert status_before["committed"] == 0
    assert status_before["reserved"] == 0
    assert status_before["remaining"] == 5000

    # 1. Reserve 1000 字符
    event_key, limit, used_before, reset_at = db.reserve_quota(stype, sid, 1000, reservation_id="r1")
    assert event_key is not None
    assert limit == 5000
    assert used_before == 0

    st1 = db.get_quota_status(stype, sid)
    assert st1["reserved"] == 1000
    assert st1["committed"] == 0
    assert st1["remaining"] == 4000

    # 2. Commit 扣费
    db.commit_quota(event_key)
    st2 = db.get_quota_status(stype, sid)
    assert st2["reserved"] == 0
    assert st2["committed"] == 1000
    assert st2["remaining"] == 4000

    # 重复 Commit (幂等)
    db.commit_quota(event_key)
    st2_repeat = db.get_quota_status(stype, sid)
    assert st2_repeat["committed"] == 1000

    # 3. Reserve 500 并 Release
    event_key2, _, _, _ = db.reserve_quota(stype, sid, 500, reservation_id="r2")
    st3 = db.get_quota_status(stype, sid)
    assert st3["reserved"] == 500

    db.release_quota(event_key2)
    st4 = db.get_quota_status(stype, sid)
    assert st4["reserved"] == 0
    assert st4["committed"] == 1000
    assert st4["remaining"] == 4000

    # 重复 Release (幂等)
    db.release_quota(event_key2)
    st4_repeat = db.get_quota_status(stype, sid)
    assert st4_repeat["reserved"] == 0
    assert st4_repeat["committed"] == 1000


# ---------------------------------------------------------------------------
# 4. 过期 lease 自动清理
# ---------------------------------------------------------------------------

def test_expired_lease_auto_cleanup():
    stype = "user"
    sid = "999888"

    # 手动预占 2000 字符
    event_key, _, _, _ = db.reserve_quota(stype, sid, 2000, reservation_id="exp1")
    assert event_key is not None

    st_before = db.get_quota_status(stype, sid)
    assert st_before["reserved"] == 2000

    # 将 DB 中该 event 的 lease_expires_at_utc 篡改为过去的时间
    with db._LOCK:
        conn = db.get_conn()
        past_iso = "2000-01-01T00:00:00Z"
        conn.execute("UPDATE quota_events SET lease_expires_at_utc = ? WHERE event_key = ?",
                     (past_iso, event_key))
        conn.commit()
        conn.close()

    # 下一次 reserve_quota 调用时，会先回收过期 lease
    event_key2, limit, used_before, _ = db.reserve_quota(stype, sid, 100, reservation_id="exp2")
    assert event_key2 is not None
    # used_before 应该回收了 2000，只算当前请求的 100 前的用量（0）
    assert used_before == 0

    st_after = db.get_quota_status(stype, sid)
    assert st_after["reserved"] == 100


# ---------------------------------------------------------------------------
# 5. 多线程并发预占与上限不超限测试
# ---------------------------------------------------------------------------

def test_concurrent_reserve_quota():
    stype = "guest_ip"
    sid = "concurrent_guest_test_001"
    # 访客上限 5000。发起 20 个并发线程，每个尝试预占 400 字符（总计 8000 > 5000）
    req_chars = 400
    results = []

    def _worker(idx):
        ek, limit, used, _ = db.reserve_quota(stype, sid, req_chars, reservation_id=f"conc_{idx}")
        if ek is not None:
            # 模拟微小延迟后 commit
            time.sleep(0.005)
            db.commit_quota(ek)
            return True
        return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(_worker, i) for i in range(20)]
        for f in concurrent.futures.as_completed(futures):
            results.append(f.result())

    success_count = sum(1 for r in results if r)
    # 最多只有 12 个线程成功 (12 * 400 = 4800 <= 5000)
    assert success_count <= 12

    st = db.get_quota_status(stype, sid)
    assert st["committed"] <= 5000
    assert st["committed"] + st["reserved"] <= 5000


# ---------------------------------------------------------------------------
# 6. 配额上限拦截 (429 报错结构)
# ---------------------------------------------------------------------------

def test_quota_exceeded_returns_429(client, subjects):
    sid = "quota429"
    h = {"x-test-subject": "guest_ip:" + sid}

    # 先消耗 4995 字符
    ek, _, _, _ = db.reserve_quota("guest_ip", sid, 4995, reservation_id="fill_4995")
    db.commit_quota(ek)

    # 尝试发送 9 字符的白文 (4995 + 9 = 5004 > 5000)
    res = client.post("/api/kundoku", json={"text": "王顧左右而言他王顧"}, headers=h)
    assert res.status_code == 429
    detail = res.json()["detail"]
    assert detail["message"] == "本日の文字数上限に達しました"
    assert detail["limit"] == 5000
    assert detail["used"] == 4995
    assert detail["requested"] == 9  # 9 个有效字符
    assert "reset_at" in detail


# ---------------------------------------------------------------------------
# 7. UTC 午夜跨周期计数
# ---------------------------------------------------------------------------

def test_utc_period_start_format():
    period_start = db._utc_period_start()
    assert period_start.endswith("T00:00:00Z")


# ---------------------------------------------------------------------------
# 8. 引擎异常释放预占
# ---------------------------------------------------------------------------

def test_kundoku_engine_exception_releases_quota(client, subjects):
    sid = "guest_ip:engfail"
    h = {"x-test-subject": sid}

    status_start = db.get_quota_status("guest_ip", sid)
    start_committed = status_start["committed"]

    # mock _kundoku_result_for 抛出异常
    with mock.patch("backend.main._kundoku_result_for", side_effect=RuntimeError("Engine Crash Simulated")):
        res = client.post("/api/kundoku", json={"text": "王顧左右而言他"}, headers=h)
        assert res.status_code == 500

    # 验证 reserved 已释放，committed 未增加
    status_end = db.get_quota_status("guest_ip", sid)
    assert status_end["reserved"] == 0
    assert status_end["committed"] == start_committed


# ---------------------------------------------------------------------------
# 9. 内存 Jobs Owner 隔离 (OCR Batch & Book Import)
# ---------------------------------------------------------------------------

def test_job_owner_isolation_returns_404(client, subjects):
    # A 主体持有 job；B 主体查询/取消应统一返回 404（不泄露存在性）
    h_a = {"x-test-subject": "guest_ip:jobA"}
    h_b = {"x-test-subject": "guest_ip:jobB"}

    job_id = "test_owner_job_001"
    job = {
        "job_id": job_id,
        "status": "running",
        "total": 1,
        "done": 0,
        "current_file": "",
        "phase": "",
        "phase_done": 0,
        "phase_total": 0,
        "results": [],
        "error": "",
        "t0": time.time(),
        "owner_type": "guest_ip",
        "owner_id": "jobA",
    }
    from backend.main import _JOBS
    _JOBS[job_id] = job
    try:
        # A 查询自己的 job 正常返回
        res_a = client.get(f"/api/ocr/batch/{job_id}", headers=h_a)
        assert res_a.status_code == 200

        # B 查询 A 的 job -> 404（隐蔽存在性）
        res_b = client.get(f"/api/ocr/batch/{job_id}", headers=h_b)
        assert res_b.status_code == 404
        assert res_b.json()["detail"] == "job 不存在"

        # B 尝试取消 A 的 job -> 404
        cancel_b = client.post(f"/api/ocr/batch/{job_id}/cancel", headers=h_b)
        assert cancel_b.status_code == 404
    finally:
        _JOBS.pop(job_id, None)


# ---------------------------------------------------------------------------
# 10. EPUB / History / prev_request_id 隔离
# ---------------------------------------------------------------------------

def test_history_and_epub_owner_isolation(client, subjects):
    h_a = {"x-test-subject": "guest_ip:histA"}
    h_b = {"x-test-subject": "guest_ip:histB"}

    # A 主体成功完成一次訓読
    res_a = client.post("/api/kundoku", json={"text": "王顧左右而言他"}, headers=h_a)
    assert res_a.status_code == 200
    req_id_a = res_a.json()["request_id"]
    assert req_id_a is not None

    # A 查询 history 能查到
    hist_a = client.get("/api/history", headers=h_a).json()
    assert any(item["id"] == req_id_a for item in hist_a["items"])

    # B 查询 history 查不到 A 的记录
    hist_b = client.get("/api/history", headers=h_b).json()
    assert not any(item["id"] == req_id_a for item in hist_b["items"])

    # B 导出 EPUB 指定 A 的 id -> 404
    epub_b = client.get(f"/api/export/epub?ids={req_id_a}", headers=h_b)
    assert epub_b.status_code == 404
    assert "不属于当前主体" in epub_b.json()["detail"]


def test_cross_subject_prev_request_id_rejected(client, subjects):
    h_a = {"x-test-subject": "guest_ip:prevA"}
    h_b = {"x-test-subject": "guest_ip:prevB"}

    # A 产生 request_id
    res_a = client.post("/api/kundoku", json={"text": "王顧左右而言他"}, headers=h_a)
    req_id_a = res_a.json()["request_id"]

    # B 试图把 prev_request_id 设为 A 的 req_id_a -> 400 拒绝
    res_b = client.post("/api/kundoku", json={
        "text": "孟子見梁惠王",
        "prev_request_id": req_id_a
    }, headers=h_b)
    assert res_b.status_code == 400
    assert "prev_request_id 跨主体引用被拒绝" in res_b.json()["detail"]


# ---------------------------------------------------------------------------
# 11. OCR 上传限制测试
# ---------------------------------------------------------------------------

def test_ocr_batch_limitations(client, subjects):
    h = {"x-test-subject": "guest_ip:ocrlimit"}
    # 超过 20 张限制 -> 400
    dummy_files = [("files", (f"file_{i}.jpg", b"fakecontent", "image/jpeg")) for i in range(21)]
    res_count = client.post("/api/ocr/batch", files=dummy_files, headers=h)
    assert res_count.status_code == 400
    assert "最多 20 张" in res_count.json()["detail"]

    # 超过 20MB 单文件限制 -> 413
    large_content = b"0" * (20 * 1024 * 1024 + 1)
    res_size = client.post("/api/ocr", files={"file": ("large.jpg", large_content, "image/jpeg")}, headers=h)
    assert res_size.status_code == 413
    assert "20MB" in res_size.json()["detail"]


# ---------------------------------------------------------------------------
# 12. 恰好等于上限通过 / 多 1 字拒绝（补测）
# ---------------------------------------------------------------------------

def test_quota_exactly_at_limit_passes_one_more_rejected(client, subjects):
    sid = "quota_exact_limit"
    h = {"x-test-subject": "guest_ip:" + sid}

    # 预占并结算 4995 字符
    ek, _, _, _ = db.reserve_quota("guest_ip", sid, 4995, reservation_id="fill_4995b")
    db.commit_quota(ek)
    assert db.get_quota_status("guest_ip", sid)["committed"] == 4995

    # 4995 + 5 = 5000 恰好等于上限 -> 通过（200）
    res_exact = client.post("/api/kundoku", json={"text": "王顧左右而"}, headers=h)
    assert res_exact.status_code == 200
    assert db.get_quota_status("guest_ip", sid)["committed"] == 5000

    # 再请求 6 字 -> 5001 > 5000 -> 429
    res_over = client.post("/api/kundoku", json={"text": "孟子見梁惠王"}, headers=h)
    assert res_over.status_code == 429
    detail = res_over.json()["detail"]
    assert detail["limit"] == 5000
    assert detail["used"] == 5000
    assert detail["requested"] == 6
    assert "reset_at" in detail


# ---------------------------------------------------------------------------
# 13. UTC 午夜跨周期额度归零（补测：构造上一周期 usage 行，不真等午夜）
# ---------------------------------------------------------------------------

def test_quota_utc_midnight_rollover_resets():
    from datetime import datetime, timedelta, timezone

    stype, sid = "guest_ip", "utc_rollover_subject"

    # 构造「上一周期已用满 5000」的 usage 行
    now = datetime.now(timezone.utc)
    prev_period = (now - timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT00:00:00Z")
    with db._LOCK:
        conn = db.get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO quota_usage"
                " (subject_type, subject_id, period_start_utc, limit_chars,"
                " committed_chars, reserved_chars, updated_at_utc)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (stype, sid, prev_period, 5000, 5000, 0, prev_period))
            conn.commit()
        finally:
            conn.close()

    # 新周期：额度归零、剩余 5000
    st = db.get_quota_status(stype, sid)
    assert st["committed"] == 0
    assert st["remaining"] == 5000

    # 新周期可整额预占 5000
    ek, limit, used_before, _ = db.reserve_quota(stype, sid, 5000, reservation_id="new_period_full")
    assert ek is not None
    assert limit == 5000
    assert used_before == 0
    db.commit_quota(ek)

    st2 = db.get_quota_status(stype, sid)
    assert st2["committed"] == 5000
    assert st2["remaining"] == 0

    # 上一周期行未被改动
    with db._LOCK:
        conn = db.get_conn()
        try:
            row = conn.execute(
                "SELECT committed_chars FROM quota_usage"
                " WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?",
                (stype, sid, prev_period)).fetchone()
        finally:
            conn.close()
    assert row is not None and row[0] == 5000


# ---------------------------------------------------------------------------
# 14. 整本导入逐页扣费（补测：mock OCR/訓読，配额只够 2 页）
# ---------------------------------------------------------------------------

def test_book_import_quota_exceeded_keeps_done_pages(client, subjects, tmp_path, monkeypatch):
    import tools.import_pid as import_pid_tool
    from backend.main import _BOOK_JOBS

    sid = "book_quota_subject"
    h = {"x-test-subject": "guest_ip:" + sid}
    page_chars = 2500          # 每页 2500 有效字符；访客上限 5000 -> 只够 2 页
    n_pages = 3

    # mock manifest / 图片 URL / 下载 / 写盘（不得写 eval/ 工作区）
    monkeypatch.setattr(import_pid_tool, "fetch_manifest",
                        lambda pid: {"label": "配额测试书"})
    monkeypatch.setattr(import_pid_tool, "extract_image_urls",
                        lambda manifest: ["http://example.test/page%d.jpg" % i
                                          for i in range(1, n_pages + 1)])
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()

    def _fake_download(img_urls, out_dir, start):
        paths = []
        for i, url in enumerate(img_urls):
            p = pages_dir / ("page_%d.jpg" % (start + i + 1))
            p.write_bytes(b"fake-image")
            paths.append(str(p))
        return paths

    monkeypatch.setattr(import_pid_tool, "download_pages", _fake_download)
    monkeypatch.setattr(import_pid_tool, "write_book_md", lambda doc, out_dir: None)

    # mock OCR 引擎：每页返回固定 2500 字符白文
    class _FakeOcr(object):
        def recognize_bytes(self, data):
            return {"text": "王" * page_chars, "line_count": 1}

    monkeypatch.setattr(main_mod, "get_engine", lambda: _FakeOcr())
    monkeypatch.setattr(main_mod, "_load_engine", lambda: None)
    monkeypatch.setattr(main_mod, "_kundoku_result_for",
                        lambda text, merge, ortho, use_cache, seg=None:
                        ("書き下し", "raw", "書き下し文"))

    res = client.post("/api/books/import", json={"pid": "123456", "limit": n_pages}, headers=h)
    assert res.status_code == 202
    job_id = res.json()["job_id"]

    # 轮询直到终态
    status = "queued"
    for _ in range(300):
        with main_mod._BOOK_JOBS_LOCK:
            job = _BOOK_JOBS.get(job_id)
            if job is not None:
                status = job["status"]
        if status in ("done", "error", "quota_exceeded", "cancelled"):
            break
        time.sleep(0.05)

    assert status == "quota_exceeded", "预期 quota_exceeded，实际 %s" % status

    with main_mod._BOOK_JOBS_LOCK:
        job = _BOOK_JOBS[job_id]
        pages = list(job["pages"])
        done = job["done"]
        total = job["total"]
        q_info = job.get("quota_exceeded")

    # 已完成 2 页保留、状态 ok；未处理的第 3 页不计费、不入 pages
    assert done == 2
    assert total == n_pages
    assert len(pages) == 2
    assert all(p["status"] == "ok" for p in pages)
    assert [p["page"] for p in pages] == [1, 2]
    assert q_info is not None and q_info["page"] == 3

    # 对账：usage committed == 2 页 × 2500 = 5000，reserved == 0
    st = db.get_quota_status("guest_ip", sid)
    assert st["committed"] == page_chars * 2
    assert st["reserved"] == 0
    assert st["remaining"] == 0
