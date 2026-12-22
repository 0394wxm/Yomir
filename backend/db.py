# -*- coding: utf-8 -*-
"""
db.py — SQLite 持久化（Night 2 建表 / Night 7 历史记录扩展 / Night 161 认证数据层）。

requests : id, hakubun(提交白文), ocr_hakubun(OCR 原始白文，纠错基线，可为 NULL),
           prev_request_id(上一条请求，用于翻回), created_at
results  : id, request_id, kaeriten_text, kakikudashi, created_at

历史翻回：GET /api/history（main.py）按 id 倒序返回 requests⋈results。

N161 认证表（幂等迁移，只加表不删旧数据）：
users        : id, email_normalized(UNIQUE), password_hash, status, email_verified_at, created_at_utc, updated_at_utc
auth_sessions: id, user_id(FK), token_hash(UNIQUE), created_at_utc, last_seen_at_utc,
               idle_expires_at_utc, absolute_expires_at_utc, revoked_at_utc
email_tokens : id, user_id(FK), purpose(verify|password_reset), token_hash(UNIQUE),
               created_at_utc, expires_at_utc, consumed_at_utc
"""
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone

DB_PATH = os.environ.get("KANBUN_DB", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kanbun.db"))

_LOCK = threading.Lock()


def utc_now_iso():
    """N161: 所有新时间字段统一用 UTC ISO-8601 结尾带 Z。"""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def _column_exists(conn, table, column):
    cur = conn.execute("PRAGMA table_info(%s)" % table)
    return any(row[1] == column for row in cur.fetchall())


def init_db():
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS requests ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " hakubun TEXT NOT NULL,"
                " created_at TEXT NOT NULL)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS results ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " request_id INTEGER NOT NULL REFERENCES requests(id),"
                " kaeriten_text TEXT NOT NULL,"
                " kakikudashi TEXT NOT NULL,"
                " created_at TEXT NOT NULL)")
            # Night 7 迁移：纠错工作流需要的两列（存在则跳过）
            if not _column_exists(conn, "requests", "ocr_hakubun"):
                conn.execute("ALTER TABLE requests ADD COLUMN ocr_hakubun TEXT")
            if not _column_exists(conn, "requests", "prev_request_id"):
                conn.execute("ALTER TABLE requests ADD COLUMN prev_request_id INTEGER")
            # N198 履歴完全復元：現代語訳・語釈も results に保存（旧行は NULL）
            if not _column_exists(conn, "results", "modern"):
                conn.execute("ALTER TABLE results ADD COLUMN modern TEXT")
            if not _column_exists(conn, "results", "glossary_json"):
                conn.execute("ALTER TABLE results ADD COLUMN glossary_json TEXT")
            # Night 161 认证表（幂等：全部 CREATE TABLE IF NOT EXISTS，旧数据不动）
            conn.execute(
                "CREATE TABLE IF NOT EXISTS users ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " email_normalized TEXT NOT NULL UNIQUE,"
                " password_hash TEXT NOT NULL,"
                " status TEXT NOT NULL DEFAULT 'unverified',"
                " email_verified_at TEXT,"
                " created_at_utc TEXT NOT NULL,"
                " updated_at_utc TEXT NOT NULL)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS auth_sessions ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,"
                " token_hash TEXT NOT NULL UNIQUE,"
                " created_at_utc TEXT NOT NULL,"
                " last_seen_at_utc TEXT NOT NULL,"
                " idle_expires_at_utc TEXT NOT NULL,"
                " absolute_expires_at_utc TEXT NOT NULL,"
                " revoked_at_utc TEXT)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS email_tokens ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,"
                " purpose TEXT NOT NULL CHECK (purpose IN ('verify', 'password_reset')),"
                " token_hash TEXT NOT NULL UNIQUE,"
                " created_at_utc TEXT NOT NULL,"
                " expires_at_utc TEXT NOT NULL,"
                " consumed_at_utc TEXT)")
            # N162 配额表（幂等：全部 CREATE TABLE IF NOT EXISTS，旧数据不动）
            conn.execute(
                "CREATE TABLE IF NOT EXISTS quota_usage ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " subject_type TEXT NOT NULL CHECK (subject_type IN ('user', 'guest_ip')),"
                " subject_id TEXT NOT NULL,"
                " period_start_utc TEXT NOT NULL,"
                " limit_chars INTEGER NOT NULL,"
                " committed_chars INTEGER NOT NULL DEFAULT 0,"
                " reserved_chars INTEGER NOT NULL DEFAULT 0,"
                " updated_at_utc TEXT NOT NULL,"
                " UNIQUE(subject_type, subject_id, period_start_utc))")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS quota_events ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " event_key TEXT NOT NULL UNIQUE,"
                " subject_type TEXT NOT NULL CHECK (subject_type IN ('user', 'guest_ip')),"
                " subject_id TEXT NOT NULL,"
                " period_start_utc TEXT NOT NULL,"
                " request_chars INTEGER NOT NULL,"
                " status TEXT NOT NULL CHECK (status IN ('reserved', 'committed', 'released')),"
                " lease_expires_at_utc TEXT,"
                " created_at_utc TEXT NOT NULL,"
                " settled_at_utc TEXT)")
            # N162 requests 表主体列（幂等迁移：旧记录保持 NULL，不自动归属）
            if not _column_exists(conn, "requests", "user_id"):
                conn.execute("ALTER TABLE requests ADD COLUMN user_id INTEGER")
            if not _column_exists(conn, "requests", "guest_subject_id"):
                conn.execute("ALTER TABLE requests ADD COLUMN guest_subject_id TEXT")
            # 索引按设计稿 §5：配额事件按主体/周期/status/lease
            conn.execute("CREATE INDEX IF NOT EXISTS idx_quota_usage_subject ON quota_usage(subject_type, subject_id, period_start_utc)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_quota_events_subject ON quota_events(subject_type, subject_id, period_start_utc)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_quota_events_status ON quota_events(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_quota_events_lease ON quota_events(lease_expires_at_utc)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_requests_user ON requests(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_requests_guest ON requests(guest_subject_id)")
            # 索引按设计稿 §5：会话按用户与有效期，邮件令牌按用户/purpose/过期时间
            conn.execute("CREATE INDEX IF NOT EXISTS idx_auth_sessions_user ON auth_sessions(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_auth_sessions_expiry ON auth_sessions(idle_expires_at_utc)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_email_tokens_user ON email_tokens(user_id, purpose)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_email_tokens_expiry ON email_tokens(expires_at_utc)")
            conn.commit()
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# N161 认证 helper：用户 / 会话 / 邮件令牌。保持短事务，昂贵处理不占锁。
# ---------------------------------------------------------------------------


def create_user(email_normalized: str, password_hash: str) -> int:
    """注册新用户（status=unverified）。返回 user id。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO users (email_normalized, password_hash, status, created_at_utc, updated_at_utc)"
                " VALUES (?, ?, 'unverified', ?, ?)",
                (email_normalized, password_hash, now, now))
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()


def get_user_by_email(email_normalized: str):
    """按规范化邮箱取用户（未找到返回 None）。"""
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "SELECT id, email_normalized, password_hash, status, email_verified_at,"
                " created_at_utc, updated_at_utc FROM users WHERE email_normalized = ?",
                (email_normalized,))
            row = cur.fetchone()
        finally:
            conn.close()
    if not row:
        return None
    return {
        "id": row[0], "email_normalized": row[1], "password_hash": row[2],
        "status": row[3], "email_verified_at": row[4],
        "created_at_utc": row[5], "updated_at_utc": row[6],
    }


def get_user(user_id: int):
    """按 id 取用户（未找到返回 None）。"""
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "SELECT id, email_normalized, password_hash, status, email_verified_at,"
                " created_at_utc, updated_at_utc FROM users WHERE id = ?",
                (int(user_id),))
            row = cur.fetchone()
        finally:
            conn.close()
    if not row:
        return None
    return {
        "id": row[0], "email_normalized": row[1], "password_hash": row[2],
        "status": row[3], "email_verified_at": row[4],
        "created_at_utc": row[5], "updated_at_utc": row[6],
    }


def activate_user(user_id: int):
    """验证通过：status -> active，email_verified_at = now。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE users SET status = 'active', email_verified_at = ?, updated_at_utc = ?"
                " WHERE id = ?", (now, now, int(user_id)))
            conn.commit()
        finally:
            conn.close()


def update_user_password(user_id: int, password_hash: str):
    """改密：只换哈希与 updated_at（不在此撤销会话，调用方负责）。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at_utc = ? WHERE id = ?",
                (password_hash, now, int(user_id)))
            conn.commit()
        finally:
            conn.close()


def list_active_sessions(user_id: int):
    """未撤销且未绝对过期的会话（供重置密码后统一撤销）。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "SELECT id FROM auth_sessions WHERE user_id = ? AND revoked_at_utc IS NULL"
                " AND absolute_expires_at_utc > ?", (int(user_id), now))
            rows = cur.fetchall()
        finally:
            conn.close()
    return [r[0] for r in rows]


def revoke_session(session_id: int):
    """登出：撤销单个会话。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE auth_sessions SET revoked_at_utc = ? WHERE id = ? AND revoked_at_utc IS NULL",
                (now, int(session_id)))
            conn.commit()
        finally:
            conn.close()


def revoke_all_sessions(user_id: int):
    """改密/重置后撤销该用户全部现存会话（保留已撤销行不动）。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE auth_sessions SET revoked_at_utc = ?"
                " WHERE user_id = ? AND revoked_at_utc IS NULL",
                (now, int(user_id)))
            conn.commit()
        finally:
            conn.close()


def create_session(user_id: int, token_hash: str, idle_expires_at: str, absolute_expires_at: str):
    """签发会话，返回 session id。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO auth_sessions (user_id, token_hash, created_at_utc, last_seen_at_utc,"
                " idle_expires_at_utc, absolute_expires_at_utc) VALUES (?, ?, ?, ?, ?, ?)",
                (int(user_id), token_hash, now, now, idle_expires_at, absolute_expires_at))
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()


def consume_session(token_hash: str, now_iso: str):
    """校验会话：未撤销、未绝对过期、未空闲过期则返回 session dict；否则 None。
    成功时顺带刷新 last_seen（不延长绝对上限）。"""
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "SELECT id, user_id, revoked_at_utc, idle_expires_at_utc, absolute_expires_at_utc"
                " FROM auth_sessions WHERE token_hash = ?", (token_hash,))
            row = cur.fetchone()
            if row is None:
                return None
            sid, user_id, revoked_at, idle_expires, absolute_expires = row
            if revoked_at is not None:
                return None
            if idle_expires <= now_iso or absolute_expires <= now_iso:
                return None
            conn.execute(
                "UPDATE auth_sessions SET last_seen_at_utc = ? WHERE id = ?", (now_iso, sid))
            conn.commit()
        finally:
            conn.close()
    return {"id": sid, "user_id": user_id}


def create_email_token(user_id: int, purpose: str, token_hash: str, expires_at: str) -> int:
    """签发邮件令牌（verify / password_reset）。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO email_tokens (user_id, purpose, token_hash, created_at_utc, expires_at_utc)"
                " VALUES (?, ?, ?, ?, ?)", (int(user_id), purpose, token_hash, now, expires_at))
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()


def consume_email_token(token_hash: str, now_iso: str):
    """消费邮件令牌：一次性。未消费、未过期则标记 consumed 并返回 user_id；否则 None。
    用 UPDATE ... WHERE consumed_at_utc IS NULL 保证原子一次性（并发只有一个请求成功）。"""
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "UPDATE email_tokens SET consumed_at_utc = ?"
                " WHERE token_hash = ? AND consumed_at_utc IS NULL AND expires_at_utc > ?",
                (now_iso, token_hash, now_iso))
            conn.commit()
            if cur.rowcount != 1:
                return None
            row = conn.execute(
                "SELECT user_id, purpose FROM email_tokens WHERE token_hash = ?",
                (token_hash,)).fetchone()
        finally:
            conn.close()
    return {"user_id": row[0], "purpose": row[1]}


def revoke_unused_email_tokens(user_id: int, purpose: str):
    """新建重置令牌时，撤销该邮箱之前未使用的同 purpose 令牌（防旧链接重放）。"""
    now = utc_now_iso()
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE email_tokens SET consumed_at_utc = ?"
                " WHERE user_id = ? AND purpose = ? AND consumed_at_utc IS NULL",
                (now, int(user_id), purpose))
            conn.commit()
        finally:
            conn.close()


def _parse_glossary_json(raw):
    """N198: results.glossary_json を list に戻す。旧行 NULL・壊れた値は []。"""
    if not raw:
        return []
    try:
        val = json.loads(raw)
    except (ValueError, TypeError):
        return []
    return val if isinstance(val, list) else []


def get_history(limit: int = 20, subject_type=None, subject_id=None):
    """按 id 倒序返回最近请求及其訓読结果（翻回上一条用）。

    N162: 若提供 subject_type/subject_id，只返回属于该主体的记录。
    """
    with _LOCK:
        conn = get_conn()
        try:
            if subject_type is not None and subject_id is not None:
                if subject_type == "user":
                    where = " WHERE r.user_id = ?"
                    params = [int(subject_id)]
                else:
                    where = " WHERE r.guest_subject_id = ?"
                    params = [subject_id]
                params.append(int(limit))
                cur = conn.execute(
                    "SELECT r.id, r.hakubun, r.ocr_hakubun, r.prev_request_id, r.created_at,"
                    " s.kaeriten_text, s.kakikudashi, s.modern, s.glossary_json"
                    " FROM requests r LEFT JOIN results s ON s.request_id = r.id"
                    + where +
                    " ORDER BY r.id DESC LIMIT ?", tuple(params))
            else:
                cur = conn.execute(
                    "SELECT r.id, r.hakubun, r.ocr_hakubun, r.prev_request_id, r.created_at,"
                    " s.kaeriten_text, s.kakikudashi, s.modern, s.glossary_json"
                    " FROM requests r LEFT JOIN results s ON s.request_id = r.id"
                    " ORDER BY r.id DESC LIMIT ?", (int(limit),))
            rows = cur.fetchall()
        finally:
            conn.close()
    return [
        {
            "id": row[0], "hakubun": row[1], "ocr_hakubun": row[2],
            "prev_request_id": row[3], "created_at": row[4],
            "kaeriten_text": row[5], "kakikudashi": row[6],
            "modern": row[7] or "",
            "glossary": _parse_glossary_json(row[8]),
        }
        for row in rows
    ]


def get_requests_by_ids(ids, subject_type=None, subject_id=None):
    """NIGHT52: 按 id 列表取请求（id 升序，EPUB 导出用）。

    与 get_history 同一投影；找不到的 id 不在返回里（调用方据此报 404）。
    N162: 若提供 subject_type/subject_id，只返回属于该主体的记录。
    """
    ids = [int(i) for i in ids]
    if not ids:
        return []
    with _LOCK:
        conn = get_conn()
        try:
            qmarks = ",".join("?" * len(ids))
            if subject_type is not None and subject_id is not None:
                if subject_type == "user":
                    where = " AND r.user_id = ?"
                    params = ids + [int(subject_id)]
                else:
                    where = " AND r.guest_subject_id = ?"
                    params = ids + [subject_id]
            else:
                where = ""
                params = ids
            cur = conn.execute(
                "SELECT r.id, r.hakubun, r.ocr_hakubun, r.prev_request_id, r.created_at,"
                " s.kaeriten_text, s.kakikudashi, s.modern, s.glossary_json"
                " FROM requests r LEFT JOIN results s ON s.request_id = r.id"
                " WHERE r.id IN (%s)" % qmarks + where +
                " ORDER BY r.id ASC", tuple(params))
            rows = cur.fetchall()
        finally:
            conn.close()
    return [
        {
            "id": row[0], "hakubun": row[1], "ocr_hakubun": row[2],
            "prev_request_id": row[3], "created_at": row[4],
            "kaeriten_text": row[5], "kakikudashi": row[6],
            "modern": row[7] or "",
            "glossary": _parse_glossary_json(row[8]),
        }
        for row in rows
    ]


# ---------------------------------------------------------------------------
# N162：UTC 日配额原子 reserve/commit/release 与主体解析
# ---------------------------------------------------------------------------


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
    # 剔除空白后空串仍按现有规则返回 400（调用方判断）
    return len(chars)


def _utc_period_start() -> str:
    """返回当日 UTC 周期开始时间（YYYY-MM-DDT00:00:00Z）——即 UTC 午夜。"""
    now = datetime.now(timezone.utc)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.strftime("%Y-%m-%dT00:00:00Z")


def _make_event_key(subject_type: str, subject_id: str, period_start_utc: str, *, reservation_id: str = "") -> str:
    """生成唯一的配额事件键。加入 reservation_id 使每次预占互不冲突（UNIQUE 约束安全）。

    reservation_id 为空时使用 UUID 生成，显式传入时用于幂等测试或已知场景。
    """
    import uuid as _uuid
    base = f"{subject_type}:{subject_id}:{period_start_utc}"
    if reservation_id:
        return f"{base}:{reservation_id}"
    return f"{base}:{_uuid.uuid4().hex[:12]}"


def reserve_quota(subject_type: str, subject_id: str, request_chars: int, lease_minutes: int = 15, *, reservation_id: str = ""):
    """原子预占配额。BEGIN IMMEDIATE 保证并发安全。

    返回 (event_key, limit, used_before, reset_at)：
    - event_key 为 None 表示超额（HTTP 429）
    - used_before 为预占前的 committed+reserved 用量
    """
    from datetime import datetime, timedelta, timezone

    period_start = _utc_period_start()
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    tomorrow = (now_dt + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    reset_at = tomorrow.strftime("%Y-%m-%dT00:00:00Z")

    event_key = _make_event_key(subject_type, subject_id, period_start, reservation_id=reservation_id)
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            # 1. 清理该主体/周期内已过期的 reserved lease（先回收再检查额度）
            expired_rows = conn.execute(
                "SELECT request_chars FROM quota_events"
                " WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?"
                " AND status = 'reserved' AND lease_expires_at_utc <= ?",
                (subject_type, subject_id, period_start, now_iso)).fetchall()
            if expired_rows:
                expired_total = sum(r[0] for r in expired_rows)
                conn.execute(
                    "UPDATE quota_events SET status = 'released'"
                    " WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?"
                    " AND status = 'reserved' AND lease_expires_at_utc <= ?",
                    (subject_type, subject_id, period_start, now_iso))
                conn.execute(
                    "UPDATE quota_usage SET reserved_chars = MAX(0, reserved_chars - ?),"
                    " updated_at_utc = ?"
                    " WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?",
                    (expired_total, now_iso, subject_type, subject_id, period_start))

            # 2. 读取或创建该主体/周期的使用行
            cur = conn.execute(
                "SELECT id, limit_chars, committed_chars, reserved_chars"
                " FROM quota_usage WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?",
                (subject_type, subject_id, period_start))
            row = cur.fetchone()
            if row is None:
                # 新建日：访客 5000，会员 70000
                if subject_type == "guest_ip":
                    limit_chars = 5000
                elif subject_type == "user":
                    limit_chars = 70000
                else:
                    conn.execute("ROLLBACK")
                    return None, 0, request_chars, reset_at
                conn.execute(
                    "INSERT INTO quota_usage (subject_type, subject_id, period_start_utc, limit_chars,"
                    " committed_chars, reserved_chars, updated_at_utc)"
                    " VALUES (?, ?, ?, ?, 0, 0, ?)",
                    (subject_type, subject_id, period_start, limit_chars, now_iso))
                committed = 0
                reserved = 0
                limit = limit_chars
            else:
                committed = row[2]
                reserved = row[3]
                limit = row[1]

            used_before = committed + reserved
            # 3. 检查是否还有空闲：committed + reserved + requested <= limit
            available = limit - used_before
            if request_chars > available:
                conn.execute("ROLLBACK")
                return None, limit, used_before, reset_at

            # 4. 插入 reserved 事件
            lease_expires = (now_dt + timedelta(minutes=lease_minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute(
                "INSERT INTO quota_events (event_key, subject_type, subject_id, period_start_utc,"
                " request_chars, status, lease_expires_at_utc, created_at_utc)"
                " VALUES (?, ?, ?, ?, ?, 'reserved', ?, ?)",
                (event_key, subject_type, subject_id, period_start, request_chars, lease_expires, now_iso))

            # 5. 增加 reserved_chars
            conn.execute(
                "UPDATE quota_usage SET reserved_chars = reserved_chars + ?, updated_at_utc = ?"
                " WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?",
                (request_chars, now_iso, subject_type, subject_id, period_start))
            conn.commit()
            return event_key, limit, used_before, reset_at
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            conn.close()


def commit_quota(event_key: str):
    """幂等将 quota_event 从 reserved 转为 committed，并将预占转为已用。

    幂等：若 event 已 committed 或 released，重复调用不再改变状态，不重复扣费。
    使用 BEGIN IMMEDIATE 保证并发结算的原子性。
    """
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.execute(
                "SELECT subject_type, subject_id, period_start_utc, request_chars, status"
                " FROM quota_events WHERE event_key = ?", (event_key,))
            row = cur.fetchone()
            if row is None:
                conn.execute("ROLLBACK")
                return  # 事件不存在，无需处理
            subject_type, subject_id, period_start, request_chars, status = row
            if status != "reserved":
                conn.execute("ROLLBACK")
                return  # 已 committed/released，幂等不重复扣费

            conn.execute(
                "UPDATE quota_events SET status = 'committed', settled_at_utc = ?"
                " WHERE event_key = ?", (utc_now_iso(), event_key))
            conn.execute(
                "UPDATE quota_usage SET"
                " committed_chars = committed_chars + ?,"
                " reserved_chars = MAX(0, reserved_chars - ?),"
                " updated_at_utc = ?"
                " WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?",
                (request_chars, request_chars, utc_now_iso(), subject_type, subject_id, period_start))
            conn.commit()
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            conn.close()


def release_quota(event_key: str):
    """幂等将 quota_event 从 reserved 转为 released，释放预占。

    幂等：若 event 已 committed 或 released，重复调用不再改变状态，不再退费。
    已 committed 的事件不退费（计算已成功完成）。
    使用 BEGIN IMMEDIATE 保证并发释放的原子性。
    """
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.execute(
                "SELECT subject_type, subject_id, period_start_utc, request_chars, status"
                " FROM quota_events WHERE event_key = ?", (event_key,))
            row = cur.fetchone()
            if row is None:
                conn.execute("ROLLBACK")
                return
            subject_type, subject_id, period_start, request_chars, status = row
            if status != "reserved":
                conn.execute("ROLLBACK")
                return  # 已 committed/released，幂等不处理

            conn.execute(
                "UPDATE quota_events SET status = 'released'"
                " WHERE event_key = ?", (event_key,))
            conn.execute(
                "UPDATE quota_usage SET reserved_chars = MAX(0, reserved_chars - ?),"
                " updated_at_utc = ?"
                " WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?",
                (request_chars, utc_now_iso(), subject_type, subject_id, period_start))
            conn.commit()
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            conn.close()


def get_quota_status(subject_type: str, subject_id: str):
    """返回当前主体的配额状态：limit / committed / reserved / remaining / period_start / reset_at。"""
    from datetime import datetime, timedelta, timezone
    period_start = _utc_period_start()
    now_dt = datetime.now(timezone.utc)
    tomorrow = (now_dt + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    reset_at = tomorrow.strftime("%Y-%m-%dT%H:%M:%SZ")
    if subject_type == "guest_ip":
        limit = 5000
    elif subject_type == "user":
        limit = 70000
    else:
        limit = 0
    with _LOCK:
        conn = get_conn()
        try:
            cur = conn.execute(
                "SELECT committed_chars, reserved_chars FROM quota_usage"
                " WHERE subject_type = ? AND subject_id = ? AND period_start_utc = ?",
                (subject_type, subject_id, period_start))
            row = cur.fetchone()
        finally:
            conn.close()
    if row:
        committed, reserved = row
    else:
        committed, reserved = 0, 0
    return {
        "subject_type": subject_type,
        "subject_id": subject_id,
        "limit": limit,
        "committed": committed,
        "reserved": reserved,
        "remaining": max(0, limit - committed - reserved),
        "period_start": period_start,
        "reset_at": reset_at,
    }


def _assert_prev_request_allowed(conn, prev_request_id, user_id, guest_subject_id):
    """prev_request_id 跨主体引用校验（N162）。N184: 保存前的只读判定抽成函数，
    好让 /api/kundoku 在配额预占之前就用同一规则拒绝（拒绝的请求不扣配额）。"""
    if prev_request_id is None:
        return
    cur = conn.execute(
        "SELECT user_id, guest_subject_id FROM requests WHERE id = ?",
        (int(prev_request_id),))
    prev_row = cur.fetchone()
    if prev_row is None:
        return
    prev_uid, prev_gsid = prev_row
    # 旧记录可能两者都为 NULL（N162 前的数据），不允许引用
    if prev_uid is not None:
        if user_id is None or int(user_id) != int(prev_uid):
            raise ValueError("prev_request_id 跨主体引用被拒绝")
    elif prev_gsid is not None:
        if guest_subject_id is None or guest_subject_id != prev_gsid:
            raise ValueError("prev_request_id 跨主体引用被拒绝")
    else:
        # 旧记录无主体，不允许新有主体记录引用
        raise ValueError("prev_request_id 指向旧无主体记录，跨主体引用被拒绝")


def check_prev_request_owner(prev_request_id, user_id=None, guest_subject_id=None):
    """N184: 预占配额前预检 prev_request_id 的主体归属。

    规则与 save_kundoku 完全一致（共用 _assert_prev_request_allowed），不合法时
    抛同样的 ValueError；不写库。"""
    if prev_request_id is None:
        return
    with _LOCK:
        conn = get_conn()
        try:
            _assert_prev_request_allowed(conn, prev_request_id, user_id, guest_subject_id)
        finally:
            conn.close()


def save_kundoku(hakubun: str, kaeriten_text: str, kakikudashi: str,
                 ocr_hakubun=None, prev_request_id=None,
                 user_id=None, guest_subject_id=None,
                 modern: str = "", glossary=None) -> int:
    """一次訓読成功后落库，返回 request id。

    N162: 新增 user_id / guest_subject_id。新记录必须且只能设置一个主体。
    若传递 prev_request_id，校验其主体归属——跨主体引用拒绝。
    """
    now = datetime.now().isoformat(timespec="seconds")
    with _LOCK:
        conn = get_conn()
        try:
            # 1. 校验主体：不能同时设置两个主体（user_id 与 guest_subject_id 互斥）
            #    两者都为 None 时允许（向后兼容 N162 前的测试与旧数据），
            #    API 层保证始终传入恰好一个主体。
            if user_id is not None and guest_subject_id is not None:
                raise ValueError("只能指定一个主体：user_id 或 guest_subject_id，不能两者都设")

            # 2. 校验 prev_request_id 跨主体引用（N184 起与预占前预检共用同一函数）
            _assert_prev_request_allowed(conn, prev_request_id, user_id, guest_subject_id)

            # 3. 插入请求记录
            if user_id is not None:
                cur = conn.execute(
                    "INSERT INTO requests (hakubun, ocr_hakubun, prev_request_id, user_id, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (hakubun, ocr_hakubun, prev_request_id, int(user_id), now))
            elif guest_subject_id is not None:
                cur = conn.execute(
                    "INSERT INTO requests (hakubun, ocr_hakubun, prev_request_id, guest_subject_id, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (hakubun, ocr_hakubun, prev_request_id, guest_subject_id, now))
            else:
                cur = conn.execute(
                    "INSERT INTO requests (hakubun, ocr_hakubun, prev_request_id, created_at)"
                    " VALUES (?, ?, ?, ?)",
                    (hakubun, ocr_hakubun, prev_request_id, now))
            rid = cur.lastrowid
            conn.execute(
                "INSERT INTO results (request_id, kaeriten_text, kakikudashi, modern, glossary_json, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (rid, kaeriten_text, kakikudashi, modern or "",
                 json.dumps(glossary or [], ensure_ascii=False), now))
            conn.commit()
            return rid
        finally:
            conn.close()
