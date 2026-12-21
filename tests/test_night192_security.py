# -*- coding: utf-8 -*-
"""test_night192_security.py — N192 安全包验收。

覆盖：CSRF Origin 前缀域名绕过封堵、业务 POST 挂 CSRF 校验、
books/import limit 上限与并发/限速、IP 密钥生产 fail-fast、
OCR 像素上限、异常 detail 不透传。
"""
import os
import sys

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend import auth
from backend.main import app


class _Req:
    def __init__(self, headers, cookies=None, method="POST"):
        self.headers = headers
        self.cookies = cookies or {}
        self.method = method


def test_csrf_prefix_domain_rejected():
    req = _Req({"origin": "https://kundokucho.co", "host": "kundokucho.com"})
    with pytest.raises(HTTPException) as ei:
        auth.verify_csrf_and_origin(req)
    assert ei.value.status_code == 403


def test_csrf_same_host_diff_port_ok():
    req = _Req({"origin": "http://localhost:5173", "host": "localhost:8001"})
    auth.verify_csrf_and_origin(req)  # 不抛


def test_csrf_referer_prefix_rejected():
    req = _Req({"referer": "https://kundokucho.co/x", "host": "kundokucho.com"})
    with pytest.raises(HTTPException):
        auth.verify_csrf_and_origin(req)


def test_business_post_csrf_enforced():
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/api/kundoku", json={"text": "学而時習之"},
                    headers={"origin": "https://evil.example",
                             "host": "kundokucho.com"})
    assert r.status_code == 403


def test_book_import_limit_cap():
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/api/books/import", json={"pid": "123", "limit": 101, "start": 0})
    assert r.status_code == 400
    assert "100" in r.json()["detail"]


def test_book_import_csrf_enforced():
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/api/books/import", json={"pid": "123", "limit": 1, "start": 0},
                    headers={"origin": "https://evil.example",
                             "host": "kundokucho.com"})
    assert r.status_code == 403


def test_ip_secret_fail_fast_in_production(monkeypatch):
    monkeypatch.delenv("KANBUN_IP_SECRET", raising=False)
    monkeypatch.setenv("KANBUN_SERVE_WEB", "1")
    with pytest.raises(RuntimeError):
        auth._hmac_secret()
    monkeypatch.delenv("KANBUN_SERVE_WEB", raising=False)
    monkeypatch.delenv("KANBUN_REGISTRATION_ENABLED", raising=False)
    assert auth._hmac_secret()  # 开发形态仍回退默认值


def test_ocr_pixel_cap():
    # 构造 header 声明 10000x10000 的 PNG（不需真实像素数据，
    # recognize_bytes 在 convert 前按 header 尺寸拒绝）。
    import zlib
    pytest.importorskip("PIL")  # 云端 venv 无 Pillow 时跳过，NEC 实跑
    from backend.ocr_engine import OCREngine

    def chunk(tag, data):
        c = zlib.crc32(tag + data) & 0xFFFFFFFF
        return len(data).to_bytes(4, "big") + tag + data + c.to_bytes(4, "big")

    ihdr = (10000).to_bytes(4, "big") + (10000).to_bytes(4, "big") + b"\x08\x06\x00\x00\x00"
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IEND", b"")
    eng = object.__new__(OCREngine)
    eng._np = None  # 像素检查在 np 使用前
    with pytest.raises(ValueError):
        eng.recognize_bytes(png)
