# 注册、认证与字符配额设计（Night 160）

**范围：** 设计稿，不包含任何实现。本方案针对现有 FastAPI + SQLite 后端、单页 React 前端，以及同步 OCR、异步 OCR 和 NDL 整本导入接口。

## 1. 已拍板规则与方案总览

- 认证方式：邮箱 + 密码；新注册必须完成邮箱验证后才成为正式会员。
- 未登录访客：每日最多处理 **5,000 个有效字符**，按客户端 IP 归属；同一 IP 下访客共享额度。
- 已验证会员：每日最多处理 **70,000 个有效字符**，按用户账号归属；登录后的会员额度不再按 IP 共享。
- 日界线：UTC 每日 00:00；返回当前 UTC 配额周期和 `reset_at`，前端显示本地时间时只做展示转换。
- 配额字符：应用 Unicode NFC 后，在送入訓読处理的白文中统计 Unicode 码点；所有 Unicode 空白字符不计，其余字符（汉字、假名、标点、数字等）均计 1。空白归一后为空的输入仍按现有规则返回 400。
- 同一文本每次重新提交都会再次计费；OCR 识别本身不扣字符额度，文字进入訓読处理时扣费。原始 EPUB 导出不扣字符额度。
- 配额按准入时预占，成功完成訓読后确认；处理失败或取消则释放预占。数据库写入配额失败时拒绝处理，不得绕过配额继续执行。

理由：身份、字符数和 UTC 周期均能由服务端确定；预占避免并发请求同时检查余额而超额。IP 共享是访客额度的明确边界，代价是 NAT/校园网/家庭网络用户共享 5,000 字，这一点在界面需明示。

## 2. 注册、登录、登出

### 注册与邮箱验证

1. `POST /api/auth/register` 接收邮箱、密码；邮箱 trim 后以 Unicode casefold 规范化并唯一索引。密码不 trim，避免悄悄改变用户输入。
2. 密码长度采用 12–128 个 Unicode 码点；不强制大小写/数字/符号组合，不接受已知常见密码（实现时使用本地维护的小型拒绝列表，不把密码发送到外部检查服务）。超长输入在哈希前拒绝，避免资源消耗攻击。
3. 注册成功创建 `unverified` 用户并寄送一次性验证链接。响应不透露邮箱是否已注册；对重复邮箱返回同样的通用提示。尚未验证的账号不能创建已登录会员会话，使用访客额度。
4. 验证链接令牌由 CSPRNG 生成至少 256 bit 随机值，数据库仅存令牌 SHA-256；有效期 24 小时、一次性使用。验证成功后激活账号，并建立登录会话。
5. 前端提供注册、验证结果、重新发送验证邮件入口；发送频率按邮箱和 IP 限制，避免邮件轰炸。

### 登录与登出

- `POST /api/auth/login`：邮箱 + 密码验证。邮箱不存在、密码错误、未验证统一返回通用错误，避免枚举账号；对账号和 IP 双维度限速。正确但未验证时提示检查邮件，不签发会员会话。
- 密码哈希：使用 `pwdlib[argon2]` 的 Argon2id 密码哈希（随机 salt，由库管理）；参数按上线主机实测调到约 200–500 ms/次，并记录参数版本以便未来重哈希。禁止明文、可逆加密、SHA-256 直接存密码；不自行实现哈希算法。该依赖目前不在 `backend/requirements.txt`，由实现夜显式添加并锁定可复现版本。
- 会话：服务器端 opaque bearer token，CSPRNG 生成 256 bit；浏览器只持有 HttpOnly、Secure、SameSite=Lax cookie，SQLite 仅保存 token 的 SHA-256 摘要。会话空闲 7 天过期、绝对 30 天过期；每次成功认证活动更新 `last_seen_at`，但不延长绝对上限。登出立即撤销当前会话；账户改密/重置密码后撤销该用户全部会话。
- `GET /api/auth/me` 返回最小用户资料和角色/验证状态；`POST /api/auth/logout` 撤销当前会话并清除 cookie。所有非只读状态变更的认证端点校验 `Origin`，并使用 SameSite cookie 与 CSRF token 双重保护。

**选择服务器会话而非 JWT：** 本服务是单体 FastAPI + SQLite，没有多服务验证需求；服务端会话能即时撤销、改密时统一失效，避免 JWT 刷新/吊销黑名单复杂度。横向扩容时需将会话存储迁移到共享数据库/缓存，不能继续依赖进程内状态。

## 3. 密码恢复与邮件通道

- `POST /api/auth/password/forgot` 对存在/不存在邮箱均返回相同成功文案与大致一致响应时间；按邮箱/IP 限流。
- 对已验证账号发送一次性重置链接。随机令牌至少 256 bit，数据库只存 SHA-256 摘要，有效期 30 分钟、成功后立即作废；新建重置令牌时撤销该邮箱之前未使用的重置令牌。
- `POST /api/auth/password/reset` 校验令牌、密码长度与拒绝列表，事务内改哈希、消费令牌、撤销全部现存会话。不得把密码或明文令牌写入日志。
- 邮件通道推荐标准 SMTP Submission + STARTTLS（端口 587），配置从环境变量/部署 secret 注入：`KANBUN_SMTP_HOST/PORT/USER/PASSWORD/FROM`、公开 HTTPS `KANBUN_PUBLIC_BASE_URL`；生产必须验证 TLS 证书，禁止把密钥提交到仓库。发送失败时不激活用户/不声称邮件已发出，返回可重试的通用提示并记录不含令牌的服务端错误。
- 当前仓库没有邮件发送实现或 SMTP 配置；NEC 部署是否允许外发邮件尚无证据。采用 SMTP 是接口/部署方案，不声称当前环境已具备投递能力。上线门禁：先由部署方提供可用 SMTP 凭据和可达性验证；若不可用，注册/验证/找回不得对公众开放，不能用“仅打印链接到日志”替代生产邮件。

## 4. 配额定义、扣费时机与 API 行为

### 记账模型

`quota_usage` 以 `(subject_type, subject_id, period_start_utc)` 唯一标识一个额度主体和日周期，记录 `limit_chars`、`committed_chars`、`reserved_chars`。主体为 `user` 或 `guest_ip`。访客 IP 不原样持久化：以服务端 secret 对规范化 IP 做 HMAC-SHA256，数据库存摘要；IPv4 按单地址，IPv6 按 /64 网段归一化。只信任显式配置的反向代理网段所提供的转发头，否则使用 TCP peer 地址；不得直接信任任意 `X-Forwarded-For`。

每次訓読请求在昂贵处理前，以 SQLite `BEGIN IMMEDIATE` 原子执行：确定当前主体/UTC 周期、创建或读取 usage 行、校验 `committed + reserved + requested <= limit`，通过后插入 `quota_events` 的 `reserved` 事件并增加预占值；否则返回 HTTP 429，响应含 `limit`、`used`、`requested`、`reset_at`。运算成功后在事务内将事件改为 `committed` 并将预占转为已用；引擎异常、明确取消或服务端处理失败则释放预占并标记 `released`。请求进程崩溃导致遗留预占时，预占关联的 lease 在 15 分钟后由清理任务释放；提交事件必须可幂等重试，不能重复扣费。

只将真正进入訓読计算且成功返回的字符计入已用量；准入预占保障并发容量，失败不消耗额度。若用户断开连接但计算已成功完成，仍确认扣费。相同文本重复处理照常计费，因为每次都会消耗处理资源。

### 各端点计费范围

- `POST /api/kundoku`：对规范化后的 `req.text` 预占/结算；超额在引擎运行前返回 429。
- `POST /api/ocr`、`/api/ocr/batch`、`/api/ocr/batch/async`：单纯 OCR 不扣字符数，因尚未请求訓読；另加上传字节、文件数、请求频率限制。用户随后提交识别结果到 `/api/kundoku` 时按字符计费。
- `POST /api/books/import`：整本导入会在内部对每个非空 OCR 页面调用訓読，必须按页预占并结算，禁止绕开 `/api/kundoku` 的公共额度层。遇到额度不足时任务以 `quota_exceeded` 结束，保留已完成页面，未处理页面不计费；取消/失败页释放预占。
- `/api/history`、EPUB 导出、任务状态查询、登录/验证等不扣字符额度；这些仍需速率限制。`POST /api/export/epub` 的原始客户端章节导出只做现有章节数/请求体大小限制，不视为訓読计算。

### 查询与前端提示

新增 `GET /api/quota`，返回主体类型、每日上限、已确认字符、预占字符、剩余额度、UTC `period_start` 和 `reset_at`。前端在主界面显示“访客 5,000/日（按网络 IP 共享）”或“会员 70,000/日”及剩余数；401 提供登录/注册入口；429 显示重置时刻与本次字符数，不自动重试，不清空输入。密码、会话 cookie、邮件令牌不进入 localStorage；只有服务端 cookie 保存会话凭据。

## 5. 数据结构与迁移

在现有 `backend/db.py` 的 `init_db()` 采用幂等迁移新建表，不改写或删除旧数据：

- `users(id, email_normalized UNIQUE, password_hash, status, email_verified_at, created_at_utc, updated_at_utc)`；status 至少 `unverified|active|disabled`。
- `auth_sessions(id, user_id FK, token_hash UNIQUE, created_at_utc, last_seen_at_utc, idle_expires_at_utc, absolute_expires_at_utc, revoked_at_utc)`；索引 `user_id` 与有效期。
- `email_tokens(id, user_id FK, purpose, token_hash UNIQUE, created_at_utc, expires_at_utc, consumed_at_utc)`；purpose 为 `verify|password_reset`，索引用户、purpose、过期时间。
- `quota_usage(id, subject_type, subject_id, period_start_utc, limit_chars, committed_chars DEFAULT 0, reserved_chars DEFAULT 0, updated_at_utc, UNIQUE(subject_type, subject_id, period_start_utc))`。
- `quota_events(id, event_key UNIQUE, subject_type, subject_id, period_start_utc, request_chars, status, lease_expires_at_utc, created_at_utc, settled_at_utc)`；status 为 `reserved|committed|released`，索引主体/周期/status/lease。
- 给 `requests` 增加可空 `user_id` 与 `guest_subject_id`，新记录必须且只能设置一个主体；查询历史按当前主体过滤。旧记录保持原值，不自动归给首个注册用户；旧全局历史不向任何新账号暴露。`prev_request_id` 跨主体引用必须拒绝。

所有新时间字段使用 UTC ISO-8601 `Z` 时间戳，SQLite 事务由短事务保护，昂贵的 OCR/訓読不在数据库锁内执行。实现前需确定现有本地数据库备份和迁移回滚方案；迁移只加表/列，不丢旧数据。

## 6. 后端、前端改造边界

### 后端

- 新增 `backend/auth.py`：邮箱规范化、Argon2id、会话 cookie 解析、CSRF/Origin 验证、认证依赖、令牌生成/消费。
- 扩展 `backend/db.py`：上述表、原子配额预占/结算/释放函数、按主体隔离历史与请求查询；避免在 route 层拼接 SQL。
- 新增认证/配额 endpoints：`POST /api/auth/register|verify|login|logout|password/forgot|password/reset`、`GET /api/auth/me`、`GET /api/quota`；确认具体路由命名保持统一 REST 风格即可，不改变其语义约束。
- 在 `/api/kundoku` 入口处统一执行主体解析、预占、结算；将相同策略应用到整本导入的内部訓読调用。认证后的历史、EPUB GET 导出和异步任务资源均须按 owner 过滤。
- 现有 `_JOBS`、`_BOOK_JOBS` 只在进程内存保存且没有 owner。每个 job 必须记录 `owner_type/owner_id`；创建、轮询、取消、取结果时执行 owner 校验，不存在与非本人资源均返回相同 404。job 在重启后丢失的现状本夜不要求改为持久化。
- CORS 明确允许的前端 origin 并设置 `allow_credentials=True`；不能使用 `*` 搭配凭据。部署反向代理需强制 HTTPS、安全 cookie，并有可信代理列表。

### 前端

- `frontend/src/App.tsx` 增加 auth/quota 状态、注册/登录/登出、验证提示、密码找回表单及剩余配额组件；请求使用 `credentials: 'include'`，401 刷新登录状态，429 展示服务端重置时刻。
- 继续保留访客当前 OCR/訓読流程；注册/验证失败不丢输入。邮箱验证和密码找回表单通过通用状态反馈，不暴露邮箱是否存在。
- 所有 API 成功/失败、轮询任务、历史与 EPUB 路由都需携带 cookie；登出后清空前端私有历史/job 数据并重新获取访客视图。
- `App.tsx`/`App.css` 当前干净；实现夜再按增量修改，不把设计夜误作实现提交。

## 7. 安全、滥用和隐私保护

- 对注册、登录、验证重发、找回密码、OCR 上传、job 创建和通用 API 设按 IP/账号的速率限制；失败登录逐步退避，避免永久锁号造成拒绝服务。验证码/挑战作为观察到滥用后的可选升级，不作为初版硬依赖。
- 注册/登录/找回使用统一错误文案；一次性 token 使用恒时摘要比较（或安全库等价实现）、短有效期、一次性消费。对邮件发送、认证失败与额度异常做审计，但不记录密码、完整令牌、上传图像或完整正文。
- 参数校验限制输入文本长度、图片体积/张数、并发导入数和 EPUB 请求体；异步任务结果、历史和导出执行主体权限检查，防止 IDOR。客户端提供的 `user_id`、`owner_id`、转发 IP 一律不作为身份凭据。
- Cookie：`HttpOnly; Secure; SameSite=Lax; Path=/`；生产仅 HTTPS。状态变更校验 CSRF token 与 `Origin`。CORS allowlist 精确到部署源。
- 登录会话、验证令牌、重置令牌、配额准入均有过期和清理策略；邮箱及 IP HMAC secret 通过部署 secret 管理并支持轮换计划。
- IP 配额会影响共享网络中的访客；界面明确说明并引导注册。不得通过浏览器指纹或隐蔽追踪扩展访客身份。

## 8. 2–3 夜实施顺序与验收门

### Night 161 — 数据层与认证基础

新增依赖、SQLite 幂等迁移、密码哈希、注册/验证邮件、登录/登出、服务器会话、CSRF/Origin 保护、me endpoint。以测试 SMTP sink 验证邮件内容/令牌流程；生产邮件可达性在部署凭据到位后单独验证。验收：覆盖重复邮箱通用响应、哈希不存明文、过期/重放 token、未验证不能获得会员会话、会话吊销、Cookie 属性、并发登录失败限速；完整 pytest、README facts、夜间 acceptance。

### Night 162 — 配额和资源授权

实现 UTC 日配额原子 reserve/commit/release、IP HMAC 访客主体、会员主体、`/api/quota`；接入 `/api/kundoku`、整本导入按页扣费、历史/EPUB owner 隔离及 OCR/book job owner 校验。验收：多线程并发不超限、恰好等于上限通过/多 1 字拒绝、UTC 午夜边界、异常释放与过期 lease 回收、匿名 IP 隔离、NAT 共享、不同账号数据隔离、非本人 job 统一 404、失败不重复扣费。

### Night 163（需要时）— 前端收口与上线准备

在 `App.tsx` 建立认证/配额 UI，覆盖登录后刷新、登出、401/429、验证/找回及输入保留；完成安全配置和部署文档。验收：前端构建与真实浏览器流程、允许源 CORS + credential、生产 HTTPS/Secure cookie、SMTP sink 或部署 SMTP 实测、完整 pytest/README facts/acceptance；发现缺陷则修复，不为凑夜数空做第三夜。

**上线阻断条件：** SMTP 未提供且实测不可达、HTTPS/cookie 配置不成立、数据库迁移没有备份/回滚方案、job/历史/EPUB 任一路径仍能跨主体读取、或并发配额测试超额时，不开放注册或宣称配额已强制生效。
