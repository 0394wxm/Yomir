# -*- coding: utf-8 -*-
"""
test_night163_cors.py — N163 跨域白名单（KANBUN_ALLOWED_ORIGINS）配置测试。

覆盖：
1. 未配置时返回空列表、不挂 CORSMiddleware（同源默认行为不变）。
2. 配置后精确解析、去尾斜杠、去空白。
3. 配置后预检只放行白名单 Origin，外站 Origin 得不到 Access-Control-Allow-Origin。
4. 允许凭据（Access-Control-Allow-Credentials: true）。
"""
import importlib

import pytest
from fastapi.testclient import TestClient


def _fresh_main(monkeypatch, origins):
    import backend.main as m

    if origins is None:
        monkeypatch.delenv("KANBUN_ALLOWED_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("KANBUN_ALLOWED_ORIGINS", origins)
    importlib.reload(m)
    return m


@pytest.fixture
def restore_main():
    yield
    import backend.main as m

    importlib.reload(m)


def test_parse_allowed_origins_empty(monkeypatch, restore_main):
    m = _fresh_main(monkeypatch, None)
    assert m._parse_allowed_origins() == []
    assert m.ALLOWED_ORIGINS == []


def test_parse_allowed_origins_normalizes(monkeypatch, restore_main):
    m = _fresh_main(
        monkeypatch,
        " https://kanbun.example.com/ , http://localhost:5173 ,, ",
    )
    assert m.ALLOWED_ORIGINS == [
        "https://kanbun.example.com",
        "http://localhost:5173",
    ]


def test_preflight_allows_only_allowlisted_origin(monkeypatch, restore_main):
    m = _fresh_main(monkeypatch, "https://kanbun.example.com")
    with TestClient(m.app) as client:
        ok = client.options(
            "/api/auth/login",
            headers={
                "Origin": "https://kanbun.example.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-csrf-token",
            },
        )
        assert ok.status_code == 200
        assert ok.headers.get("access-control-allow-origin") == "https://kanbun.example.com"
        assert ok.headers.get("access-control-allow-credentials") == "true"

        bad = client.options(
            "/api/auth/login",
            headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-csrf-token",
            },
        )
        assert bad.headers.get("access-control-allow-origin") is None


def test_no_cors_headers_when_unconfigured(monkeypatch, restore_main):
    m = _fresh_main(monkeypatch, None)
    with TestClient(m.app) as client:
        res = client.get("/api/quota", headers={"Origin": "https://evil.example"})
        assert res.headers.get("access-control-allow-origin") is None


# ---------------------------------------------------------------------------
# CSRF Origin 白名单联动（分域部署时 Origin != Host，必须按白名单放行）
# ---------------------------------------------------------------------------

def test_origin_allowlisted_helper():
    import os

    from backend import auth

    os.environ["KANBUN_ALLOWED_ORIGINS"] = "https://kanbun.example.com/ , http://localhost:5173"
    try:
        assert auth._origin_allowlisted("https://kanbun.example.com")
        assert auth._origin_allowlisted("http://localhost:5173/some/path")
        assert not auth._origin_allowlisted("https://evil.example")
        assert not auth._origin_allowlisted("")
        # 浏览器 Origin 会省掉默认端口，白名单按原样精确比对
        assert not auth._origin_allowlisted("https://kanbun.example.com:443")
    finally:
        os.environ.pop("KANBUN_ALLOWED_ORIGINS", None)


def test_csrf_allows_allowlisted_split_origin(monkeypatch, restore_main):
    """分域部署：Origin 为白名单前端域名、Host 是后端域名 → 应放行。"""
    m = _fresh_main(monkeypatch, "https://kanbun.example.com")
    with TestClient(m.app) as client:
        res = client.post(
            "/api/auth/logout",
            headers={
                "Origin": "https://kanbun.example.com",
                "Host": "api.kanbun.example.com",
            },
        )
        assert res.status_code == 200


def test_csrf_rejects_non_allowlisted_split_origin(monkeypatch, restore_main):
    m = _fresh_main(monkeypatch, "https://kanbun.example.com")
    with TestClient(m.app) as client:
        res = client.post(
            "/api/auth/logout",
            headers={
                "Origin": "https://evil.example",
                "Host": "api.kanbun.example.com",
            },
        )
        assert res.status_code == 403
        assert "Origin mismatch" in res.json()["detail"]
