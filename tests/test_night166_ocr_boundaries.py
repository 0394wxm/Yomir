# -*- coding: utf-8 -*-
"""
test_night166_ocr_boundaries.py — N166 OCR 上传边界补测（N165 §10 第 3、4 项「未测」）。

N165 只补了 async 路由（/api/ocr/batch/async）的两侧边界；这里补另外两条路由。
覆盖范围与现状如下（行号以 master dcfa415 为准）：

/api/ocr（backend/main.py:1524-1566）：
  1. 恰好 20MB 通过，整包原样到达引擎。
  2. 20MB 多 1 字节 → 413，错误体逐字，引擎不被调用
     （N162 的 test_ocr_batch_limitations 测过状态码；这里补错误体与「引擎没被调用」）。
  3. 0 字节 → 400「上传内容为空」，引擎不被调用。

/api/ocr/batch（同步批量，backend/main.py:961-1004）：
  4. 恰好 20 张通过：顺序与上传一致，逐个到达引擎
     （21 张 → 400 已由 N162 的 test_ocr_batch_limitations 覆盖，这里不重复）。
  5. 单个文件恰好 20MB 通过。
  6. 单个文件 20MB 多 1 字节：请求仍是 200，该文件结果为 too_large，其余文件照常处理，
     超限文件不到引擎。与 async 路由「整请求 413」不同，是 N162 起的现状，不是本夜新定的行为。
  7. 0 字节文件：结果为 empty，不到引擎，其余文件照常处理。

不在本文件范围（仍待拍板，见 REPORT_NIGHT165 §11 / REPORT_NIGHT166）：
两条批量路由的 IP 限流（没实现）、非图片文件的上传期拒绝（没实现）。

约定同 N165：引擎一律用桩（不加载真模型），边界文件在内存里构造，不往仓库放大文件；
每条测试一个空限速器（/api/ocr 每 IP 10 次/60 秒，避免与别的测试串状态），不等真窗口、不用 sleep。
"""
import os
import sys

# 临时 DB 由根 conftest.py 统一分配（NIGHT54，先于任何测试模块导入生效）。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import auth  # noqa: E402
import backend.main as m  # noqa: E402

MB20 = 20 * 1024 * 1024      # backend/main.py:1543（单张）与 :978（同步批量）的上限
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class _StubEngine:
    """桩引擎：记下每个文件收到的字节数，立刻返回一行白文。"""

    def __init__(self):
        self.sizes = []

    def recognize_bytes(self, data, order=None, progress_cb=None):
        self.sizes.append(len(data))
        return {"text": "白文", "lines": ["白文"], "line_count": 1,
                "junk_filtered": 0, "order": "cluster", "elapsed_sec": 0.0}


@pytest.fixture
def engine(monkeypatch):
    stub = _StubEngine()
    monkeypatch.setattr(m, "get_engine", lambda: stub)
    monkeypatch.setattr(m, "is_available", lambda: True)
    monkeypatch.setattr(auth, "RATE_LIMITER", auth.RateLimiter())
    return stub


def _png(size):
    """PNG 魔数＋填充，凑到 size 字节（size 为 0 时就是空字节串）。"""
    if size == 0:
        return b""
    return PNG_MAGIC + b"\x00" * (size - len(PNG_MAGIC))


def _batch(files):
    """files＝[(文件名, 字节)] → multipart 的 files 字段（路由形参名就是 files）。"""
    return [("files", (name, data, "image/png")) for name, data in files]


# ---------------------------------------------------------------------------
# /api/ocr
# ---------------------------------------------------------------------------

def test_ocr_single_exactly_20mb_is_accepted(engine):
    with TestClient(m.app, client=("203.0.113.10", 50000)) as c:
        r = c.post("/api/ocr", files={"file": ("a.png", _png(MB20), "image/png")})
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert engine.sizes == [MB20]


def test_ocr_single_20mb_plus_one_is_rejected_before_engine(engine):
    with TestClient(m.app, client=("203.0.113.10", 50000)) as c:
        r = c.post("/api/ocr", files={"file": ("a.png", _png(MB20 + 1), "image/png")})
    assert r.status_code == 413
    assert r.json() == {"detail": "上传文件过大（限制 20MB）"}
    assert engine.sizes == []


def test_ocr_single_empty_file_is_rejected_before_engine(engine):
    with TestClient(m.app, client=("203.0.113.10", 50000)) as c:
        r = c.post("/api/ocr", files={"file": ("a.png", _png(0), "image/png")})
    assert r.status_code == 400
    assert r.json() == {"detail": "上传内容为空"}
    assert engine.sizes == []


# ---------------------------------------------------------------------------
# /api/ocr/batch（同步）
# ---------------------------------------------------------------------------

def test_sync_batch_exactly_20_files_is_accepted(engine):
    files = [("f%02d.png" % i, _png(16 + i)) for i in range(20)]
    with TestClient(m.app) as c:
        r = c.post("/api/ocr/batch", files=_batch(files))
    assert r.status_code == 200
    body = r.json()
    assert body["n"] == 20
    assert [x["file"] for x in body["results"]] == [name for name, _ in files]
    assert [x["status"] for x in body["results"]] == ["ok"] * 20
    assert engine.sizes == [16 + i for i in range(20)]


def test_sync_batch_exactly_20mb_file_is_accepted(engine):
    with TestClient(m.app) as c:
        r = c.post("/api/ocr/batch", files=_batch([("big.png", _png(MB20))]))
    assert r.status_code == 200
    body = r.json()
    assert body["n"] == 1
    assert body["results"][0]["file"] == "big.png"
    assert body["results"][0]["status"] == "ok"
    assert engine.sizes == [MB20]


def test_sync_batch_20mb_plus_one_file_is_marked_too_large(engine):
    with TestClient(m.app) as c:
        r = c.post("/api/ocr/batch", files=_batch([
            ("big.png", _png(MB20 + 1)), ("small.png", _png(16))]))
    assert r.status_code == 200
    body = r.json()
    assert body["n"] == 2
    assert body["results"][0] == {"file": "big.png", "status": "too_large", "note": "单文件超过 20MB 限制"}
    assert body["results"][1]["file"] == "small.png"
    assert body["results"][1]["status"] == "ok"
    assert engine.sizes == [16]        # 超限文件没有到达引擎


def test_sync_batch_empty_file_is_reported_empty(engine):
    with TestClient(m.app) as c:
        r = c.post("/api/ocr/batch", files=_batch([
            ("empty.png", _png(0)), ("small.png", _png(16))]))
    assert r.status_code == 200
    body = r.json()
    assert body["n"] == 2
    assert body["results"][0] == {"file": "empty.png", "status": "empty"}
    assert body["results"][1]["file"] == "small.png"
    assert body["results"][1]["status"] == "ok"
    assert engine.sizes == [16]        # 空文件没有到达引擎
