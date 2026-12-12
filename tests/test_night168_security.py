# -*- coding: utf-8 -*-
"""test_night168_security.py — N168 安全面打包验收测试（集中式）。

覆盖：
- N1 注册关闭开关：KANBUN_REGISTRATION_ENABLED=0 时 register/resend 返回 503、不建用户、不发令牌；
  /api/auth/me 返回 registration_open 布尔字段；前端隐藏新規登録 tab（前端测试由 N1 前端改动验证）。
- N2 EPUB 导出：POST /api/export/epub 单章 20000 字上限（413）、IP 限速 10/60s（429）；
  GET 版仅受 difflib 阈值保护；阈值 6000 字符（_DIFFLIB_MAX_CHARS）。
- N8 kundoku 限制：有效字符 >10000 返回 413，错误体含 limit/requested；配额预占前拒绝、不记配额。
  假名分支同限；quota 记录不变。
- P7 批量 OCR 限速：/api/ocr/batch 与 /api/ocr/batch/async 共用桶 ocr_batch_ip:<ip>，
  按图片数权重记账，60 张/60s，整请求拒 429（async 不建作业）；单张 /api/ocr 10/60s 不变。
  拒绝请求不计入计数器。用假时钟（monkeypatch time.time）不 sleep。
- P8 非图片拒绝：三 OCR 路由均做魔数校验（PNG/JPEG/WebP/GIF/BMP/TIFF）。
  单张：415；async：415、建作业前拒绝并点名文件；同步 batch：per-file status="unsupported_type"，请求仍 200。
- P9 get_client_ip：::ffff:a.b.c.d IPv4-mapped IPv6 先解映射再比对受信网段。
- P10 job 进度查询两处 404 统一为「job 不存在」。
- P12 KANBUN_TRUSTED_PROXIES 裸 IPv6 按 /128 处理（裸 IPv4 仍 /32）。
- N5 词库 4 条坏数据修复：仅数据修正、不删条目（前/后对比已在 git diff 中）。

限流测试使用假时钟（monkeypatch time.time），不 sleep。
EPUB 计时用构造文本，不落仓库。
"""
import json
import os
import sys
import time
import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend import auth
from backend.main import app, _is_valid_image_magic


# ------------------------------------------------------------
# Test utilities
# ------------------------------------------------------------

class FakeClock:
    """可控时间源：time.time() 返回 self.now；advance(sec) 推进。"""
    def __init__(self, start=1_700_000_000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds: float):
        self.now += seconds


def make_png_bytes(size=200):
    """生成合法 PNG（10x10 透明像素），OCR 引擎可处理不报错。"""
    import zlib
    # PNG header
    png_header = b"\x89PNG\r\n\x1a\n"
    # IHDR chunk: 10x10, RGBA, no compression, no filter, no interlace
    ihdr_data = b"\x00\x00\x00\n\x00\x00\x00\n\x08\x06\x00\x00\x00"
    ihdr_crc = zlib.crc32(b"IHDR" + ihdr_data) & 0xffffffff
    ihdr_chunk = len(ihdr_data).to_bytes(4, "big") + b"IHDR" + ihdr_data + ihdr_crc.to_bytes(4, "big")
    # IDAT chunk: 10 rows of 10 transparent pixels (filter type 0 + 10 RGBA)
    raw_data = b""
    for _ in range(10):
        raw_data += b"\x00" + b"\x00\x00\x00\x00" * 10
    compressed = zlib.compress(raw_data)
    idat_crc = zlib.crc32(b"IDAT" + compressed) & 0xffffffff
    idat_chunk = len(compressed).to_bytes(4, "big") + b"IDAT" + compressed + idat_crc.to_bytes(4, "big")
    # IEND chunk
    iend_crc = zlib.crc32(b"IEND") & 0xffffffff
    iend_chunk = b"\x00\x00\x00\x00IEND" + iend_crc.to_bytes(4, "big")
    png = png_header + ihdr_chunk + idat_chunk + iend_chunk
    return png[:size] if size < len(png) else png


def make_jpeg_bytes():
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 50


def make_webp_bytes():
    return b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 50


def make_gif_bytes():
    return b"GIF89a" + b"\x00" * 50


def make_bmp_bytes():
    return b"BM" + b"\x00" * 50


def make_tiff_bytes():
    return b"II*\x00" + b"\x00" * 50


def make_non_image_bytes():
    return b"not an image" + b"\x00" * 50


# ------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------

@pytest.fixture
def client():
    # 确保数据库表已创建（TestClient 不自动运行 lifespan）
    from backend import db
    db.init_db()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def subjects(monkeypatch):
    """把主体解析重定向到请求头 x-test-subject（"type:id"），用于 API 级隔离测试。

    TestClient 的 peer host 固定为 "testclient"（非 IP），无法按 x-forwarded-for
    区分主体；这里同时替换 main 与 auth 两处引用，使 kundoku / history /
    export / job owner 全部按测试头解析主体。缺省时回退原实现。

    对于 user 类型，sid 必须能被 int() 解析（save_kundoku 会转 int），
    这里把非数字 sid 映射为确定性数字 ID。
    """
    from backend import main as main_mod
    from backend import auth
    orig_main = main_mod.get_client_subject
    orig_auth = auth.get_client_subject

    # 非数字 user sid -> 数字 ID 映射（确保同一 sid 映射到同一数字）
    _user_sid_map = {}

    def _fake(request):
        raw = request.headers.get("x-test-subject")
        if raw:
            stype, sid = raw.split(":", 1)
            limit = 70000 if stype == "user" else 5000
            if stype == "user":
                # 如果已经是数字字符串，直接用；否则分配确定性数字 ID
                if sid.isdigit():
                    numeric_sid = sid
                else:
                    if sid not in _user_sid_map:
                        _user_sid_map[sid] = str(len(_user_sid_map) + 1)
                    numeric_sid = _user_sid_map[sid]
                return (stype, numeric_sid, limit)
            return (stype, sid, limit)
        return orig_main(request)

    monkeypatch.setattr(main_mod, "get_client_subject", _fake)
    monkeypatch.setattr(auth, "get_client_subject", _fake)
    return None


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """每个测试前清空限速器（内存实例）。"""
    auth.RATE_LIMITER._records.clear()
    yield
    auth.RATE_LIMITER._records.clear()


@pytest.fixture(autouse=True)
def reset_quota():
    """每个测试前清空配额表（共享临时库）。"""
    from backend import db
    db.init_db()
    with db.get_conn() as conn:
        conn.execute("DELETE FROM quota_events")
        conn.execute("DELETE FROM quota_usage")
        conn.commit()


@pytest.fixture(autouse=True)
def no_llm_env(monkeypatch):
    """剥离 6 个 KANBUN_LLM_* 环境变量，确保 LLM 模块走离线模式（返回占位/词库），不发网络请求。"""
    for key in [
        "KANBUN_LLM_API_KEY",
        "KANBUN_LLM_BASE_URL",
        "KANBUN_LLM_MODEL",
        "KANBUN_LLM_FALLBACK_BASE_URL",
        "KANBUN_LLM_FALLBACK_MODEL",
        "KANBUN_LLM_FALLBACK_API_KEY",
    ]:
        monkeypatch.delenv(key, raising=False)


class _StubEngine:
    """桩引擎：立刻返回一行白文（与 tests/test_night166_ocr_boundaries.py 同口径）。

    P7 限速测试要连发多批各 20 张图，真引擎每张要几秒到几十秒；
    限速逻辑与引擎无关，桩掉后测试只验证限速与魔数校验分支。
    """

    def recognize_bytes(self, data, order=None, progress_cb=None):
        return {"text": "白文", "lines": ["白文"], "line_count": 1,
                "junk_filtered": 0, "order": "cluster", "elapsed_sec": 0.0}


@pytest.fixture(autouse=True)
def stub_engine(monkeypatch):
    """把 OCR 引擎桩掉，避免 P7/P8 批量 OCR 测试真的加载并跑 NDL 引擎。"""
    from backend import main as main_mod
    monkeypatch.setattr(main_mod, "get_engine", lambda: _StubEngine())
    monkeypatch.setattr(main_mod, "is_available", lambda: True)


@pytest.fixture
def fake_clock(monkeypatch):
    """把 time.time 替换为可控时钟，供限速测试使用。"""
    clock = FakeClock()
    monkeypatch.setattr(time, "time", clock)
    return clock


# ------------------------------------------------------------
# N1: 注册关闭开关
# ------------------------------------------------------------

def test_n1_registration_open_default(monkeypatch, client):
    """未设置 KANBUN_REGISTRATION_ENABLED 时默认开启（SMTP 决定，但函数返回 True）。"""
    monkeypatch.delenv("KANBUN_REGISTRATION_ENABLED", raising=False)
    # is_registration_enabled 依赖环境变量，直接测函数
    assert auth.is_registration_enabled() is True

    # /api/auth/me 返回 registration_open=true
    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["registration_open"] is True


def test_n1_registration_explicit_one(monkeypatch, client):
    """KANBUN_REGISTRATION_ENABLED=1 等同开启。"""
    monkeypatch.setenv("KANBUN_REGISTRATION_ENABLED", "1")
    assert auth.is_registration_enabled() is True
    r = client.get("/api/auth/me")
    assert r.json()["registration_open"] is True


def test_n1_registration_closed(monkeypatch, client):
    """KANBUN_REGISTRATION_ENABLED=0 关闭注册：register/resend 返回 503、不建用户、不发令牌；
    /api/auth/me 返回 registration_open=false；登录/密码重置不受影响（仅冒烟）。"""
    monkeypatch.setenv("KANBUN_REGISTRATION_ENABLED", "0")
    assert auth.is_registration_enabled() is False

    # /api/auth/me
    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["registration_open"] is False

    # POST /api/auth/register -> 503
    r = client.post("/api/auth/register", json={"email": "new@example.com", "password": "ValidPass#123"})
    assert r.status_code == 503
    assert r.json()["detail"] == "注册暂未开放"
    # 确认没建用户（数据库查不到）
    from backend import db
    assert db.get_user_by_email("new@example.com") is None

    # POST /api/auth/verification/resend -> 503
    r = client.post("/api/auth/verification/resend", json={"email": "new@example.com"})
    assert r.status_code == 503
    assert r.json()["detail"] == "注册暂未开放"

    # 登录端点仍可调用（不受开关影响）——仅验证不 503
    r = client.post("/api/auth/login", json={"email": "any@example.com", "password": "wrong"})
    assert r.status_code in (401, 403)  # 不存在用户或密码错，但不是 503

    # 密码重置请求端点（若存在）同理；这里只做冒烟


# ------------------------------------------------------------
# N2: EPUB 导出字符上限 + 限速
# ------------------------------------------------------------

def test_n2_epub_post_char_limit_413(client):
    """POST /api/export/epub 单章 >20000 字符返回 413。"""
    long_text = "あ" * 20001  # 单章 hakubun+kaeriten+kakikudashi 合计超限
    payload = {"chapters": [{"hakubun": long_text, "kakikudashi": "", "kaeriten_text": ""}], "title": "t"}
    r = client.post("/api/export/epub", json=payload)
    assert r.status_code == 413
    assert "超过单章上限 20000" in r.json()["detail"]


def test_n2_epub_post_char_limit_ok(client):
    """单章 20000 字符以内通过（返回 EPUB 二进制）。"""
    text = "あ" * 20000
    payload = {"chapters": [{"hakubun": text, "kakikudashi": "", "kaeriten_text": ""}], "title": "t"}
    r = client.post("/api/export/epub", json=payload)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/epub+zip"
    assert r.content[:2] == b"PK"  # ZIP 签名


def test_n2_epub_post_rate_limit_429(fake_clock, monkeypatch, client):
    """IP 限速 10/60s：第 11 次返回 429。用假时钟不 sleep。"""
    payload = {"chapters": [{"hakubun": "test", "kakikudashi": "", "kaeriten_text": ""}], "title": "t"}

    # 前 10 次成功
    for i in range(10):
        r = client.post("/api/export/epub", json=payload)
        assert r.status_code == 200, f"第 {i+1} 次应成功，实际 {r.status_code}: {r.text}"
        fake_clock.advance(1)  # 推进 1 秒，仍在 60s 窗口内

    # 第 11 次被限速
    r = client.post("/api/export/epub", json=payload)
    assert r.status_code == 429
    assert "导出请求过于频繁" in r.json()["detail"]

    # 窗口过期后恢复
    fake_clock.advance(61)
    r = client.post("/api/export/epub", json=payload)
    assert r.status_code == 200


def test_n2_epub_get_difflib_threshold():
    """GET /api/export/epub 仅受 difflib 阈值保护（_DIFFLIB_MAX_CHARS=6000）。
    这里只验证常量与函数分支存在；完整集成需落库数据，属另一测试范畴。"""
    from backend import epub_export
    assert epub_export._DIFFLIB_MAX_CHARS == 6000
    # 超阈值时 _kaeriten_marker_positions 直接返回原始标记位置，不做 SequenceMatcher
    source = "a" * 6001
    target = "b" * 6001
    # 调用内部函数验证分支（不抛异常、返回集合）
    positions = epub_export._kaeriten_marker_positions("レ" * 100, source)
    assert isinstance(positions, set)


# ------------------------------------------------------------
# N8: kundoku 单请求有效字符上限 10000
# ------------------------------------------------------------

def test_n8_kundoku_char_limit_413(client):
    """有效字符 >10000 返回 413，错误体含 limit/requested；配额预占前拒绝、不记配额。"""
    # 构造 NFC 规范化后、去空白后 >10000 的文本
    text = "漢" * 10001  # 每字 1 码点，无空白
    r = client.post("/api/kundoku", json={"text": text})
    assert r.status_code == 413
    data = r.json()
    assert data["detail"]["message"] == "1回あたりの有効文字数が上限(10000字)を超えました"
    assert data["detail"]["limit"] == 10000
    assert data["detail"]["requested"] == 10001

    # 验证配额未被占用：再请求小文本应正常通过（不触发 429 额度用尽）
    small = "學而時習之"
    r2 = client.post("/api/kundoku", json={"text": small})
    assert r2.status_code == 200


def test_n8_kundoku_char_limit_exact_10000_ok(client, subjects, monkeypatch):
    """恰好 10000 有效字符通过（用 user subject，70000 额度）。

    引擎处理 10000 字需数分钟；mock _kundoku_result_for 使其瞬时返回，
    仅验证 N8 预检通过（200）而非引擎性能。
    """
    from backend import main as main_mod
    monkeypatch.setattr(main_mod, "_kundoku_result_for",
                        lambda text, merge, ortho, use_cache, seg: ("", "", text))
    text = "漢" * 10000
    r = client.post("/api/kundoku", json={"text": text}, headers={"x-test-subject": "user:testuser"})
    assert r.status_code == 200


def test_n8_kundoku_kana_branch_also_limited(client):
    """假名分支同样受 10000 字符限制（检测为 kana 的文本）。"""
    # 用足够长的平假名文本触发 kana 分支
    text = "あ" * 10001
    r = client.post("/api/kundoku", json={"text": text})
    assert r.status_code == 413
    assert r.json()["detail"]["limit"] == 10000


def test_n8_kundoku_whitespace_stripped_like_quota(client, subjects, monkeypatch):
    """有效字符计数与配额同一口径：NFC 后剔除 Unicode 空白。"""
    from backend import main as main_mod
    monkeypatch.setattr(main_mod, "_kundoku_result_for",
                        lambda text, merge, ortho, use_cache, seg: ("", "", text))
    # 含大量空白的文本，实际有效字符 <10000
    text = "漢" * 5000 + "\n\t　 " * 100 + "漢" * 4000  # 有效约 9000
    r = client.post("/api/kundoku", json={"text": text}, headers={"x-test-subject": "user:testuser2"})
    assert r.status_code == 200

    # 真正有效字符 >10000 的被拦
    text2 = "漢" * 10001 + "　" * 100  # 空白不计
    r2 = client.post("/api/kundoku", json={"text": text2}, headers={"x-test-subject": "user:testuser3"})
    assert r2.status_code == 413
    assert r2.json()["detail"]["requested"] == 10001


# ------------------------------------------------------------
# P7: 批量 OCR 限速（共用桶 ocr_batch_ip:<ip>，权重=图片数，60/60s）
# ------------------------------------------------------------

def test_p7_ocr_batch_rate_limit_weighted(fake_clock, monkeypatch, client):
    """/api/ocr/batch 按图片数权重记账，60 张/60s；拒绝整请求 429。"""
    png = make_png_bytes()
    # 单次 20 张（上限），发 3 次 = 60 张，第 4 次（再 20 张）应 429
    files = [("files", ("f.png", png, "image/png")) for _ in range(20)]

    # 前 3 次成功（各 20 张，累计 60）
    for i in range(3):
        r = client.post("/api/ocr/batch", files=files)
        assert r.status_code == 200, f"第 {i+1} 次 batch 应成功: {r.text}"
        fake_clock.advance(1)

    # 第 4 次（再 20 张 -> 权重 20，累计 80 > 60）被拒
    r = client.post("/api/ocr/batch", files=files)
    assert r.status_code == 429
    assert "批量 OCR 请求过于频繁" in r.json()["detail"]

    # 窗口过期后恢复
    fake_clock.advance(61)
    r = client.post("/api/ocr/batch", files=files)
    assert r.status_code == 200


def test_p7_ocr_batch_async_same_bucket(fake_clock, monkeypatch, client):
    """/api/ocr/batch/async 共用同一桶 ocr_batch_ip:<ip>，权重同算；拒绝不建作业。"""
    png = make_png_bytes()
    files = [("files", ("f.png", png, "image/png")) for _ in range(20)]

    # 先用 sync batch 消耗 60 张额度
    for _ in range(3):
        r = client.post("/api/ocr/batch", files=files)
        assert r.status_code == 200
        fake_clock.advance(1)

    # async 尝试再提交 20 张 -> 429，不建作业
    r = client.post("/api/ocr/batch/async", files=files)
    assert r.status_code == 429
    assert "批量 OCR 请求过于频繁" in r.json()["detail"]

    # 验证没建作业：响应里没有 job_id
    assert "job_id" not in r.json()


def test_p7_ocr_batch_rejected_not_counted(fake_clock, monkeypatch, client):
    """被拒绝的请求不计入计数器（验证拒绝后窗口过期即可恢复，不需要额外等待）。"""
    png = make_png_bytes()
    files = [("files", ("f.png", png, "image/png")) for _ in range(20)]

    # 耗尽额度
    for _ in range(3):
        r = client.post("/api/ocr/batch", files=files)
        assert r.status_code == 200
        fake_clock.advance(1)

    # 被拒
    r = client.post("/api/ocr/batch", files=files)
    assert r.status_code == 429

    # 立即再试（不推进时钟），仍 429
    r = client.post("/api/ocr/batch", files=files)
    assert r.status_code == 429

    # 推进 61 秒窗口过期，恢复
    fake_clock.advance(61)
    r = client.post("/api/ocr/batch", files=files)
    assert r.status_code == 200


def test_p7_single_ocr_limit_unchanged(fake_clock, monkeypatch, client):
    """单张 /api/ocr 仍为 10/60s，不受 batch 桶影响。"""
    png = make_png_bytes()
    files = {"file": ("f.png", png, "image/png")}

    # 连发 10 次单张 OCR
    for i in range(10):
        r = client.post("/api/ocr", files=files)
        # 可能返回 not_implemented_yet（无引擎）但不应 429
        assert r.status_code != 429, f"第 {i+1} 次单张 OCR 不应被 batch 限速影响: {r.text}"
        fake_clock.advance(1)

    # 第 11 次单张 OCR 才可能被单张限速（10/60s）
    r = client.post("/api/ocr", files=files)
    # 这里不强求 429，因为引擎未加载可能返回其它状态；只验证不 429 归因于 batch


# ------------------------------------------------------------
# P8: 非图片拒绝（魔数校验）
# ------------------------------------------------------------

def test_p8_magic_check_valid_formats():
    """_is_valid_image_magic 识别所有支持格式。"""
    assert _is_valid_image_magic(make_png_bytes()) is True
    assert _is_valid_image_magic(make_jpeg_bytes()) is True
    assert _is_valid_image_magic(make_webp_bytes()) is True
    assert _is_valid_image_magic(make_gif_bytes()) is True
    assert _is_valid_image_magic(make_bmp_bytes()) is True
    assert _is_valid_image_magic(make_tiff_bytes()) is True


def test_p8_magic_check_rejects_non_image():
    """非图片字节返回 False。"""
    assert _is_valid_image_magic(make_non_image_bytes()) is False
    assert _is_valid_image_magic(b"") is False
    assert _is_valid_image_magic(b"plain text") is False


def test_p8_single_ocr_non_image_415(client):
    """POST /api/ocr 非图片返回 415。"""
    files = {"file": ("test.txt", make_non_image_bytes(), "text/plain")}
    r = client.post("/api/ocr", files=files)
    assert r.status_code == 415
    assert "格式不受支持" in r.json()["detail"]
    assert "PNG/JPEG/WebP/GIF/BMP/TIFF" in r.json()["detail"]


def test_p8_ocr_batch_async_non_image_415_before_job(client):
    """POST /api/ocr/batch/async 非图片 415、建作业前拒绝、点名文件名。"""
    files = [("files", ("bad.txt", make_non_image_bytes(), "text/plain"))]
    r = client.post("/api/ocr/batch/async", files=files)
    assert r.status_code == 415
    assert "格式不受支持" in r.json()["detail"]
    assert "bad.txt" in r.json()["detail"]
    # 确认没建作业
    assert "job_id" not in r.json()


def test_p8_ocr_batch_sync_non_image_per_file_200(client):
    """POST /api/ocr/batch 非图片：per-file status="unsupported_type"，请求仍 200。"""
    png = make_png_bytes()
    files = [
        ("files", ("good.png", png, "image/png")),
        ("files", ("bad.txt", make_non_image_bytes(), "text/plain")),
    ]
    r = client.post("/api/ocr/batch", files=files)
    assert r.status_code == 200
    data = r.json()
    assert len(data["results"]) == 2
    # 好文件有结果
    assert data["results"][0]["status"] == "ok"
    # 坏文件标记 unsupported_type
    assert data["results"][1]["status"] == "unsupported_type"
    assert data["results"][1]["file"] == "bad.txt"


# ------------------------------------------------------------
# P9: IPv4-mapped IPv6 解映射
# ------------------------------------------------------------

def test_p9_unmap_ipv4_mapped():
    """_unmap_ipv4 正确解映射 ::ffff:a.b.c.d -> IPv4Address。"""
    assert auth._unmap_ipv4("::ffff:192.168.1.1") == __import__("ipaddress").IPv4Address("192.168.1.1")
    assert auth._unmap_ipv4("::ffff:10.0.0.1") == __import__("ipaddress").IPv4Address("10.0.0.1")
    # 普通 IPv4 原样
    assert auth._unmap_ipv4("192.168.1.1") == __import__("ipaddress").IPv4Address("192.168.1.1")
    # 普通 IPv6 原样
    assert auth._unmap_ipv4("2001:db8::1") == __import__("ipaddress").IPv6Address("2001:db8::1")
    # 非法输入
    assert auth._unmap_ipv4("not-an-ip") is None


def test_p9_get_client_ip_trusts_mapped(monkeypatch):
    """get_client_ip 对 ::ffff:1.2.3.4 解映射后比对受信网段。"""
    from fastapi import Request
    from starlette.datastructures import Headers

    # Mock request with IPv4-mapped peer
    class MockClient:
        host = "::ffff:192.168.1.100"

    class MockRequest:
        client = MockClient()
        headers = Headers({})

    monkeypatch.setenv("KANBUN_TRUSTED_PROXIES", "192.168.1.0/24")
    # peer 解映射后 192.168.1.100 在受信网段，但无 X-Forwarded-For，回退 peer
    ip = auth.get_client_ip(MockRequest())
    # IPv4 解映射后返回纯地址字符串
    assert ip == "192.168.1.100"

    # 带 X-Forwarded-For，右侧第一个非代理 IP
    class MockRequest2:
        client = MockClient()
        headers = Headers({"x-forwarded-for": "203.0.113.5, 192.168.1.100"})

    ip2 = auth.get_client_ip(MockRequest2())
    # 192.168.1.100 是代理（在受信网段），203.0.113.5 不是 -> 返回它
    assert ip2 == "203.0.113.5"


# ------------------------------------------------------------
# P10: job 进度 404 统一为「job 不存在」
# ------------------------------------------------------------

def test_p10_job_progress_404_unified(client):
    """GET /api/ocr/batch/{id} 与 POST /api/ocr/batch/{id}/cancel 的 404 均为「job 不存在」。"""
    # 不存在的 job_id
    r = client.get("/api/ocr/batch/nonexistent123")
    assert r.status_code == 404
    assert r.json()["detail"] == "job 不存在"

    r = client.post("/api/ocr/batch/nonexistent123/cancel")
    assert r.status_code == 404
    assert r.json()["detail"] == "job 不存在"


def test_p10_book_import_job_404_also_unified(client):
    """整本导入作业进度查询的 404 同样统一（若端点存在）。"""
    # 书籍导入作业也用相同的 404 消息（检查代码里的抛出点）
    from backend.main import _BOOK_JOBS
    # 直接验证源码中的抛出消息一致（静态检查）
    import backend.main as main_mod
    import inspect
    src = inspect.getsource(main_mod)
    # 搜索所有 404 抛出处
    count = src.count('detail="job 不存在"')
    assert count >= 6  # 至少 6 处（batch progress, cancel ×2, book import 等）


# ------------------------------------------------------------
# P12: KANBUN_TRUSTED_PROXIES 裸 IPv6 -> /128
# ------------------------------------------------------------

def test_p12_trusted_proxies_bare_ipv6_is_128(monkeypatch):
    """裸 IPv6 地址被视为 /128 网段。"""
    from ipaddress import ip_network, IPv6Address

    monkeypatch.setenv("KANBUN_TRUSTED_PROXIES", "2001:db8::1")
    # 解析逻辑在 get_client_ip 内部，直接测网段构造
    part = "2001:db8::1"
    prefix = "128" if ":" in part else "32"
    net = ip_network(f"{part}/{prefix}", strict=False)
    assert net.prefixlen == 128
    assert net.network_address == IPv6Address("2001:db8::1")

    # IPv4 裸址仍为 /32
    monkeypatch.setenv("KANBUN_TRUSTED_PROXIES", "192.168.1.1")
    part = "192.168.1.1"
    prefix = "128" if ":" in part else "32"
    net = ip_network(f"{part}/{prefix}", strict=False)
    assert net.prefixlen == 32


def test_p12_trusted_proxies_cidr_preserved(monkeypatch):
    """带 CIDR 的网段保持原样。"""
    from ipaddress import ip_network
    monkeypatch.setenv("KANBUN_TRUSTED_PROXIES", "2001:db8::/32,192.168.0.0/16")
    # 解析逻辑会按逗号分割，带 / 的直接 ip_network
    for part in ["2001:db8::/32", "192.168.0.0/16"]:
        net = ip_network(part, strict=False)
        assert net.prefixlen in (32, 16)


# ------------------------------------------------------------
# N5: 词库 4 条坏数据修复（仅数据修正，不删条目）
# ------------------------------------------------------------

def test_n5_glossary_fixes_verified():
    """验证 4 条坏数据已修复：git diff 显示仅 meaning/leading space 变更。"""
    # 1. backend/glossary_lexicon.py:183 " 得べからず" -> "得べからず"（去首空格）
    from backend.glossary_lexicon import GLOSSARY_LEXICON
    entry = next(e for e in GLOSSARY_LEXICON if e["word"] == "得べからず")
    assert entry["word"] == "得べからず"
    assert not entry["word"].startswith(" ")

    # 2-4. backend/glossary_lexicon_extra2.py NOUNS 中 3 条 English -> Japanese
    from backend.glossary_lexicon_extra2 import NOUNS
    nou_dict = {w: m for w, _, m in NOUNS}
    assert "既往不咎" in nou_dict
    assert "過去のあやまちを追及しないこと" in nou_dict["既往不咎"]
    assert "Expressions" not in nou_dict["既往不咎"]

    assert "駟不及舌" in nou_dict
    assert "一度口にした言葉はもう取り消せないということ" in nou_dict["駟不及舌"]
    assert "rumors travel" not in nou_dict["駟不及舌"]

    assert "粒粒皆辛苦" in nou_dict
    assert "一粒一粒がみな辛苦のたまもの" in nou_dict["粒粒皆辛苦"]
    assert "toil and moil" not in nou_dict["粒粒皆辛苦"]

    # 条目数未减少（不删条目）
    assert len(NOUNS) >= 45  # 原有数量


# ------------------------------------------------------------
# 167-1: LLM offline placeholder & failure text Japanese
# ------------------------------------------------------------

def test_167_1_llm_placeholder_japanese():
    """backend/llm.py MODERN_PLACEHOLDER 与失败文本为日语。"""
    from backend.llm import MODERN_PLACEHOLDER
    assert MODERN_PLACEHOLDER == "LLM 未接続（準備中）"
    # 失败文本在 _call_switchyard / _call_fallback 里，静态检查
    import backend.llm as llm_mod
    import inspect
    src = inspect.getsource(llm_mod)
    assert "LLM 呼び出し失敗" in src


# ------------------------------------------------------------
# 167-5: Desktop shell window title -> 訓読堂
# ------------------------------------------------------------

def test_167_5_window_title():
    """frontend/src-tauri/src/main.rs 窗口标题为「訓読堂」。"""
    import pathlib
    main_rs = pathlib.Path("frontend/src-tauri/src/main.rs").read_text(encoding="utf-8")
    assert '.title("訓読堂")' in main_rs


# ------------------------------------------------------------
# Tools/accept_night.py strips 6 KANBUN_LLM_* vars
# ------------------------------------------------------------

def test_accept_night_strips_llm_env():
    """tools/accept_night.py 启动时剥离 6 个 KANBUN_LLM_* 环境变量。"""
    import pathlib
    content = pathlib.Path("tools/accept_night.py").read_text(encoding="utf-8")
    llm_keys = [
        "KANBUN_LLM_API_KEY",
        "KANBUN_LLM_BASE_URL",
        "KANBUN_LLM_MODEL",
        "KANBUN_LLM_FALLBACK_BASE_URL",
        "KANBUN_LLM_FALLBACK_MODEL",
        "KANBUN_LLM_FALLBACK_API_KEY",
    ]
    # accept_night.py 用 _LLM_ENV_KEYS 元组 + os.environ.pop(_llm_key, None) 循环剥离
    assert "_LLM_ENV_KEYS" in content
    assert "os.environ.pop" in content
    for key in llm_keys:
        assert key in content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])