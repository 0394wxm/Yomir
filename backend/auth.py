# -*- coding: utf-8 -*-
"""
auth.py — 认证、密码哈希、会话管理、CSRF 校验、限速与邮件通道（Night 161）。
"""
import hashlib
import hmac
import logging
import os
import re
import secrets
import smtplib
import time
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from typing import Optional, Tuple, Dict

import pwdlib
from fastapi import Request, HTTPException, Response, Depends, status

from backend import db

logger = logging.getLogger("kanbun.auth")

# Argon2id 密码哈希器
_pwd_hash = pwdlib.PasswordHash.recommended()

# 本地常见弱密码拒绝列表（全小写，比对时转化小写测试）
COMMON_PASSWORDS = {
    "123456789012", "1234567890123", "password123456", "qwertyuiop12",
    "administrator123", "iloveyou123456", "welcome123456", "111111111111",
    "000000000000", "abcdefghijkl", "monkey123456", "dragon123456",
}


def normalize_email(email: str) -> str:
    """邮箱规范化：trim + Unicode casefold。格式不合法抛 400。"""
    if not email or not isinstance(email, str):
        raise HTTPException(status_code=400, detail="邮箱不能为空")
    normalized = email.strip().casefold()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", normalized):
        raise HTTPException(status_code=400, detail="邮箱格式不正确")
    if len(normalized) > 254:
        raise HTTPException(status_code=400, detail="邮箱长度超出限制")
    return normalized


def validate_password_policy(password: str):
    """校验密码规则：12–128 Unicode 码点，且不在常见密码拒绝列表中。"""
    if not password or not isinstance(password, str):
        raise HTTPException(status_code=400, detail="密码不能为空")
    code_point_count = len(password)
    if code_point_count < 12 or code_point_count > 128:
        raise HTTPException(status_code=400, detail="密码长度须为 12–128 个字符")
    if password.lower() in COMMON_PASSWORDS:
        raise HTTPException(status_code=400, detail="密码过于简单，请选用更复杂的密码")


def hash_password(password: str) -> str:
    """使用 Argon2id 进行密码哈希。"""
    return _pwd_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """验证密码与 Argon2id 哈希匹配。"""
    try:
        return _pwd_hash.verify(password, hashed)
    except Exception:
        return False


def generate_cprng_token() -> Tuple[str, str]:
    """生成 256-bit+ CSPRNG 随机令牌 (raw_token, token_hash)。"""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    return raw_token, token_hash


def hash_token(raw_token: str) -> str:
    """计算明文令牌的 SHA-256 摘要。"""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# 限速器 (In-Memory Rate Limiter)
# ---------------------------------------------------------------------------

class RateLimiter:
    """内存固定窗口/滑块限速器。按 IP 与 account 两个维度记录。"""

    def __init__(self):
        self._records: Dict[str, list] = {}

    def is_rate_limited(self, key: str, max_attempts: int, window_seconds: int) -> bool:
        now = time.time()
        cutoff = now - window_seconds
        timestamps = [t for t in self._records.get(key, []) if t > cutoff]
        self._records[key] = timestamps
        return len(timestamps) >= max_attempts

    def record_attempt(self, key: str):
        now = time.time()
        if key not in self._records:
            self._records[key] = []
        self._records[key].append(now)

    def clear(self, key: str):
        self._records.pop(key, None)


RATE_LIMITER = RateLimiter()


def get_client_ip(request: Request) -> str:
    """获取客户端 IP（开发/部署默认信任 peer；未配置反代时优先 peer）。"""
    if request.client:
        return request.client.host
    return "127.0.0.1"


# ---------------------------------------------------------------------------
# CSRF / Origin 校验
# ---------------------------------------------------------------------------

def verify_csrf_and_origin(request: Request):
    """状态变更请求校验 CSRF Token 与 Origin/Referer Header。"""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return

    # 1. Origin / Referer 校验
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    host = request.headers.get("host")
    
    # 允许同一 Host 或者无 Origin/Referer（部分无头客户端/CLI），但如果有必须比对 host
    if origin:
        # origin 格式: http://localhost:8000
        origin_host = origin.split("://")[-1]
        if host and origin_host != host and not host.startswith(origin_host):
            logger.warning("CSRF check failed: Origin %r mismatch Host %r", origin, host)
            raise HTTPException(status_code=403, detail="跨站请求拒绝 (Origin mismatch)")
    elif referer:
        referer_host = referer.split("://")[-1].split("/")[0]
        if host and referer_host != host and not host.startswith(referer_host):
            logger.warning("CSRF check failed: Referer %r mismatch Host %r", referer, host)
            raise HTTPException(status_code=403, detail="跨站请求拒绝 (Referer mismatch)")

    # 2. 双重 Cookie CSRF 校验：若客户端有 csrf_token Cookie，则 Header X-CSRF-Token 必须一致
    cookie_csrf = request.cookies.get("csrf_token")
    header_csrf = request.headers.get("x-csrf-token")
    if cookie_csrf:
        if not header_csrf or not hmac.compare_digest(cookie_csrf, header_csrf):
            logger.warning("CSRF check failed: Cookie token mismatch Header X-CSRF-Token")
            raise HTTPException(status_code=403, detail="CSRF 令牌无效或缺失")


# ---------------------------------------------------------------------------
# 邮件发信逻辑
# ---------------------------------------------------------------------------

def send_auth_email(to_email: str, subject: str, text_body: str):
    """通过环境变量指定的 SMTP 发送验证/重置邮件。
    如果未配置 SMTP_HOST，抛 RuntimeError 供上层捕获报通用错。
    """
    host = os.environ.get("KANBUN_SMTP_HOST", "").strip()
    if not host:
        raise RuntimeError("SMTP 未配置")

    port = int(os.environ.get("KANBUN_SMTP_PORT", "587"))
    user = os.environ.get("KANBUN_SMTP_USER", "").strip()
    password = os.environ.get("KANBUN_SMTP_PASSWORD", "").strip()
    from_addr = os.environ.get("KANBUN_SMTP_FROM", "noreply@kanbun.local").strip()

    msg = MIMEText(text_body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_email

    use_tls = os.environ.get("KANBUN_SMTP_USE_TLS", "1").strip() not in ("0", "false", "no")

    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            if use_tls:
                server.starttls()
            if user and password:
                server.login(user, password)
            server.send_message(msg)
    except Exception as e:
        logger.error("SMTP send failed to %s: %r", to_email, e)
        raise RuntimeError("邮件发送失败")


def get_public_base_url() -> str:
    """获取基准 URL 用于生成邮件中的验证/重置链接。"""
    return os.environ.get("KANBUN_PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")


# ---------------------------------------------------------------------------
# Session Cookie & Current User 依赖
# ---------------------------------------------------------------------------

def get_current_user_from_request(request: Request) -> Optional[dict]:
    """解析 Cookie 中的 session_id 并到 SQLite 校验 Session 有效性。
    有效则返回 user 字典，无效或不存在返回 None。
    """
    raw_token = request.cookies.get("session_id")
    if not raw_token:
        return None
    token_hash = hash_token(raw_token)
    now_iso = db.utc_now_iso()
    session = db.consume_session(token_hash, now_iso)
    if not session:
        return None
    user = db.get_user(session["user_id"])
    if not user or user["status"] == "disabled":
        return None
    return user


def set_auth_cookies(response: Response, raw_session_token: str, request: Request):
    """设置安全的 HttpOnly Session Cookie 和双重 Cookie CSRF Token。"""
    # 同一 Cookie 设置规则: HttpOnly, SameSite=Lax, Path=/
    # Secure: 仅在 HTTPS 请求或 Secure 环境变量显式开启时设置
    is_secure = request.url.scheme == "https" or os.environ.get("KANBUN_SECURE_COOKIE", "").strip() == "1"

    response.set_cookie(
        key="session_id",
        value=raw_session_token,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        path="/"
    )
    
    # 如果没有 csrf_token Cookie，签发一个新的 csrf_token (JS 可读，非 HttpOnly)
    csrf_token = request.cookies.get("csrf_token") or secrets.token_urlsafe(16)
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=False,
        secure=is_secure,
        samesite="lax",
        path="/"
    )


def clear_auth_cookies(response: Response):
    """清除登录与 CSRF Cookie。"""
    response.delete_cookie(key="session_id", path="/")
    response.delete_cookie(key="csrf_token", path="/")
