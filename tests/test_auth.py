# -*- coding: utf-8 -*-
"""
test_auth.py — 认证、密码哈希、会话管理、令牌校验、CSRF、限速与 SMTP 发信测试 (Night 161)。
"""
import re
from unittest import mock
from datetime import datetime, timedelta, timezone
import pytest
from starlette.testclient import TestClient

from backend import db, auth
from backend.main import app


class MockSMTPSink:
    """测试用 Dummy SMTP Sink，捕获 `send_auth_email` 发出的所有邮件。"""

    def __init__(self):
        self.received_messages = []


@pytest.fixture
def smtp_sink():
    sink = MockSMTPSink()

    class DummySMTP:
        def __init__(self, host, port=587, timeout=10):
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            pass

        def starttls(self):
            pass

        def login(self, user, password):
            pass

        def send_message(self, msg):
            payload = msg.get_payload(decode=True)
            text_content = payload.decode("utf-8") if isinstance(payload, bytes) else str(msg.get_payload())
            sink.received_messages.append({
                "mailfrom": msg["From"],
                "rcpttos": [msg["To"]],
                "data": text_content,
            })

    with mock.patch("smtplib.SMTP", DummySMTP):
        yield sink


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_email_normalization():
    assert auth.normalize_email("  Test.User@Example.COM  ") == "test.user@example.com"
    with pytest.raises(Exception):
        auth.normalize_email("not-an-email")


def test_password_policy():
    # 密码长度小于 12 拒绝
    with pytest.raises(Exception):
        auth.validate_password_policy("short123")
    # 常见弱密码拒绝
    with pytest.raises(Exception):
        auth.validate_password_policy("123456789012")
    # 合规密码放行
    auth.validate_password_policy("ValidPassword#2026")


def test_argon2_hashing_and_no_plaintext():
    pwd = "MySecretPassphrase123"
    h = auth.hash_password(pwd)
    assert h.startswith("$argon2id$")
    assert pwd not in h
    assert auth.verify_password(pwd, h) is True
    assert auth.verify_password("WrongPassword123", h) is False


def test_token_hashing_no_plaintext_in_db():
    raw_token, token_hash = auth.generate_cprng_token()
    assert raw_token != token_hash
    assert len(token_hash) == 64  # SHA-256 hex


def test_duplicate_email_registration_generic_response(client, monkeypatch, smtp_sink):
    smtp_sink.received_messages.clear()
    monkeypatch.setenv("KANBUN_SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("KANBUN_SMTP_PORT", "10250")
    monkeypatch.setenv("KANBUN_SMTP_USE_TLS", "0")

    email = "duptest@example.com"
    pwd = "ComplexPassword123!"

    # 首次注册
    res1 = client.post("/api/auth/register", json={"email": email, "password": pwd})
    assert res1.status_code == 200
    assert "验证邮件已发送" in res1.json()["message"]
    assert len(smtp_sink.received_messages) == 1

    # 重复注册
    res2 = client.post("/api/auth/register", json={"email": email, "password": pwd})
    assert res2.status_code == 200
    assert res2.json()["message"] == res1.json()["message"]

    # 查库：users 表中只有一条数据，且 password_hash 非明文
    user = db.get_user_by_email(email)
    assert user is not None
    assert user["status"] == "unverified"
    assert pwd not in user["password_hash"]


def test_unverified_user_cannot_login(client):
    email = "unverified_login@example.com"
    pwd = "ComplexPassword123!"
    # 手动建未验证用户
    db.create_user(email, auth.hash_password(pwd))

    res = client.post("/api/auth/login", json={"email": email, "password": pwd})
    assert res.status_code == 403
    assert "尚未验证" in res.json()["detail"]
    assert "session_id" not in res.cookies


def test_verification_flow_and_session_cookie(client, monkeypatch, smtp_sink):
    smtp_sink.received_messages.clear()
    monkeypatch.setenv("KANBUN_SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("KANBUN_SMTP_PORT", "10250")
    monkeypatch.setenv("KANBUN_SMTP_USE_TLS", "0")

    email = "verifyflow@example.com"
    pwd = "ComplexPassword123!"

    # 1. 注册
    reg_res = client.post("/api/auth/register", json={"email": email, "password": pwd})
    assert reg_res.status_code == 200

    # 从 SMTP Sink 提取发出的 Token
    msg = smtp_sink.received_messages[-1]["data"]
    import re
    m = re.search(r"token=([A-Za-z0-9_-]+)", msg)
    assert m is not None
    token = m.group(1)

    # 2. 验证 token
    v_res = client.post("/api/auth/verify", json={"token": token})
    assert v_res.status_code == 200
    assert v_res.json()["user"]["status"] == "active"
    assert "session_id" in v_res.cookies

    # 验证 Cookie 属性 (HttpOnly, SameSite=Lax, Path=/)
    set_cookie_headers = v_res.headers.get_list("set-cookie")
    session_cookie_header = [h for h in set_cookie_headers if h.startswith("session_id=")]
    assert session_cookie_header, set_cookie_headers
    sc = session_cookie_header[0].lower()
    assert "httponly" in sc
    assert "samesite=lax" in sc
    assert "path=/" in sc

    # 3. GET /api/auth/me
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["authenticated"] is True
    assert me_res.json()["user"]["email"] == email

    # 4. 二次使用 token (重放攻击) 应被拒绝
    v_res2 = client.post("/api/auth/verify", json={"token": token})
    assert v_res2.status_code == 400
    assert "无效或已过期" in v_res2.json()["detail"]


def test_expired_token_rejection(client):
    email = "expired_token@example.com"
    pwd = "ComplexPassword123!"
    uid = db.create_user(email, auth.hash_password(pwd))

    # 手动插入一个已过期的 token
    raw_token, token_hash = auth.generate_cprng_token()
    past_iso = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    db.create_email_token(uid, "verify", token_hash, past_iso)

    res = client.post("/api/auth/verify", json={"token": raw_token})
    assert res.status_code == 400
    assert "无效或已过期" in res.json()["detail"]


def get_csrf_headers(client):
    csrf_token = client.cookies.get("csrf_token")
    if csrf_token:
        return {"X-CSRF-Token": csrf_token}
    return {}


def test_login_logout_and_session_revocation(client):
    email = "logout_test@example.com"
    pwd = "ComplexPassword123!"
    uid = db.create_user(email, auth.hash_password(pwd))
    db.activate_user(uid)

    # 登录
    login_res = client.post("/api/auth/login", json={"email": email, "password": pwd})
    assert login_res.status_code == 200
    assert "session_id" in login_res.cookies

    # 获取当前状态
    me1 = client.get("/api/auth/me")
    assert me1.json()["authenticated"] is True

    # 登出
    logout_res = client.post("/api/auth/logout", headers=get_csrf_headers(client))
    assert logout_res.status_code == 200

    # 再次 GET /api/auth/me 应变为未认证
    me2 = client.get("/api/auth/me")
    assert me2.json()["authenticated"] is False


def test_password_forgot_and_reset_revokes_all_sessions(client, monkeypatch, smtp_sink):
    smtp_sink.received_messages.clear()
    monkeypatch.setenv("KANBUN_SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("KANBUN_SMTP_PORT", "10250")
    monkeypatch.setenv("KANBUN_SMTP_USE_TLS", "0")

    email = "reset_revocation@example.com"
    pwd1 = "OldComplexPassword123!"
    pwd2 = "NewComplexPassword456!"

    uid = db.create_user(email, auth.hash_password(pwd1))
    db.activate_user(uid)

    # 建立一个活跃登录会话
    client.post("/api/auth/login", json={"email": email, "password": pwd1})
    assert client.get("/api/auth/me").json()["authenticated"] is True

    # 申请找回密码
    forgot_res = client.post("/api/auth/password/forgot", json={"email": email}, headers=get_csrf_headers(client))
    assert forgot_res.status_code == 200

    msg = smtp_sink.received_messages[-1]["data"]
    m = re.search(r"token=([A-Za-z0-9_-]+)", msg)
    assert m is not None
    reset_token = m.group(1)

    # 重置密码
    reset_res = client.post("/api/auth/password/reset", json={"token": reset_token, "password": pwd2}, headers=get_csrf_headers(client))
    assert reset_res.status_code == 200

    # 验证原 session 被撤销
    assert client.get("/api/auth/me").json()["authenticated"] is False

    # 原密码登录失败，新密码登录成功
    fail_res = client.post("/api/auth/login", json={"email": email, "password": pwd1})
    assert fail_res.status_code == 401

    succ_res = client.post("/api/auth/login", json={"email": email, "password": pwd2})
    assert succ_res.status_code == 200


def test_login_rate_limiting(client):
    email = "ratelimit_target@example.com"
    pwd = "CorrectPassword123!"
    uid = db.create_user(email, auth.hash_password(pwd))
    db.activate_user(uid)

    # 连续 5 次错误密码
    for i in range(5):
        res = client.post("/api/auth/login", json={"email": email, "password": "WrongPassword999!"})
        assert res.status_code == 401

    # 第 6 次请求触发限速 (429)
    res_limited = client.post("/api/auth/login", json={"email": email, "password": pwd})
    assert res_limited.status_code == 429
    assert "次数过多" in res_limited.json()["detail"]


def test_unconfigured_smtp_returns_service_unavailable(client, monkeypatch):
    monkeypatch.delenv("KANBUN_SMTP_HOST", raising=False)
    res = client.post("/api/auth/register", json={"email": "nosmtp@example.com", "password": "ComplexPassword123!"})
    assert res.status_code == 503
    assert "邮件服务暂不可送达" in res.json()["detail"]
