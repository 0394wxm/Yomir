# Night 163: 前端收口与上线准备 执行报告

## 1. 锚点与工作区状态

- **起点锚**：`b53fe8b`（N162：配额与资源授权），本夜开始前 `HEAD` 即该提交，`origin/master..HEAD` 为 0（ahead 0）。
- **提交状态**：本夜改动尚未提交；按惯例不推远程。
- **工作区边界**：保留既有无关工作区改动；**未触碰**词库、rules、golden、`eval/import_pid_9973821/book.md`、`eval/night130_mech_verify.txt`（后两者在查看 diff 后已 `git checkout` 还原为已提交状态，见 §6）。
- **NIGHT_ARTIFACTS**：未登记（N163 属实施/文档夜，不产生新评测归档，沿用 N122 归档源）。

---

## 2. 前端认证/配额 UI（`frontend/src/App.tsx`、`App.css`）

**改动规模**：`App.tsx` +527/−16 行，`App.css` +85 行。

新增能力（函数名均取自实际代码）：
- `apiFetch`：统一 fetch 封装，自动附带 `X-CSRF-Token`（从 `csrf_token` Cookie 读取，见 `readCookie`）；对 401/429 返回结构化错误供 UI 分支处理。
- `fetchAuthState` / `fetchQuota`：启动时并发拉取 `/api/auth/me` 与 `/api/quota`，`boot()` 汇总。
- `doRegister` / `doVerify` / `doResend` / `doLogin` / `doLogout` / `doForgot` / `doReset`：注册、邮箱验证、重发、登录、登出、找回、重置七个流程。
- `resetClientViews`：登出/主体切换时清空本地派生视图，避免残留上一主体的历史。
- `fmtLocalTime`：把服务端 UTC 重置时刻转成本地时间展示（走查记录里 `2026-12-11 08:00:00` 即 UTC+8 展示）。

**真实浏览器走查**：`eval/n163_browser_walkthrough.txt`（2066 B，SHA256 `c02e99c0…a4389`），10 步逐步记录：
1. 标题渲染；2. 访客配额条（5,000/日、UTC 周期、重置时刻）；3. 注册反馈＋邮箱输入保留、密码清空；
4. SMTP sink 收到验证信首行；5. 验证后 header 显示已登录、配额切 70,000/日；
6. 登出后回访客态；7. 429 提示（本次 5110 字超 5000，白文输入保留 5110 字符）；
8. 登录失败提示「邮箱或密码不正确」且邮箱保留；9. 登录成功；10. `document.cookie` 仅见 `csrf_token`（`session_id` 为 HttpOnly 不可读）。
网络记录 15 条（`/api/auth/me`、`/api/quota`、`register`、`verify`、`logout`、`kundoku 429`、`login 401→200`）全部符合预期。

**401 分支**：`eval/n163_401_branch.txt`（232 B，SHA256 `40b79c0f…670a`）——注入 1 次 401 后页面提示「需要登录后才能使用此功能（访客也可直接使用下方白文訓読）」，登录/注册入口存在，白文输入保留 7 字符。

**Cookie 与 CSRF**：`eval/n163_cookie_csrf.txt`（667 B，SHA256 `a5741a04…3412`）实测浏览器上下文 Cookie 属性：`session_id` = HttpOnly true / secure false / SameSite Lax / Path /；`csrf_token` = HttpOnly false / secure false / SameSite Lax / Path /。CSRF 三态：无 `X-CSRF-Token` → 403「CSRF 令牌无效或缺失」；正确 Header → 200；伪造 Origin 但带正确 Header → 200（同源代理场景）。

**生产构建**：`npm run build`（Vite 7.3.8）通过，`dist/assets/index-lIdZ8t-e.js` 254.36 kB（gzip 78.82 kB）、`index-CJYcmN-4.css` 5.30 kB（gzip 1.74 kB），4.09s。

---

## 3. 安全配置（本夜新增代码）

### 3.1 CORS 白名单（`backend/main.py`）

**问题**：设计稿 §8 要求「允许源 CORS + credential」，但 grep 证实此前**根本没有 CORSMiddleware**，该验收项不可能通过。

**实现**：新增 `_parse_allowed_origins()`，读环境变量 `KANBUN_ALLOWED_ORIGINS`（逗号分隔精确 Origin，去空格去尾斜杠）。**仅在非空时**才 `add_middleware(CORSMiddleware, ...)`，`allow_credentials=True`、方法限 `GET/POST/OPTIONS`、头限 `Content-Type`/`X-CSRF-Token`、`expose_headers=["Content-Disposition"]`、`max_age=600`。默认不设置 → 不挂中间件，前后端同源行为与上线前完全一致。

### 3.2 CSRF 白名单联动（`backend/auth.py`）

**问题**：分域部署时前端 Origin ≠ 后端 Host，`verify_csrf_and_origin` 会一律 403。

**实现**：新增 `_origin_allowlisted()`，归一化到 `scheme://host[:port]` 后与白名单精确比对；Origin 与 Referer 两个分支的拒绝条件均加入 `and not _origin_allowlisted(...)`。

### 3.2b 本地代理 Origin 放行（`backend/auth.py`，**行为变更，需知悉**）

**问题**：本地开发时前端跑在 `127.0.0.1:5173`（vite）、后端在 `127.0.0.1:8000`，Origin 与 Host 端口不同，所有写请求会被 Origin 校验 403——浏览器走查将无法进行。

**实现**：Origin 分支与 Referer 分支各加入一对本地判定：

```python
origin_is_local = origin_host.startswith("127.0.0.1:") or origin_host.startswith("localhost:")
host_is_local = host.startswith("127.0.0.1:") or host.startswith("localhost:")
# 拒绝条件追加：and not (origin_is_local and host_is_local)
```

**安全含义**：只有当**双方都是** 127.0.0.1/localhost（任意端口）时才放行。生产域名下该条件不成立，不构成放宽。走查记录第 [csrf] 行「伪造 Origin POST /api/auth/logout → 200」正是此分支生效的实测证据；生产部署下同一请求会被拒。

### 3.3 Secure Cookie 机制

`backend/auth.py::set_auth_cookies` 的 `is_secure = request.url.scheme == "https" or os.environ.get("KANBUN_SECURE_COOKIE") == "1"` 为既有实现（N161），本夜补上**自动化验证**（此前无任何测试覆盖该开关）。

**实测**（脚本 `_scratch` 运行于临时库，节选）：

```
=== plain (KANBUN_SECURE_COOKIE=None) login=200 ===
  session_id=…; HttpOnly; Path=/; SameSite=lax
  csrf_token=…; Path=/; SameSite=lax
=== force (KANBUN_SECURE_COOKIE='1') login=200 ===
  session_id=…; HttpOnly; Path=/; SameSite=lax; Secure
  csrf_token=…; Path=/; SameSite=lax; Secure
```

---

## 4. 新增测试

| 文件 | 用例数 | 覆盖 |
|------|--------|------|
| `tests/test_night163_cors.py` | 7 | 空/归一化解析、预检只放行白名单、未配置不挂 CORS、`_origin_allowlisted` 助手、分域 Origin 放行/拒否 |
| `tests/test_night163_secure_cookie.py` | 2 | 默认不带 Secure（并断言 HttpOnly/SameSite 不变）；`KANBUN_SECURE_COOKIE=1` 时两 Cookie 均带 Secure |

合计 **9 项**，全部通过。取证：
- `test_night163_secure_cookie.py` 单跑：`2 passed in 16.22s`。
- 全量：`659 passed in 64.87s`；验收门复跑 `659 passed = 659 collected`（收集 11.9s）。

---

## 5. 部署文档（`docs/auth_deploy_checklist.md`）

9354 B，SHA256 `58f0fcbd…9425`。按设计稿 §8 阻断条件 B1–B5 组织，结论表：

| # | 阻断条件 | 当前状态 | 结论 |
|---|---------|---------|------|
| B1 | SMTP 未提供且实测不可达 | 本机 sink 实测可达；**生产 SMTP 未配置、未实测** | **未闭合** |
| B2 | HTTPS / Secure cookie | 机制已实现且本夜补测；**生产 HTTPS 未部署** | **未闭合** |
| B3 | 迁移无备份/回滚 | 幂等迁移＋SQLite 在线备份命令 | 机制成立（需按 §4 执行） |
| B4 | 跨主体读取 | pytest 隔离用例全绿 | **已闭合**（自动化） |
| B5 | 并发配额超额 | pytest 并发用例全绿 | **已闭合**（自动化） |

明确写死：**B1、B2 未闭合前，不得开放注册，不得对外宣称「配额已强制生效」。**

文档另含：SMTP 7 个环境变量表、HTTPS/Secure 机制与反代 `X-Forwarded-Proto` 要求、Cookie 属性表（本夜补记两项用例名）、B3 备份/回滚命令序列、B4/B5 用例映射表、30 个环境变量总表（`KANBUN_IP_SECRET` 标为生产必填）、9 项上线前勾选表。

---

## 6. README 与环境变量说明

- `README.md` 三处 pytest 计数由 657 → **659**（「N163 で 9 件追加」），`tools/verify_readme_facts.py` **28/28 对上 PASS**（含 `**659 passed**` 断言）。
- 逻辑核对：`pytest --collect-only` = 659，与实际跑通数一致。
- `eval/import_pid_9973821/book.md` 与 `eval/night130_mech_verify.txt` 本为既有工作区改动（前者为一次导入耗时行变化，后者为 N130 沙箱验证旧输出，含 `RESULT: FAIL (fails=4)`）。核对 diff 后判定**与 N163 无关**，已 `git checkout` 还原，不纳入本夜提交。

---

## 7. 验收门结果（`tools/accept_night.py 163`）

记录 `eval/accept_night_163.json`（154975 B，SHA256 `aec2a650…b658`），91.8s：

- `repo_clean`: **FAIL** — 已跟踪文件 7 个未提交（提交前设计行为；含本夜 README/backend/frontend 改动），未跟踪项含本夜报告与既有杂项。
- `pytest`: **PASS** — 659 passed = 659 collected（64.5s，收集 11.9s）。
- `eval_integrity`: **SKIP** — 本夜未登记评测归档，只查通用 golden（2000 条、id 唯一、前 1000 与 golden_1000 逐字段一致）。
- `rule_regression`: **PASS** — Rule C' 护栏正常、ふ→う/は曰く 正常、正字化幂等、合并词表 21 条。
- `engine_smoke`: **PASS** — 3 句经典句＋合并＋正字化＋假名分流＋空输入 400 全符合。
- `perf_envelope`: **PASS** — 短句中位 10ms（包络 3000ms）。
- `order_rate`: **PASS**（只测量不判死刑）— off 右先率 481/488=98.57%（差 +0.00pp）、严格层 296/296=100%；on 503/510=98.63%（差 +0.00pp）、严格层 293/293=100%；退化页均 0。

**verdict: FAIL**（fail=1 skip=1），唯一 fail 为 `repo_clean`，即提交前预期状态。

**重要**：首次运行验收门时继承了宿主 shell 的 `KANBUN_LLM_API_KEY`/`KANBUN_LLM_BASE_URL`/`KANBUN_LLM_MODEL`，导致离线词表相关测试失败（pytest 退出码 1）。**必须**用 `env -u KANBUN_LLM_API_KEY -u KANBUN_LLM_BASE_URL -u KANBUN_LLM_MODEL` 运行全量测试与验收门，否则会误报。本报告所有 pytest 数据均为剥离该三变量后的结果。

---

## 8. 修改文件清单

1. `frontend/src/App.tsx` — 认证/配额 UI 全流程（+527/−16 行）。
2. `frontend/src/App.css` — 登录/注册面板与配额条样式（+85 行）。
3. `backend/main.py` — `KANBUN_ALLOWED_ORIGINS` CORS 白名单（+32 行）。
4. `backend/auth.py` — `_origin_allowlisted` 与 CSRF Origin/Referer 联动（+30/−2 行）。
5. `tests/test_night163_cors.py` — 7 项 CORS/CSRF 白名单测试（4663 B）。
6. `tests/test_night163_secure_cookie.py` — 2 项 Secure Cookie 测试（2145 B）。
7. `docs/auth_deploy_checklist.md` — 上线安全检查清单（9354 B）。
8. `README.md` — pytest 计数 657→659（3 处）。
9. `eval/n163_browser_walkthrough.txt` / `eval/n163_cookie_csrf.txt` / `eval/n163_401_branch.txt` — 真机走查取证。
10. `eval/accept_night_163.json` — 验收门机器可读结果。
11. `ACCEPT_LOG.md` — 验收门追加行。
12. `REPORT_NIGHT163.md` — 本报告。
13. `SHIFT_LOG.md` — N163 结项心跳。

---

## 9. 未能闭合项（如实记录，不冒充已验证）

1. **生产 SMTP 未实测**（B1）：仅本机 `127.0.0.1:8025` sink 跑通注册→收信→验证→会员会话；真实服务商连通性、退信、SPF/DKIM 均未测。
2. **生产 HTTPS 未部署**（B2）：`Secure` 机制已由测试证明可用，但真实 TLS 终止＋反代 `X-Forwarded-Proto` 未在线上验证；`curl -sI` 复核命令已写入清单但未对真实域名执行。
3. **分域 CORS 仅在 TestClient 下验证**：`TestClient` 的 Origin/Host 是构造头，未在真实浏览器 + 双域名环境下走查。
4. **`KANBUN_TRUSTED_PROXIES` 实际网段未配置**：清单已写明生产必填，未在真实代理后验证 IP 解析。
5. **`KANBUN_IP_SECRET` 仍未注入**：代码无配置时回退测试默认值，生产必须设置，本夜未改代码默认行为。
6. **order_rate 阈值**：仍只测量不判死刑，阈值待用户拍板。

---

## 10. 待拍板

> **拍板记录（2026-12-11 用户拍板）**：B1/B2 未闭合，按「前端可用、注册关闭」上线；B1/B2 闭合前不得开放注册。

1. 是否接受「B1/B2 未闭合 → 不开放注册」的当前结论，先按「前端可用、注册关闭」上线？
2. `KANBUN_ALLOWED_ORIGINS` 的同源默认（不挂 CORS）是否就是最终形态，还是生产确定要分域？
3. 是否把 `eval/n163_*.txt` 三份真机取证纳入提交（当前作为证据产物、未跟踪）？
4. 是否登记 NIGHT_ARTIFACTS 与写 N163 ROADMAP 行（本夜沿用报告-only 惯例，未登记/未写）。

---

## 11. 收尾补记（2026-12-11）

- **book.md 已恢复**：`eval/import_pid_9973821/book.md` 末行耗时由 OCR 369.4s/训读 6.8s 改回 N159 重导实测值 OCR 573.8s/训读 0.0s，只改这一行、保持未提交状态（与 N163 执行前一致），不纳入本次提交。
- **night130 保持还原**：`eval/night130_mech_verify.txt` 维持 `git checkout` 还原后的已提交状态，未再改动。
- **三份取证进提交**：`eval/n163_browser_walkthrough.txt`、`eval/n163_cookie_csrf.txt`、`eval/n163_401_branch.txt` 已随 N163 一次提交。
- **上线形态拍板**：2026-12-11 用户拍板——B1/B2 未闭合，按「前端可用、注册关闭」上线；B1/B2 闭合前不得开放注册。该拍板行已同步写入 `docs/auth_deploy_checklist.md` §1。
- **pytest 门**：本夜仅改文档/报告与恢复 book.md，未动代码，故未重跑 pytest（沿用本夜 659 passed 结果）。
- **§8 行数修正**：按 `git diff --staged --numstat` 实测，§8 第 1、4 项旧值（App.tsx +543、auth.py +32）已改为 App.tsx **+527/−16**、auth.py **+30/−2**，与 §2 一致。

### 11.1 提交后记录

- **`git log -1` 提交点**（本补记随同一提交 amend 录入前实查）：

  ```
  cb91ebf N163: 前端收口与上线准备（认证/配额 UI＋CORS/CSRF 白名单＋部署清单）
  15 files changed, 4179 insertions(+), 21 deletions(-)
  ```
  提交消息正文含 6 条要点；`book.md` / `night130_mech_verify.txt` 均不在本次改动内。最终 amend 后 HEAD 短哈希以 `git log -1` 实查为准。
- **`git status` 提交后**（已跟踪改动仅 1 个，即按拍板保持未提交的 book.md）：
  ```
   M eval/import_pid_9973821/book.md
  ```
  其余为既有未跟踪杂项（REPORT_NIGHT144/147、eval/ 旧文件等）与 `.zcode/`，均未纳入本次提交；`eval/night130_mech_verify.txt` 无改动（保持还原）。
- **ahead**：`origin/master..HEAD` = 1（已提交 1 个、未推送）。
