# -*- coding: utf-8 -*-
"""
test_night163_secure_cookie.py — N163 Secure Cookie 机制测试。

覆盖 KANBUN_SECURE_COOKIE 开关：默认（http）Session/CSRF Cookie 不带
Secure；显式设 KANBUN_SECURE_COOKIE=1 时（反代侧 TLS 终止时推荐）两个
Cookie 均带 Secure。
"""
import pytest
from starlette.testclient import TestClient

from backend import db, auth
from backend.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _make_active_user(email, pwd):
    uid = db.create_user(email, auth.hash_password(pwd))
    db.activate_user(uid)


def _login(client, email, pwd):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": pwd},
    )


def test_session_cookie_not_secure_by_default(client):
    """默认 http：两个 Cookie 均不带 Secure。"""
    email = "secure_default@example.com"
    pwd = "ComplexPassword123!"
    _make_active_user(email, pwd)
    res = _login(client, email, pwd)
    assert res.status_code == 200
    sc = res.headers.get_list("set-cookie")
    session = [h for h in sc if h.startswith("session_id=")][0].lower()
    csrf = [h for h in sc if h.startswith("csrf_token=")][0].lower()
    assert "secure" not in session
    assert "secure" not in csrf
    assert "httponly" in session
    assert "samesite=lax" in session
    assert "httponly" not in csrf


def test_session_cookie_secure_with_env_flag(client, monkeypatch):
    """KANBUN_SECURE_COOKIE=1：session_id 与 csrf_token 均带 Secure。"""
    monkeypatch.setenv("KANBUN_SECURE_COOKIE", "1")
    email = "secure_flag@example.com"
    pwd = "ComplexPassword123!"
    _make_active_user(email, pwd)
    res = _login(client, email, pwd)
    assert res.status_code == 200
    sc = res.headers.get_list("set-cookie")
    session = [h for h in sc if h.startswith("session_id=")][0].lower()
    csrf = [h for h in sc if h.startswith("csrf_token=")][0].lower()
    assert "secure" in session
    assert "secure" in csrf
    # 其余属性不变
    assert "httponly" in session
    assert "samesite=lax" in session
    assert "samesite=lax" in csrf
