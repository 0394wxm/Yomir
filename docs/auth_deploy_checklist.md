# 上线安全检查清单（Night 163）

本清单对应 `docs/auth_quota_design.md` §8 的「上线阻断条件」，逐条给出**当前状态**、
**配置方法**与**验证命令**。凡标注「未闭合」的项，按设计稿规定**不得开放注册、
不得宣称配额已强制生效**。

状态日期：2026-12-10（Night 163）。Night 166（2026-12-12）只在 §3「部署要点」第 3 条下补了两条（可信代理网段与 `X-Forwarded-For`），其余未动。
本地实测环境：Python 3.12 / SQLite / Vite 7.3.8 / 127.0.0.1 同源（vite proxy）。

---

## 1. 阻断条件总览

| # | 阻断条件 | 当前状态 | 结论 |
|---|---------|---------|------|
| B1 | SMTP 未提供且实测不可达 | 本机 SMTP sink 实测可达；**生产 SMTP 未配置、未实测** | **未闭合** |
| B2 | HTTPS / Secure cookie 配置不成立 | 机制已实现且可验证；**生产 HTTPS 未部署** | **未闭合** |
| B3 | 数据库迁移没有备份 / 回滚方案 | 迁移幂等、可先备份再迁移；本节给出命令 | 机制成立（需按 §4 执行） |
| B4 | job / 历史 / EPUB 任一路径仍能跨主体读取 | pytest 隔离用例全绿 | **已闭合**（自动化） |
| B5 | 并发配额测试超额 | pytest 并发用例全绿 | **已闭合**（自动化） |

> 结论：**B1、B2 未闭合前，不得开放注册，不得对外宣称「配额已强制生效」。**
> B4/B5 由自动化测试覆盖，但生产环境仍应按 §5 复跑一次。
>
> **拍板记录（2026-12-11 用户拍板）**：B1/B2 未闭合，按「前端可用、注册关闭」上线；B1/B2 闭合前不得开放注册。

---

## 2. B1 邮件通道（SMTP）

### 需要的环境变量

| 变量 | 说明 | 示例 |
|------|------|------|
| `KANBUN_SMTP_HOST` | SMTP 服务器地址，**未设置时发信直接失败** | `smtp.example.com` |
| `KANBUN_SMTP_PORT` | 端口，默认 587 | `587` |
| `KANBUN_SMTP_USER` | 登录用户名（可为空） | `noreply@example.com` |
| `KANBUN_SMTP_PASSWORD` | 登录密码 / 应用专用密码（可为空） | `********` |
| `KANBUN_SMTP_FROM` | 发件人地址，默认 `noreply@kanbun.local` | `noreply@example.com` |
| `KANBUN_SMTP_USE_TLS` | 是否 STARTTLS，默认 `1`；本地 sink 设 `0` | `1` |
| `KANBUN_PUBLIC_BASE_URL` | 邮件里验证/重置链接的前缀，**必须是对外可访问的前端地址** | `https://kanbun.example.com` |

### 已完成的实测（本机，2026-12-10）

- 本地 SMTP sink（`127.0.0.1:8025`，见 `eval/n163_browser_walkthrough.txt`）
  收到注册验证邮件，正文含 `{KANBUN_PUBLIC_BASE_URL}/verify?token=...` 链接。
- 注册 → 收信 → 验证 → 拿到会员会话，全链路在真实浏览器走查通过（10 步）。

### 尚未完成的（阻断项）

- 真实 SMTP 服务商（如 SES / 企业邮箱）的连通性、退信率、SPF/DKIM 未测。
- 因此 `KANBUN_SMTP_HOST` 一旦指向真实服务器，**必须先手动发一封测试信确认可达**，
  再开放注册。

### 验证命令

```bash
# 配置后，注册一个测试邮箱，观察服务端日志与收件箱
curl -s -X POST http://127.0.0.1:8000/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"smtp-probe@example.com","password":"ValidPassword#2026"}'
# 服务端日志若出现 "SMTP send failed"，说明配置不通，不得开放注册
```

---

## 3. B2 HTTPS 与 Secure Cookie

### 机制

`backend/auth.py::set_auth_cookies` 的判定：

```python
is_secure = request.url.scheme == "https" or os.environ.get("KANBUN_SECURE_COOKIE", "").strip() == "1"
```

- 走 HTTPS（且反向代理正确传递 `X-Forwarded-Proto`）时自动 `Secure`。
- 反向代理终止 TLS、后端只见 http 时，必须显式设 `KANBUN_SECURE_COOKIE=1`。
- 反之，若在纯 HTTP 环境误设 `KANBUN_SECURE_COOKIE=1`，浏览器不会回传 Cookie，
  登录会「静默失效」——这是本项最容易踩的坑。

### Cookie 属性（已实测，见 `eval/n163_cookie_csrf.txt` + `tests/test_night163_secure_cookie.py`）

| Cookie | HttpOnly | Secure（本地 http） | SameSite | Path |
|--------|---------|--------------------|----------|------|
| `session_id` | true | false | Lax | / |
| `csrf_token` | false | false | Lax | / |

生产 HTTPS 下 `Secure` 应为 true，需在部署后复核。

**N163 自动化验证**：`KANBUN_SECURE_COOKIE=1` 时 `session_id` 与 `csrf_token` 均带 `Secure`，默认（无配置）则不带 `Secure`。对应用例：
- `test_session_cookie_not_secure_by_default`
- `test_session_cookie_secure_with_env_flag`

### 部署要点

1. 反向代理（Nginx / Caddy）必须设置
   `proxy_set_header X-Forwarded-Proto $scheme;`
   否则 `request.url.scheme` 恒为 `http`，`Secure` 不会自动加。
2. 或直接设 `KANBUN_SECURE_COOKIE=1`（TLS 终止在代理时推荐）。
3. 生产必须设 `KANBUN_TRUSTED_PROXIES=<代理网段>`，
   否则所有访客会被识别成代理 IP，**共享同一份 5,000 字配额**（配额被误伤）。

   Night 166 补充两条（都来自 N165 对 `get_client_ip` 的修复，见 `REPORT_NIGHT165.md` §5、`backend/auth.py:357-379`）：

   - **网段必须包含反向代理连到后端时的源地址**（后端只监听 `127.0.0.1` 时，就是 `127.0.0.1/32`）。
     后端只在 TCP 对端落在这个网段内时才读 `X-Forwarded-For`；网段配错的表现同样是所有访客共享一份配额。
     后端若用双栈监听（`--host ::`），IPv4 代理会以 `::ffff:127.0.0.1` 这种形式出现，不被 IPv4 网段匹配——
     这种情况代码未处理（`REPORT_NIGHT165.md` §11-4），所以后端要按 `README.md` 的部署写法只监听 `127.0.0.1`。
   - **反向代理必须自己设置 `X-Forwarded-For`**，不要把客户端自带的这个头原样转给后端。单层反代：
     ```nginx
     proxy_set_header X-Forwarded-For $remote_addr;
     ```
     应用取的是头里**右侧第一个不在可信网段内的地址**（`backend/auth.py:379-406`）。客户端自带的头若被原样转过来，
     访客可以自报 IP 换身份，绕过按 IP 的配额与限流。这一条按 nginx 的默认行为判断（默认不新增该头、但会透传客户端的），
     **未在真实反代上实测**；部署后用 `docs/prod_smoke_checklist.md` 的 S33／S34 验证。

### 验证命令

```bash
# 部署后确认 Set-Cookie 带 Secure
curl -sI -X POST https://kanbun.example.com/api/auth/login \
  -H 'Content-Type: application/json' -d '{"email":"...","password":"..."}' \
  | grep -i set-cookie
# 期望看到 session_id=...; HttpOnly; Secure; SameSite=lax
```

---

## 4. B3 数据库迁移的备份与回滚

### 迁移性质

- 迁移在 `backend/db.py::init_db()`，**幂等**（`CREATE TABLE IF NOT EXISTS` ＋
  `ALTER TABLE ... ADD COLUMN` 前先查 `PRAGMA table_info`）。
- 新增对象：`users` / `auth_sessions` / `email_tokens` /
  `quota_usage` / `quota_events` 表，`requests` 表新增
  `user_id` / `guest_subject_id` 列。
- 迁移**不删列、不改既有列类型**，因此回滚只需恢复备份文件。

### 上线前必做（按顺序）

```bash
# 1) 停服务（避免迁移中写入）
# 2) 备份（用 SQLite 在线备份 API，别直接 cp 正在写入的库）
python -c "import sqlite3;s=sqlite3.connect('kanbun.db');d=sqlite3.connect('kanbun.db.bak-$(date +%Y%m%d)');s.backup(d);d.close();s.close()"
# 3) 校验备份可打开且表数一致
python -c "import sqlite3;print(sqlite3.connect('kanbun.db.bak-YYYYMMDD').execute(\"select count(*) from sqlite_master where type='table'\").fetchone())"
# 4) 启动服务，init_db() 自动迁移
# 5) 复核表与列
python -c "import sqlite3;c=sqlite3.connect('kanbun.db');print([r[1] for r in c.execute('pragma table_info(requests)')])"
# 6) 冒烟：/health + 一次 /api/kundoku
```

### 回滚

```bash
# 停服务 -> 用备份覆盖 -> 重启 -> 复核
mv kanbun.db kanbun.db.failed-$(date +%Y%m%d)
mv kanbun.db.bak-YYYYMMDD kanbun.db
```

> 注意：回滚会丢失迁移后产生的数据（新用户、配额流水）。这是可接受的，
> 因为回滚本身就是「上线失败」的动作；若要保留，先另存一份再覆盖。

---

## 5. B4 / B5 跨主体隔离与并发配额

自动化覆盖位置：`tests/test_night162_quota.py`

| 用例 | 覆盖内容 |
|------|---------|
| `test_concurrent_reserve_quota` | 多线程并发预占不超额（20 线程 × 400 字 vs 5,000 上限） |
| `test_job_owner_isolation_returns_404` | 非本人 OCR/整本导入 job 返回 404 |
| `test_history_and_epub_owner_isolation` | history / EPUB 按主体过滤 |
| `test_cross_subject_prev_request_id_rejected` | 跨主体 `prev_request_id` 拒绝 |
| `test_quota_exactly_at_limit_passes_one_more_rejected` | 恰好到上限通过、多 1 字 429 |
| `test_quota_utc_midnight_rollover_resets` | UTC 跨日归零 |
| `test_book_import_quota_exceeded_keeps_done_pages` | 整本导入超额时保留已完成页 |

生产环境复跑建议（部署后、开放注册前）：

```bash
pytest tests/test_night162_quota.py -q
```

---

## 6. 其他必须配置的环境变量

| 变量 | 必要性 | 说明 |
|------|--------|------|
| `KANBUN_REGISTRATION_ENABLED` | **生产建议显式设 `0`** | 注册开关（N168 N1）。未设或 `"1"` = 按 B1 SMTP 可达性决定；设 `"0"` = 直接返回 503「注册暂未开放」，不建用户行、不发信、不扣配额。**B1 SMTP 闭合前必须设 `0`**（与拍板记录一致：B1/B2 未闭合前不得开放注册）。 |
| `KANBUN_IP_SECRET` | **生产必填** | 访客 IP HMAC 密钥。未设时用代码内测试默认值，**所有部署共用同一密钥**，等于访客主体可被跨站关联。 |
| `KANBUN_TRUSTED_PROXIES` | 有反向代理时必填 | 逗号分隔网段，用于正确解析 `X-Forwarded-For`。 |
| `KANBUN_ALLOWED_ORIGINS` | 分域部署时必填 | 逗号分隔精确 Origin，如 `https://kanbun.example.com`。**同源部署留空**。禁止写 `*`。 |
| `KANBUN_DB` | 建议显式 | SQLite 文件绝对路径，避免随 CWD 漂移。 |
| `KANBUN_LLM_API_KEY` 等 | 按需 | LLM 現代語訳/語釈；无 key 时返回占位，不影响认证与配额。 |

### 关于 `KANBUN_ALLOWED_ORIGINS`（N163 新增）

- 默认不设置 → 不挂载 CORS 中间件，前后端同源，行为与上线前完全一致。
- 设置后：
  - 只对白名单 Origin 返回 `Access-Control-Allow-Origin`，且
    `Access-Control-Allow-Credentials: true`；
  - CSRF 的 Origin/Referer 校验同步放行白名单，否则分域部署会所有写请求 403。
- 验证：`pytest tests/test_night163_cors.py -q`（7 项）。

---

## 7. 上线前最终检查表

- [ ] B1：真实 SMTP 测试信可达，服务端日志无 `SMTP send failed`
- [ ] B2：`Set-Cookie` 含 `Secure`，`X-Forwarded-Proto` 已透传
- [ ] B3：迁移前备份文件存在且可打开，回滚步骤演练过
- [ ] B4/B5：`pytest tests/test_night162_quota.py -q` 全绿
- [ ] `KANBUN_IP_SECRET` 已设且未入库
- [ ] `KANBUN_REGISTRATION_ENABLED=0`（B1 SMTP 闭合前注册必须关闭，N168 N1）
- [ ] `KANBUN_TRUSTED_PROXIES` 已按实际代理网段设置
- [ ] 分域部署时 `KANBUN_ALLOWED_ORIGINS` 已设且无 `*`
- [ ] 全量 `pytest` 通过、`tools/verify_readme_facts.py` 28/28
- [ ] `tools/accept_night.py 163` 除 repo_clean 外全绿
