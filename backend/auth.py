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


def is_registration_enabled() -> bool:
    """N168 N1: 注册开关。KANBUN_REGISTRATION_ENABLED=0 关闭新注册；

    未设置或其它值（含 1）沿用现有 SMTP 开关行为。关闭时注册/重发验证
    接口返回 503 且不建用户、不发令牌；登录与密码重置不受影响。
    """
    raw = os.environ.get("KANBUN_REGISTRATION_ENABLED", "1").strip()
    return raw != "0"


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
    """内存固定窗口/滑块限速器。按 IP 与 account 两个维度记录。

    N168 P7: 支持权重记账（按张数计费的批量 OCR）。一条记录按 weight 份
    timestamp 展开，沿用原有「窗口内计数」口径；weight 缺省 1 时行为与
    旧版完全一致（len + 1 > max 等价旧版 len >= max）。
    """

    def __init__(self):
        self._records: Dict[str, list] = {}

    def is_rate_limited(self, key: str, max_attempts: int,
                        window_seconds: int, weight: int = 1) -> bool:
        now = time.time()
        cutoff = now - window_seconds
        timestamps = [t for t in self._records.get(key, []) if t > cutoff]
        self._records[key] = timestamps
        return len(timestamps) + weight > max_attempts

    def record_attempt(self, key: str, weight: int = 1):
        now = time.time()
        if key not in self._records:
            self._records[key] = []
        self._records[key].extend([now] * weight)

    def clear(self, key: str):
        self._records.pop(key, None)


RATE_LIMITER = RateLimiter()


# ---------------------------------------------------------------------------
# CSRF / Origin 校验
# ---------------------------------------------------------------------------

def _origin_allowlisted(origin_or_referer: str) -> bool:
    """N163: 判断 Origin/Referer 是否落在 KANBUN_ALLOWED_ORIGINS 白名单内。

    分域部署时前端 Origin 与后端 Host 天然不同，必须按白名单放行，
    否则所有状态变更请求会被 Origin 校验一律 403。
    """
    raw = os.environ.get("KANBUN_ALLOWED_ORIGINS", "").strip()
    if not raw or not origin_or_referer:
        return False
    allowed = {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}
    # 归一化到 scheme://host[:port]，去掉路径部分
    parts = origin_or_referer.split("://")
    if len(parts) != 2:
        return False
    origin_base = "%s://%s" % (parts[0], parts[1].split("/")[0])
    return origin_base in allowed


def _hostname(hostport: str) -> str:
    """剥掉 :port 只留主机名（IPv6 字面量原样返回）。

    N192: Origin/Referer 与 Host 的比对必须按主机名精确相等——旧实现
    host.startswith(origin_host) 允许前缀域名（如 kundokucho.co 对
    kundokucho.com）绕过。端口差异（代理场景）由剥 port 容忍。
    """
    h = (hostport or "").strip().lower()
    if h.count(":") == 1:
        return h.rsplit(":", 1)[0]
    return h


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
        # 代理场景：Origin 和 Host 端口不同但都是本地（127.0.0.1 或 localhost），允许
        origin_is_local = origin_host.startswith("127.0.0.1:") or origin_host.startswith("localhost:")
        host_is_local = host.startswith("127.0.0.1:") or host.startswith("localhost:")
        if (host and _hostname(origin_host) != _hostname(host)
                and not (origin_is_local and host_is_local)
                and not _origin_allowlisted(origin)):
            logger.warning("CSRF check failed: Origin %r mismatch Host %r", origin, host)
            raise HTTPException(status_code=403, detail="跨站请求拒绝 (Origin mismatch)")
    elif referer:
        referer_host = referer.split("://")[-1].split("/")[0]
        # 代理场景：Referer 和 Host 端口不同但都是本地，允许
        referer_is_local = referer_host.startswith("127.0.0.1:") or referer_host.startswith("localhost:")
        host_is_local = host.startswith("127.0.0.1:") or host.startswith("localhost:")
        if (host and _hostname(referer_host) != _hostname(host)
                and not (referer_is_local and host_is_local)
                and not _origin_allowlisted(referer)):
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


# ---------------------------------------------------------------------------
# N162：IP 主体解析、客户端主体判定与有效字符统计
# ---------------------------------------------------------------------------


def get_client_subject(request: Request) -> Optional[Tuple[str, str, int]]:
    """获取客户端主体身份，供配额使用。

    返回 (主体类型, 主体标识, 当日上限)
    - 已登录会员：("user", str(user["id"]), 70000)
    - 未登录访客：("guest_ip", hmac_hex_digest, 5000)
    - 无法判定时返回 None（调用方应返回 401）
    """
    # 先尝试从请求中解析已登录会员
    user_info = get_current_user_from_request(request)
    if user_info is not None:
        return ("user", str(user_info["id"]), 70000)

    # 未登录：基于 IP 计算访客主体
    client_ip = get_client_ip(request)
    if client_ip:
        ip_bytes = client_ip.encode("utf-8")
        secret = _hmac_secret()
        hmac_digest = hmac.new(secret.encode("utf-8"), ip_bytes, hashlib.sha256).hexdigest()
        return ("guest_ip", hmac_digest, 5000)

    return None


def count_effective_chars(text: str) -> int:
    """统计有效字符数：Unicode NFC 规范化后，剔除所有 Unicode 空白字符。

    空白判定：Unicode Category 以 Z 开头（Zs/Zl/Zp），或字符属于
    Cc 类且 Python str.isspace() 为 True（覆盖 \\t \\n \\r 等）。
    返回码点计数；若结果为 0（全为空白）仍按现有规则返回 400。
    """
    import unicodedata
    normalized = unicodedata.normalize("NFC", text)
    chars = [
        c for c in normalized
        if not unicodedata.category(c).startswith("Z")
        and not (c.isspace() and unicodedata.category(c) == "Cc")
    ]
    return len(chars)


def _ipv6_prefix64(addr: str) -> str:
    """将 IPv6 地址归一化为 /64 网段前缀（如 2001:db8::1 -> 2001:db8::/64）。"""
    import ipaddress
    try:
        net = ipaddress.ip_network("%s/64" % addr, strict=False)
    except ValueError:
        return addr
    return "%s/64" % net.network_address


def _unmap_ipv4(ip_str: str):
    """N168 P9: 若 ip_str 为 IPv4-mapped IPv6 (::ffff:a.b.c.d) 则解映射为纯 IPv4；

    返回 IPv4Address 或 IPv6Address 对象。普通 IPv4/IPv6 原样返回。
    解析失败返回 None。
    """
    import ipaddress
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address):
        mapped = ip.ipv4_mapped
        if mapped is not None:
            return mapped
    return ip


def _hmac_secret() -> str:
    """从环境变量读取 IP HMAC 密钥；无配置时返回测试默认值（带注明仅限测试）。"""
    import os
    val = os.environ.get("KANBUN_IP_SECRET", "").strip()
    if val:
        return val
    # N192: 生产形态（挂 Web 或开放注册）缺密钥直接 fail-fast，
    # 不许静默退化成源码硬编码默认值（访客限流可被伪造绕过）。
    if os.environ.get("KANBUN_SERVE_WEB", "").strip() in ("1", "true", "yes", "on") \
            or os.environ.get("KANBUN_REGISTRATION_ENABLED", "").strip() in ("1", "true", "yes", "on"):
        raise RuntimeError(
            "KANBUN_IP_SECRET 未配置：生产部署必须注入访客 IP HMAC 密钥")
    # 仅作开发/测试使用，生产必须部署注入环境变量，严禁写入仓库
    return "test-secret-key-only-for-development-do-not-use-in-production"


def get_client_ip(request: Request) -> str:
    """获取客户端 IP，仅信任显式配置的反向代理网段的转发头，否则用 TCP peer 地址。

    返回结果：
    - IPv4：单纯的地址字符串
    - IPv6：归一化为 /64 网段前缀

    优先级：
    1. 若 peer IP 位于 KANBUN_TRUSTED_PROXIES 网段，则使用 X-Forwarded-For 中右侧第一个非代理 IP
    2. 否则使用 request.client.host (TCP peer 地址)，IPv6 归一化为 /64
    """
    import os
    from ipaddress import ip_address, ip_network, ip_interface

    peer = request.client.host if request.client else None
    if not peer:
        return None

    trusted = os.environ.get("KANBUN_TRUSTED_PROXIES", "").strip()
    peer_is_trusted = False

    # Import ipaddress module for isinstance check
    import ipaddress

    if trusted:
        trusted_nets = []
        for part in trusted.split(","):
            part = part.strip()
            if "/" in part:
                trusted_nets.append(ip_network(part, strict=False))
            else:
                # N168 P12: 单个 IP 视为 /32（IPv4）或 /128（IPv6）
                prefix = "128" if ":" in part else "32"
                trusted_nets.append(ip_network(f"{part}/{prefix}", strict=False))

        # N165: peer 本身落在可信网段内，才有资格读它带来的转发头（上面 docstring
        # 一直是这么写的，此前漏了这一步：只要配置非空就读，直连后端的任何人都能
        # 用 X-Forwarded-For 自报 IP，绕过按 IP 的限速与访客配额）。
        # peer 不是 IP 字面量（如测试客户端）时同样按不可信处理。
        # N168 P9: ::ffff:a.b.c.d 形式的 IPv4-mapped IPv6 先解映射再比对。
        peer_ip = _unmap_ipv4(peer)
        peer_is_trusted = peer_ip is not None and any(peer_ip in net for net in trusted_nets)

    if peer_is_trusted:
        # X-Forwarded-For 格式: client, proxy1, proxy2
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            # 取右侧第一个可能是真实客户端 IP
            ips = [ip.strip() for ip in forwarded_for.split(",")]
            # 从右向左逐个检查是否为可信代理
            for candidate in reversed(ips):
                try:
                    # N168 P9: ::ffff:a.b.c.d 先解映射再比对可信网段
                    cand_ip = _unmap_ipv4(candidate)
                    if cand_ip is None:
                        continue
                    # 检查是否在受信任网段（作为转发者）
                    is_trusted = False
                    for net in trusted_nets:
                        if cand_ip in net:
                            is_trusted = True
                            break
                    if is_trusted:
                        continue  # 该 IP 可能是代理，继续检查下一个
                    else:
                        # 不在受信任网段，作为真实客户端返回
                        # 解映射后的 IPv4 按纯地址返回；IPv6 归一化为 /64
                        if isinstance(cand_ip, ipaddress.IPv6Address):
                            return _ipv6_prefix64(str(cand_ip))
                        return str(cand_ip)
                except ValueError:
                    continue
            # 如果全部是可信代理 IP，则回退到 peer
            return peer if peer else None

    # 无信任代理配置，直接返回 peer 地址
    # N168 P9: ::ffff:a.b.c.d 先解映射
    peer_ip = _unmap_ipv4(peer)
    if peer_ip is not None and not isinstance(peer_ip, ipaddress.IPv6Address):
        return str(peer_ip)
    # IPv6 归一化为 /64
    if ":" in peer:
        return _ipv6_prefix64(peer)
    return peer
