# Night 160 Report: 注册与限流设计夜

## 1. 起点与范围控制

- **起点锚：** `master` 分支 `522495a`（N159 follow-up），`origin/master..HEAD` 数量为 0。
- **本夜性质：** **只出设计稿，不包含实现代码。** 不修改后端业务逻辑、前端 UI、词库、规则或 Golden 数据；不改动 README 统计数字；保留 `App.tsx` 和 `App.css` 的干净状态；保留既有 `eval/` 工作区改动与未跟踪文件。
- **交付产物：**
  - 设计稿：`docs/auth_quota_design.md`
  - 夜总结：`REPORT_NIGHT160.md`
  - 调度日志：`SHIFT_LOG.md` 追加 Night 160 心跳
  - 验收日志：`ACCEPT_LOG.md` 记录 Night 160 运行结果

## 2. 设计方案摘要

详细设计见 `docs/auth_quota_design.md`，核心结论如下：

1. **认证与身份**
   - 方式：邮箱 + 密码；以 `pwdlib[argon2]` 实现 Argon2id 密码哈希（独立加盐，参数实测约 200–500ms）。
   - 注册与激活：必须经过 24 小时有效的邮箱验证链接；未验证账号置于 `unverified` 状态，不能建会员会话，只能使用访客额度。
   - 找回密码：30 分钟一次性重置令牌；重置成功后撤销该邮箱所有活跃会话。

2. **会话与安全**
   - 会话机制：服务端 opaque bearer token（256-bit 随机值），数据库存 SHA-256 摘要。
   - Cookie 属性：`HttpOnly; Secure; SameSite=Lax; Path=/`；支持空闲 7 天、绝对 30 天过期。
   - 防护：所有写接口校验 `Origin` 与 CSRF token；注册/登录/找回接口具备账号与 IP 限流，避免暴力枚举和接口轰炸。

3. **邮件投递通道与部署约束**
   - 方案推荐：标准 SMTP Submission + STARTTLS（端口 587），配置通过环境变量（`KANBUN_SMTP_*`）注入。
   - 现况事实：仓库目前无邮件发送代码，环境无现有 SMTP 配置。
   - **上线阻断条件：** 部署方未配置可用 SMTP 服务前，注册、邮箱验证及找回密码功能不得对公众开放。

4. **字符配额与记账**
   - 配额上限：未登录访客 5,000 字/日（按客户端 IP HMAC 摘要归属）；已验证会员 70,000 字/日（按账号归属）。
   - 重置时刻：UTC 00:00 划定周期。
   - 字符定义：文本经 Unicode NFC 规范化后，统计传入訓読白文的有效码点；排除所有 Unicode 空白字符。
   - 扣费时机：`POST /api/kundoku` 昂贵计算前通过 SQLite `BEGIN IMMEDIATE` 事务执行预占（reserve）；訓読成功落库时转为已用（commit）；引擎抛错、手动取消或失败时释放（release）。
   - 端点边界：单纯 OCR（同步/异步）不扣字符配额；整本导入在内部按页训读预占并扣费；EPUB 导出、历史查询及任务状态查询不扣配额。

5. **资源归属与 IDOR 防护**
   - `requests` 表扩展 `user_id` 与 `guest_subject_id`；历史查询限定属于当前请求主体。
   - 内存中的异步 OCR 作业与 NDL 导入作业增设 `owner_type/owner_id`；轮询、取消及取结果端点做 owner 校验，非本人资源统一返回 404。

6. **实施拆分计划（2–3 夜）**
   - **Night 161（数据与认证）：** 数据库表迁移、Argon2id 哈希、注册/验证/登录/找回端点、Session 管理与 CSRF 防护；配合测试 SMTP sink 完成流程测试。
   - **Night 162（配额与归属）：** UTC 周期配额原子预占/确认/释放机制、访客 IP HMAC 转换、`/api/kundoku` 和整本导入扣费接入、历史与异步任务 owner 隔离。
   - **Night 163（前端与上线准备，视需要）：** `App.tsx` 接入认证状态、配额指示与表单交互；全量回归测试与生产 SMTP 部署验证。

## 3. 测试门禁与验收结果

| 检查项 | 期望 | 实际结果 | 状态 |
|---|---|---|---|
| 全量 pytest (`pytest tests`) | 620 passed | **620 passed** in 20.29s (离线) / 23.0s (验收) | **PASS** |
| README 事实校验 (`tools/verify_readme_facts.py`) | 28/28 PASS | **28/28 PASS** | **PASS** |
| 夜间验收 (`tools/accept_night.py 160`) | FAIL (repo_clean 单项) | **FAIL: 1 fail, 1 skip in 46.5s** | **FAIL (设计行为)** |

`accept_night.py 160` 明细：
- PASS: `pytest` (620/620 passed), `rule_regression`, `engine_smoke`, `perf_envelope` (短句 16ms < 3000ms), `order_rate` (off 98.57%, on 98.63%).
- SKIP: `eval_integrity` (未登记评测归档，golden_2000 完整性正常).
- FAIL: `repo_clean` (存在既有未提交改动与未跟踪文件，此为保存现场的设计行为，不强制清理).

## 4. 提交控制

- 不登记 `NIGHT_ARTIFACTS`。
- 不在 `ROADMAP.md` 中增加自夜记录。
- 仅暂存并提交 `docs/auth_quota_design.md`、`REPORT_NIGHT160.md`、`SHIFT_LOG.md` 及 `ACCEPT_LOG.md`。
- 保留未跟踪文件与既有工作区改动。
- 直接提交至 `master` 分支，不推送远程。
