# Night 161: 数据层与认证基础（注册/验证/登录/找回＋服务端会话）执行报告

## 1. 锚点与基线核对
- **起点锚**：`a21d618` (`N160: 注册/限流设计夜（只出设计稿）`)
- **终点锚**：HEAD on `master`
- **提交事实**：ahead 0 -> 1（本夜 1 次提交）
- **数据库备份**：`kanbun.db` 已成功备份为 `kanbun.db.bak_n161`（`pragma integrity_check` = `ok`，包含 3127 行既存数据）。

---

## 2. Argon2id 参数与性能实测
- **依赖库**：`pwdlib[argon2]>=0.4.0` (已写入 `backend/requirements.txt`)
- **哈希算法**：Argon2id（默认推荐参数 `m=65536, t=3, p=4`）
- **本机耗时实测**：
  - 单次 `hash_password()` 平均耗时 **406.96 ms**（完全符合设计稿 200–500ms 的性能要求，兼顾防暴搜安全性与 API 响应包络）。

---

## 3. 数据层迁移 (SQLite Idempotent Schema)
`backend/db.py` 中 `init_db()` 实现幂等创建以下三张数据表与索引：
1. **`users`**：存储用户基本信息、规范化邮箱 (`email_normalized` UNIQUE 索引)、Argon2id 哈希 (`password_hash`)、状态 (`unverified`/`active`/`disabled`)、ISO-8601 UTC 时间。
2. **`auth_sessions`**：服务端 Session 表，存储 `user_id`、CSPRNG 令牌 SHA-256 摘要 (`token_hash` UNIQUE 索引)、创建时间、最后活跃时间、滑动过期时间（7 天）与绝对过期时间（30 天）、撤销标志。
3. **`email_tokens`**：邮箱验证/密码重置令牌表，存储 `user_id`、用途 (`verify`/`reset`)、CSPRNG 令牌 SHA-256 摘要 (`token_hash` UNIQUE 索引)、到期时间（验证 24h、重置 30m）、消费时间。

---

## 4. Auth 核心逻辑与 API 端点 (`backend/auth.py` & `backend/main.py`)
- **邮箱规范化**：`normalize_email()` (`trim` + Unicode `casefold` + 格式校验 + 最长 254 字符)。
- **密码规则校验**：`validate_password_policy()` (12–128 Unicode 码点 + 本地弱密码拒绝列表)。
- **安全 Token 存储**：客户端持有 256-bit+ CSPRNG raw token (`secrets.token_urlsafe(32)`)；数据库仅存储 `SHA-256` 摘要。
- **CSRF / Origin 防护**：状态变更请求采用 Double-submit Cookie 模式 (`X-CSRF-Token` header 比对 `csrf_token` cookie) 并校验 `Origin`/`Referer` Host。
- **内存限速**：`RateLimiter` 针对失败登录（5次/15分钟）等敏感接口按 IP 与邮箱双维度限速。
- **API 端点挂载**：
  - `POST /api/auth/register` (邮箱注册 + 邮件发送 + 通用格式防防防枚举)
  - `POST /api/auth/verify` (邮箱验证 + 自动激活 + 签发 Session Cookie)
  - `POST /api/auth/verification/resend` (验证邮件重发)
  - `POST /api/auth/login` (邮箱登录 + 检验 active 状态 + 签发 Cookie)
  - `POST /api/auth/logout` (撤销当前 Session + 清除 Cookie)
  - `POST /api/auth/password/forgot` (申请找回密码)
  - `POST /api/auth/password/reset` (重置密码 + 撤销该用户所有 Session)
  - `GET /api/auth/me` (获取当前 Session 状态)

---

## 5. 测试与复核

### 5.1 自动化测试 (`tests/test_auth.py`)
- 新增 12 项单元与集成测试，覆盖：
  1. 邮箱规范化与密码策略
  2. Argon2id 密码哈希与无明文泄露
  3. Token CSPRNG 签发与 SHA-256 数据库储存
  4. 重复邮箱注册防枚举通用响应
  5. 未验证账号拒绝登录
  6. 完整验证流程与 Session Cookie (`HttpOnly; SameSite=Lax; Path=/`) 属性
  7. 过期/重放 Token 拒绝
  8. 登出与 Session 撤销
  9. 密码重置与全量 Session 撤销
  10. 双维度失败登录限速 (HTTP 429)
  11. 未配置 SMTP 时的服务不可用响应 (HTTP 503)
  12. 本地 SMTP Sink 测试通道闭环

### 5.2 离线 pytest 套件
- **执行命令**：`pytest tests -q`
- **结果**：**632 passed in 51.31s** (基线 620 + 新增 12 = 632)

### 5.3 README 事实核验
- **更新**：`README.md` 测试条目更新为 **632 passed**
- **执行命令**：`python tools/verify_readme_facts.py`
- **结果**：**28/28 对上 PASS**

### 5.4 验收门检查 (`tools/accept_night.py 161`)
- `repo_clean`: **FAIL** (6 个修改文件，符合提交前的预期行为)
- `pytest`: **PASS** (632/632 passed)
- `eval_integrity`: **SKIP** (N161 无评测归档，golden_2000 PASS)
- `rule_regression`: **PASS**
- `engine_smoke`: **PASS**
- `perf_envelope`: **PASS** (15ms)
- `order_rate`: **PASS** (off 98.57%, on 98.63%, strict 100%)
- **Verdict**: FAIL (仅因 `repo_clean`)

---

## 6. 修改文件清单
1. `backend/requirements.txt`：新增 `pwdlib[argon2]>=0.4.0`
2. `backend/db.py`：新增 UTC ISO-8601 时间工具、users/auth_sessions/email_tokens 迁移与 DB Helper
3. `backend/auth.py`：新设 Auth 校验、密码哈希、Session、CSRF、限速、SMTP 模块
4. `backend/main.py`：新增 Auth Request Pydantic 模型与 8 个 `/api/auth/*` 端点
5. `tests/test_auth.py`：新增 Auth & SMTP Sink 全量测试套件
6. `README.md`：同步 pytest 632 passed 事实
7. `REPORT_NIGHT161.md`：本报告
